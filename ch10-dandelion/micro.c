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

enum { STORE = 1024, NREG = 16, DMEM = 1024, MEMSIZE = 1 << 20, NOPS = 129 };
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
    if (m.mem == OUT && m.a > 9) return "undefined output port";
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


/* ---- The Blue Book host (chapter 9) --------------------------------------
 *
 * blue.ma runs the common bytecodes of Smalltalk-80 itself. For the rest
 * (sends, returns, the less common bytecodes, and arithmetic that is not
 * on two SmallIntegers) it writes the bytecode to port 7, and this host
 * carries it out, as Balloon's interpreter does (balloon/vm/interp.c, whose
 * structure and names this follows), on the object memory in M that
 * st/load.py lays out: M[i] is the body of object 2i, the class is two
 * words before the body, the size three.
 *
 * The microcode keeps the registers of the active context in its own: an
 * escape reads them, does its work, and writes them back:
 *   r0  0 to go on; 1 the run is finished; 2 an error stopped it
 *   r1  the address of the next bytecode    r2  the address of the top of stack
 *   r3  the active context's body           r4  the home context's body
 *   r5  the receiver's body (0 if a SmallInteger)
 *   r6  the address of literal 0            r7  the receiver
 * At the end the result is in r8. */

enum { BB_NIL = 2, BB_FALSE = 4, BB_TRUE = 6, BB_SPECIALS = 8 };
enum { SO_SMALLINTEGER = 0, SO_ARRAY = 2, SO_METHOD_CONTEXT = 3, SO_SPECIAL_SELECTORS = 12 };
enum { CLASS_SUPERCLASS = 0, CLASS_METHODS = 1, CLASS_FORMAT = 2 };
enum { MDICT_VALUES = 1, MDICT_SELECTORS = 2 };
enum { CTX_SENDER = 0, CTX_IP = 1, CTX_SP = 2, CTX_METHOD = 3, CTX_RECEIVER = 5, CTX_TEMPS = 6 };
enum { BLOCK_HOME = 5 };
enum { SMALL_FRAME = 16, LARGE_FRAME = 56 };

static uint32_t bb_ctx, bb_home, bb_method, bb_rcvr;
static int32_t bb_ip, bb_sp;
static uint32_t ot_next, ot_end, heap_top;     /* for allocation */
static uint32_t bench_class, start_selector;
static long escapes, escape_kind[256];

#define BODY(o)       (M[(o) >> 1])
#define FLD(o, i)     (M[BODY(o) + (i)])
#define SETF(o, i, v) (M[BODY(o) + (i)] = (v))
#define INT(v)        ((uint32_t)(v) << 1 | 1)
#define VAL(o)        ((int32_t)(o) >> 1)

static uint32_t class_of(uint32_t o)
{
    return o & 1 ? FLD(BB_SPECIALS, SO_SMALLINTEGER) : M[BODY(o) - 2];
}
static uint32_t nfields(uint32_t o) { return M[BODY(o) - 3] - 3; }
static int32_t header_of(uint32_t m) { return VAL(FLD(m, 0)); }
static uint32_t bytes_at(uint32_t m) { return BODY(m) + 1 + (header_of(m) >> 22 & 0xff); }
static int is_block(uint32_t c) { return FLD(c, CTX_METHOD) & 1; }

static void bb_error(const char *why)
{
    fflush(stdout);
    fprintf(stderr, "error: %s\n", why);
    r[0] = 2;
}

static uint32_t bb_alloc(uint32_t cls, uint32_t n)
{
    if (ot_next == ot_end || heap_top + n + 3 > MEMSIZE) { bb_error("out of memory"); return BB_NIL; }
    uint32_t i = ot_next++, oop = 2 * i;
    M[heap_top] = n + 3;
    M[heap_top + 1] = cls;
    M[heap_top + 2] = oop;
    M[i] = heap_top + 3;
    for (uint32_t k = 0; k < n; k++) M[heap_top + 3 + k] = BB_NIL;
    heap_top += n + 3;
    return oop;
}

/* The registers, between the host's form and the microcode's. */
static void from_micro(void)
{
    bb_ip = (int32_t)(r[1] - bytes_at(bb_method));
    bb_sp = (int32_t)(r[2] - BODY(bb_ctx));
}
static void to_micro(void)
{
    r[1] = bytes_at(bb_method) + (uint32_t)bb_ip;
    r[2] = BODY(bb_ctx) + (uint32_t)bb_sp;
    r[3] = BODY(bb_ctx);
    r[4] = BODY(bb_home);
    r[5] = bb_rcvr & 1 ? 0 : BODY(bb_rcvr);
    r[6] = BODY(bb_method) + 1;
    r[7] = bb_rcvr;
}
static void store_registers(void)
{
    SETF(bb_ctx, CTX_IP, INT(bb_ip));
    SETF(bb_ctx, CTX_SP, INT(bb_sp));
}
static void fetch_registers(void)
{
    bb_home = is_block(bb_ctx) ? FLD(bb_ctx, BLOCK_HOME) : bb_ctx;
    bb_method = FLD(bb_home, CTX_METHOD);
    bb_rcvr = FLD(bb_home, CTX_RECEIVER);
    bb_ip = VAL(FLD(bb_ctx, CTX_IP));
    bb_sp = VAL(FLD(bb_ctx, CTX_SP));
}

static void push(uint32_t v) { SETF(bb_ctx, (uint32_t)++bb_sp, v); }
static uint32_t pop(void) { return FLD(bb_ctx, (uint32_t)bb_sp--); }
static uint32_t peek(int i) { return FLD(bb_ctx, (uint32_t)(bb_sp - i)); }
static uint32_t literal(int i) { return FLD(bb_method, (uint32_t)i + 1); }
static uint32_t next_byte(void) { return M[bytes_at(bb_method) + (uint32_t)bb_ip++]; }

static uint32_t dict_lookup(uint32_t dict, uint32_t sel)
{
    if (dict & 1 || dict == BB_NIL) return 0;
    uint32_t n = nfields(dict);
    if (n <= MDICT_SELECTORS) return 0;
    n -= MDICT_SELECTORS;
    uint32_t i = (sel >> 1) % n;
    for (uint32_t k = 0; k < n; k++) {
        uint32_t key = FLD(dict, MDICT_SELECTORS + i);
        if (key == sel) return FLD(FLD(dict, MDICT_VALUES), i);
        if (key == BB_NIL) return 0;
        i = (i + 1) % n;
    }
    return 0;
}

static uint32_t lookup(uint32_t cls, uint32_t sel)
{
    for (uint32_t k = cls; k != BB_NIL; k = FLD(k, CLASS_SUPERCLASS)) {
        uint32_t m = dict_lookup(FLD(k, CLASS_METHODS), sel);
        if (m) return m;
    }
    return 0;
}

static void activate(uint32_t m, int argc)
{
    int32_t h = header_of(m);
    if ((h >> 10 & 0x1f) != argc) { bb_error("wrong number of arguments"); return; }
    uint32_t c = bb_alloc(FLD(BB_SPECIALS, SO_METHOD_CONTEXT),
                          CTX_TEMPS + (h >> 21 & 1 ? LARGE_FRAME : SMALL_FRAME));
    if (r[0]) return;
    SETF(c, CTX_SENDER, bb_ctx);
    SETF(c, CTX_IP, INT(0));
    SETF(c, CTX_METHOD, m);
    SETF(c, CTX_RECEIVER, peek(argc));
    for (int i = 0; i < argc; i++) SETF(c, (uint32_t)(CTX_TEMPS + i), peek(argc - 1 - i));
    bb_sp -= argc + 1;
    if (bb_ctx != BB_NIL) store_registers();
    bb_ctx = bb_home = c;
    bb_method = m;
    bb_rcvr = FLD(c, CTX_RECEIVER);
    bb_ip = 0;
    bb_sp = CTX_TEMPS + (h >> 15 & 0x3f) - 1;
}

static void return_to(uint32_t value, uint32_t to)
{
    for (uint32_t c = bb_ctx; c != to && c != BB_NIL; ) {
        uint32_t next = FLD(c, CTX_SENDER);
        SETF(c, CTX_SENDER, BB_NIL);
        SETF(c, CTX_IP, BB_NIL);
        c = next;
    }
    if (to == BB_NIL) {                 /* the start context returns: done */
        r[8] = value;
        r[0] = 1;
        return;
    }
    bb_ctx = to;
    fetch_registers();
    push(value);
}

/* Primitives: the few these programs reach, numbered as in the Blue Book
 * and in Balloon. On failure the stack is as it was, and the method runs. */
static int succeed(int argc, uint32_t v) { bb_sp -= argc + 1; push(v); return 1; }

static int64_t floor_div(int64_t a, int64_t b)
{
    int64_t q = a / b;
    if ((a % b != 0) && ((a < 0) != (b < 0))) q--;
    return q;
}

static int primitive(int prim, int argc)
{
    uint32_t a = peek(argc), b = argc ? peek(0) : 0;
    if (prim >= 1 && prim <= 17) {
        if (!(a & 1) || !(b & 1) || argc != 1) return 0;
        int64_t x = VAL(a), y = VAL(b), v;
        switch (prim) {
        case 1: v = x + y; break;
        case 2: v = x - y; break;
        case 3: return succeed(1, x < y ? BB_TRUE : BB_FALSE);
        case 4: return succeed(1, x > y ? BB_TRUE : BB_FALSE);
        case 5: return succeed(1, x <= y ? BB_TRUE : BB_FALSE);
        case 6: return succeed(1, x >= y ? BB_TRUE : BB_FALSE);
        case 7: return succeed(1, x == y ? BB_TRUE : BB_FALSE);
        case 8: return succeed(1, x != y ? BB_TRUE : BB_FALSE);
        case 9: v = x * y; break;
        case 10: if (y == 0 || x % y != 0) return 0; v = x / y; break;
        case 11: if (y == 0) return 0; v = x - floor_div(x, y) * y; break;
        case 12: if (y == 0) return 0; v = floor_div(x, y); break;
        case 13: if (y == 0) return 0; v = x / y; break;
        case 14: v = x & y; break;
        case 15: v = x | y; break;
        case 16: v = x ^ y; break;
        case 17:
            if (y >= 0) { if (y > 31) return 0; v = x * ((int64_t)1 << y); }
            else v = y < -31 ? (x < 0 ? -1 : 0) : x >> -y;
            break;
        default: return 0;
        }
        if (v < -(1 << 30) || v > (1 << 30) - 1) return 0;
        return succeed(1, INT((int32_t)v));
    }
    switch (prim) {
    case 60: case 61: case 62: {        /* at:, at:put:, size: Arrays only */
        uint32_t o = peek(argc);
        if (o & 1 || class_of(o) != FLD(BB_SPECIALS, SO_ARRAY)) return 0;
        uint32_t n = nfields(o);
        if (prim == 62) return argc == 0 && succeed(0, INT((int32_t)n));
        uint32_t i = peek(argc - 1);
        if (!(i & 1) || VAL(i) < 1 || (uint32_t)VAL(i) > n) return 0;
        if (prim == 60) return argc == 1 && succeed(1, FLD(o, (uint32_t)VAL(i) - 1));
        if (argc != 2) return 0;
        SETF(o, (uint32_t)VAL(i) - 1, peek(0));
        return succeed(2, peek(0));
    }
    case 70: case 71: {                 /* basicNew, basicNew: */
        uint32_t cls = peek(argc);
        int32_t f = VAL(FLD(cls, CLASS_FORMAT));
        uint32_t n = (uint32_t)(f & 0xfff);
        if ((f >> 13 & 3) != 0) return 0;               /* pointer objects only */
        if (prim == 71) {
            if (!(f >> 12 & 1) || !(b & 1) || VAL(b) < 0) return 0;
            n += (uint32_t)VAL(b);
        }
        uint32_t o = bb_alloc(cls, n);
        return !r[0] && succeed(argc, o);
    }
    case 110: return argc == 1 && succeed(1, a == b ? BB_TRUE : BB_FALSE);
    case 111: return argc == 0 && succeed(0, class_of(a));
    }
    return 0;
}

static void send_selector(uint32_t sel, int argc)
{
    uint32_t m = lookup(class_of(peek(argc)), sel);
    if (!m) { bb_error("message not understood"); return; }
    int prim = header_of(m) & 0x3ff;
    if (prim && primitive(prim, argc)) return;
    activate(m, argc);
}

static void send_special(int i)
{
    static const int8_t args[32] = {
        1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,
        1, 2, 0, 0, 1, 0, 1, 0, 1, 0, 1, 1, 0, 1, 0, 0,
    };
    send_selector(FLD(FLD(BB_SPECIALS, SO_SPECIAL_SELECTORS), (uint32_t)i), args[i]);
}

static void bb_escape(uint32_t b)
{
    escapes++;
    escape_kind[b & 255]++;
    from_micro();
    if (b >= 208) {
        send_selector(literal((int)(b & 15)), (int)(b - 208) >> 4);
    } else if (b >= 176) {
        int i = (int)b - 176;
        static const int8_t arith[16] = { 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 18, 17, 12, 14, 15 };
        if (b == 199) push(class_of(pop()));
        else if (!(b < 192 && primitive(arith[i], 1))) send_special(i);
    } else if (b >= 152 && b < 160) {   /* a conditional jump on what is not a Boolean */
        bb_error("not a Boolean");
    } else {
        switch (b) {
        case 120: return_to(bb_rcvr, FLD(bb_ctx, CTX_SENDER)); break;
        case 121: return_to(BB_TRUE, FLD(bb_ctx, CTX_SENDER)); break;
        case 122: return_to(BB_FALSE, FLD(bb_ctx, CTX_SENDER)); break;
        case 123: return_to(BB_NIL, FLD(bb_ctx, CTX_SENDER)); break;
        case 124: { uint32_t v = pop(); return_to(v, FLD(bb_ctx, CTX_SENDER)); break; }
        case 128: case 129: case 130: {    /* extended push, store, pop and store */
            uint32_t e = next_byte(), i = e & 63, v = b == 128 ? 0 : b == 129 ? peek(0) : pop();
            uint32_t *place = e >> 6 == 0 ? &M[BODY(bb_rcvr) + i]
                            : e >> 6 == 1 ? &M[BODY(bb_home) + CTX_TEMPS + i]
                            : e >> 6 == 2 ? &M[BODY(bb_method) + 1 + i]
                            : &M[BODY(literal((int)i)) + 1];    /* an Association's value */
            if (b == 128) push(*place);
            else if (e >> 6 == 2) bb_error("store into a literal constant");
            else *place = v;
            break;
        }
        case 131: { uint32_t e = next_byte(); send_selector(literal((int)(e & 31)), (int)(e >> 5)); break; }
        case 132: { uint32_t n = next_byte(), l = next_byte(); send_selector(literal((int)l), (int)n); break; }
        default:
            fflush(stdout);
            fprintf(stderr, "error: bytecode %u, which this machine does not have\n", b);
            r[0] = 2;
        }
    }
    if (r[0] == 0) to_micro();
}

/* Load build/bench.bm and start: send the selector named on the command
 * line to the class Bench, from a context with no sender. */
static int load_blue(const char *path, const char *test)
{
    FILE *f = fopen(path, "r");
    static char line[4096];
    char name[128];
    unsigned long a, b, c;
    if (!f) { perror(path); return -1; }
    while (fgets(line, sizeof line, f)) {
        if (line[0] == '#') continue;
        if (line[0] == '@') {
            char *p = line + 1, *end;
            a = strtoul(p, &end, 16);
            for (p = end; a < MEMSIZE; a++) {
                unsigned long w = strtoul(p, &end, 16);
                if (end == p) break;
                M[a] = (uint32_t)w;
                p = end;
            }
        } else if (sscanf(line, "ot %lx %lx %lx", &a, &b, &c) == 3) {
            ot_next = (uint32_t)a; ot_end = (uint32_t)b; heap_top = (uint32_t)c;
        } else if (sscanf(line, "class Bench %lx", &a) == 1) {
            bench_class = (uint32_t)a;
        } else if (sscanf(line, "sel %127s %lx", name, &a) == 2 && !strcmp(name, test)) {
            start_selector = (uint32_t)a;
        }
    }
    fclose(f);
    if (!start_selector) { fprintf(stderr, "%s: no selector %s\n", path, test); return -1; }
    uint32_t m = lookup(class_of(bench_class), start_selector);
    if (!m) { fprintf(stderr, "%s: Bench class does not understand %s\n", path, test); return -1; }
    /* As Balloon starts: a context with no sender, for the start method. */
    bb_ctx = BB_NIL;
    uint32_t start = bb_alloc(FLD(BB_SPECIALS, SO_METHOD_CONTEXT), CTX_TEMPS + LARGE_FRAME);
    SETF(start, CTX_SP, INT(CTX_TEMPS));
    SETF(start, CTX_TEMPS + 1, bench_class);
    bb_ctx = bb_home = start;
    bb_sp = CTX_TEMPS + 1;
    activate(m, 0);
    SETF(bb_ctx, CTX_SENDER, BB_NIL);     /* so its return ends the run */
    to_micro();
    r[0] = 0;
    return 0;
}

/* Print a result as Balloon's printString would, for what these programs
 * return: SmallIntegers, nil, true, false, Arrays of them. */
static void print_blue(uint32_t v)
{
    if (v & 1) printf("%d", VAL(v));
    else if (v == BB_NIL) printf("nil");
    else if (v == BB_TRUE) printf("true");
    else if (v == BB_FALSE) printf("false");
    else if (class_of(v) == FLD(BB_SPECIALS, SO_ARRAY)) {
        printf("(");
        for (uint32_t i = 0; i < nfields(v); i++) { print_blue(FLD(v, i)); printf(" "); }
        printf(")");
    } else printf("an object");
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

/* Chapter 10, after the Dandelion (its Hardware Manual, 1982):
 *
 *   -R  rounds: the processor is shared not by priority but in clicks of
 *       3 cycles, 5 clicks to a round. Click 4 belongs to the display's
 *       tasks; in it, or in any click whose owner does not want it, the
 *       emulator runs. Tasks change only between clicks, and the hardware
 *       does it: the task bit of a microword is ignored.
 *   -H  the display fetches the bitmap itself, through a port of its own
 *       to M, as the Dandelion's display controller reads its display
 *       bank. Its microcode, task 3, only gives the controller each line's
 *       address (port 8) and says it is done (port 9). Tasks 1 and 2, the
 *       Alto's way, then never ask for the processor. */
static int rounds, hwfetch;
static uint32_t line_addr;
static int line_given;

static int wants(unsigned t)
{
    switch (t) {
    case 0: return 1;
    case 1: return !hwfetch && line_request;
    case 2: return !hwfetch && data_awake && fcount <= FIFO - 2;
    case 3: return hwfetch && line_request;
    default: return 0;
    }
}

static void display_tick(long cycle)
{
    long phase = cycle % line;
    if (phase == 0) {               /* a new scan line */
        words_left = WORDS;
        line_request = 1;
        line_given = 0;
    }
    long first = line - period * WORDS;     /* the line is shown at its end */
    if (words_left > 0 && phase >= first && (phase - first) % period == period - 1) {
        if (hwfetch) {              /* the controller reads M itself */
            if (!line_given) underruns++;
            else {
                if (M[line_addr + (uint32_t)(WORDS - words_left)] != expect) wrong++;
                shown++;
            }
        } else if (fcount == 0) {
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
    case 8: line_addr = y; line_given = 1; break;         /* -H: this line's words */
    case 9: line_request = 0; break;                      /* -H: the line task is done */
    case 7: bb_escape(y); break;                          /* the Blue Book host */
    }
}

int main(int argc, char **argv)
{
    int trace = 0, list = 0, stats = 0, macro = 0, lisp = 0, blue = 0, i;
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
        else if (!strcmp(argv[i], "-R")) rounds = 1;
        else if (!strcmp(argv[i], "-H")) hwfetch = 1;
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

    if (i < argc && strlen(argv[i]) > 3 && !strcmp(argv[i] + strlen(argv[i]) - 3, ".bm")) {
        if (i + 1 >= argc || load_blue(argv[i], argv[i + 1]) < 0) return 2;
        i += 2;
        macro = blue = 1;
    } else if (i < argc && strlen(argv[i]) > 3 && !strcmp(argv[i] + strlen(argv[i]) - 3, ".lm")) {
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
        if (rounds && cycles % 3 == 0) {        /* a new click: whose is it? */
            unsigned click = (unsigned)(cycles / 3 % 5), nt = 0;
            if (click == 4)
                for (unsigned t = NTASK - 1; t > 0; t--)
                    if (wants(t)) { nt = t; break; }
            if (nt != task) {
                if (nt && waiting_since[nt] >= 0 && cycles - waiting_since[nt] > longest_wait)
                    longest_wait = cycles - waiting_since[nt];
                tpc[task] = upc;
                task = nt;
                upc = tpc[nt];
            }
        }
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
            if (blue && stats) {
                fprintf(stderr, "escapes %ld\n", escapes);
                for (int e = 0; e < 256; e++)
                    if (escape_kind[e])
                        fprintf(stderr, "escape %3d  %8ld\n", e, escape_kind[e]);
            }
            if (blue && (m.konst & 0xff) == 0) {
                print_blue(r[8]);
                printf("\n");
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
        if (m.task && !rounds) {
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
                    "[image.bm test | image.lm function | program.vm | rN=value ...]\n       micro ... interp.hex "
                    "[program.vm | rN=value ...]\n");
    return 3;
}
