# Chapter 9: The Blue Book, and an escape

The code for chapter 9 of the book, *The Blue Book, and an escape*:
chapter 8's machine running part of the Smalltalk-80 virtual machine of
the Blue Book in microcode. The microcode does the common bytecodes
itself and escapes to the host for the rest: sends, returns, contexts
and primitives. The objects are those of Balloon, a Smalltalk-80 in C.
The book explains the split and where the line falls; this page says
what is here and how to run it.

## Files

| file | what it is |
|------|------------|
| [`micro.c`](micro.c) | the machine, with M of 2^20 words, the escape on port 7, and the host: method lookup, contexts, returns and primitives, after Balloon's interpreter |
| [`masm.py`](masm.py) | chapter 8's micro-assembler |
| [`samples/blue.ma`](samples/blue.ma) | the microcode, 139 words: pushes, stores, constants, jumps, `==`, and arithmetic on two SmallIntegers |
| [`st/Bench.st`](st/Bench.st) | the test programs: fib, a summing loop, gcd, tak, an Array of squares, a counter, `==` |
| [`st/bench.image.gz`](st/bench.image.gz) | `Bench.st` and Balloon's kernel, compiled by Balloon's compiler |
| [`st/load.py`](st/load.py) | lays the image out in M as Balloon lays out its object memory |
| [`st/eval.txt`](st/eval.txt) | what each test must print |
| [`measure/blue.py`](measure/blue.py) | how many bytecodes the microcode does, with `blue.ma` and with a variant that leaves 128–130 to the host ([`blue.out`](measure/blue.out)) |
| [`tests/`](tests) | the trace, the listing, the round trip, the test runner, bad programs |

## Running it

    make
    ./micro build/blue.hex build/bench.bm testFib        # runs one test
    ./micro -s build/blue.hex build/bench.bm testFib     # bytecodes, escapes, cycles
    python3 measure/blue.py

The image is in the repository, so nothing here needs Balloon.
`make image` makes it again from a built checkout of Balloon beside
this one, and `make balloon` checks `st/eval.txt` in Balloon itself,
with Balloon's own TestRunner. Neither is part of `make test`.

## Tests

    make test

checks:

- that every test of `Bench.st` prints what Balloon prints for it
  ([`tests/blue.py`](tests/blue.py));
- the trace of `testNegative`, cycle by cycle, the listing and the
  round trip;
- the refusals ([`tests/errors.sh`](tests/errors.sh)): a test that
  does not exist, a selector `Bench` does not understand, and a run that
  stops with "message not understood".
