# Chapter 3: Horizontal and vertical

The code for chapter 3 of the book, *Horizontal and vertical*: the same
sources assembled to chapter 1's 32-bit horizontal words and to 16-bit
vertical words, which either compute or branch, with a flag register
between them. A third, unencoded word of 58 bits is counted, not built.

<p align="center"><img src="../assets/fig-formats.svg" width="780" alt="the unencoded word of 58 bits, the horizontal of 32, and the two vertical formats of 16"></p>

## Files

| file | what it is |
|------|------------|
| [`micro.c`](micro.c) | the machine; `-v` reads a vertical store |
| [`masm.py`](masm.py) | chapter 2's assembler; `-v` writes vertical words |
| [`samples/`](samples) | `mul.ma`, `div.ma` and `every.ma`, as in chapter 2 |
| [`measure/encodings.py`](measure/encodings.py) | words, bits and cycles in each encoding ([`encodings.out`](measure/encodings.out)) |
| [`tests/`](tests) | traces, listings, round trips, products, divisions, bad words |

The vertical word: bits 15–14 are the kind. Compute (`00`): `alu` 4,
`a` 3, `b` 3, `dest` 3, `we` 1. Branch (`01`): `cond` 3, four zero
bits, `target` 7.

## Running it

    make                                        # builds micro, build/X.hex and build/X.v.hex
    ./micro -v -d build/mul.v.hex               # the vertical listing
    ./micro -v -t build/mul.v.hex r0=13 r1=11   # 31 cycles, against 18
    python3 measure/encodings.py

## Tests

    make test

checks:

- the horizontal words and trace of `mul` against chapter 1;
- the vertical trace of 13 × 11 and the vertical listing, line for line;
- the round trip of both listings, and the same final registers from
  both encodings of every sample;
- the refusals of chapter 2, plus a horizontal word with no action and
  vertical words with an undefined kind or an unused bit set;
- 3050 products and 3034 divisions in both encodings, with the cycles of
  `mul` (3 + 3·bits + ones horizontal, 4 + 6·bits + ones vertical) and
  of `div` (horizontal).
