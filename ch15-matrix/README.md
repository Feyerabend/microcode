# Chapter 15: Wilkes's matrices, in gates

The code for chapter 15 of the book, *Wilkes's matrices, in gates*. A
microprogram becomes a netlist for chapter 14's simulator: a decoder of
upc, matrix A for the word's fields and matrix B for the next address,
with the branching rows split by `take`. The book counts the gates and
the diodes, works out the time of a read and follows one gate by gate.
This page says what is here and how to run it.

<p align="center"><img src="../assets/fig-diodes.svg" width="860" alt="the decoder's six row lines cross matrix A's seventeen columns and, after rows 1 and 2 are split by take, matrix B's three; a dot wherever a row line goes into a column"></p>

## Files

| file | what it is |
|------|------------|
| [`matrix.py`](matrix.py) | reads a program as `masm.py` writes it, one 32-bit word a line, and writes its netlist: inputs `U` (upc) and `take`, outputs `A` (bits 31 to 15 of the word) and `N` (the next address) |
| [`masm.py`](masm.py), [`micro.c`](micro.c) | the micro-assembler and chapter 1's machine, copies of chapter 2's |
| [`gates.c`](gates.c) | chapter 14's simulator, a copy |
| [`samples/`](samples) | `mul.ma`, `every.ma` and `div.ma`, the three programs |
| [`tests/check.py`](tests/check.py) | every read of every program, the counts and the times |
| [`tests/read.trace`](tests/read.trace) | the trace of one read of `mul`, gate by gate |

## Running it

    make                       # micro, gates, and build/mul.net, every.net, div.net
    printf 'at 0 set U 1\nat 0 set take 1\nat 100 set U 2\nat 120 print U N\n' | ./gates -t build/mul.net

## Tests

`make test` needs only a C compiler and Python 3. It checks that
`build/mul.hex` is word for word chapter 1's `samples/mul.hex`, and
[`tests/check.py`](tests/check.py) checks, for the three programs, every
read from every word to every other, for `take` 0 and 1 (968 reads),
against `micro -d`'s own listing; the worst read time against the
count by hand, D + max(T_A, T_B); the diodes against the 1-bits of the
words; and the trace of one read against
[`tests/read.trace`](tests/read.trace).
