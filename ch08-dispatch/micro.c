/*
 * micro.c: chapter 5, the machine of chapter 4 with micro-subroutines.
 *
 * New since chapter 4: 'call' and 'ret' (conditions 10 and 11) with a
 * return stack of 8 addresses; a second output port, standard error
 * (out with a = 1); constant data that the microprogram image puts in M
 * (lines 'm <address> <word>'); and the loader's checks and messages of
 * section 7 of the specification.
 *
 * The machine of chapter 2, made able to run the stack machine of
 * *Growing a Machine* (specification version 2) as its macro machine:
 *
 *   - sixteen registers of 32 bits, and a fourth flag, V (overflow);
 *   - a main memory M of 32-bit words, read and written by microwords;
 *   - a constant in each microword, for the B input of the ALU;
 *   - a byte output port;
 *   - a dispatch table: one microword can send control to the microcode
 *     of the macro instruction whose opcode it has just read.
 *
 * A microword is 64 bits, from the top bit down:
 *
 *   63-60  alu    what the ALU computes
 *   59-56  a      register on the A input
 *   55-52  b      register on the B input ...
 *   51     k      ... or, if this bit is 1, the constant instead
 *   50-47  dest   register the result is written to ...
 *   46     we     ... if this bit is 1
 *   45-44  mem    0 none; 1 read: the result is M[A]; 2 write: M[A] = B;
 *                 3 out: write the low byte of B to standard output, or,
 *                 if the a field is 1, to standard error
 *   43-40  cond   0 never, 1 Z, 2 NZ, 3 C, 4 NC, 5 N, 6 NN, 7 LT, 8 GE,
 *                 9 dispatch, 10 call: push next on the return stack and
 *                 go to alt, 11 ret: go to the address popped, 15 halt
 *   39-30  next   the following microword if cond does not hold
 *   29-20  alt    the following microword if cond holds
 *   19-0   const  a constant, signed; for halt, the exit status
 *
 * "dispatch" (chapter 8, after the CADR's dispatch) takes a field of the
 * result and looks it up in a dispatch memory of 1024 entries. For a
 * dispatch word, the constant field says where and what:
 *
 *   9-0    base   the table's first entry in the dispatch memory
 *   12-10  len    the field is len bits (1 to 7) ...
 *   16-13  shift  ... starting at this bit of the result
 *   17     wide   if the value does not fit in len bits, use the entry
 *                 after the table's last (base + 2^len): its default
 *   18     count  count this dispatch as a macro instruction, for -s
 *
 * Each entry is a micro-address and a transfer type: 0 jump there; 1 call
 * it, as 'call' does, returning to the dispatch word's next; 2 fall
 * through to the dispatch word's next, as if there had been no dispatch.
 * 'io 6 B' writes an entry while the machine runs: B is the entry's index
 * shifted left 12, its type shifted left 10, and its address.
 *
 *   micro [-t] [-d] [-s] [-c max] interp.hex [program.vm | rN=value ...]
 *
 *   -t   trace: one line per cycle, to standard error
 *   -d   list the control store and the dispatch table, and stop
 *   -s   statistics at the end, to standard error: cycles per opcode
 *   -c   stop with an error after max cycles (default 100000000)
 *
 * With a program, the machine loads it into M from address 0, puts its
 * length in r0, and runs; at halt it exits with the status the halt word
 * gives. Without one, the registers start as given, and at halt it prints
 * them, as in chapters 1 to 3.
 *
 * Exit status: the halt word's; 2 for a program file that cannot be
 * loaded; 3 for a micro-machine error (a bad interp.hex, a memory address
 * out of range, no halt).
 */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

enum { STORE = 1024, NREG = 16, DMEM = 1024, MEMSIZE = 1 << 17, NOPS = 129 };
enum { D_JUMP, D_CALL, D_FALL };

enum { A, B, ADD, SUB, AND, OR, XOR, SHL, SHR, ZERO, INC, DEC, NOT, NALU };
enum { NEVER, IFZ, IFNZ, IFC, IFNC, IFN, IFNN, IFLT, IFGE, DISPATCH, CALL, RET,
       IFV, IFNV, HALT = 15 };
enum { RSTACK = 8 };
enum { NOMEM, READ, WRITE, OUT };

static const char *cond_name[] = {
    "", "Z", "NZ", "C", "NC", "N", "NN", "LT", "GE", "", "", "", "V", "NV"
};

static uint64_t store[STORE];
static int loaded;                  /* words 0 .. loaded-1 are the program */
static unsigned dmem[DMEM];         /* type << 10 | address */
static char dset[DMEM];             /* entries given in the image, for -d */
static uint32_t r[NREG];
static uint32_t M[MEMSIZE];
static unsigned rstack[RSTACK];
enum { NTASK = 4 };                 /* tasks: see below, before main */
static unsigned tpc[NTASK];         /* each task's micro-pc while it waits */
static int has_task[NTASK];         /* given a start by a 't' line */
enum { MAXDATA = 4096 };
static unsigned data_addr[MAXDATA];  /* where the data lines went, for -d */
static int ndata;     /* the return stack of call and ret */
static int rsp;

#define FIELD(w, hi, lo) ((unsigned)(((w) >> (lo)) & ((1ull << ((hi) - (lo) + 1)) - 1)))

struct micro {
    unsigned alu, a, b, k, dest, we, mem, cond, next, alt, task;
    int32_t konst;
};

static struct micro decode(uint64_t w)
{
    struct micro m = {
        FIELD(w, 63, 60), FIELD(w, 59, 56), FIELD(w, 55, 52), FIELD(w, 51, 51),
        FIELD(w, 50, 47), FIELD(w, 46, 46), FIELD(w, 45, 44), FIELD(w, 43, 40),
        FIELD(w, 39, 30), FIELD(w, 29, 20), 0, 0
    };
    m.task = FIELD(w, 19, 19);
    m.konst = (int32_t)(FIELD(w, 18, 0) << 13) >> 13;     /* sign-extend */
    return m;
}

/* The B input as text: a register or the constant. */
static void b_text(char *s, size_t n, struct micro m)
{
    if (m.k)
        snprintf(s, n, "%d", m.konst);
    else
        snprintf(s, n, "r%u", m.b);
}

/* The ALU expression as text, for listings and traces. */
static void alu_text(char *s, size_t n, struct micro m)
{
    static const char *op[] = { "", "", "+", "-", "&", "|", "^" };
    char bt[16];
    b_text(bt, sizeof bt, m);
    switch (m.alu) {
    case A:    snprintf(s, n, "r%u", m.a); break;
    case B:    snprintf(s, n, m.k ? "%s" : "b %s", bt); break;
    case ADD: case SUB: case AND: case OR: case XOR:
               snprintf(s, n, "r%u %s %s", m.a, op[m.alu], bt); break;
    case SHL:  snprintf(s, n, "r%u << 1", m.a); break;
    case SHR:  snprintf(s, n, "r%u >> 1", m.a); break;
    case ZERO: snprintf(s, n, "0"); break;
    case INC:  snprintf(s, n, "r%u + 1", m.a); break;
    case DEC:  snprintf(s, n, "r%u - 1", m.a); break;
    case NOT:  snprintf(s, n, "~r%u", m.a); break;
    default:   snprintf(s, n, "alu?%u", m.alu); break;
    }
}

/* One microword as text: "r5 <- M[r1]; dispatch". */
static void disasm(char *s, size_t n, uint64_t w)
{
    struct micro m = decode(w);
    char e[40], bt[16];
    int k = 0;
    b_text(bt, sizeof bt, m);
    if (m.cond == HALT) {
        if (m.konst)
            snprintf(s, n, "halt %d", m.konst);
        else
            snprintf(s, n, "halt");
        return;
    }
    if (m.mem == READ)
        k = snprintf(s, n, "r%u <- M[r%u]", m.dest, m.a);
    else if (m.mem == WRITE)
        k = snprintf(s, n, "M[r%u] <- %s", m.a, bt);
    else if (m.mem == OUT)
        k = m.a < 2 ? snprintf(s, n, "%s %s", m.a ? "err" : "out", bt)
                    : snprintf(s, n, "io %u %s", m.a, bt);
    else {
        alu_text(e, sizeof e, m);
        if (m.we)
            k = snprintf(s, n, "r%u <- %s", m.dest, e);
        else
            k = snprintf(s, n, "test %s", e);
    }
    if (m.cond == DISPATCH) {
        unsigned raw = FIELD(w, 18, 0);
        k += snprintf(s + k, n - k, "; dispatch @%03x:%u:%u:%s%s", raw & 1023, raw >> 10 & 7,
                      raw >> 13 & 15, raw >> 17 & 1 ? "w" : "", raw >> 18 & 1 ? "c" : "");
    }
    else if (m.cond == CALL)
        k += snprintf(s + k, n - k, "; call %03x", m.alt);
    else if (m.cond == RET)
        k += snprintf(s + k, n - k, "; ret");
    else if (m.cond == NEVER)
        k += snprintf(s + k, n - k, "; goto %03x", m.next);
    else
        k += snprintf(s + k, n - k, "; if %s goto %03x else %03x",
                      cond_name[m.cond], m.alt, m.next);
    if (m.task && k < (int)n)
        snprintf(s + k, n - k, "; task");
}

/* Is this word one the machine can run? Returns a reason, or NULL. */
static const char *check(uint64_t w)
{
    struct micro m = decode(w);
    if (m.alu >= NALU) return "undefined ALU operation";
    if (m.cond > IFNV && m.cond != HALT) return "undefined condition";
    if (m.mem == OUT && m.a > 6) return "undefined output port";
    if (m.cond == DISPATCH) {
        unsigned raw = FIELD(w, 18, 0);
        if ((raw >> 10 & 7) == 0) return "a dispatch on a field of no bits";
    }
    if (m.task && m.cond == HALT) return "a halt cannot give up the processor";
    if (m.mem == READ && !m.we) return "a read must write a register";
    if ((m.mem == WRITE || m.mem == OUT) && m.we) return "a write cannot also write a register";
    return NULL;                    /* the addresses are checked once all are loaded */
}

static int load(const char *path)
{
    FILE *f = fopen(path, "r");
    char line[256];
    int lineno = 0;
    if (!f) { perror(path); return -1; }
    while (fgets(line, sizeof line, f)) {
        char *p = line, *end;
        unsigned long long w;
        const char *why;
        lineno++;
        if (strchr(p, '#')) *strchr(p, '#') = 0;
        while (isspace((unsigned char)*p)) p++;
        if (!*p) continue;
        if (*p == 'm' && isspace((unsigned char)p[1])) {      /* m <address> <word> */
            unsigned long a = strtoul(p + 1, &end, 16), v = 0;
            char *e2;
            if (end != p + 1)
                v = strtoul(end, &e2, 16);
            if (end == p + 1 || e2 == end || a >= MEMSIZE || v > 0xffffffffUL) {
                fprintf(stderr, "%s:%d: bad data line\n", path, lineno);
                fclose(f); return -1;
            }
            while (isspace((unsigned char)*e2)) e2++;
            if (*e2) {
                fprintf(stderr, "%s:%d: bad data line\n", path, lineno);
                fclose(f); return -1;
            }
            M[a] = (uint32_t)v;
            data_addr[ndata++ % MAXDATA] = (unsigned)a;
            continue;
        }
        if (*p == 't' && isspace((unsigned char)p[1])) {      /* t <task> <address> */
            unsigned long t = strtoul(p + 1, &end, 10), a = 0;
            char *e2 = end;
            if (end != p + 1)
                a = strtoul(end, &e2, 16);
            while (isspace((unsigned char)*e2)) e2++;
            if (end == p + 1 || e2 == end || *e2 || t < 1 || t >= NTASK || a >= STORE) {
                fprintf(stderr, "%s:%d: bad task line\n", path, lineno);
                fclose(f); return -1;
            }
            tpc[t] = (unsigned)a;
            has_task[t] = 1;
            continue;
        }
        if (*p == 'd' && isspace((unsigned char)p[1])) {      /* d <index> <type> <address> */
            unsigned long ix, ty, ad;
            char *e2, *e3;
            ix = strtoul(p + 1, &end, 16);
            ty = strtoul(end, &e2, 16);
            ad = strtoul(e2, &e3, 16);
            while (isspace((unsigned char)*e3)) e3++;
            if (end == p + 1 || e2 == end || e3 == e2 || *e3 || ix >= DMEM || ty > D_FALL
                || ad >= STORE) {
                fprintf(stderr, "%s:%d: bad dispatch entry\n", path, lineno);
                fclose(f); return -1;
            }
            dmem[ix] = (unsigned)(ty << 10 | ad);
            dset[ix] = 1;
            continue;
        }
        w = strtoull(p, &end, 16);
        if (end - p > 16) end = p;                          /* too many digits */
        while (end != p && isspace((unsigned char)*end)) end++;
        if (end == p || *end) {
            fprintf(stderr, "%s:%d: not a microword\n", path, lineno);
            fclose(f); return -1;
        }
        if (loaded == STORE) {
            fprintf(stderr, "%s:%d: control store full (%d words)\n",
                    path, lineno, STORE);
            fclose(f); return -1;
        }
        if ((why = check(w))) {
            fprintf(stderr, "%s:%d: %s\n", path, lineno, why);
            fclose(f); return -1;
        }
        store[loaded++] = w;
    }
    fclose(f);
    if (loaded == 0) { fprintf(stderr, "%s: no microwords\n", path); return -1; }
    return 0;
}

/* The macro program: a .vm file of version 1 (grow/ch05-files/FORMAT.md),
 * with the checks and messages of section 7 of the specification, made in
 * the order it lists them. */
static int load_program(const char *path)
{
    FILE *f = fopen(path, "rb");
    static unsigned char buf[8 + 4 * 65536 + 1];
    size_t len;
    int32_t n;
    const char *why = NULL;
    if (!f) { why = "cannot open"; goto bad; }
    len = fread(buf, 1, sizeof buf, f);
    fclose(f);
    if (len < 8) why = "too short to be a program";
    else if (memcmp(buf, "SVM", 3)) why = "not a program (wrong magic number)";
    else if (buf[3] != 1) why = "unknown format version";
    else {
        n = (int32_t)(buf[4] | buf[5] << 8 | buf[6] << 16 | (uint32_t)buf[7] << 24);
        if (n < 1 || n > 65536) why = "bad code length";
        else if (len < 8 + 4 * (size_t)n) why = "code ends early";
        else if (len > 8 + 4 * (size_t)n) why = "extra bytes after the code";
        else {
            for (int32_t i = 0; i < n; i++) {
                unsigned char *b = buf + 8 + 4 * i;
                M[i] = b[0] | b[1] << 8 | b[2] << 16 | (uint32_t)b[3] << 24;
            }
            r[0] = (uint32_t)n;
            return 0;
        }
    }
bad:
    fprintf(stderr, "%s: %s\n", path, why);
    return -1;
}

/* ---- A Lisp image (chapter 8) ------------------------------------------
 *
 * lisp/image.lm, written by lisp/dump.py from Lantern's compiled code:
 * 'sym NAME WORD' and 'fn NAME WORD' name values, 'heap N' is how many
 * conses the constants took, and '@ADDRESS WORD' fills M. The function to
 * run is named on the command line; it goes in r0, the heap count in r1.
 * At the halt, the value in r7 is printed, as Lantern would print it. */

enum { MAXNAMES = 256, HEAP = 80000 };
static char name_of[MAXNAMES][64];
static uint32_t word_of[MAXNAMES];
static int nnames;

static int load_image(const char *path, const char *main_fn)
{
    FILE *f = fopen(path, "r");
    char line[256], name[128];
    unsigned long a, w;
    int lineno = 0, found = 0;
    if (!f) { perror(path); return -1; }
    while (fgets(line, sizeof line, f)) {
        lineno++;
        if (line[0] == '#' || line[0] == '\n') continue;
        if (sscanf(line, "@%lx %lx", &a, &w) == 2 && a < MEMSIZE) {
            M[a] = (uint32_t)w;
        } else if ((sscanf(line, "sym %127s %lx", name, &w) == 2 ||
                    sscanf(line, "fn %127s %lx", name, &w) == 2) && nnames < MAXNAMES) {
            snprintf(name_of[nnames], sizeof name_of[0], "%s", name);
            word_of[nnames++] = (uint32_t)w;
            int same = strlen(name) == strlen(main_fn);
            for (size_t c = 0; same && name[c]; c++)
                same = toupper((unsigned char)name[c]) == toupper((unsigned char)main_fn[c]);
            if (line[0] == 'f' && same) {
                r[0] = (uint32_t)w;
                found = 1;
            }
        } else if (sscanf(line, "heap %lx", &w) == 1) {
            r[1] = (uint32_t)w;
        } else {
            fprintf(stderr, "%s:%d: not a line of an image\n", path, lineno);
            fclose(f);
            return -1;
        }
    }
    fclose(f);
    if (!found) {
        fprintf(stderr, "%s: no function %s\n", path, main_fn);
        return -1;
    }
    return 0;
}

/* Print a value as Lantern prints it: numbers, symbols, lists. */
static void print_value(uint32_t x, int depth)
{
    if (depth > 1000) { printf("..."); return; }
    switch (x & 7) {
    case 0: printf("%d", (int32_t)x >> 3); return;
    case 1:
        printf("(");
        for (;;) {
            uint32_t cell = HEAP + (x >> 2);
            print_value(M[cell], depth + 1);
            x = M[cell + 1];
            if ((x & 7) != 1) break;
            printf(" ");
        }
        if (x != 4) { printf(" . "); print_value(x, depth + 1); }
        printf(")");
        return;
    default:
        for (int i = 0; i < nnames; i++)
            if (word_of[i] == x) {
                if ((x & 7) == 2) printf("#<Compiled-function %s>", name_of[i]);
                else printf("%s", name_of[i]);
                return;
            }
        printf("#<%08x>", x);
    }
}

static void print_regs(FILE *out)
{
    for (int i = 0; i < NREG; i++)
        fprintf(out, "%sr%d=%08x", i ? " " : "", i, r[i]);
    fprintf(out, "\n");
}

/* Statistics: cycles and count per opcode, from one dispatch to the next,
 * counting the emulator's cycles only. */
static long op_count[NOPS], op_cycles[NOPS];

/* ---- Tasks ------------------------------------------------------------
 *
 * Task 0 is the emulator, the interpreter of the macro machine; tasks 1 to
 * 3 serve devices, and the higher the number, the higher the priority.
 * Each task has its own micro-pc, and its own copy of registers 12 to 15
 * (r0 to r11 are shared). A word with the task bit set gives up the
 * processor (see the end of main). */

static unsigned task;               /* the task running */
static uint32_t bank[NTASK][4];     /* each task's r12 to r15 */
static long tcycles[NTASK];

static uint32_t *reg(unsigned i)
{
    return i < 12 ? &r[i] : &bank[task][i - 12];
}

/* ---- The display ------------------------------------------------------
 *
 * A raster display in the manner of the Alto's: every LINE cycles a new
 * scan line starts, and while it is shown, at the end of the line after
 * the retrace, the display takes one word of bitmap every PERIOD cycles
 * from a FIFO of 16 words. Task 2, the data
 * task, keeps the FIFO filled from the bitmap in M; task 1, the line task,
 * wakes it at the start of each line. The display never touches M: the
 * processor makes every memory reference.
 *
 * The bitmap is LINES lines of WORDS words at BMAP, and word i of it holds
 * i, so the display can check that it is shown each word in order.
 *
 * Its ports, the task-specific functions of this device ('io N B'):
 *   2  put B in the FIFO
 *   3  the data task goes to sleep: no wakeups until the next line
 *   4  wake the data task
 *   5  the line task is done with this line */

enum { FIFO = 16, WORDS = 38, LINES = 808, BMAP = 72000 };
static long period, line;           /* -P and -L: 0 means no display */
static int display;
static uint32_t fifo[FIFO];
static int fhead, fcount, data_awake, line_request, words_left;
static uint32_t expect;             /* the bitmap word that should come next */
static long shown, underruns, wrong, overruns, longest_wait;
static long waiting_since[NTASK] = { -1, -1, -1, -1 };

static int wants(unsigned t)
{
    switch (t) {
    case 0: return 1;
    case 1: return line_request;
    case 2: return data_awake && fcount <= FIFO - 2;
    default: return 0;
    }
}

static void display_tick(long cycle)
{
    long phase = cycle % line;
    if (phase == 0) {               /* a new scan line */
        words_left = WORDS;
        line_request = 1;
    }
    long first = line - period * WORDS;     /* the line is shown at its end */
    if (words_left > 0 && phase >= first && (phase - first) % period == period - 1) {
        if (fcount == 0) {
            underruns++;            /* the word is late: the line is wrong */
        } else {
            if (fifo[fhead] != expect) wrong++;
            fhead = (fhead + 1) % FIFO;
            fcount--;
            shown++;
        }
        expect = (expect + 1) % (LINES * WORDS);
        words_left--;
    }
    for (unsigned t = 1; t < NTASK; t++) {
        if (wants(t) && waiting_since[t] < 0 && task != t) waiting_since[t] = cycle;
        if (!wants(t) || task == t) waiting_since[t] = -1;
    }
}

static void port(unsigned p, uint32_t y)
{
    switch (p) {
    case 0: putchar((int)(y & 0xff)); break;
    case 1: fflush(stdout); fputc((int)(y & 0xff), stderr); break;
    case 2:
        if (fcount == FIFO) overruns++;
        else { fifo[(fhead + fcount) % FIFO] = y; fcount++; }
        break;
    case 3: data_awake = 0; break;
    case 4: data_awake = 1; break;
    case 5: line_request = 0; break;
    case 6: dmem[y >> 12 & (DMEM - 1)] = y & 0xfff; break;  /* a dispatch entry */
    }
}

int main(int argc, char **argv)
{
    int trace = 0, list = 0, stats = 0, macro = 0, lisp = 0, i;
    long max = 100000000, cycles = 0, op_start = 0;
    int cur = -1;                   /* the macro instruction being run */
    unsigned upc = 0;

    for (i = 1; i < argc && argv[i][0] == '-'; i++) {
        if (!strcmp(argv[i], "-t")) trace = 1;
        else if (!strcmp(argv[i], "-d")) list = 1;
        else if (!strcmp(argv[i], "-s")) stats = 1;
        else if (!strcmp(argv[i], "-c") && i + 1 < argc) max = atol(argv[++i]);
        else if (!strcmp(argv[i], "-P") && i + 1 < argc) period = atol(argv[++i]);
        else if (!strcmp(argv[i], "-L") && i + 1 < argc) line = atol(argv[++i]);
        else goto usage;
    }
    if (i >= argc) goto usage;
    display = period > 0;
    if (display && line == 0) line = 224;
    if (display && (period < 1 || line < period * WORDS)) {
        fprintf(stderr, "micro: a line of %d words at -P %ld needs -L %ld or more\n",
                WORDS, period, period * WORDS);
        return 3;
    }
    if (load(argv[i++]) < 0) return 3;
    for (int a = 0; a < loaded; a++) {
        struct micro m = decode(store[a]);
        int bad = 0;
        if (m.cond != HALT && m.cond != DISPATCH && m.cond != RET) {
            bad = m.next >= (unsigned)loaded;
            bad |= m.cond != NEVER && m.alt >= (unsigned)loaded;
        }
        if (bad) {
            fprintf(stderr, "micro: word %03x goes to an address past the program\n", a);
            return 3;
        }
    }
    for (int d = 0; d < DMEM; d++)
        if (dset[d] && (dmem[d] & 1023) >= (unsigned)loaded) {
            fprintf(stderr, "micro: dispatch entry %03x is past the program\n", d);
            return 3;
        }

    if (list) {
        char s[96];
        for (int a = 0; a < loaded; a++) {
            disasm(s, sizeof s, store[a]);
            printf("%03x  %016llx  %s\n", a, (unsigned long long)store[a], s);
        }
        for (int t = 1; t < NTASK; t++)
            if (has_task[t])
                printf("%23s.task %d %03x\n", "", t, tpc[t]);
        for (int d = 0; d < ndata && d < MAXDATA; d++)
            printf("%23s.data %u %u\n", "", data_addr[d], M[data_addr[d]]);
        for (int d = 0; d < DMEM; d++)
            if (dset[d])
                printf("%23s.dmem %03x %u %03x\n", "", d, dmem[d] >> 10, dmem[d] & 1023);
        return 0;
    }

    if (i < argc && strlen(argv[i]) > 3 && !strcmp(argv[i] + strlen(argv[i]) - 3, ".lm")) {
        if (i + 1 >= argc || load_image(argv[i], argv[i + 1]) < 0) return 2;
        i += 2;
        macro = lisp = 1;
    } else if (i < argc && strchr(argv[i], '.') && !strchr(argv[i], '=')) {
        if (load_program(argv[i++]) < 0) return 2;
        macro = 1;
    }
    for (; i < argc; i++) {
        unsigned n;
        long long v;
        char *end;
        if (macro || sscanf(argv[i], "r%u=", &n) != 1 || n >= NREG) goto usage;
        v = strtoll(strchr(argv[i], '=') + 1, &end, 0);
        if (*end || v < -2147483648LL || v > 4294967295LL) goto usage;
        r[n] = (uint32_t)v;
    }

    if (display) {                  /* the bitmap: word i holds i */
        for (uint32_t w = 0; w < LINES * WORDS; w++)
            M[BMAP + w] = w;
    }

    for (;;) {
        struct micro m;
        uint32_t x, y, res = 0;
        unsigned z, neg, c = 0, v = 0, take, next;

        if (cycles == max) {
            fprintf(stderr, "micro: no halt after %ld cycles\n", max);
            return 3;
        }
        if (display)
            display_tick(cycles);
        m = decode(store[upc]);
        x = *reg(m.a);
        y = m.k ? (uint32_t)m.konst : *reg(m.b);

        if (m.mem == READ || m.mem == WRITE) {
            if (x >= MEMSIZE) {
                fflush(stdout);
                fprintf(stderr, "micro: memory address %u out of range at %03x\n", x, upc);
                return 3;
            }
        }
        switch (m.mem) {
        case READ:  res = M[x]; break;
        case WRITE: M[x] = y; res = y; break;
        case OUT:
            port(m.a, y);
            res = y;
            break;
        default:
            /* The ALU, on 32 bits, with the carry and overflow worked out. */
            switch (m.alu) {
            case A:    res = x; break;
            case B:    res = y; break;
            case ADD:  res = x + y; c = res < x;
                       v = ((x ^ res) & (y ^ res)) >> 31; break;
            case SUB:  res = x - y; c = x >= y;                  /* C: no borrow */
                       v = ((x ^ y) & (x ^ res)) >> 31; break;
            case AND:  res = x & y; break;
            case OR:   res = x | y; break;
            case XOR:  res = x ^ y; break;
            case SHL:  res = x << 1; c = x >> 31; break;
            case SHR:  res = x >> 1; c = x & 1; break;
            case ZERO: res = 0; break;
            case INC:  res = x + 1; c = res == 0; v = res == 0x80000000u; break;
            case DEC:  res = x - 1; c = x != 0; v = x == 0x80000000u; break;
            default:   res = ~x; break;                          /* NOT */
            }
        }
        z = res == 0;
        neg = res >> 31;
        if (m.we) *reg(m.dest) = res;
        cycles++;
        tcycles[task]++;

        switch (m.cond) {
        case IFZ:  take = z; break;
        case IFNZ: take = !z; break;
        case IFC:  take = c; break;
        case IFNC: take = !c; break;
        case IFN:  take = neg; break;
        case IFNN: take = !neg; break;
        case IFLT: take = neg != v; break;
        case IFGE: take = neg == v; break;
        case IFV:  take = v; break;
        case IFNV: take = !v; break;
        default:   take = 0; break;
        }

        if (trace) {
            char s[96];
            disasm(s, sizeof s, store[upc]);
            fflush(stdout);
            fprintf(stderr, "%8ld %u %03x  %-40s %c%c%c%c", cycles, task, upc, s,
                    z ? 'Z' : '.', neg ? 'N' : '.', c ? 'C' : '.', v ? 'V' : '.');
            if (m.we)
                fprintf(stderr, "  r%u=%08x", m.dest, res);
            else if (m.mem == WRITE)
                fprintf(stderr, "  M[%u]=%08x", x, y);
            fprintf(stderr, "\n");
        }

        if (m.cond == HALT) {
            if (cur >= 0) op_cycles[cur] += tcycles[0] - op_start;
            fflush(stdout);
            if (stats) {
                long n = 0;
                for (int d = 0; d < NOPS; d++) n += op_count[d];
                fprintf(stderr, "%ld cycles, %ld instructions\n", cycles, n);
                for (int d = 0; d < NOPS; d++)
                    if (op_count[d])
                        fprintf(stderr, "op %2d%s  %8ld  %10ld\n", d,
                                d == NOPS - 1 ? "+" : " ", op_count[d], op_cycles[d]);
                for (int t = 0; t < NTASK; t++)
                    if (tcycles[t])
                        fprintf(stderr, "task %d  %10ld cycles  %5.1f%%\n", t, tcycles[t],
                                100.0 * tcycles[t] / cycles);
                if (display)
                    fprintf(stderr, "display  %ld words shown, %ld late, %ld wrong, "
                            "%ld lost; longest wait %ld cycles\n",
                            shown, underruns, wrong, overruns, longest_wait);
            }
            if (lisp && (m.konst & 0xff) == 0) {
                print_value(r[7], 0);
                printf("\n");
            }
            if (!macro) {
                printf("halted at %03x after %ld cycles\n", upc, cycles);
                print_regs(stdout);
            }
            return m.konst & 0xff;
        }

        if (m.cond == DISPATCH) {
            unsigned raw = FIELD(store[upc], 18, 0);
            unsigned base = raw & 1023, len = raw >> 10 & 7, shift = raw >> 13 & 15;
            uint32_t field = res >> shift;
            unsigned key = (raw >> 17 & 1) && (field >> len) ? 1u << len
                                                              : field & ((1u << len) - 1);
            unsigned entry = dmem[(base + key) % DMEM];
            if (raw >> 18 & 1) {        /* a macro instruction: count it */
                unsigned d = key < NOPS ? key : NOPS - 1;
                if (cur >= 0) op_cycles[cur] += tcycles[0] - 1 - op_start;
                cur = (int)d;
                op_count[d]++;
                op_start = tcycles[0] - 1;
            }
            switch (entry >> 10) {
            case D_CALL:
                if (rsp == RSTACK) {
                    fprintf(stderr, "micro: return stack overflow at %03x\n", upc);
                    return 3;
                }
                rstack[rsp++] = m.next;
                next = entry & 1023;
                break;
            case D_FALL: next = m.next; break;
            default:     next = entry & 1023; break;
            }
        } else if (m.cond == CALL) {
            if (rsp == RSTACK) {
                fprintf(stderr, "micro: return stack overflow at %03x\n", upc);
                return 3;
            }
            rstack[rsp++] = m.next;
            next = m.alt;
        } else if (m.cond == RET) {
            if (rsp == 0) {
                fprintf(stderr, "micro: ret with nothing to return to at %03x\n", upc);
                return 3;
            }
            next = rstack[--rsp];
        } else {
            next = take ? m.alt : m.next;
        }

        /* TASK: this task gives up the processor. Its next address is kept
         * in its own micro-pc, and the task with the highest priority that
         * wants the processor takes it, at its own micro-pc. The emulator,
         * task 0, always wants it. */
        if (m.task) {
            unsigned t = NTASK - 1;
            tpc[task] = next;
            while (t > 0 && !wants(t))
                t--;
            if (t != task && wants(t) && waiting_since[t] >= 0) {
                long wait = cycles - waiting_since[t];
                if (wait > longest_wait) longest_wait = wait;
            }
            task = t;
            next = tpc[t];
        }
        upc = next;
    }

usage:
    fprintf(stderr, "usage: micro [-t] [-d] [-s] [-c max] [-P period [-L line]] interp.hex "
                    "[image.lm function | program.vm | rN=value ...]\n       micro ... interp.hex "
                    "[program.vm | rN=value ...]\n");
    return 3;
}
