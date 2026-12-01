# Chapter 14: Gates, and a simulator of our own

The code for chapter 14 of the book, *Gates, and a simulator of our
own*. Here is an event-driven simulator of gates, each one delay, and a
generator of the chapter's circuits with no memory in them: adders,
multiplexers and a decoder. The book explains the simulator, measures
how long each circuit takes to settle and follows the glitches of the
ripple carry. This page says what is here and how to run it.

<p align="center"><img src="../assets/fig-adder.svg" width="860" alt="the full adder: p = a xor b, s = p xor cin, g = a and b, t = p and cin, cout = g or t; and four full adders in a row, the carry from each into the next"></p>

<p align="center"><img src="../assets/fig-ripple.svg" width="760" alt="waveforms from time 99 to 110: A goes from 0 to f and B from 0 to 1 at 100; S[1], S[2] and S[3] go up at 102 and down again at 103, 105 and 107; c1, c2, c3 and cout go up at 102, 104, 106 and 108"></p>

## Files

| file | what it is |
|------|------------|
| [`gates.c`](gates.c) | the simulator: reads a netlist of two-input gates and `not`s, then a stimulus on stdin, and runs it with one delay a gate |
| [`gen.py`](gen.py) | writes the seven netlists into `build/`: `half`, `full`, `add4`, `add32`, `mux1`, `mux32`, `dec3`, and broken ones for the error tests |
| [`tests/check.py`](tests/check.py) | the circuits against their truth tables, the settling times, the glitches and the errors |
| [`tests/glitch.trace`](tests/glitch.trace) | the trace of `add4` adding 1 to 0xf, change by change |

## Running it

    make                       # gates, and the netlists in build/
    printf 'at 100 set A 15\nat 100 set B 1\nat 120 print A B S cout\n' | ./gates -t build/add4.net

The stimulus has three kinds of line:

```
at T set NAME 0|1        an input
at T set BUS VALUE       a bus, from bit 0 up; VALUE as in C: 15, 0xf
at T print NAME...       the values at the end of time T
```

```
gates [-t] [-v file.vcd] [-l limit] net.txt < stimulus
```

`-t` prints every change of every wire with its time, `-v` writes the
changes as a VCD file for GTKWave, and `-l` stops a circuit that never
settles, with status 2.

## Tests

`make test` needs only a C compiler and Python 3.
[`tests/check.py`](tests/check.py) checks every circuit against its
truth table (the 4-bit adder over all 2⁹ inputs, the 32-bit adder and
multiplexer on edge cases and seeded random ones against Python's own
arithmetic, 1380 cases in all), the settling times of the book's table,
the glitches against [`tests/glitch.trace`](tests/glitch.trace), the
form of the VCD, and that bad netlists and stimuli are refused with the
right message.
