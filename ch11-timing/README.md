# Chapter 11: Clock rates, and a microword read ahead

The code for chapter 11 of the book, *Clock rates, and a microword read
ahead*. Here chapter 6's circuit, and the hardwired one of *Growing a
Machine*, are placed and routed on an iCE40 HX8K, which gives each of
them a clock rate. `micro.v` is chapter 6's circuit with one change: it
reads both possible successors of each microword while that microword
runs, and a dispatch is followed by one empty cycle. The book has the
numbers and what they show. This page says what is here and how to run
it.

<p align="center"><img src="../assets/fig-readahead.svg" width="760" alt="three bar charts: logic cells, 3245 for chapter 6, 4081 for chapter 11 and 11181 for grow's CPU against the HX8K's 7680; the best clock, 33.8 and 34.7 MHz; the samples, 92.2 ms and 96.8 ms"></p>

## Files

| file | what it is |
|------|------------|
| [`micro.v`](micro.v) | the circuit, reading ahead from two copies of the control store (`store`, `store_b`), with a bubble after a dispatch |
| [`tb.v`](tb.v) | its test bench |
| [`micro.c`](micro.c) | the same machine in C, counting the bubbles too |
| [`masm.py`](masm.py) | the micro-assembler |
| [`samples/interp.ma`](samples/interp.ma) | chapter 5's interpreter, unchanged |
| [`vrun.py`](vrun.py) | runs a `.vm` file on the circuit as if it were a machine |
| [`grow/`](grow) | *Growing a Machine*'s hardwired CPU, for the place-and-route comparison |
| [`measure/timing.py`](measure/timing.py) | synthesis with Yosys, place and route with nextpnr-ice40, three seeds each ([`timing.out`](measure/timing.out), and the critical paths in [`path.out`](measure/path.out)) |
| [`macro/`](macro) | from *Growing a Machine*: its assembler, conformance suite and runner, and samples |
| [`tests/same.py`](tests/same.py) | the circuit and `micro.c` agree on every program, cycle for cycle |

## Running it

    make                                            # micro, sim, grow/sim, build/interp.hex
    python3 vrun.py build/interp.hex build/samples-fib.vm   # a macro program on the circuit
    python3 measure/timing.py                       # needs Yosys and nextpnr-ice40, and takes minutes

`icetime`, icestorm's timing tool, has no chip database in Homebrew's
build, so `timing.py` uses nextpnr's own timing analysis.

## Tests

    make test

builds the circuit with Icarus Verilog, and checks:

- the conformance suite on the circuit, through `vrun.py`, with the
  same 49 cases of versions 1 and 2 passing as in chapter 6;
- that the circuit and `micro.c` give the same output, standard error,
  status and cycles on all 73 programs of the suite and the samples.

`measure/timing.py` is not part of the test, since it needs Yosys and
nextpnr and takes minutes.
