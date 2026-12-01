"""Write the chapter's adders of gates into build/: chapter 14's ripple
adder, 16 bits wide as in chapter 17's ALU, and the same with its carry
made of nands.

    python3 gen.py [dir]

add16.net    chapter 14's: cout = or(and(a, b), and(p, cin))
add16n.net   cout = nand(nand(a, b), nand(p, cin))

Both are A[0..15] B[0..15] cin -> S[0..15] cout. In gates the two carries
are the same: two gates a bit. In transistors the first is an and and an
or, each a nand or a nor and a not, four stages; the second is two.
"""

import os
import sys


def adder(bits, carry):
    lines = ["# a %d-bit ripple adder, the carry of %s" % (bits, carry),
             "input cin"]
    lines += ["input A[%d]" % i for i in range(bits)]
    lines += ["input B[%d]" % i for i in range(bits)]
    lines += ["output S[%d]" % i for i in range(bits)] + ["output cout"]
    c = "cin"
    for i in range(bits):
        a, b, p = "A[%d]" % i, "B[%d]" % i, "p%d" % i
        co = "cout" if i == bits - 1 else "c%d" % (i + 1)
        lines += ["xor %s %s %s" % (p, a, b), "xor S[%d] %s %s" % (i, p, c)]
        if carry == "and and or":
            lines += ["and g%d %s %s" % (i, a, b), "and t%d %s %s" % (i, p, c),
                      "or %s g%d t%d" % (co, i, i)]
        else:
            lines += ["nand g%d %s %s" % (i, a, b), "nand t%d %s %s" % (i, p, c),
                      "nand %s g%d t%d" % (co, i, i)]
        c = co
    return lines


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "build"
    os.makedirs(out, exist_ok=True)
    for name, carry in (("add16", "and and or"), ("add16n", "nands")):
        with open(os.path.join(out, name + ".net"), "w") as f:
            f.write("\n".join(adder(16, carry)) + "\n")


if __name__ == "__main__":
    main()
