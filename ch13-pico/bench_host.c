/* bench_host.c: bench.c on the host, timed in nanoseconds. */
#define _POSIX_C_SOURCE 199309L
#include <time.h>
#include "bench.h"

const char *counter_unit = "ns";

uint32_t counter(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint32_t)(ts.tv_sec * 1000000000ull + (unsigned long long)ts.tv_nsec);
}

int main(void)
{
    return bench() ? 1 : 0;
}
