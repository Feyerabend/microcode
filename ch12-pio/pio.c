/*
 * pio.c: chapter 12, one PIO block of the RP2350, simulated cycle by cycle.
 *
 * PIO is a small microcoded engine for pins. Its instructions are 16-bit
 * words, each an operation, operands, and a five-bit field of side-set (pin
 * values set as the instruction starts) and delay (idle cycles after it).
 * Four state machines, each with its own program counter, registers X and
 * Y, shift registers ISR and OSR, and FIFOs of four words to and from the
 * CPU, run in parallel from one instruction memory of 32 words.
 *
 * What this follows, from the Pico SDK 2.3.1 (Raspberry Pi's own sources):
 * the encoding in hardware/pio_instructions.h and tools/pioasm; the fields
 * and their meanings in hardware/regs/pio.h (shift directions, thresholds,
 * autopull and autopush, side-set enable, wrap); the counts in
 * hardware/platform_defs.h. Where the SDK does not say, the choice is
 * noted in the code.
 *
 * Not here: IRQ to the CPU, MOV with STATUS, the RP2350's FIFO-as-RAM
 * modes, clock dividers (one cycle is one cycle), pin direction effects
 * (every pin reads what was last written to it, or what the script set).
 *
 *   pio script.pio-run      (the scripts are in run/; see the README)
 *
 * The script plays the CPU: it loads programs, configures and starts state
 * machines, writes their TX FIFOs, runs cycles, executes instructions on a
 * state machine as the CPU can (pio_sm_exec), reads RX FIFOs, and asks for
 * a trace of pins.
 */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

enum { NSM = 4, IMEM = 32, FIFO = 4 };

static uint16_t imem[IMEM];
static int loaded;

/* A program as pioasm gave it, through piojson.py. */
struct program {
    char name[64];
    int at, length, wrap_bottom, wrap_top;
    int sideset_size, sideset_opt, sideset_pindirs;
    int relocated;
};
static struct program programs[8];
static int nprograms;

static uint32_t pins;               /* the 32 GPIOs, as seen by every machine */
static long cycle;

struct sm {
    int enabled;
    int pc, delay;
    uint32_t x, y, isr, osr;
    int isr_count, osr_count;       /* bits shifted in, bits shifted out */
    uint32_t tx[FIFO], rx[FIFO];
    int tx_n, rx_n;
    int wrap_bottom, wrap_top;
    int sideset_count, sideset_opt;
    int sideset_base, out_base, out_count, set_base, set_count, in_base, jmp_pin;
    int out_right, in_right, autopull, autopush, pull_thresh, push_thresh;
    int exec_pending;               /* an instruction from OUT/MOV EXEC or the CPU */
    uint16_t exec_instr;
    int stalled;
    long executed;                  /* instructions completed */
};
static struct sm sm[NSM];
static uint32_t irq_flags;

static void die(const char *why, const char *what)
{
    fprintf(stderr, "pio: %s%s%s\n", why, what ? ": " : "", what ? what : "");
    exit(2);
}

/* ---- pins ------------------------------------------------------------------ */

static void write_pins(int base, int count, uint32_t value)
{
    for (int i = 0; i < count; i++) {
        uint32_t bit = 1u << ((base + i) & 31);
        if (value >> i & 1) pins |= bit; else pins &= ~bit;
    }
}

static uint32_t read_pins(int base)
{
    return pins >> base | (base ? pins << (32 - base) : 0);    /* rotated, as wrapping */
}

/* ---- shift registers and FIFOs ------------------------------------------------ */

static int push_rx(struct sm *s, uint32_t v)
{
    if (s->rx_n == FIFO) return 0;
    s->rx[s->rx_n++] = v;
    return 1;
}

static int pull_tx(struct sm *s, uint32_t *v)
{
    if (s->tx_n == 0) return 0;
    *v = s->tx[0];
    memmove(s->tx, s->tx + 1, sizeof s->tx[0] * (size_t)--s->tx_n);
    return 1;
}

static uint32_t shift_out(struct sm *s, int n)
{
    uint32_t v;
    if (n == 32) { v = s->osr; s->osr = 0; }
    else if (s->out_right) { v = s->osr & ((1u << n) - 1); s->osr >>= n; }
    else { v = s->osr >> (32 - n); s->osr <<= n; }
    s->osr_count = s->osr_count + n > 32 ? 32 : s->osr_count + n;
    return v;
}

static void shift_in(struct sm *s, uint32_t v, int n)
{
    if (n < 32) v &= (1u << n) - 1;
    if (n == 32) s->isr = v;
    else if (s->in_right) s->isr = s->isr >> n | v << (32 - n);
    else s->isr = s->isr << n | v;
    s->isr_count = s->isr_count + n > 32 ? 32 : s->isr_count + n;
}

static uint32_t reverse(uint32_t v)
{
    uint32_t r = 0;
    for (int i = 0; i < 32; i++) r |= (v >> i & 1) << (31 - i);
    return r;
}

/* ---- one instruction ---------------------------------------------------------- */

/* Run instruction w on machine s. Returns 0 if it stalls (it will run again
 * next cycle), 1 if it completed and pc moves on, 2 if it completed and set
 * pc itself (a jump, or OUT/MOV to PC), 3 if it completed by handing the
 * machine an instruction to execute next (OUT/MOV EXEC). */
static int execute(int k, uint16_t w)
{
    struct sm *s = &sm[k];
    int op = w >> 13, arg1 = w >> 5 & 7, arg2 = w & 31, n = arg2 ? arg2 : 32;
    uint32_t v = 0;
    switch (op) {
    case 0: {                                   /* JMP cond, addr */
        int take = 0;
        switch (arg1) {
        case 0: take = 1; break;
        case 1: take = s->x == 0; break;
        case 2: take = s->x != 0; s->x--; break;        /* x--: test, then decrement */
        case 3: take = s->y == 0; break;
        case 4: take = s->y != 0; s->y--; break;
        case 5: take = s->x != s->y; break;
        case 6: take = pins >> s->jmp_pin & 1; break;
        case 7: take = s->osr_count < s->pull_thresh; break;   /* !OSRE */
        }
        if (take) { s->pc = arg2; return 2; }
        return 1;
    }
    case 1: {                                   /* WAIT polarity, source, index */
        int pol = w >> 7 & 1, src = w >> 5 & 3, idx = w & 31, level = 0;
        if (src == 0) level = pins >> idx & 1;
        else if (src == 1) level = pins >> ((s->in_base + idx) & 31) & 1;
        else if (src == 2) {
            level = irq_flags >> (idx & 7) & 1;
            if (level == pol && pol) irq_flags &= ~(1u << (idx & 7));   /* wait 1 irq clears it */
        } else level = pins >> ((s->jmp_pin + idx) & 31) & 1;
        return level == pol;
    }
    case 2:                                     /* IN source, count */
        if (s->autopush && s->isr_count >= s->push_thresh) {
            if (!push_rx(s, s->isr)) return 0;
            s->isr = 0; s->isr_count = 0;
        }
        switch (arg1) {
        case 0: v = read_pins(s->in_base); break;
        case 1: v = s->x; break;
        case 2: v = s->y; break;
        case 3: v = 0; break;
        case 6: v = s->isr; break;
        case 7: v = s->osr; break;
        default: die("IN from a reserved source", NULL);
        }
        shift_in(s, v, n);
        if (s->autopush && s->isr_count >= s->push_thresh && push_rx(s, s->isr)) {
            s->isr = 0; s->isr_count = 0;
        }
        return 1;
    case 3:                                     /* OUT destination, count */
        if (s->autopull && s->osr_count >= s->pull_thresh) {
            if (!pull_tx(s, &s->osr)) return 0;             /* stall: nothing to shift */
            s->osr_count = 0;
        }
        v = shift_out(s, n);
        if (s->autopull && s->osr_count >= s->pull_thresh && pull_tx(s, &s->osr))
            s->osr_count = 0;                               /* refilled at once */
        switch (arg1) {
        case 0: write_pins(s->out_base, s->out_count, v); break;
        case 1: s->x = v; break;
        case 2: s->y = v; break;
        case 3: break;
        case 4: break;                          /* PINDIRS: directions are not modelled */
        case 5: s->pc = v & 31; return 2;
        case 6: s->isr = v; s->isr_count = n; break;
        case 7: s->exec_pending = 1; s->exec_instr = (uint16_t)v; return 3;
        }
        return 1;
    case 4:
        if (!(w & 0x80)) {                      /* PUSH iffull, block */
            if ((w & 0x40) && s->isr_count < s->push_thresh) return 1;
            if (!push_rx(s, s->isr)) {
                if (w & 0x20) return 0;         /* block: stall until there is room */
                return 1;                       /* noblock: dropped (the SDK sets a flag) */
            }
        } else {                                /* PULL ifempty, block */
            if ((w & 0x40) && s->osr_count < s->pull_thresh) return 1;
            if (!pull_tx(s, &s->osr)) {
                if (w & 0x20) return 0;
                s->osr = s->x;                  /* noblock on empty: OSR <- X */
            }
            s->osr_count = 0;
            return 1;
        }
        s->isr = 0; s->isr_count = 0;
        return 1;
    case 5: {                                   /* MOV destination, op, source */
        int mop = w >> 3 & 3, src = w & 7;
        switch (src) {
        case 0: v = read_pins(s->in_base); break;
        case 1: v = s->x; break;
        case 2: v = s->y; break;
        case 3: v = 0; break;
        case 6: v = s->isr; break;
        case 7: v = s->osr; break;
        default: die("MOV from a source not modelled (STATUS)", NULL);
        }
        if (mop == 1) v = ~v;
        else if (mop == 2) v = reverse(v);
        switch (arg1) {
        case 0: write_pins(s->out_base, s->out_count, v); break;
        case 1: s->x = v; break;
        case 2: s->y = v; break;
        case 3: break;                          /* PINDIRS */
        case 4: s->exec_pending = 1; s->exec_instr = (uint16_t)v; return 3;
        case 5: s->pc = v & 31; return 2;
        case 6: s->isr = v; s->isr_count = 0; break;
        case 7: s->osr = v; s->osr_count = 0; break;
        }
        return 1;
    }
    case 6: {                                   /* IRQ clear, wait, index */
        int idx = w & 7;
        if (w & 0x40) irq_flags &= ~(1u << idx);
        else irq_flags |= 1u << idx;
        return 1;                               /* (IRQ WAIT is not modelled) */
    }
    default:                                    /* SET destination, data */
        switch (arg1) {
        case 0: write_pins(s->set_base, s->set_count, (uint32_t)arg2); break;
        case 1: s->x = (uint32_t)arg2; break;
        case 2: s->y = (uint32_t)arg2; break;
        case 4: break;                          /* PINDIRS */
        default: die("SET to a reserved destination", NULL);
        }
        return 1;
    }
}

/* Side-set and delay share bits 12 to 8. With side-set count c (which
 * includes the enable bit, if side-set is optional), the top c bits are
 * side-set and the rest delay. Side-set happens as the instruction starts,
 * even if it then stalls (as the SDK's ws2812.pio notes). */
static void sideset(struct sm *s, uint16_t w, int *delay)
{
    int field = w >> 8 & 31, c = s->sideset_count;
    *delay = field & ((1 << (5 - c)) - 1);
    if (!c) return;
    int ss = field >> (5 - c);
    if (s->sideset_opt) {
        if (!(ss >> (c - 1) & 1)) return;       /* the enable bit is clear */
        write_pins(s->sideset_base, c - 1, (uint32_t)ss);
    } else {
        write_pins(s->sideset_base, c, (uint32_t)ss);
    }
}

static void step(int k)
{
    struct sm *s = &sm[k];
    int delay, r;
    uint16_t w;
    if (!s->enabled) return;
    if (s->delay) { s->delay--; s->stalled = 0; return; }
    w = s->exec_pending ? s->exec_instr : imem[s->pc];
    sideset(s, w, &delay);
    int from_exec = s->exec_pending;
    r = execute(k, w);
    if (r == 0) { s->stalled = 1; return; }
    s->stalled = 0;
    s->executed++;
    if (from_exec && r != 3) s->exec_pending = 0;
    if (r == 1 && !from_exec)
        s->pc = s->pc == s->wrap_top ? s->wrap_bottom : (s->pc + 1) & 31;
    if (r == 3 && !from_exec)                   /* the exec'd instruction runs next; then on */
        s->pc = s->pc == s->wrap_top ? s->wrap_bottom : (s->pc + 1) & 31;
    s->delay = r == 3 ? 0 : delay;              /* (the delay of an OUT/MOV EXEC is ignored) */
}

/* ---- the script ------------------------------------------------------------- */

static int load_program(const char *path)
{
    FILE *f = fopen(path, "r");
    char line[256];
    struct program *p = NULL;
    if (!f) die("cannot open", path);
    while (fgets(line, sizeof line, f)) {
        unsigned w;
        if (line[0] == '#' || line[0] == '\n') continue;
        if (!strncmp(line, "program ", 8)) {
            if (nprograms == 8) die("too many programs", path);
            p = &programs[nprograms++];
            memset(p, 0, sizeof *p);
            sscanf(line + 8, "%63s", p->name);
            p->at = loaded;
        } else if (p && sscanf(line, "wrap %d %d", &p->wrap_bottom, &p->wrap_top) == 2) {
        } else if (p && sscanf(line, "sideset %d %d %d", &p->sideset_size, &p->sideset_opt,
                               &p->sideset_pindirs) == 3) {
        } else if (p && sscanf(line, "%x", &w) == 1) {
            if (loaded == IMEM) die("the 32 words of instruction memory are full", path);
            imem[loaded++] = (uint16_t)w;
            p->length++;
        } else die("not a line of a program file", line);
    }
    fclose(f);
    return 0;
}

static struct program *find(const char *name)
{
    for (int i = 0; i < nprograms; i++)
        if (!strcmp(programs[i].name, name)) return &programs[i];
    die("no program", name);
    return NULL;
}

/* A jump, OUT PC or MOV PC inside a program jumps to its own addresses: as
 * the SDK does when it loads a program at an offset, add it to JMP targets. */
static void relocate(struct program *p)
{
    if (p->relocated++) return;
    for (int a = p->at; a < p->at + p->length; a++)
        if ((imem[a] >> 13) == 0)
            imem[a] = (uint16_t)((imem[a] & ~31u) | ((imem[a] + p->at) & 31));
}

static long trace_mask;
static int count_pin = -1;
static long rising;

static void print_trace(void)
{
    printf("%6ld  ", cycle);
    for (int b = 31; b >= 0; b--)
        if (trace_mask >> b & 1) putchar(pins >> b & 1 ? '1' : '0');
    for (int k = 0; k < NSM; k++)
        if (sm[k].enabled)
            printf("  sm%d %02d%s", k, sm[k].exec_pending ? 99 : sm[k].pc,
                   sm[k].stalled ? " stall" : sm[k].delay ? " delay" : "");
    printf("\n");
}

static void run(long n, int until_stalled)
{
    for (long i = 0; i < n; i++) {
        uint32_t before = pins;
        for (int k = 0; k < NSM; k++) step(k);
        cycle++;
        if (count_pin >= 0 && !(before >> count_pin & 1) && (pins >> count_pin & 1)) rising++;
        if (trace_mask) print_trace();
        if (until_stalled >= 0 && sm[until_stalled].stalled) return;
    }
    if (until_stalled >= 0) die("the machine did not stall", NULL);
}

static void configure(int k, char *opts)
{
    struct sm *s = &sm[k];
    for (char *t = strtok(opts, " \t\n"); t; t = strtok(NULL, " \t\n")) {
        char key[32];
        int v = 0;
        char word[32] = "";
        if (sscanf(t, "%31[^=]=%31s", key, word) != 2) die("not key=value", t);
        v = atoi(word);
        if (!strcmp(key, "program")) {
            struct program *p = find(word);
            relocate(p);
            s->pc = p->at;
            s->wrap_bottom = p->at + p->wrap_bottom;
            s->wrap_top = p->at + p->wrap_top;
            s->sideset_count = p->sideset_size + p->sideset_opt;
            s->sideset_opt = p->sideset_opt;
        }
        else if (!strcmp(key, "sideset_base")) s->sideset_base = v;
        else if (!strcmp(key, "out_base")) s->out_base = v;
        else if (!strcmp(key, "out_count")) s->out_count = v;
        else if (!strcmp(key, "set_base")) s->set_base = v;
        else if (!strcmp(key, "set_count")) s->set_count = v;
        else if (!strcmp(key, "in_base")) s->in_base = v;
        else if (!strcmp(key, "jmp_pin")) s->jmp_pin = v;
        else if (!strcmp(key, "out_shift")) s->out_right = !strcmp(word, "right");
        else if (!strcmp(key, "in_shift")) s->in_right = !strcmp(word, "right");
        else if (!strcmp(key, "autopull")) { s->autopull = 1; s->pull_thresh = v ? v : 32; }
        else if (!strcmp(key, "autopush")) { s->autopush = 1; s->push_thresh = v ? v : 32; }
        else die("unknown setting", key);
    }
}

int main(int argc, char **argv)
{
    FILE *f;
    char line[512];
    if (argc != 2) { fprintf(stderr, "usage: pio script.pio-run\n"); return 2; }
    if (!(f = fopen(argv[1], "r"))) die("cannot open", argv[1]);
    for (int k = 0; k < NSM; k++) {
        sm[k].pull_thresh = sm[k].push_thresh = 32;
        sm[k].osr_count = 32;                   /* an empty OSR, as after a reset */
        sm[k].out_right = sm[k].in_right = 1;   /* the SDK's default config shifts right */
    }
    while (fgets(line, sizeof line, f)) {
        char *p = line, word[256];
        int k;
        long n;
        unsigned v;
        while (isspace((unsigned char)*p)) p++;
        if (!*p || *p == '#') continue;
        if (sscanf(p, "load %255s", word) == 1) load_program(word);
        else if (sscanf(p, "sm %d %n", &k, (int *)&n) == 1 && k >= 0 && k < NSM) {
            configure(k, p + n);
        }
        else if (sscanf(p, "start %d", &k) == 1) sm[k].enabled = 1;
        else if (sscanf(p, "tx %d %i", &k, (int *)&v) == 2) {
            if (sm[k].tx_n == FIFO) die("the TX FIFO is full", p);
            sm[k].tx[sm[k].tx_n++] = v;
        }
        else if (sscanf(p, "run until %d stalls", &k) == 1) run(100000000L, k);
        else if (sscanf(p, "run %ld", &n) == 1) run(n, -1);
        else if (sscanf(p, "exec %d %x", &k, &v) == 2) {
            /* As the CPU writes SMx_INSTR: the instruction runs at once, here
             * in a cycle of its own. */
            sm[k].exec_pending = 1;
            sm[k].exec_instr = (uint16_t)v;
            int was = sm[k].enabled;
            sm[k].enabled = 1;
            step(k);
            sm[k].enabled = was;
            cycle++;
        }
        else if (sscanf(p, "rx %d", &k) == 1) {
            uint32_t r;
            if (!sm[k].rx_n) die("the RX FIFO is empty", p);
            r = sm[k].rx[0];
            memmove(sm[k].rx, sm[k].rx + 1, sizeof r * (size_t)--sm[k].rx_n);
            printf("rx %d %u\n", k, r);
        }
        else if (sscanf(p, "trace %i", (int *)&v) == 1) trace_mask = v;
        else if (sscanf(p, "count %d", &k) == 1) { count_pin = k; rising = 0; }
        else if (!strncmp(p, "rising", 6)) printf("rising %ld\n", rising);
        else if (!strncmp(p, "cycles", 6)) printf("cycles %ld\n", cycle);
        else if (sscanf(p, "say %255[^\n]", word) == 1) printf("%s\n", word);
        else die("not a line of a script", p);
    }
    fclose(f);
    return 0;
}
