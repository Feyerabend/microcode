# Sources

The works the chapters draw on, with a line on what each contributes.

## Microprogramming

- Wilkes, M. V. "The Best Way to Design an Automatic Calculating
  Machine". *Report of the Manchester University Computer Inaugural
  Conference*, July 1951, pp. 16–18. Reprinted in Campbell-Kelly, M. and
  Williams, M. R. (eds.), *The Early British Computer Conferences*, MIT
  Press, 1989, pp. 182–184.
  <https://www.cs.princeton.edu/courses/archive/fall10/cos375/BestWay.pdf>.
  The idea itself: micro-operations, micro-orders, a decoding tree and
  two diode matrices, A for the gates and B for the next address, a
  conditional micro-order steered by a potential, the order code changed
  by rewiring, and the erasable store that would give "a machine with no
  fixed order code" (chapters 1, 15).
- Wilkes, M. V. and Stringer, J. B. "Micro-programming and the design of
  the control circuits in an electronic digital computer". *Proc.
  Cambridge Philosophical Society* 49(2), April 1953, pp. 230–238.
  Reprinted in Bell and Newell 1971, ch. 28. A worked machine of 11
  orders in 38 micro-orders, registers I and II, fetch and dispatch on
  the function digits placed in register II,
  conditional flip-flops, the "dynamic stop", micro-subroutines
  (chapters 1, 4, 5).
- Wilkes, M. V., Renwick, W. and Wheeler, D. J. "The design of the
  control unit of an electronic digital computer". *Proc. IEE* 105,
  pt. B, 1958, pp. 121–128 (IEE paper no. 2365 M, 1957). EDSAC 2's
  control: a matrix of ferrite cores in place of diodes.
- Wilkes, M. V. "Microprogramming". *Proc. Eastern Joint Computer
  Conference*, December 1958, pp. 18–20. doi:10.1145/1458043.1458047.
  The scheme looked back on, the order code decided late, EDSAC 2's
  1,024-core matrix in operation, and doubts about an erasable control
  store.
- Glantz, H. T. "A note on microprogramming". *JACM* 3(2), April 1956,
  pp. 77–84. doi:10.1145/320825.320828. Microprogramming as an order
  code composed by the programmer.
- Mercer, R. J. "Micro-programming". *JACM* 4(2), April 1957,
  pp. 157–171. doi:10.1145/320868.320875. Wilkes's sense, worked through
  a hypothetical machine.
- Blankenbaker, J. V. "Logically micro-programmed computers". *IRE
  Trans. Electronic Computers* EC-7, June 1958, pp. 103–109. Very simple
  machines built on logical micro-operations.
- Kampe, T. W. "The design of a general-purpose microprogram-controlled
  computer with elementary structure". *IRE Trans. Electronic Computers*
  EC-9, June 1960, pp. 208–213. Reprinted in Bell and Newell 1971,
  ch. 29. The SD-2.
- Grasselli, A. "The design of program-modifiable micro-programmed
  control units". *IRE Trans. Electronic Computers* EC-11, June 1962,
  pp. 336–339. A program-loaded sequence of addresses over fixed
  micro-orders.
- Gerace, G. B. "Microprogrammed control for computing systems". *IEEE
  Trans. Electronic Computers* EC-12, December 1963, pp. 733–747.
  Extensions of Wilkes's scheme for a large machine.
- Boutwell, E., Jr. and Hoskinson, E. A. "The logical organization of
  the PB 440 microprogrammable computer". *Proc. FJCC*, 1963,
  pp. 201–213. doi:10.1145/1463822.1463847. A machine whose user writes
  the micro-orders.
- Hagiwara, H. and Okugawa, S. "The KT-Pilot computer". *Memoirs of the
  Faculty of Engineering, Kyoto University* 28(1), pp. 128–151.
  Microprogram control from a phototransistor read-only memory.
- Tucker, S. G. "Emulation of large systems". *CACM* 8(12), December
  1965, pp. 753–761. doi:10.1145/365691.365931. The word *emulation*, as
  the Alto later used it (chapter 7).
- Tucker, S. G. "Microprogram control for System/360". *IBM Systems
  Journal* 6(4), 1967, pp. 222–241. Read-only stores, their cost, and
  emulation across a family.
- Weber, H. "A microprogrammed implementation of EULER on IBM System/360
  Model 30". *CACM* 10(9), September 1967, pp. 549–558. Reprinted in Bell
  and Newell 1971, ch. 32. A high-level language's own machine in
  microcode, the idea of Part III.
- Chu, Y. *A Higher-order Language for Describing Microprogrammed
  Computers*. Technical Report 68-78, Computer Science Center, University
  of Maryland, 1968 (NASA CR-97602). One bit per micro-operation, and
  `H=R(OP)`: the opcode as the address of its own microcode (chapters 3,
  4).
- Reigel, E. W., Faber, U. and Fisher, D. A. "The interpreter: a
  microprogrammable building block system". *Proc. SJCC*, 1972,
  pp. 705ff. doi:10.1145/1478873.1478965. Dynamic against static
  microprogramming, with a history from 1951 to 1971.
- Husson, S. S. *Microprogramming: Principles and Practices*.
  Prentice-Hall, 1970. The first textbook.
- Bell, C. G. and Newell, A. *Computer Structures: Readings and
  Examples*. McGraw-Hill, 1971. Part 4, Section 3, "Processors defined by
  a microprogram". Online:
  <https://gordonbell.azurewebsites.net/Computer_Structures__Readings_and_Examples/contents.html>.

## The Alto (chapter 7)

- Thacker, C. P., McCreight, E. M., Lampson, B. W., Sproull, R. F. and
  Boggs, D. R. *Alto: A Personal Computer*. Xerox PARC report CSL-79-11,
  1979. Also in Siewiorek, Bell and Newell, *Computer Structures:
  Principles and Examples*, McGraw-Hill, 1982, pp. 549–572.
  <https://bwlampson.site/25-Alto/25-AltoOCR.htm>. Sixteen
  fixed-priority tasks with a micro-PC each, the emulator lowest and
  always requesting, and a display that "consumes about 60% of the
  cycles".
- Xerox PARC. *Alto Hardware Manual*, 1976 and 1979.

## The CADR (chapter 8)

- Knight, T. F., Jr., Moon, D. A., Holloway, J. and Steele, G. L., Jr.
  *CADR*. MIT AI Memo 528, May 1979. <http://hdl.handle.net/1721.1/5718>;
  transcription at <https://unlambda.com/cadr/memo528.html>. A
  microprogrammable processor for the Lisp Machine's order code: a
  writable control store, single-instruction lookahead, and dispatch
  through a writable dispatch memory.

## Smalltalk (chapter 9)

- Goldberg, A. and Robson, D. *Smalltalk-80: The Language and its
  Implementation*. Addison-Wesley, 1983 (the Blue Book), part four: the
  bytecodes and the virtual machine.
- Krasner, G. (ed.) *Smalltalk-80: Bits of History, Words of Advice*.
  Addison-Wesley, 1983: the Dorado and other implementations.
- Deutsch, L. P. and Schiffman, A. M. "Efficient implementation of the
  Smalltalk-80 system". *POPL* 1984: translation to machine code, the
  road not microcoded.

## The Dandelion (chapter 10)

- Crane, R., Davies, D., Garner, R. and Ogus, R. *Dandelion Hardware
  Manual*, version 2.2. Xerox Office Products Division, 1982.
  <https://xeroxparcarchive.computerhistory.org/_cd8_/dicentra/dlion/>.
  Rounds of clicks instead of priorities, a display controller that
  reads its own memory, and the Emulator's share of the machine.
- Xerox. *Mesa Processor Principles of Operation*.

## The RP2350 (chapters 12 and 13)

- Raspberry Pi Ltd. *RP2350 Datasheet*.
  <https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf>.
- Raspberry Pi Ltd. *Pico SDK*. <https://github.com/raspberrypi/pico-sdk>.
  The PIO's encoding, registers and `ws2812.pio`.
- Wren, L. *Hazard3*. <https://github.com/Wren6991/Hazard3>. The RISC-V
  core of the RP2350.

## Other

- Hennessy, J. L. and Patterson, D. A. *Computer Architecture: A
  Quantitative Approach*, 5th ed. Morgan Kaufmann, 2012. Appendix L,
  section L.4, on the evolution of instruction sets and the turn to
  RISC; section 3.13, on the Core i7's micro-ops and microcode engine
  (chapter 0).
- Alexander, W. G. and Wortman, D. B. "Static and dynamic
  characteristics of XPL programs". *IEEE Computer* 8(11), 1975,
  pp. 41–46; Tanenbaum, A. S. "Implications of structured programming
  for machine architecture". *Comm. ACM* 21(3), 1978, pp. 237–246. The
  1970s measurements of programs (chapter 0).
- Crawford, J. H. "The i486 CPU: executing instructions in one clock
  cycle". *IEEE Micro* 10(1), 1990, pp. 27–36 (chapter 0).
- Intel. *Intel 64 and IA-32 Architectures Software Developer's
  Manual*, vol. 3A, "Microcode update facilities" (chapter 0).
- Heller, L. C. and Farrell, M. S. "Millicode in an IBM zSeries
  processor". *IBM J. Research and Development* 48(3/4), 2004,
  pp. 425–434 (chapter 0).
- The Visual 6502 project, <http://www.visual6502.org>: the 6502's
  decode PLA (chapter 6).
- Our own: [grow](https://github.com/feyerabend/grow) (the machine and
  its suite, chapters 4–6 and 11), [lantern](https://github.com/feyerabend/lantern)
  (chapter 8) and [balloon](https://github.com/feyerabend/balloon)
  (chapter 9).
