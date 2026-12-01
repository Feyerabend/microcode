# Chapter 2: A micro-assembler

The code for chapter 2 of the book, *A micro-assembler*: `masm.py`
turns a source with labels and a default successor into chapter 1's
words, and the machine's listing assembles back to the same words. The
machine is chapter 1's, with one change: its listing writes an `alu` of
`B` as `b rN`.

## Files

| file | what it is |
|------|------------|
| [`masm.py`](masm.py) | the micro-assembler |
| [`micro.c`](micro.c) | chapter 1's machine |
| [`samples/mul.ma`](samples/mul.ma) | chapter 1's multiplication, with names |
| [`samples/div.ma`](samples/div.ma) | 16-bit division: quotient and remainder |
| [`samples/every.ma`](samples/every.ma) | every operation and every condition once |
| [`measure/cycles.py`](measure/cycles.py) | the cycles of `div.ma` ([`cycles.out`](measure/cycles.out)) |
| [`tests/`](tests) | the round trip, products, divisions and bad programs |

## Running it

    make                                        # builds micro and build/*.hex
    python3 masm.py -l samples/div.ma build/div.hex
    ./micro build/div.hex r0=100 r1=7           # r2 = 14, r3 = 2
    ./micro -d build/div.hex                    # the listing, itself a source
    python3 measure/cycles.py

## Tests

    make test

checks:

- that `mul.ma` gives chapter 1's six words and chapter 1's trace;
- the round trip for every sample: assemble, list, assemble the listing,
  and compare the words ([`tests/roundtrip.sh`](tests/roundtrip.sh));
- that `masm.py` refuses bad programs with the right message
  ([`tests/errors.sh`](tests/errors.sh)): a label defined twice, an
  undefined target, a register, expression or condition the machine
  does not have, a last word that falls off the end, an empty file, 129
  words; and chapter 1's errors from `micro`;
- 6174 products, and 4446 divisions with their quotients, remainders
  and cycles, 85 + ones(dividend) + 2·ones(quotient).
