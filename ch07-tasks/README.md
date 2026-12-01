# Chapter 7: The Alto's tasks

The code for chapter 7 of the book, *The Alto's tasks*: chapter 5's
machine with the Xerox Alto's way of sharing one processor among tasks.
There are four tasks with fixed priorities, a micro-pc each, a task bit
in the microword, a bank of registers for each task, and a simulated
display at the Alto's timing, run by a line task and a data task in
microcode. The book explains the mechanism and its numbers; this page
says what is here and how to run it.

<p align="center"><img src="../assets/fig-sharing.svg" width="780" alt="one scan line of fib: the Alto's way, where the data task takes most cycles, and the Dandelion's, where the emulator keeps them"></p>

## Files

| file | what it is |
|------|------------|
| [`micro.c`](micro.c) | the machine, with tasks, banked registers r12–r15, and the display (`-P period -L line`) and its ports 2 to 5 |
| [`masm.py`](masm.py) | the micro-assembler, now with `.task N label` and `; task` |
| [`samples/interp.ma`](samples/interp.ma) | chapter 5's interpreter, giving up the processor at the fetch and in its loops, with the display's 16 words of microcode at the end |
| [`samples/mul.ma`](samples/mul.ma) | chapter 1's multiplication, unchanged |
| [`measure/display.py`](measure/display.py) | what the display leaves for the emulator, and where the emulator must give up the processor ([`display.out`](measure/display.out)) |
| [`measure/cpi.py`](measure/cpi.py) | micro-cycles per macro instruction on the samples |
| [`macro/`](macro) | from *Growing a Machine*: its assembler, conformance suite and runner, and samples |
| [`tests/`](tests) | the traces with and without the display, the listing, the round trip, the samples runner, bad programs |

## Running it

    make
    ./micro build/interp.hex build/star.vm                       # prints *
    ./micro -t -P 5 -L 224 build/interp.hex build/star.vm        # trace with the display
    ./micro -s -P 5 -L 224 build/interp.hex build/samples-fib.vm # cycles, and the display's account
    python3 measure/display.py

With `-P 5 -L 224` a line starts every 224 cycles and the display takes
38 words, one every 5 cycles, from a FIFO of 16: the Alto's timing in
170 ns cycles. `-s` reports how many words the display got, and how
many came late.

## Tests

    make test

checks:

- the trace of `star.asm` alone and with the display, line by line;
  with the display, the task column shows the line and data tasks
  taking over at the emulator's first fetch;
- that `fib` with the display gets all 1,238,408 of its words, in order
  and in time;
- the whole conformance suite and the 11 samples twice, without the
  display and with it: a program's output must not change because a
  display steals cycles;
- the listing and the round trip;
- the refusals ([`tests/errors.sh`](tests/errors.sh)), now also the
  task directives, the task bit on a halt, device ports, and a line too
  short for its 38 words.
