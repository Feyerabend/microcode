# Chapter 8: The CADR's dispatch

The code for chapter 8 of the book, *The CADR's dispatch*: chapter 7's
machine with the MIT CADR's dispatch memory, 1024 entries of a
micro-address and a transfer type (jump, call or fall), looked up on a
field of 1 to 7 bits of the result. With it, a microprogram runs part of
the bytecode of Lantern, a Lisp Machine of today, as Lantern's own
compiler makes it. The book explains the dispatch and its numbers; this
page says what is here and how to run it.

<p align="center"><img src="../assets/fig-cadr.svg" width="820" alt="the dispatch words 098 and 0c5, the eight entries of the tables cartag at 049 and fixtag at 059, and the words each entry sends control to: car_cons, car_sym and t_list; the next word on a fall, and t_num"></p>

## Files

| file | what it is |
|------|------------|
| [`micro.c`](micro.c) | the machine, with the dispatch memory, `io 6` to write it, and the conditions V and NV |
| [`masm.py`](masm.py) | the micro-assembler, now with `.table` and `.entry`; `.dispatch N label` still works |
| [`samples/lisp.ma`](samples/lisp.ma) | 32 of Lantern's 50 instructions, in 235 microwords and 97 dispatch entries |
| [`samples/interp.ma`](samples/interp.ma) | chapter 7's interpreter, unchanged |
| [`samples/rewire.ma`](samples/rewire.ma) | a dispatch that goes one way, and another after `io 6` |
| [`samples/mul.ma`](samples/mul.ma) | chapter 1's multiplication |
| [`lisp/programs.lisp`](lisp/programs.lisp) | the 16 Lisp tests: fib, list length, reverse, append, member, tak and others |
| [`lisp/image.lm`](lisp/image.lm) | the tests as Lantern compiled them, laid out for M |
| [`lisp/expected.txt`](lisp/expected.txt) | what Lantern printed for each test |
| [`lisp/dump.py`](lisp/dump.py) | makes the two files above again with Lantern (`make image`) |
| [`measure/lisp.py`](measure/lisp.py) | cycles per Lantern instruction ([`lisp.out`](measure/lisp.out)) |
| [`macro/`](macro) | from *Growing a Machine*: its assembler, conformance suite and runner, and samples |
| [`tests/`](tests) | the traces, both listings, the round trip, the Lisp tests, the rewiring, bad programs |

## Running it

    make
    ./micro build/lisp.hex lisp/image.lm test-fib        # runs one test
    ./micro -s build/lisp.hex lisp/image.lm test-fib     # cycles per instruction
    ./micro -d build/lisp.hex                            # the listing, with the dispatch memory
    python3 measure/lisp.py

`lisp/image.lm` and `lisp/expected.txt` are in the repository, so
nothing here needs Lantern. `make image` makes them again from a built
checkout of Lantern beside this one.

## Tests

    make test

checks:

- that the 13 tests that should succeed print exactly what Lantern
  printed, and that the three error tests stop with the right message
  ([`tests/lisp.py`](tests/lisp.py));
- the trace of `test-negative`, cycle by cycle;
- the listings of both microprograms, and their round trip, which now
  includes the dispatch memory;
- the rewiring;
- chapter 7's interpreter on the whole suite and the samples, with the
  display and without;
- the refusals of the new directives ([`tests/errors.sh`](tests/errors.sh)).
