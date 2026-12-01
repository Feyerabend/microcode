# Chapter 18: The gates, as switches

The code for chapter 18 of the book, *The gates, as switches*. A
switch-level simulator, which knows only nmos and pmos switches and the
nodes between them, and a translator from a netlist of gates to one of
CMOS switches. With them chapter 17's machine runs again in about 15,000
transistors, cycle for cycle against `micro.c`. The book explains the
strengths and the x, shows why the ripple carry takes twice as long in
switches, and measures the fastest clock again. This page says what is
here and how to run it.

<p align="center"><img src="../assets/fig-cmos.svg" width="860" alt="not, nand and nor drawn as transistors: in the not, a pmos from vdd to y and an nmos from y to gnd, both with gate a. In the nand, two pmos in parallel from vdd to y, gates a and b, and two nmos in series from y through y.s to gnd. In the nor, two pmos in series from vdd through y.s to y, and two nmos in parallel from y to gnd"></p>

## Files

| file | what it is |
|------|------------|
| [`switches.c`](switches.c) | the simulator: two strengths (drive and charge), 0, 1 and x, fights counted, one delay a stage. Its stimulus, flags and output are those of chapter 16's `gates` |
| [`cmos.py`](cmos.py) | `cmos.py in.net out.net`: every gate as CMOS switches |
| [`gen.py`](gen.py) | writes `add16` and `add16n`, the 16-bit adder with its carry of `and`s and `or`s and of `nand`s |
| [`samples/dlatch.net`](samples/dlatch.net) | a latch of three transistors that holds a charge |
| [`samples/fight.net`](samples/fight.net) | two inverters driving one node |
| [`tests/run.py`](tests/run.py) | chapter 17's, running `switches` by default and `gates` with `-g` |
| [`tests/stages.py`](tests/stages.py) | chapter 17's `sta.py`, with each gate weighed by its stages |
| [`tests/check.py`](tests/check.py) | the gates, the adders, the flip-flop, the samples and the machine |

A switch netlist:

```
input a
output y
pmos a vdd y        # closed while a is 0: y joined to vdd
nmos a y gnd        # closed while a is 1: y joined to gnd
```

## Running it

    make                       # switches; chapters 14, 16 and 17; their netlists through cmos.py
    ./switches -t samples/dlatch.net < samples/dlatch.stim
    ./switches samples/fight.net < samples/fight.stim
    python3 tests/run.py mul 57 r0=13 r1=11

## Tests

`make test` builds chapters 14, 16 and 17 first, then runs
[`tests/check.py`](tests/check.py). It checks each gate's transistors,
stages and table over 0, 1 and x against chapter 16's `gates`; the
adders in all their cases, and their carry in delays and stages; the
flip-flop's trace against `gates`', change for change; the two samples;
and for each program its transistors, its longest path in stages, every
cycle against `micro -t`, and the fastest clock and one less.
