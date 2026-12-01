# Chapter 6: Hardwired and microcoded

The code for chapter 6 of the book, *Hardwired and microcoded*: chapter
5's micro-machine as a circuit, `micro.v`, beside the hardwired stack
machine of *Growing a Machine*, `grow/cpu.v`, both simulated with Icarus
Verilog and synthesised with Yosys for an iCE40. The book explains the
comparison and its numbers; this page says what is here and how to run
it.

<p align="center"><img src="../assets/fig-wired.svg" width="820" alt="left, grow's cpu.v: code[pc] feeds 27 blocks, one per instruction, into case (op) and the stack; right, micro.v: upc, the control store, the 64-bit microword split into its fields, two registers or a constant into one ALU, the condition, and the next address back to upc"></p>

## Files

| file | what it is |
|------|------------|
| [`micro.v`](micro.v) | the micro-machine as a circuit, one microword per clock |
| [`tb.v`](tb.v), [`vrun.py`](vrun.py) | its test bench, and a runner that makes it behave as a machine: output, stderr, status |
| [`micro.c`](micro.c), [`masm.py`](masm.py), [`samples/`](samples) | chapter 5's machine, assembler and interpreter |
| [`grow/`](grow) | from *Growing a Machine*: `cpu.v` and its test bench and runner, and `size.py` and `build.py` for its 32-cycle divider |
| [`macro/`](macro) | from *Growing a Machine*: assembler, conformance suite, samples |
| [`measure/speed.py`](measure/speed.py) | cycles of the samples on both machines ([`speed.out`](measure/speed.out)) |
| [`measure/size.py`](measure/size.py) | both synthesised: LUT4s, carry cells, flip-flops, block RAMs, levels ([`size.out`](measure/size.out)) |
| [`tests/same.py`](tests/same.py) | `micro.v` and `micro.c` give the same output, status and cycles |

## Running it

    make                                            # micro, sim, grow/sim, build/interp.hex
    python3 vrun.py build/interp.hex build/samples-fib.vm   # a macro program on the circuit
    python3 measure/speed.py
    python3 measure/size.py                         # needs Yosys, and takes minutes

## Tests

    make test

checks:

- the circuit against the conformance suite: the same 49 cases of
  versions 1 and 2 pass as with `micro.c` and `cpu.v`;
- that `micro.v` and `micro.c` are the same machine: for all 62
  programs of the suite and the 11 samples, the same output, standard
  error, status and number of cycles ([`tests/same.py`](tests/same.py)).
