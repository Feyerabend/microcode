/*
 * micro.c: chapter 11, the machine of chapter 5 (and of micro.v), counting
 * the bubble after each dispatch that micro.v's prefetch costs.
 *
 * Chapter 5: the machine of chapter 4 with micro-subroutines.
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
 * "dispatch" sends control to dispatch[result] if the result is 0 to 31,
 * and to dispatch[32] otherwise.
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

enum { STORE = 1024, NREG = 16, NDISP = 33, MEMSIZE = 1 << 17 };

enum { A, B, ADD, SUB, AND, OR, XOR, SHL, SHR, ZERO, INC, DEC, NOT, NALU };
enum { NEVER, IFZ, IFNZ, IFC, IFNC, IFN, IFNN, IFLT, IFGE, DISPATCH, CALL, RET,
       HALT = 15 };
enum { RSTACK = 8 };
enum { NOMEM, READ, WRITE, OUT };

static const char *cond_name[] = {
    "", "Z", "NZ", "C", "NC", "N", "NN", "LT", "GE"
};

static uint64_t store[STORE];
static int loaded;                  /* words 0 .. loaded-1 are the program */
static unsigned dispatch[NDISP];
static int ndispatch;
static uint32_t r[NREG];
static uint32_t M[MEMSIZE];
static unsigned rstack[RSTACK];
enum { MAXDATA = 4096 };
static unsigned data_addr[MAXDATA];  /* where the data lines went, for -d */
static int ndata;     /* the return stack of call and ret */
static int rsp;

#define FIELD(w, hi, lo) ((unsigned)(((w) >> (lo)) & ((1ull << ((hi) - (lo) + 1)) - 1)))

struct micro {
    unsigned alu, a, b, k, dest, we, mem, cond, next, alt;
    int32_t konst;
};

static struct micro decode(uint64_t w)
{
    struct micro m = {
        FIELD(w, 63, 60), FIELD(w, 59, 56), FIELD(w, 55, 52), FIELD(w, 51, 51),
        FIELD(w, 50, 47), FIELD(w, 46, 46), FIELD(w, 45, 44), FIELD(w, 43, 40),
        FIELD(w, 39, 30), FIELD(w, 29, 20), 0
    };
    m.konst = (int32_t)(FIELD(w, 19, 0) << 12) >> 12;     /* sign-extend */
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
        k = snprintf(s, n, "%s %s", m.a ? "err" : "out", bt);
    else {
        alu_text(e, sizeof e, m);
        if (m.we)
            k = snprintf(s, n, "r%u <- %s", m.dest, e);
        else
            k = snprintf(s, n, "test %s", e);
    }
    if (m.cond == DISPATCH)
        snprintf(s + k, n - k, "; dispatch");
    else if (m.cond == CALL)
        snprintf(s + k, n - k, "; call %03x", m.alt);
    else if (m.cond == RET)
        snprintf(s + k, n - k, "; ret");
    else if (m.cond == NEVER)
        snprintf(s + k, n - k, "; goto %03x", m.next);
    else
        snprintf(s + k, n - k, "; if %s goto %03x else %03x",
                 cond_name[m.cond], m.alt, m.next);
}

/* Is this word one the machine can run? Returns a reason, or NULL. */
static const char *check(uint64_t w)
{
    struct micro m = decode(w);
    if (m.alu >= NALU) return "undefined ALU operation";
    if (m.cond > RET && m.cond != HALT) return "undefined condition";
    if (m.mem == OUT && m.a > 1) return "undefined output port";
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
        if (*p == 'd' && isspace((unsigned char)p[1])) {      /* d <address> */
            unsigned long a = strtoul(p + 1, &end, 16);
            while (isspace((unsigned char)*end)) end++;
            if (*end || ndispatch == NDISP || a >= STORE) {
                fprintf(stderr, "%s:%d: bad dispatch entry\n", path, lineno);
                fclose(f); return -1;
            }
            dispatch[ndispatch++] = (unsigned)a;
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
    if (ndispatch != 0 && ndispatch != NDISP) {
        fprintf(stderr, "%s: the dispatch table needs %d entries, not %d\n",
                path, NDISP, ndispatch);
        return -1;
    }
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

static void print_regs(FILE *out)
{
    for (int i = 0; i < NREG; i++)
        fprintf(out, "%sr%d=%08x", i ? " " : "", i, r[i]);
    fprintf(out, "\n");
}

/* Statistics: cycles and count per opcode, from one dispatch to the next. */
static long op_count[NDISP], op_cycles[NDISP];

int main(int argc, char **argv)
{
    int trace = 0, list = 0, stats = 0, macro = 0, i;
    long max = 100000000, cycles = 0, op_start = 0;
    int cur = -1;                   /* the macro instruction being run */
    unsigned upc = 0;

    for (i = 1; i < argc && argv[i][0] == '-'; i++) {
        if (!strcmp(argv[i], "-t")) trace = 1;
        else if (!strcmp(argv[i], "-d")) list = 1;
        else if (!strcmp(argv[i], "-s")) stats = 1;
        else if (!strcmp(argv[i], "-c") && i + 1 < argc) max = atol(argv[++i]);
        else goto usage;
    }
    if (i >= argc) goto usage;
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
    for (int d = 0; d < ndispatch; d++)
        if (dispatch[d] >= (unsigned)loaded) {
            fprintf(stderr, "micro: dispatch entry %d is past the program\n", d);
            return 3;
        }

    if (list) {
        char s[96];
        for (int a = 0; a < loaded; a++) {
            disasm(s, sizeof s, store[a]);
            printf("%03x  %016llx  %s\n", a, (unsigned long long)store[a], s);
        }
        for (int d = 0; d < ndata && d < MAXDATA; d++)
            printf("%23s.data %u %u\n", "", data_addr[d], M[data_addr[d]]);
        for (int d = 0; d < ndispatch; d++) {
            if (d < NDISP - 1)
                printf("%23s.dispatch %d %03x\n", "", d, dispatch[d]);
            else
                printf("%23s.dispatch default %03x\n", "", dispatch[d]);
        }
        return 0;
    }

    if (i < argc && strchr(argv[i], '.') && !strchr(argv[i], '=')) {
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

    for (;;) {
        struct micro m;
        uint32_t x, y, res = 0;
        unsigned z, neg, c = 0, v = 0, take;

        if (cycles == max) {
            fprintf(stderr, "micro: no halt after %ld cycles\n", max);
            return 3;
        }
        m = decode(store[upc]);
        x = r[m.a];
        y = m.k ? (uint32_t)m.konst : r[m.b];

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
            if (m.a) {              /* standard error, after what is printed */
                fflush(stdout);
                fputc((int)(y & 0xff), stderr);
            } else {
                putchar((int)(y & 0xff));
            }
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
        if (m.we) r[m.dest] = res;
        cycles++;

        switch (m.cond) {
        case IFZ:  take = z; break;
        case IFNZ: take = !z; break;
        case IFC:  take = c; break;
        case IFNC: take = !c; break;
        case IFN:  take = neg; break;
        case IFNN: take = !neg; break;
        case IFLT: take = neg != v; break;
        case IFGE: take = neg == v; break;
        default:   take = 0; break;
        }

        if (trace) {
            char s[96];
            disasm(s, sizeof s, store[upc]);
            fflush(stdout);
            fprintf(stderr, "%8ld  %03x  %-40s %c%c%c%c", cycles, upc, s,
                    z ? 'Z' : '.', neg ? 'N' : '.', c ? 'C' : '.', v ? 'V' : '.');
            if (m.we)
                fprintf(stderr, "  r%u=%08x", m.dest, res);
            else if (m.mem == WRITE)
                fprintf(stderr, "  M[%u]=%08x", x, y);
            fprintf(stderr, "\n");
        }

        if (m.cond == DISPATCH) {
            cycles++;               /* chapter 11: the bubble while its target is read */
            unsigned d = res < NDISP - 1 ? res : NDISP - 1;
            if (cur >= 0) op_cycles[cur] += cycles - 1 - op_start;
            cur = (int)d;
            op_count[d]++;
            op_start = cycles - 1;
            upc = dispatch[d];
            continue;
        }
        if (m.cond == CALL) {
            if (rsp == RSTACK) {
                fprintf(stderr, "micro: return stack overflow at %03x\n", upc);
                return 3;
            }
            rstack[rsp++] = m.next;
            upc = m.alt;
            continue;
        }
        if (m.cond == RET) {
            if (rsp == 0) {
                fprintf(stderr, "micro: ret with nothing to return to at %03x\n", upc);
                return 3;
            }
            upc = rstack[--rsp];
            continue;
        }
        if (m.cond == HALT) {
            if (cur >= 0) op_cycles[cur] += cycles - op_start;
            fflush(stdout);
            if (stats) {
                long n = 0;
                for (int d = 0; d < NDISP; d++) n += op_count[d];
                fprintf(stderr, "%ld cycles, %ld instructions\n", cycles, n);
                for (int d = 0; d < NDISP; d++)
                    if (op_count[d])
                        fprintf(stderr, "op %2d%s  %8ld  %10ld\n", d,
                                d == NDISP - 1 ? "+" : " ", op_count[d], op_cycles[d]);
            }
            if (!macro) {
                printf("halted at %03x after %ld cycles\n", upc, cycles);
                print_regs(stdout);
            }
            return m.konst & 0xff;
        }
        upc = take ? m.alt : m.next;
    }

usage:
    fprintf(stderr, "usage: micro [-t] [-d] [-s] [-c max] interp.hex "
                    "[program.vm | rN=value ...]\n");
    return 3;
}
