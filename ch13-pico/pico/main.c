/*
 * main.c: chapter 13's machine on a Pico 2 W.
 *
 * It runs bench.c, every program of image.c both ways, and writes the
 * table over USB serial, timed in the core's own cycles: DWT_CYCCNT on the
 * Cortex-M33, mcycle on Hazard3. Then it does it again every ten seconds,
 * so that the port can be opened at any time.
 */
#include <stdio.h>
#include "pico/stdlib.h"
#include "hardware/clocks.h"
#include "bench.h"
#if defined(__riscv)
#include "hardware/riscv.h"
#else
#include "hardware/structs/m33.h"
#endif

#if defined(__riscv)
const char *counter_unit = "Hazard3 cycles";

static void counter_start(void)
{
    riscv_clear_csr(mcountinhibit, 1);      /* mcycle counts only once let */
}

uint32_t counter(void)
{
    return riscv_read_csr(mcycle);
}
#else
const char *counter_unit = "Cortex-M33 cycles";

static void counter_start(void)
{
    m33_hw->demcr |= M33_DEMCR_TRCENA_BITS;         /* the DWT on */
    m33_hw->dwt_cyccnt = 0;
    m33_hw->dwt_ctrl |= M33_DWT_CTRL_CYCCNTENA_BITS;
}

uint32_t counter(void)
{
    return m33_hw->dwt_cyccnt;
}
#endif

int main(void)
{
    stdio_init_all();
    sleep_ms(3000);                             /* time to open the serial port */
    counter_start();
    for (;;) {
        printf("micro_pico: clk_sys %lu Hz, %s\n", (unsigned long)clock_get_hz(clk_sys),
               counter_unit);
        bench();
        printf("\n");
        sleep_ms(10000);
    }
}
