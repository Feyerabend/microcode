# Chapter 4: Fetch and dispatch

The code for chapter 4 of the book, *Fetch and dispatch*: the
micro-machine grown to 64-bit horizontal words, sixteen 32-bit
registers, a main memory M and a dispatch table, and a microprogram that
interprets the stack machine of *Growing a Machine* (its specification,
version 2). The book explains the dispatch, the interpreter and its
numbers; this page says what is here and how to run it.

<p align="center"><img src="../assets/fig-dispatch.svg" width="780" alt="the fetch word reads the opcode and dispatches through the table to its microcode, which ends with goto fetch"></p>

## Files

| file | what it is |
|------|------------|
| [`micro.c`](micro.c) | the machine: control store of 1024 words, dispatch table of 33 entries, M of 2^17 words |
| [`masm.py`](masm.py) | the micro-assembler, now with `.reg`, `.const` and `.dispatch` |
| [`samples/interp.ma`](samples/interp.ma) | the interpreter, 213 words, with none of the specification's checks |
| [`samples/mul.ma`](samples/mul.ma) | chapter 1's multiplication, unchanged |
| [`measure/cpi.py`](measure/cpi.py) | micro-cycles per macro instruction on the samples ([`cpi.out`](measure/cpi.out)) |
| [`macro/`](macro) | from *Growing a Machine*: its assembler, conformance suite and sample programs |
| [`tests/`](tests) | the star trace, the listing, the round trip, the suite and samples runners, bad programs |

The word, from bit 63 down: `alu` 4, `a` 4, `b` 4, `k` 1 (the constant
on B), `dest` 4, `we` 1, `mem` 2 (none, read, write, out), `cond` 4
(with LT, GE and dispatch), `next` 10, `alt` 10, `const` 20.

## Running it

    make                                            # micro, the hex files, the test programs
    ./micro -d build/interp.hex                     # list the store and the dispatch table
    ./micro build/interp.hex build/star.vm          # run a macro program: prints *
    ./micro -t build/interp.hex build/star.vm       # trace it, one line per cycle, to stderr
    ./micro -s build/interp.hex build/star.vm       # cycles per macro instruction, to stderr
    ./micro build/mul.hex r0=13 r1=11               # a microprogram on its own
    python3 measure/cpi.py

`-c max` sets the cycle limit. Exit status 2 is a program file that
cannot be loaded, 3 an error of the micro-machine.

## Tests

    make test

checks:

- the trace of `star.asm` and the listing of `interp.ma`, line for line;
- the round trip: listing, assembled again, gives the same words and
  dispatch table ([`tests/roundtrip.sh`](tests/roundtrip.sh));
- the 13 cases of the conformance suite of versions 1 and 2 in which no
  trap is expected ([`tests/suite.py`](tests/suite.py));
- the 11 sample programs, each printing what it prints elsewhere
  ([`tests/samples.py`](tests/samples.py));
- `mul.ma`, 13 × 11 = 143 in 18 cycles;
- that bad microprograms and program files are refused with the right
  message ([`tests/errors.sh`](tests/errors.sh)).
