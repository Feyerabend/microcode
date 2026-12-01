# Chapter 1: Wilkes's matrix

The code for chapter 1 of the book, *Wilkes's matrix*: a control store
of 32-bit microwords, a micro-program counter `upc`, a two-way branch,
and eight 16-bit registers. The book explains the machine, its word and
its multiplication; this page says what is here and how to run it.

<p align="center"><img src="../assets/fig-matrix.svg" width="780" alt="upc selects a row of the control store; its fields drive the data path, and next or alt, chosen by this cycle's flags, becomes the next upc"></p>

## Files

| file | what it is |
|------|------------|
| [`micro.c`](micro.c) | the machine: loads a store of hexadecimal words and runs it |
| [`samples/mul.hex`](samples/mul.hex) | 16-bit multiplication by shift and add, six words |
| [`measure/cycles.py`](measure/cycles.py) | the cycles of `mul.hex` by multiplier ([`cycles.out`](measure/cycles.out)) |
| [`tests/`](tests) | the expected trace and listing, the products, and bad programs |

The word, from bit 31 down: `alu` 4, `a` 3, `b` 3, `dest` 3, `we` 1,
`cond` 3, a spare bit (0), `next` 7, `alt` 7.

## Running it

    make                                        # builds micro
    ./micro -d samples/mul.hex                  # list the store
    ./micro -t samples/mul.hex r0=13 r1=11      # trace a run, one line per cycle
    ./micro samples/mul.hex r0=13 r1=11         # run: registers at the halt
    python3 measure/cycles.py

`-c max` sets the cycle limit (default 1000000).

## Tests

    make test

checks:

- the trace of 13 × 11 and the listing, line for line, against
  [`tests/mul-13x11.trace`](tests/mul-13x11.trace) and
  [`tests/mul.list`](tests/mul.list);
- 6174 products against Python's, and each one's cycles against
  3 + 3·bits(b) + ones(b) ([`tests/mul.py`](tests/mul.py));
- that bad programs are refused with the right message
  ([`tests/errors.sh`](tests/errors.sh)): a word that is not
  hexadecimal or uses an undefined ALU code, an empty file, a jump past
  the last word, a loop that never halts, bad register arguments.
