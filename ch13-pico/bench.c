/*
 * bench.c: every program of image.c, run both ways on the machine of
 * machine.c, checked, and timed. The same file runs on the host (make
 * bench, timed in ns) and on the RP2350 (the firmware, timed in cycles).
 *
 * A program is right when it prints what it must, halts with the status it
 * must, and takes exactly the micro-cycles and macro instructions the
 * host's micro counted. The times are of the second of two runs, so that
 * caches and branch predictors have seen the code once.
 */
#include <stdio.h>
#include <string.h>
#include "bench.h"
#include "image.h"
#include "machine.h"

enum { MAX = 100000000 };

static char printed[4096];
static int nprinted;

static void capture(int port, int byte)
{
    if (port == 0 && nprinted < (int)sizeof printed)
        printed[nprinted++] = (char)byte;
}

/* What the host's loaders do, from arrays. */
static void load(const struct program *p)
{
    const struct microprogram *u = p->micro;
    memset(M, 0, sizeof M);
    for (int i = 0; i < u->nwords; i++) store[i] = u->words[i];
    loaded = u->nwords;
    for (int i = 0; i < u->ndispatch; i++) dispatch[i] = u->dispatch[i];
    ndispatch = u->ndispatch;
    for (int i = 0; i < u->ndata; i++) M[u->data[i][0]] = u->data[i][1];
    reset();
    if (p->code) {
        for (int i = 0; i < p->ncode; i++) M[i] = p->code[i];
        r[0] = (uint32_t)p->ncode;
    } else {
        r[0] = p->regs[0];
        r[1] = p->regs[1];
    }
    nprinted = 0;
}

static int once(const struct program *p, int pre, uint32_t *t)
{
    int status;
    uint32_t t0;
    load(p);
    if (pre) predecode();
    t0 = counter();
    status = pre ? run_decoded(MAX) : run_words(MAX);
    *t = counter() - t0;
    return status;
}

static int right(const struct program *p, int status)
{
    if (status != p->status || cycles != p->cycles || instructions != p->instructions)
        return 0;
    if (nprinted != p->nprinted || memcmp(printed, p->printed, (size_t)nprinted))
        return 0;
    return p->code || r[2] == p->regs[0] * p->regs[1];
}

int bench(void)
{
    unsigned long tc = 0, ti = 0;
    double tw = 0, td = 0;
    int bad = 0;
    uint32_t t0, t;

    out_byte = capture;
    printf("%-26s %8s %9s   %-20s %-20s\n", "", "", "", "decoded each cycle", "decoded once");
    printf("%-26s %8s %9s   %9s %10s %9s %10s\n", "program", "instr.", "ucycles",
           "/ucycle", "/instr.", "/ucycle", "/instr.");
    for (int i = 0; i < nprograms; i++) {
        const struct program *p = &programs[i];
        uint32_t w, d;
        int ok;
        once(p, 0, &w);
        ok = right(p, once(p, 0, &w));
        once(p, 1, &d);
        ok &= right(p, once(p, 1, &d));
        if (!ok) bad++;
        if (p->instructions)
            printf("%-26s %8lu %9lu   %9.2f %10.1f %9.2f %10.1f%s\n", p->name,
                   p->instructions, p->cycles, (double)w / p->cycles,
                   (double)w / p->instructions, (double)d / p->cycles,
                   (double)d / p->instructions, ok ? "" : "  WRONG");
        else                        /* chapter 1's program: no macro instructions */
            printf("%-26s %8s %9lu   %9.2f %10s %9.2f %10s%s\n", p->name, "-",
                   p->cycles, (double)w / p->cycles, "-", (double)d / p->cycles, "-",
                   ok ? "" : "  WRONG");
        if (p->micro == &interp) {
            tc += p->cycles;
            ti += p->instructions;
            tw += w;
            td += d;
        }
    }
    printf("%-26s %8lu %9lu   %9.2f %10.1f %9.2f %10.1f\n", "all samples", ti, tc,
           tw / tc, tw / ti, td / tc, td / ti);
    load(&programs[0]);
    t0 = counter();
    predecode();
    t = counter() - t0;
    printf("in %s; decoded once, the samples take %.1f%% of the time;\n"
           "decoding the %d words at load costs %lu\n",
           counter_unit, 100.0 * td / tw, loaded, (unsigned long)t);
    printf("%s\n", bad ? "some programs went WRONG" : "every program right, to the micro-cycle");
    return bad;
}
