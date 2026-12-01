# Microcode

*From Wilkes's matrix to virtual machines and gates*, by Set Lonnert.

**[Read the book (PDF)](microcode.pdf)**: A5, 163 pages, set for two-sided print.

The book builds one microprogrammed machine and changes it chapter by
chapter. Every chapter is a folder of code in this repository that runs,
the previous chapter's machine plus one idea, and every chapter ends with
a number or a trace that can be checked.

- **Chapter 0, history.** Where microcode came from, and where it is today.
- **Part I, the idea (chapters 1–3).** Wilkes's matrix as a table of
  words; an assembler for it; horizontal and vertical microwords.
- **Part II, a macro machine (chapters 4–6).** Fetch and dispatch turn
  the microprogram into an interpreter for a whole instruction set; the
  machine in Verilog, beside a hardwired circuit for the same instructions.
- **Part III, the originals (chapters 7–10).** The Alto, the CADR, the
  Blue Book's Smalltalk and the Dandelion: tasks, dispatch, the escape,
  and rounds.
- **Part IV, silicon (chapters 11–13).** The Verilog placed and routed
  on a real FPGA; the RP2350's PIO as a microcode engine; the machine
  interpreted on the RP2350's own cores.
- **Part V, gates (chapters 14–18).** A simulator of gates and their
  delays; Wilkes's matrices, a flip-flop and a clock from gates; chapter
  1's machine as about three thousand gates; and at last as transistors.
- **Building one.** What it takes to make one of these machines real, on
  an FPGA or from discrete parts.

## Licence

The book is © 2026 Set Lonnert and licensed under the Creative Commons
Attribution 4.0 International licence,
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): you may copy,
share and adapt it for any purpose, as long as you credit the author.
The code, in the book and in this repository, is in the public domain:
see [UNLICENSE](../UNLICENSE).
