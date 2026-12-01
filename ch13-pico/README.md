# Chapter 13: the micro-machine on the RP2350's cores

The code for chapter 13 of the book, *The micro-machine on the RP2350's
cores*. Here is chapter 5's micro-machine, cut free of files and
standard I/O so that it runs on a Pico 2 W's Cortex-M33 or Hazard3 cores
as well as on the host, in two ways: decoding each 64-bit microword as
it runs, or decoding the whole control store once, at load, into a
`struct micro` per word. A benchmark holds both ways to the host's
counts, to the micro-cycle, and times them in the core's own cycles. The
book gives the results. This page says what is here and how to run it.

<p align="center"><img src="../assets/fig-decoding.svg" width="760" alt="bars of core cycles per micro-cycle over all samples: Hazard3 66.47 decoded each cycle and 59.49 decoded once; Cortex-M33 62.15 and 64.91"></p>

## Files

| file | what it is |
|------|------------|
| [`machine.c`](machine.c), [`machine.h`](machine.h) | the machine: control store, dispatch table, registers, M, return stack, and the cycle, written once in `run()`. `run_words()` decodes each word as it runs, `run_decoded()` uses the words that `predecode()` made at load. Output goes through `out_byte` |
| [`micro.c`](micro.c) | the host's machine: loads files and runs `machine.c`; `-p` uses the decoded store |
| [`masm.py`](masm.py) | the micro-assembler |
| [`samples/interp.ma`](samples/interp.ma), [`samples/mul.ma`](samples/mul.ma) | chapter 5's interpreter and chapter 1's multiplication |
| [`image.py`](image.py) | writes `build/image.c`: both microprograms and the 11 samples as arrays, each sample with what it must print and the micro-cycles and instructions the host counted |
| [`bench.c`](bench.c), [`bench.h`](bench.h) | runs every program both ways and checks it, to the micro-cycle |
| [`bench_host.c`](bench_host.c) | the benchmark's clock on the host, in nanoseconds |
| [`pico/main.c`](pico/main.c) | the firmware: the benchmark, counted with `DWT_CYCCNT` on the Cortex-M33 and `mcycle` on Hazard3, built `copy_to_ram` with M of 73,728 words |
| [`macro/`](macro) | from *Growing a Machine*: its assembler, conformance suite and runner, and samples |
| [`tests/`](tests) | 13 × 11, and `same.py`: both ways agree on every sample |
| [`local.mk.example`](local.mk.example) | paths for the Pico extension for VS Code |

## Running it

    make                                   # micro, bench, and build/image.c
    ./micro build/mul.hex r0=13 r1=11
    ./micro -p build/interp.hex build/fib.vm   # decoded once
    ./bench                                # both ways, on the host

`./bench` on the host is a check more than a measure: a desktop's clock
rate and caches vary too much to give a figure.

## On a Pico 2 W

```
make                                   # the host's machine, and build/image.c
make firmware                          # Hazard3: build/pico-rp2350-riscv/micro_pico.uf2
make firmware PLATFORM=rp2350-arm-s    # Cortex-M33: build/pico-rp2350-arm-s/micro_pico.uf2
```

The firmware needs the Pico SDK as chapter 12's does, with `PICO_SDK_PATH`
and, for a compiler not on the `PATH`, `PICO_TOOLCHAIN_PATH`. A
`local.mk` (see [`local.mk.example`](local.mk.example)) sets them as in
chapter 12, and for the Arm build `PICO_TOOLCHAIN_PATH` must name Arm's
toolchain instead. To run it, hold BOOTSEL while plugging the Pico 2 W in
and copy the `.uf2` to the drive that appears, or, while a firmware with
USB serial is running, `picotool load -x -f` it. Then open the USB serial
port. The table of results repeats every ten seconds.

## Tests

    make test

needs only a C compiler and Python 3, and checks:

- chapter 1's `mul.ma` gives 143 in 18 cycles, both ways;
- the conformance suite, both ways: the 49 cases of versions 1 and 2
  pass, and the 22 of versions 3 and 4 are known failures, as in
  chapter 5;
- [`tests/same.py`](tests/same.py): on every sample, `micro` and
  `micro -p` print the same, halt with the same status, count the same
  micro-cycles and instructions, and print what is right;
- `bench`, the firmware's own check, on the host: every program in
  `image.c` right, to the micro-cycle.

The firmware is not built by `make test`, since it needs the SDK.
