/*
 * machine.c: the micro-machine of chapter 5, its cycle unchanged, with no
 * files, no standard I/O and no exit: what the host and the firmware share.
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
 *                 3 out: the low byte of B to port 0, or, if a is 1, port 1
 *   43-40  cond   0 never, 1 Z, 2 NZ, 3 C, 4 NC, 5 N, 6 NN, 7 LT, 8 GE,
 *                 9 dispatch, 10 call, 11 ret, 15 halt
 *   39-30  next   the following microword if cond does not hold
 *   29-20  alt    the following microword if cond holds
 *   19-0   const  a constant, signed; for halt, the exit status
 *
 * The cycle is written once, in step(). run_words() feeds it a word
 * decoded from store[] in every cycle; run_decoded() feeds it the same
 * word from decoded[], taken apart once at load time. Everything else is
 * the same code, so the difference in time is the decoding alone.
 */
#include "machine.h"

uint64_t store[STORE];
struct micro decoded[STORE];
int loaded;
unsigned dispatch[NDISP];
int ndispatch;
uint32_t r[NREG];
uint32_t M[MEMSIZE];
unsigned long cycles, instructions;
unsigned stop_upc;
uint32_t stop_addr;
void (*out_byte)(int port, int byte);

static unsigned rstack[RSTACK];
static int rsp;

#define FIELD(w, hi, lo) ((unsigned)(((w) >> (lo)) & ((1ull << ((hi) - (lo) + 1)) - 1)))

static inline struct micro decode(uint64_t w)
{
    struct micro m = {
        FIELD(w, 63, 60), FIELD(w, 59, 56), FIELD(w, 55, 52), FIELD(w, 51, 51),
        FIELD(w, 50, 47), FIELD(w, 46, 46), FIELD(w, 45, 44), FIELD(w, 43, 40),
        FIELD(w, 39, 30), FIELD(w, 29, 20), 0
    };
    m.konst = (int32_t)(FIELD(w, 19, 0) << 12) >> 12;     /* sign-extend */
    return m;
}

const char *check_word(uint64_t w)
{
    struct micro m = decode(w);
    if (m.alu >= NALU) return "undefined ALU operation";
    if (m.cond > RET && m.cond != HALT) return "undefined condition";
    if (m.mem == OUT && m.a > 1) return "undefined output port";
    if (m.mem == READ && !m.we) return "a read must write a register";
    if ((m.mem == WRITE || m.mem == OUT) && m.we) return "a write cannot also write a register";
    return 0;
}

int check_addresses(void)
{
    for (int a = 0; a < loaded; a++) {
        struct micro m = decode(store[a]);
        if (m.cond != HALT && m.cond != DISPATCH && m.cond != RET) {
            if (m.next >= (unsigned)loaded) return a;
            if (m.cond != NEVER && m.alt >= (unsigned)loaded) return a;
        }
    }
    for (int d = 0; d < ndispatch; d++)
        if (dispatch[d] >= (unsigned)loaded)
            return 1000 + d;
    return -1;
}

void predecode(void)
{
    for (int a = 0; a < loaded; a++)
        decoded[a] = decode(store[a]);
}

void reset(void)
{
    for (int i = 0; i < NREG; i++) r[i] = 0;
    rsp = 0;
    cycles = instructions = 0;
    stop_upc = 0;
    stop_addr = 0;
}

/* One run, from micro-address 0 to a halt or an error. 'pre' is a constant
 * in each caller, so the compiler makes two loops of this one. */
static inline __attribute__((always_inline)) int run(int pre, unsigned long max)
{
    unsigned upc = 0;
    unsigned long n = 0, ops = 0;
    int status;

    for (;;) {
        struct micro m;
        uint32_t x, y, res = 0;
        unsigned z, neg, c = 0, v = 0, take;

        if (n == max) { status = STOP_NOHALT; break; }
        if (pre)
            m = decoded[upc];
        else
            m = decode(store[upc]);
        x = r[m.a];
        y = m.k ? (uint32_t)m.konst : r[m.b];

        switch (m.mem) {
        case READ:
            if (x >= MEMSIZE) { stop_addr = x; status = STOP_MEMORY; goto out; }
            res = M[x];
            break;
        case WRITE:
            if (x >= MEMSIZE) { stop_addr = x; status = STOP_MEMORY; goto out; }
            M[x] = y; res = y;
            break;
        case OUT:
            out_byte(m.a, (int)(y & 0xff));
            res = y;
            break;
        default:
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
        n++;

        switch (m.cond) {
        case IFZ:  take = z; break;
        case IFNZ: take = !z; break;
        case IFC:  take = c; break;
        case IFNC: take = !c; break;
        case IFN:  take = neg; break;
        case IFNN: take = !neg; break;
        case IFLT: take = neg != v; break;
        case IFGE: take = neg == v; break;
        case DISPATCH:
            ops++;
            upc = dispatch[res < NDISP - 1 ? res : NDISP - 1];
            continue;
        case CALL:
            if (rsp == RSTACK) { status = STOP_OVERFLOW; goto out; }
            rstack[rsp++] = m.next;
            upc = m.alt;
            continue;
        case RET:
            if (rsp == 0) { status = STOP_RET; goto out; }
            upc = rstack[--rsp];
            continue;
        case HALT:
            status = m.konst & 0xff;
            goto out;
        default:   take = 0; break;
        }
        upc = take ? m.alt : m.next;
    }
out:
    cycles = n;
    instructions = ops;
    stop_upc = upc;
    return status;
}

int run_words(unsigned long max)   { return run(0, max); }
int run_decoded(unsigned long max) { return run(1, max); }
