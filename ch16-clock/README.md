# Chapter 16: Latches, flip-flops and a clock

The code for chapter 16 of the book, *Latches, flip-flops and a clock*.
Chapter 14's simulator gets a third value, x, and with it the chapter
builds latches, a master-slave flip-flop, a ring oscillator, a counter,
and upc in front of chapter 15's matrices. The book measures setup, hold
and clock-to-Q, counts them again by hand, and finds the fastest clock
of the counter and of the control store. This page says what is here
and how to run it.

<p align="center"><img src="../assets/fig-flipflop.svg" width="860" alt="the flip-flop as ten gates: a not on D, and two gated nand latches, the master with nclk and the slave with clk; the master's m and mn go into the slave's nands"></p>

<p align="center"><img src="../assets/fig-setup.svg" width="860" alt="three runs of the master-slave flip-flop around a clock edge at 100: D rising at 98 gives Q at 102; D rising at 100, with the clock, makes m, mn and Q oscillate every unit; D rising at 101 leaves Q at 0"></p>

## Files

| file | what it is |
|------|------------|
| [`gates.c`](gates.c) | chapter 14's simulator, with every wire starting at x |
| [`gen.py`](gen.py) | writes `srnor`, `srnand`, `dlatch`, `dff`, `ring5` and `count4` into `build/`, and with `upc` a program's matrices behind a register |
| [`matrix.py`](matrix.py), [`masm.py`](masm.py) | chapter 15's, copies |
| [`samples/`](samples) | `mul.ma` and `div.ma` |
| [`tests/check.py`](tests/check.py) | x, the latches, the flip-flop's sweep, the ring, the counter and upc |

## Running it

    make                       # gates, the netlists, build/upc_mul.net and upc_div.net
    printf 'at 0 set S 1\nat 0 set R 1\nat 20 set S 0\nat 20 set R 0\n' | ./gates -t -l 30 build/srnor.net

The last one is the SR latch released from S = R = 1: it never settles,
and `gates` stops at the limit with status 2.

## Tests

`make test` needs only a C compiler and Python 3.
[`tests/check.py`](tests/check.py) checks every gate with an x against
the rules; the latches set, reset, hold and oscillate; the flip-flop
swept from −6 to +4 both ways against the setup, hold and clock-to-Q
counted by hand, and the glitch on D; the ring's period of 10; the
counter and upc at their fastest clocks, and wrong one step below.
