#!/usr/bin/env python3
"""
The tables in the book (chapter 8): Lantern's instructions on the microcoded
machine, for the tests of lisp/programs.lisp, from micro -s.

    python3 measure/lisp.py      (from the chapter folder, after make)
"""
import re
import subprocess

NAMES = ["CONST", "PUSHNIL", "PUSHT", "FIX", "LREF", "LSET", "GREF", "GSET", "GFUNC",
         "CENV", "ENVREF", "ENVSET", "MKENV", "MKCLOSURE", "POP", "DUP",
         "JMP", "JMPNIL", "JMPT", "JMPNIL-KEEP", "JMPT-KEEP", "CALL", "TAILCALL", "RET",
         "OPTARG", "CATCH", "UWP", "HANDLER", "UNCATCH", "UNPROTECT", "END-UWP", "THROW",
         "BIND", "UNBIND", "CAR", "CDR", "CONS", "EQ", "NOT", "CONSP", "ADD", "SUB",
         "LT", "GT", "NUMEQ", "LE", "GE", "ADD1", "SUB1", "MVLIST"]

tests = [line.split()[0] for line in open("lisp/expected.txt")]
total, cycles, count = {}, 0, 0
print(f"{'test':<14} {'instructions':>12} {'cycles':>8} {'per instr.':>10}")
for t in tests:
    p = subprocess.run(["./micro", "-s", "build/lisp.hex", "lisp/image.lm", t],
                       capture_output=True, text=True)
    c = int(re.search(r"^(\d+) cycles, (\d+) instructions", p.stderr, re.M)[1])
    n = int(re.search(r"^(\d+) cycles, (\d+) instructions", p.stderr, re.M)[2])
    print(f"{t:<14} {n:>12} {c:>8} {c / n:>10.1f}")
    cycles, count = cycles + c, count + n
    for op, k, cy in re.findall(r"^op +(\d+)\+? +(\d+) +(\d+)", p.stderr, re.M):
        tk, tc = total.get(int(op), (0, 0))
        total[int(op)] = (tk + int(k), tc + int(cy))
print(f"{'all':<14} {count:>12} {cycles:>8} {cycles / count:>10.1f}")
print()
print(f"{'instruction':<12} {'count':>8} {'share':>6} {'each':>6} {'of time':>8}")
for op, (k, cy) in sorted(total.items(), key=lambda x: -x[1][1]):
    print(f"{NAMES[op]:<12} {k:>8} {100 * k / count:>5.1f}% {cy / k:>6.1f} {100 * cy / cycles:>7.1f}%")
