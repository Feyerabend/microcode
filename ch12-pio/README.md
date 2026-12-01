# Chapter 12: PIO, a microcoded engine for pins

The code for chapter 12 of the book, *PIO, a microcoded engine for
pins*. PIO is the RP2350's programmable input and output: blocks of
four state machines that share 32 words of 16-bit instructions. Here
are a simulator of one block, three programs for it, and firmware that
runs two of them on a Pico 2 W's real PIO. The book reads PIO as a
microcode engine and gives the results. This page says what is here and
how to run it.

<p align="center"><img src="../assets/fig-ws2812.svg" width="760" alt="the pin over 250 cycles: 24 bits of 10 cycles for 0xa50f3c, then low while the out stalls; below, the first byte a cycle at a time, each bit 4 cycles low, 3 high, then 3 high for a 1 or 3 low for a 0, marked T3, T1, T2"></p>

## Files

| file | what it is |
|------|------------|
| [`pio.c`](pio.c) | one PIO block, cycle by cycle: four state machines, 32 instruction words, X, Y, ISR, OSR, autopull and autopush, FIFOs of four, side-set and delay, the wrap, 32 pins. It leaves out the clock dividers, pin directions, interrupts to the CPU, `MOV` from STATUS and the RP2350's new FIFO modes |
| [`piojson.py`](piojson.py) | turns `pioasm`'s JSON output into a plain list for `pio` |
| [`programs/multiply.pio`](programs/multiply.pio) | chapter 1's multiplication, by two machines and a pin: one writes a × b pulses, the other counts them |
| [`programs/stream.pio`](programs/stream.pio) | one instruction, `out exec, 16`: the CPU as the sequencer |
| [`run/`](run) | the scripts that play the CPU: load, configure, start, write the FIFOs, run, `exec`, read back, trace the pins. `ws2812.pio-run` runs the SDK's own `ws2812.pio` |
| [`tests/check.py`](tests/check.py) | decodes and checks the pins and the results |
| [`pico/main.c`](pico/main.c) | the firmware: `multiply.pio` on GPIO 15 and `stream.pio` on GPIO 14 |
| [`local.mk.example`](local.mk.example) | paths for the Pico extension for VS Code |

## Running it

    make                                  # pio, and the programs assembled with the SDK's pioasm
    ./pio run/ws2812.pio-run              # the pin of figure 12.2
    ./pio run/multiply.pio-run            # 13 x 11 and 255 x 255
    ./pio run/stream.pio-run

The programs are assembled by the SDK's own `pioasm`, so `make` needs
`PICO_SDK_PATH` and a `pioasm`, as the tests below do.

## On a Pico 2 W

`make firmware` builds [`pico/main.c`](pico/main.c) with the SDK into
`build/pico-rp2350-riscv/pio_micro.uf2`, for the RISC-V cores (Hazard3),
with Raspberry Pi's RISC-V toolchain. With Arm's toolchain installed,
`make firmware PLATFORM=rp2350-arm-s` builds it for the Cortex-M33 cores.
It runs `multiply.pio` and `stream.pio` on the real PIO:

- **multiply:** on GPIO 15, nothing connected, the pin read back by the
  second machine. It runs 13 × 11, 255 × 255, 1000 × 3 and 3 × 1000, and
  for each prints the product, whether it is right, the time it took, and
  the cycles the simulator's formula predicts at the chip's clock.
- **stream:** on GPIO 14, with the 5 read back.

What it needs is what the Pico SDK needs ([Getting started with
Raspberry Pi Pico-series](https://datasheets.raspberrypi.com/pico/getting-started-with-pico.pdf)):
the SDK, with `PICO_SDK_PATH` naming it; a compiler for the platform, on
the `PATH` or under `PICO_TOOLCHAIN_PATH`; CMake and `ninja`; and a host
C compiler, with which the SDK builds its own `pioasm` and fetches and
builds `picotool` (from GitHub, the first time). For example:

```
export PICO_SDK_PATH=~/pico-sdk PICO_TOOLCHAIN_PATH=~/riscv-toolchain
make firmware
```

Paths particular to one machine go in `local.mk`, which git ignores and
the Makefile reads if it is there. [`local.mk.example`](local.mk.example)
is one for the Raspberry Pi Pico extension for VS Code, which puts the
SDK, its toolchains, `ninja`, `picotool` and a built `pioasm` under
`~/.pico-sdk`: copy it to `local.mk` and set the versions to the ones
there. The environment and the command line win over `local.mk`.

To run it, hold BOOTSEL while plugging the Pico 2 W in, copy the `.uf2`
to the drive that appears, and open its USB serial port within three
seconds (or, once it is running, `picotool reboot -f`, with a `picotool`
built with USB support, and open it again).

## Tests

`make test` assembles the three programs with the SDK's `pioasm` and runs
[`tests/check.py`](tests/check.py). It decodes `ws2812`'s pin into bits
and their timing, checks both products and their edge counts, and checks
the streamed pin and the 5. It needs `PICO_SDK_PATH` and a `pioasm`, on the
`PATH` or named by `PIOASM` (the SDK's `tools/pioasm`, built with CMake,
or the one in `~/.pico-sdk` through `local.mk`); without them the test
says it is skipped, so that `make check` at the top goes on.
