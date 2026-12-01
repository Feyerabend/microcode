# Chapter 17: Chapter 1's machine, from gates

The code for chapter 17 of the book, *Chapter 1's machine, from gates*.
One netlist per microprogram, of two-input gates and `not`s only: the
control store, upc, eight 16-bit registers, the read selectors, the ALU,
the flags and the condition. It is run on chapter 14's simulator and
held to `micro.c` cycle for cycle. The book counts the gates, finds the
longest path by hand and from the netlist, and makes the clock faster
until the machine breaks. This page says what is here and how to run it.

<p align="center"><img src="../assets/fig-machine.svg" width="860" alt="block diagram: upc, the decoder, matrix A and matrix B form the control store; matrix A drives the registers, the read selectors, the ALU and cond; the ALU result goes back to the registers and into the flags; cond gives take, which goes into matrix B, whose N goes back into upc"></p>

<p align="center"><img src="../assets/fig-path.svg" width="860" alt="two bars along a time axis of gate delays. slow.ma's cycle 2: upc to 3, matrix A to 5, read to 11, y into the adder to 14, the adder's carry from 14 to 46, result to 50, z to 54, take to 58, matrix B to 61, D at 61; the fastest clock 62, the longest path 66. mul.ma's cycle 17: upc, A, read, result, z, take, B, D at 31, without the adder; the fastest clock 32, the longest path 64"></p>

## Files

| file | what it is |
|------|------------|
| [`gen.py`](gen.py) | `gen.py prog.hex out.net` writes the machine for one microprogram |
| [`matrix.py`](matrix.py), [`masm.py`](masm.py), [`gates.c`](gates.c), [`micro.c`](micro.c) | the chapters before's, copies |
| [`samples/`](samples) | `mul.ma`, `div.ma`, `every.ma`, and `slow.ma`, four words that run the longest path |
| [`tests/run.py`](tests/run.py) | `run.py prog period [rN=v ...]`: writes the stimulus, runs the netlist, and prints each cycle as `micro -t` does, marking a row that differs |
| [`tests/sta.py`](tests/sta.py) | the longest path from the netlist alone, without simulating |
| [`tests/check.py`](tests/check.py) | the gates, the paths, the runs and the fastest clocks |
| [`tests/slow.path`](tests/slow.path) | `slow`'s slowest cycle, gate by gate |

## Running it

    make                       # gates, micro, and build/mul.net, div.net, every.net, slow.net
    python3 tests/run.py mul 68 r0=13 r1=11
    python3 tests/run.py slow 62 r2=0xffff
    python3 tests/sta.py build/slow.net

The clock rises every `period` delays, `rst` is 1 over the first two
edges, and the registers are loaded from the arguments.

## Tests

`make test` needs only a C compiler and Python 3.
[`tests/check.py`](tests/check.py) checks, for the four programs: a data
path of 2887 gates; `sta.py`'s longest path against the count by hand;
every cycle against `micro -t` at the longest path + 4, and the machine
still on its halt word after it; the slowest cycle, its last D and the
fastest clock of the book's table, every period down to it right and one
less wrong; and `slow`'s path against [`tests/slow.path`](tests/slow.path).
