# Chapter 10: The Dandelion

The code for chapter 10 of the book, *The Dandelion*: chapter 9's
machine with the Xerox Dandelion's two answers to the Alto's display.
`-R` shares the processor in rounds of five clicks of three cycles, as
the Dandelion's hardware does, instead of by priority. `-H` gives the
display a controller that reads the bitmap in M itself, so its
microcode only gives the address of each line. The book compares the
four combinations, and the four machines of its Part III; this page
says what is here and how to run it.

<p align="center"><img src="../assets/fig-sharing.svg" width="780" alt="one scan line of fib: the Alto's way, where the data task takes most cycles, and the Dandelion's, where the emulator keeps them"></p>

## Files

| file | what it is |
|------|------------|
| [`micro.c`](micro.c) | the machine, with rounds (`-R`) and the hardware display (`-H`, ports 8 and 9) |
| [`masm.py`](masm.py) | chapter 9's micro-assembler |
| [`samples/interp.ma`](samples/interp.ma) | chapter 7's interpreter, with task 3, the line task of the hardware display, at the end: six words, two clicks, whichever way it goes |
| [`measure/display.py`](measure/display.py) | both schedulers with both displays, and the emulator without `; task` at the fetch ([`display.out`](measure/display.out)) |
| [`macro/`](macro) | from *Growing a Machine*: its assembler, conformance suite and runner, and samples |
| [`tests/`](tests) | the trace under rounds, the listing, the round trip, the samples runner |

## Running it

    make
    ./micro -R -H -P 5 -L 224 build/interp.hex build/star.vm          # prints *
    ./micro -t -R -H -P 5 -L 224 build/interp.hex build/star.vm       # the trace of figure 10.1
    ./micro -s -R -H -P 5 -L 224 build/interp.hex build/samples-fib.vm
    python3 measure/display.py

Without `-R` the tasks share the processor by priority, as in chapter
7; without `-H` the display is chapter 7's, fed word by word by the
data task.

## Tests

    make test

checks:

- the conformance suite three ways: alone, with rounds and the hardware
  display, and with rounds and the Alto's display microcode, passing the
  same 49 cases each time;
- the samples with the hardware display under both schedulers, and
  that `fib`'s display gets every word, in order and in time, under
  both;
- the trace of `star.asm` under `-R -H`, line by line;
- the listing and the round trip.
