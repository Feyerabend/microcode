/* bench.h: what bench.c needs from the platform it runs on. */
#ifndef BENCH_H
#define BENCH_H

#include <stdint.h>

uint32_t counter(void);         /* a free-running count: cycles, or ns on a host */
extern const char *counter_unit;
int bench(void);                /* run everything, print the table; 0 if all is right */

#endif
