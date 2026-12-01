/*
 * main.c: chapter 12's PIO programs on a Pico 2 W, the real thing.
 *
 * It does on the chip what run/multiply.pio-run and run/stream.pio-run do
 * in the simulator, and writes over USB serial what came out, with the
 * time each product took and the time pio.c predicts for it at this clock.
 * GPIO 15 carries the pulses of multiply.pio between its two machines;
 * GPIO 14 is stream.pio's pin. Nothing need be connected to either.
 */
#include <stdio.h>
#include "pico/stdlib.h"
#include "hardware/pio.h"
#include "hardware/clocks.h"
#include "multiply.pio.h"
#include "stream.pio.h"

#define PULSE_PIN 15
#define STREAM_PIN 14

static PIO pio = pio0;
enum { SM_PULSES, SM_COUNT, SM_STREAM };
static uint pulses_at;

static void start(void)
{
    pulses_at = pio_add_program(pio, &pulses_program);
    uint count_at = pio_add_program(pio, &count_program);
    uint stream_at = pio_add_program(pio, &stream_program);

    pio_gpio_init(pio, PULSE_PIN);
    pio_sm_set_consecutive_pindirs(pio, SM_PULSES, PULSE_PIN, 1, true);
    pio_sm_config c = pulses_program_get_default_config(pulses_at);
    sm_config_set_set_pins(&c, PULSE_PIN, 1);
    pio_sm_init(pio, SM_PULSES, pulses_at, &c);

    c = count_program_get_default_config(count_at);
    sm_config_set_in_pins(&c, PULSE_PIN);
    pio_sm_init(pio, SM_COUNT, count_at, &c);

    pio_gpio_init(pio, STREAM_PIN);
    pio_sm_set_consecutive_pindirs(pio, SM_STREAM, STREAM_PIN, 1, true);
    c = stream_program_get_default_config(stream_at);
    sm_config_set_set_pins(&c, STREAM_PIN, 1);
    sm_config_set_out_shift(&c, true, true, 32);    /* right, autopull at 32 */
    pio_sm_init(pio, SM_STREAM, stream_at, &c);

    pio_sm_set_enabled(pio, SM_COUNT, true);
    pio_sm_set_enabled(pio, SM_PULSES, true);
}

/* a * b, by pulses and a count; the time it took, in microseconds. */
static uint32_t multiply(uint32_t a, uint32_t b, uint32_t *us)
{
    pio_sm_exec(pio, SM_COUNT, pio_encode_mov_not(pio_x, pio_null));   /* count from all ones */
    absolute_time_t t0 = get_absolute_time();
    pio_sm_put_blocking(pio, SM_PULSES, a - 1);
    pio_sm_put_blocking(pio, SM_PULSES, b - 1);
    /* done: the pulses machine is back at its first pull, with nothing to pull */
    while (!(pio_sm_is_tx_fifo_empty(pio, SM_PULSES) && pio_sm_get_pc(pio, SM_PULSES) == pulses_at))
        tight_loop_contents();
    *us = (uint32_t)absolute_time_diff_us(t0, get_absolute_time());
    busy_wait_us(1);                            /* the last edge, through the synchronisers */
    pio_sm_exec(pio, SM_COUNT, pio_encode_mov_not(pio_isr, pio_x));
    pio_sm_exec(pio, SM_COUNT, pio_encode_push(false, true));
    return pio_sm_get_blocking(pio, SM_COUNT);
}

int main(void)
{
    stdio_init_all();
    sleep_ms(3000);                             /* time to open the serial port */
    start();
    uint32_t hz = clock_get_hz(clk_sys);
    printf("pio_micro: clk_sys %lu Hz\n", (unsigned long)hz);
    static const uint32_t pairs[][2] = { {13, 11}, {255, 255}, {1000, 3}, {3, 1000} };
    for (unsigned i = 0; i < sizeof pairs / sizeof pairs[0]; i++) {
        uint32_t a = pairs[i][0], b = pairs[i][1], us;
        uint32_t p = multiply(a, b, &us);
        /* cycles as pio.c counts them: b rows of (1 + 4a + 1), and the setup */
        uint64_t predicted = (uint64_t)b * (4 * a + 2) + 4;
        printf("%lu x %lu = %lu (%s), %lu us; %llu cycles predicted, %llu us at this clock\n",
               (unsigned long)a, (unsigned long)b, (unsigned long)p, p == a * b ? "right" : "WRONG",
               (unsigned long)us, (unsigned long long)predicted,
               (unsigned long long)(predicted * 1000000 / hz));
    }
    /* stream.pio: the CPU's words, executed. set x, 5; mov isr, x; push. */
    pio_sm_set_enabled(pio, SM_STREAM, true);
    pio_sm_put_blocking(pio, SM_STREAM, 0xe100e301);                    /* the pin: 4 up, 2 down */
    pio_sm_put_blocking(pio, SM_STREAM, 0xa0c1e025);
    pio_sm_put_blocking(pio, SM_STREAM, 0xe0018020);
    uint32_t five = pio_sm_get_blocking(pio, SM_STREAM);
    printf("stream: the state machine set x to %lu (%s)\n", (unsigned long)five,
           five == 5 ? "right" : "WRONG");
    for (;;) sleep_ms(1000);
}
