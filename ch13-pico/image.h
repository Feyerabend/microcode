/* image.h: the microprograms and programs that image.py puts in image.c. */
#ifndef IMAGE_H
#define IMAGE_H

#include <stdint.h>

struct microprogram {
    const char *name;
    const uint64_t *words;
    int nwords;
    const uint16_t *dispatch;
    int ndispatch;
    const uint32_t (*data)[2];      /* address, word */
    int ndata;
};

struct program {
    const char *name;
    const struct microprogram *micro;
    const uint32_t *code;           /* a macro program, or none */
    int ncode;
    uint32_t regs[2];               /* without one: r0 and r1 */
    const char *printed;            /* what it must print */
    int nprinted;
    int status;                     /* and the status it must halt with */
    unsigned long cycles;           /* micro-cycles, as the host counted them */
    unsigned long instructions;     /* macro instructions, likewise */
};

extern const struct microprogram interp, mul;
extern const struct program programs[];
extern const int nprograms;

#endif
