/*
 * micro.c: chapter 2, the machine of chapter 1, with a listing that
 * the micro-assembler (masm.py) reads back.
 *
 * A data path (eight 16-bit registers and an ALU) and a control store of
 * 32-bit microwords. Each cycle the machine reads the microword at upc,
 * and that word alone says what the data path does in the cycle and which
 * word comes next. There are no machine instructions yet: the microprogram
 * is the program.
 *
 * A microword, from the top bit down:
 *
 *   31-28  alu    what the ALU computes (see alu_name below)
 *   27-25  a      register on the ALU's A input
 *   24-22  b      register on the ALU's B input
 *   21-19  dest   register the result is written to ...
 *   18     we     ... if this bit is 1
 *   17-15  cond   which flag decides between next and alt, or halt
 *   14     -      unused, must be 0
 *   13-7   next   the following microword if cond does not hold
 *    6-0   alt    the following microword if cond holds
 *
 * The flags are those of this cycle's result: the condition tests what the
 * ALU computed in the same microword, so no flags are kept between cycles.
 *
 *   micro [-t] [-d] [-c max] file.hex [rN=value ...]
 *
 *   -t   trace: one line per cycle
 *   -d   list the control store, decoded, and stop
 *   -c   stop with an error after max cycles (default 1000000)
 *
 * file.hex holds one microword per line in hexadecimal, from address 0 up;
 * '#' starts a comment. Registers start at 0 unless given as rN=value.
 * Exit status: 0 halted, 1 usage or file error, 2 machine error.
 */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

enum { STORE = 128, NREG = 8 };

enum { A, B, ADD, SUB, AND, OR, XOR, SHL, SHR, ZERO, INC, DEC, NOT, NALU };
enum { NEVER, IFZ, IFNZ, IFC, IFNC, IFN, IFNN, HALT };

static const char *cond_name[] = { "", "Z", "NZ", "C", "NC", "N", "NN", "halt" };

static uint32_t store[STORE];
static int loaded;                  /* words 0 .. loaded-1 are the program */
static uint16_t r[NREG];

#define FIELD(w, hi, lo) (((w) >> (lo)) & ((1u << ((hi) - (lo) + 1)) - 1))

struct micro {
    unsigned alu, a, b, dest, we, cond, spare, next, alt;
};

static struct micro decode(uint32_t w)
{
    struct micro m = {
        FIELD(w, 31, 28), FIELD(w, 27, 25), FIELD(w, 24, 22),
        FIELD(w, 21, 19), FIELD(w, 18, 18), FIELD(w, 17, 15),
        FIELD(w, 14, 14), FIELD(w, 13, 7),  FIELD(w, 6, 0)
    };
    return m;
}

/* The ALU expression as text, for listings and traces. */
static void alu_text(char *s, size_t n, struct micro m)
{
    static const char *op[] = { "", "", "+", "-", "&", "|", "^" };
    switch (m.alu) {
    case A:    snprintf(s, n, "r%u", m.a); break;
    case B:    snprintf(s, n, "b r%u", m.b); break;   /* through the B input */
    case ADD: case SUB: case AND: case OR: case XOR:
               snprintf(s, n, "r%u %s r%u", m.a, op[m.alu], m.b); break;
    case SHL:  snprintf(s, n, "r%u << 1", m.a); break;
    case SHR:  snprintf(s, n, "r%u >> 1", m.a); break;
    case ZERO: snprintf(s, n, "0"); break;
    case INC:  snprintf(s, n, "r%u + 1", m.a); break;
    case DEC:  snprintf(s, n, "r%u - 1", m.a); break;
    case NOT:  snprintf(s, n, "~r%u", m.a); break;
    default:   snprintf(s, n, "alu?%u", m.alu); break;
    }
}

/* One microword as text: "r2 <- r2 + r0; goto 04". */
static void disasm(char *s, size_t n, uint32_t w)
{
    struct micro m = decode(w);
    char e[32];
    int k;
    alu_text(e, sizeof e, m);
    if (m.we)
        k = snprintf(s, n, "r%u <- %s", m.dest, e);
    else if (m.cond == HALT && m.alu == A && m.a == 0)
        return (void)snprintf(s, n, "halt");      /* the plain halt word */
    else
        k = snprintf(s, n, "test %s", e);
    if (m.cond == HALT)
        snprintf(s + k, n - k, "; halt");
    else if (m.cond == NEVER)
        snprintf(s + k, n - k, "; goto %02x", m.next);
    else
        snprintf(s + k, n - k, "; if %s goto %02x else %02x",
                 cond_name[m.cond], m.alt, m.next);
}

static int load(const char *path)
{
    FILE *f = fopen(path, "r");
    char line[256];
    int lineno = 0;
    if (!f) { perror(path); return -1; }
    while (fgets(line, sizeof line, f)) {
        char *p = line, *end;
        unsigned long w;
        lineno++;
        if (strchr(p, '#')) *strchr(p, '#') = 0;
        while (isspace((unsigned char)*p)) p++;
        if (!*p) continue;
        w = strtoul(p, &end, 16);
        while (isspace((unsigned char)*end)) end++;
        if (end == p || *end || w > 0xffffffffUL) {
            fprintf(stderr, "%s:%d: not a microword\n", path, lineno);
            fclose(f); return -1;
        }
        if (loaded == STORE) {
            fprintf(stderr, "%s:%d: control store full (%d words)\n",
                    path, lineno, STORE);
            fclose(f); return -1;
        }
        if (decode((uint32_t)w).alu >= NALU || decode((uint32_t)w).spare) {
            fprintf(stderr, "%s:%d: undefined field in microword\n", path, lineno);
            fclose(f); return -1;
        }
        store[loaded++] = (uint32_t)w;
    }
    fclose(f);
    if (loaded == 0) { fprintf(stderr, "%s: no microwords\n", path); return -1; }
    return 0;
}

static void print_regs(void)
{
    for (int i = 0; i < NREG; i++)
        printf("%sr%d=%04x", i ? " " : "", i, r[i]);
    printf("\n");
}

int main(int argc, char **argv)
{
    int trace = 0, list = 0, i;
    long max = 1000000, cycles = 0;
    unsigned upc = 0;

    for (i = 1; i < argc && argv[i][0] == '-'; i++) {
        if (!strcmp(argv[i], "-t")) trace = 1;
        else if (!strcmp(argv[i], "-d")) list = 1;
        else if (!strcmp(argv[i], "-c") && i + 1 < argc) max = atol(argv[++i]);
        else goto usage;
    }
    if (i >= argc) goto usage;
    if (load(argv[i++]) < 0) return 1;
    for (; i < argc; i++) {
        unsigned n;
        long v;
        char *end;
        if (sscanf(argv[i], "r%u=", &n) != 1 || n >= NREG) goto usage;
        v = strtol(strchr(argv[i], '=') + 1, &end, 0);
        if (*end || v < -32768 || v > 65535) goto usage;
        r[n] = (uint16_t)v;
    }

    if (list) {
        char s[80];
        for (int a = 0; a < loaded; a++) {
            disasm(s, sizeof s, store[a]);
            printf("%02x  %08x  %s\n", a, store[a], s);
        }
        return 0;
    }

    for (;;) {
        struct micro m;
        uint32_t x, y, res;
        unsigned z, neg, c = 0, take;

        if (upc >= (unsigned)loaded) {
            fprintf(stderr, "micro: upc %02x is outside the program (0-%02x)\n",
                    upc, loaded - 1);
            return 2;
        }
        if (cycles == max) {
            fprintf(stderr, "micro: no halt after %ld cycles\n", max);
            return 2;
        }
        m = decode(store[upc]);
        x = r[m.a];
        y = r[m.b];

        /* The ALU: 17 bits wide, so that bit 16 is the carry. */
        switch (m.alu) {
        case A:    res = x; break;
        case B:    res = y; break;
        case ADD:  res = x + y; c = res >> 16; break;
        case SUB:  res = x + (~y & 0xffff) + 1; c = res >> 16; break; /* C: no borrow */
        case AND:  res = x & y; break;
        case OR:   res = x | y; break;
        case XOR:  res = x ^ y; break;
        case SHL:  res = x << 1; c = x >> 15; break;
        case SHR:  res = x >> 1; c = x & 1; break;
        case ZERO: res = 0; break;
        case INC:  res = x + 1; c = res >> 16; break;
        case DEC:  res = x + 0xffff; c = res >> 16; break;
        default:   res = ~x; break;                                  /* NOT */
        }
        res &= 0xffff;
        z = res == 0;
        neg = res >> 15;

        if (m.we) r[m.dest] = (uint16_t)res;
        cycles++;

        switch (m.cond) {
        case IFZ:  take = z; break;
        case IFNZ: take = !z; break;
        case IFC:  take = c; break;
        case IFNC: take = !c; break;
        case IFN:  take = neg; break;
        case IFNN: take = !neg; break;
        default:   take = 0; break;
        }

        if (trace) {
            char s[80];
            disasm(s, sizeof s, store[upc]);
            printf("%5ld  %02x  %-37s %c%c%c  ", cycles, upc, s,
                   z ? 'Z' : '.', neg ? 'N' : '.', c ? 'C' : '.');
            print_regs();
        }

        if (m.cond == HALT) {
            printf("halted at %02x after %ld cycles\n", upc, cycles);
            print_regs();
            return 0;
        }
        upc = take ? m.alt : m.next;
    }

usage:
    fprintf(stderr, "usage: micro [-t] [-d] [-c max] file.hex [rN=value ...]\n");
    return 1;
}
