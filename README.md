# Microcode

*From Wilkes's matrix to virtual machines and gates.*

*Growing a Machine* goes from an interpreter loop in C to the same
machine as a circuit, and in its last chapter the circuit runs one
instruction per clock, with every decision wired into gates. The
machines that the
[Reconstructions](https://feyerabend.github.io/code.html#reconstructions)
bring back worked another way. The Xerox Alto ran its instruction
sets in microcode: first a Nova's, later those of BCPL, Smalltalk and Mesa.
The MIT CADR ran Lisp macroinstructions from a writable control store,
and the Star's Dandelion ran Mesa the same way.
What follows builds that missing layer: a small
microprogrammed machine of our own, with a macro instruction set
interpreted in its microcode, and then the same machine read beside the
historical ones, put in Verilog, and run on an RP2350.

Every chapter is a folder with a complete, runnable machine, the
previous chapter's plus one idea, and every chapter ends with a number
or a trace, not only prose.

The text is a book: [`book/microcode.pdf`](book/microcode.pdf) (see
[book](book)). A chapter's folder holds its code, and its README says
what is there and how to run it.

```
make check       # build and test every chapter
```

A C compiler, `make` and Python 3 are enough for most chapters.
Chapters 6 and 11 also need Icarus Verilog; their measurements, not
their tests, need Yosys and nextpnr. Chapter 12's test needs the Pico
SDK's `pioasm`, and says it is skipped without it. The firmware of
chapters 12 and 13 needs the Pico SDK and a RISC-V or Arm toolchain.

## Contents

| Part | # | Chapter | Idea | Shown by |
|------|---|---------|------|----------|
| I. The idea | 1 | [matrix](ch01-matrix) | Wilkes's control store: `upc`, microword fields, two-way branch | 13 × 11 by shift and add; cycles = 3 + 3·bits + ones |
| | 2 | [asm](ch02-asm) | A micro-assembler with labels and a default successor; the listing reads back | the same words and trace as chapter 1; division, 85 + ones(a) + 2·ones(q) cycles |
| | 3 | [encoding](ch03-encoding) | Horizontal and vertical: one source, two encodings; a flag register for the vertical branch (Chu 1968: one bit per micro-operation) | vertical: a quarter fewer bits, 70–90% more cycles |
| II. A macro machine | 4 | [dispatch](ch04-dispatch) | Fetch and a dispatch table (Wilkes and Stringer: an order's function digits placed in register II; Chu: `H=R(OP)`): *Growing a Machine*'s spec v2 in 213 microwords, no checks yet | 13 suite cases and 11 sample programs; 8.2 micro-cycles per instruction |
| | 5 | [spec](ch05-spec) | Micro-subroutines (Wilkes and Stringer 1953): every check and trap of spec v2, in 219 words | all 49 suite cases of v1/v2: the sixth implementation; checks cost 6 words and 57% more cycles |
| | 6 | [hardwired](ch06-hardwired) | The micro-machine in Verilog, beside `grow/ch24-metal`'s hardwired CPU: same suite, same cycles as the C | 12.9× the cycles, a quarter of the LUTs, about 3.6× the time |
| III. The originals | 7 | [tasks](ch07-tasks) | The Alto: tasks with fixed priorities, a micro-pc each, a task bit; a display with a line task and a data task | at the Alto's timing the display takes 61.6% (the Alto's report: about 60%) |
| | 8 | [dispatch](ch08-dispatch) | The CADR: dispatch on a field through a writable dispatch memory, with jump, call and fall entries; 32 of Lantern's instructions, compiled by Lantern | 16 tests as Lantern gives them; 15.8 cycles per instruction, type checks one word |
| | 9 | [bluebook](ch09-bluebook) | The escape: Blue Book bytecodes in microcode on Balloon's own object memory and image, sends and returns to the host | 9 tests as Balloon gives them; 87.5% of bytecodes in microcode, the rest 99.7% sends and returns |
| | 10 | [dandelion](ch10-dandelion) | The Dandelion: clicks and rounds instead of priorities, a display that reads its own memory; the four machines in a table | the emulator's share: 38.4% the Alto's way, 97.3% with the display in hardware; rounds bound the wait to 14 cycles |
| IV. Silicon | 11 | [timing](ch11-timing) | Place and route (nextpnr), and both successors read ahead | 33.8 MHz on an iCE40 HX8K; grow's CPU does not fit; the prefetch gains about 1 MHz, costs 7.8% cycles: 5% slower |
| | 12 | [pio](ch12-pio) | The RP2350's PIO as a microcode engine: a simulator of one block, the SDK's ws2812, multiplication with no adder, the CPU streaming microcode; firmware for a Pico 2 W | ws2812's bits to the cycle; 13 × 11 in 601 PIO cycles against 18; streamed microcode at half speed |
| | 13 | [pico](ch13-pico) | Chapter 5's machine, cut free of the host, on the Cortex-M33 and on Hazard3; the control store decoded once instead of every cycle | every sample right to the micro-cycle on both cores; a micro-cycle costs 62 Cortex-M33 or 66 Hazard3 cycles; decoding once saves 10.5% on Hazard3 and costs 4.4% on the M33 |
| V. Gates | 14 | [gates](ch14-gates) | Below Verilog: a netlist of gates, each with its delay, run by an event-driven simulator of our own; adders, multiplexers, a decoder | a carry through 32 bits settles in 2n + 1 = 65 gate delays, the worst of every change for 4 bits; 74% of the 4-bit adder's input changes glitch |
| | 15 | [matrix](ch15-matrix) | Wilkes's two matrices built literally from gates, as chapter 1's control store | `mul`'s 6 words: 38 gates, 32 diodes = 32 1-bits, every read right, a read in 6 gate delays = 3 + max(2, 3); `div`'s 17 words: 173 gates, 9 |
| | 16 | [clock](ch16-clock) | Latches, flip-flops and a clock from gates, with setup and hold | the flip-flop in 10 gates: setup 3, hold 1, clock-to-Q 3, a never-settling window between, 4 for a master after a glitch; a ring of 5 with period 10; the 4-bit counter clean at 15 = 3 + 7 + 1 + 4, first wrong count at 12; upc before the matrices: 14 for `mul`, 17 for `div` |
| | 17 | [machine](ch17-machine) | Chapter 1's micro-machine in gates: 13 × 11 held cycle for cycle to `micro.c` on `mul.ma`, 18 cycles | `mul`, `div`, `every` and `slow` match `micro -t` in upc, flags and registers, every cycle; a data path of 2887 gates beside `mul`'s control store of 40; the longest path 64 to 70 delays, by hand = static, half of it the carry; fastest clock 32 for `mul`, 62 for `slow`, and one less goes wrong |
| | 18 | [switches](ch18-switches) | Every gate as CMOS transistors, in a switch-level simulator of drive, charge and x; chapter 17's machine run again in transistors | every gate's table over 0, 1, x the same as chapter 16's; the flip-flop in 36 transistors, its trace identical; `mul` in 15,306 transistors (the registers 8,362), all four programs right against `micro -t`; the ands and ors take two stages, so the fastest clock is 57 for `mul`, 117 for `slow`; a carry of nands: 32 stages for 16 bits, not 64, and 96 transistors fewer |

Part V is digital only, not analog: a gate gives 0 or 1, after a whole
number of time units.

### Figures and a stepper

- **The figures** are drawn by [`assets/src/figures.py`](assets/src/figures.py)
  as SVG into [`assets/`](assets), and shown in chapters 1, 3, 4, 6, 7, 8, 10,
  11, 12, 13, 14, 15, 16, 17 and 18. The one of chapters 7 and 10 is drawn from
  the machine's own trace, chapter 6's from the Verilog and its
  measurements, chapter 8's from the listing of `lisp.ma`, chapter 11's
  from nextpnr's results, chapter 12's from the PIO simulator's trace,
  chapter 13's from the runs on the Pico, chapters 14, 16 and 17's from
  the trace of `gates`, and chapter 15's from its netlist. Chapters 14, 16,
  17 and 18 also have a schematic, drawn by hand: the full adder, the
  flip-flop's ten gates, the machine's parts, and the not, nand and nor
  as transistors.
- **[The stepper](stepper)**, [`stepper/index.html`](stepper/index.html),
  is chapter 10's `micro.c`, unchanged, compiled to WebAssembly, in a page
  that steps through examples from the chapters a cycle at a time,
  forward and back, showing each microword's fields and the registers.
  Its tests hold it to the native machine, trace for trace.

The historical machines are read closely and their *mechanisms* built
into ours: no original microcode is run or copied. The works they are
read from are in [SOURCES.md](SOURCES.md).

## Related

- [grow](https://github.com/feyerabend/grow) and
  [vm](https://github.com/feyerabend/vm): the machine that chapter 4 on
  interprets, and its specification and suite.
- [lantern](https://github.com/feyerabend/lantern) and
  [balloon](https://github.com/feyerabend/balloon): a Lisp Machine and
  a Smalltalk-80, whose originals ran in microcode.
- [e6502](https://github.com/feyerabend/e6502): a 6502 emulator. The
  6502's own control, a decode PLA with logic around it, is
  a third answer to the question of chapter 6.

## Licence

The code is in the public domain: see [UNLICENSE](UNLICENSE).

The book, its text and the PDF, is by Set Lonnert and licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): see
[book/README.md](book/README.md).
