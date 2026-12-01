/*
 * machine.h: chapter 5's micro-machine, cut free of the host, so that the
 * same C runs on a Mac and on both cores of an RP2350.
 *
 * The microword is chapter 5's, 64 bits (see machine.c). New in this
 * chapter is only how a word reaches the data path: either decoded from
 * its 64 bits in every cycle, as chapters 1 to 11 did, or decoded once,
 * when the control store is loaded, into a struct micro of its own.
 */
#ifndef MACHINE_H
#define MACHINE_H

#include <stdint.h>

enum { STORE = 1024, NREG = 16, NDISP = 33, RSTACK = 8 };

/* Main memory, in 32-bit words. Chapter 5 had 1 << 17 (512 KB); the
 * interpreter uses addresses up to 70678, and an RP2350 has 520 KB of
 * SRAM in all, so the firmware builds with -DMEMSIZE=73728 (288 KB). */
#ifndef MEMSIZE
#define MEMSIZE (1 << 17)
#endif

/* A microword with its fields apart: 16 bytes, not 8. */
struct micro {
    uint8_t alu, a, b, k, dest, we, mem, cond;
    uint16_t next, alt;
    int32_t konst;
};

enum { A, B, ADD, SUB, AND, OR, XOR, SHL, SHR, ZERO, INC, DEC, NOT, NALU };
enum { NEVER, IFZ, IFNZ, IFC, IFNC, IFN, IFNN, IFLT, IFGE, DISPATCH, CALL, RET,
       HALT = 15 };
enum { NOMEM, READ, WRITE, OUT };

/* What a run ends with, besides a halt's status (0 to 255). */
enum { STOP_MEMORY = -1, STOP_NOHALT = -2, STOP_OVERFLOW = -3, STOP_RET = -4 };

extern uint64_t store[STORE];       /* the control store, as loaded */
extern struct micro decoded[STORE]; /* the same, decoded once */
extern int loaded;
extern unsigned dispatch[NDISP];
extern int ndispatch;
extern uint32_t r[NREG];
extern uint32_t M[MEMSIZE];

/* After a run: micro-cycles, macro instructions (dispatches), the micro-pc
 * the machine stopped at, and for STOP_MEMORY the address. */
extern unsigned long cycles, instructions;
extern unsigned stop_upc;
extern uint32_t stop_addr;

/* The output ports: 0 standard output, 1 standard error. */
extern void (*out_byte)(int port, int byte);

const char *check_word(uint64_t w);    /* NULL, or why it cannot run */
int check_addresses(void);              /* -1 if fine, else the bad word; 1000+d for dispatch d */
void predecode(void);                   /* fill decoded[] from store[] */
void reset(void);                       /* registers, return stack, counts */

int run_words(unsigned long max);       /* decode in every cycle */
int run_decoded(unsigned long max);     /* decoded once */

#endif
