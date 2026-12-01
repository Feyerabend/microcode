#!/usr/bin/env python3
"""
The table in the book (chapter 3): each sample in each encoding, by the size of
its control store and the time it takes.

  horizontal  chapter 1's word: 32 bits, fields encoded, two successors
  vertical    16 bits, either compute or branch, the next word implied
  unencoded   one bit per control line, as in Chu's 9-bit word of 1968:
              not built, only counted, with the horizontal word count

    python3 measure/encodings.py      (from the chapter folder, after make)
"""
import re
import subprocess

# Control lines of the data path, one bit each: 13 ALU operations, 8
# registers on A, 8 on B, 8 to write (none: no write), 6 conditions and
# halt, and two successors of 7 bits each (addresses stay encoded).
UNENCODED = 13 + 8 + 8 + 8 + 7 + 2 * 7

def words(hexfile):
    return sum(1 for line in open(hexfile) if re.match(r"^[0-9a-f]+\s", line))

def cycles(flags, hexfile, regs):
    out = subprocess.run(["./micro", *flags, hexfile, *regs],
                         capture_output=True, text=True, check=True).stdout
    return int(re.search(r"after (\d+) cycles", out).group(1))

cases = [("mul", "13 x 11", ["r0=13", "r1=11"]),
         ("mul", "1 x 65535", ["r0=1", "r1=65535"]),
         ("div", "100 / 7", ["r0=100", "r1=7"]),
         ("div", "65535 / 1", ["r0=65535", "r1=1"])]

print(f"{'program':<8} {'encoding':<11} {'words':>5} {'width':>5} {'bits':>5}"
      f"   {'case':<10} {'cycles':>6}")
for name in ["mul", "div", "every"]:
    h, v = f"build/{name}.hex", f"build/{name}.v.hex"
    nh, nv = words(h), words(v)
    rows = [("horizontal", nh, 32, [], h), ("vertical", nv, 16, ["-v"], v),
            ("unencoded", nh, UNENCODED, None, None)]
    for enc, n, width, flags, hexfile in rows:
        mine = [c for c in cases if c[0] == name] or [(name, "-", [])]
        for k, (_, label, regs) in enumerate(mine):
            if flags is None:
                t = "= horiz."
            else:
                t = str(cycles(flags, hexfile, regs))
            head = (f"{name:<8} {enc:<11} {n:>5} {width:>5} {n * width:>5}"
                    if k == 0 else " " * 38)
            print(f"{head}   {label:<10} {t:>6}")
