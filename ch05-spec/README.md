# Chapter 5: The specification, and micro-subroutines

The code for chapter 5 of the book, *The specification, and
micro-subroutines*: chapter 4's machine with `call` and `ret` on a
return stack of 8, a second output port to standard error, and data
words for M, and an interpreter that makes every check of the
specification and traps as it says. The book explains the subroutines,
the trap and the price of the checks; this page says what is here and
how to run it.

## Files

| file | what it is |
|------|------------|
| [`micro.c`](micro.c) | the machine, with conditions 10 `call` and 11 `ret`, `err`, and `m <addr> <word>` data lines; it also loads the program file with the specification's checks |
| [`masm.py`](masm.py) | the micro-assembler, now with `.strings` and `.string` |
| [`samples/interp.ma`](samples/interp.ma) | the interpreter, 219 words: seven subroutines, thirteen traps |
| [`samples/mul.ma`](samples/mul.ma) | chapter 1's multiplication, unchanged |
| [`measure/cpi.py`](measure/cpi.py) | micro-cycles per macro instruction on the samples ([`cpi.out`](measure/cpi.out)) |
| [`macro/`](macro) | from *Growing a Machine*: its assembler, conformance suite and runner `conform.py`, and samples |
| [`tests/`](tests) | the star trace, the listing, the round trip, the samples runner, bad programs |

The word is chapter 4's.

## Running it

    make
    ./micro build/interp.hex build/star.vm          # prints *
    ./micro -t build/interp.hex build/star.vm       # trace, to stderr
    ./micro -s build/interp.hex build/star.vm       # cycles per macro instruction
    python3 measure/cpi.py

A program that breaks the specification stops with
`trap: <reason> at <start>` on standard error and status 1.

## Tests

    make test

checks:

- the trace of `star.asm`, the listing, and the round trip, which now
  includes the data;
- the whole conformance suite, with its own runner: all 49 cases of
  versions 1 and 2 pass, and the 22 of versions 3 and 4, which use the
  heap and `CALLI` that `interp.ma` does not have, must fail
  (`--known`, picked out by the instructions they use);
- the 11 sample programs, and `mul.ma` in 18 cycles;
- the refusals ([`tests/errors.sh`](tests/errors.sh)), now also a
  string before `.strings`, a call as the last word, an undefined output
  port, a return stack that overflows, and a `ret` with nothing to
  return to.

`-t` traces micro-cycles, not the instruction trace of the
specification; the suite does not test tracing.
