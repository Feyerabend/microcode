"""Write the chapter's netlists into build/, from plain two-input gates.

    python3 gen.py [dir]

half.net    a half adder: a b -> s c
full.net    a full adder: a b cin -> s cout
add4.net    a 4-bit ripple-carry adder: A[0..3] B[0..3] cin -> S[0..3] cout
add32.net   the same, 32 bits
mux1.net    a 2-to-1 multiplexer: a b sel -> y (y = sel ? b : a)
mux32.net   the same, 32 bits wide, one select: A B sel -> Y
dec3.net    a 3-to-8 decoder: X[0..2] -> D[0..7], one high
"""

import os
import sys


class Net:
    def __init__(self, title):
        self.lines = ["# " + title]
        self.gates = 0
        self.n = 0

    def input(self, *names):
        self.lines += ["input " + n for n in names]

    def output(self, *names):
        self.lines += ["output " + n for n in names]

    def gate(self, kind, out, *ins):
        self.lines.append(" ".join((kind, out) + ins))
        self.gates += 1
        return out

    def tmp(self, stem):
        self.n += 1
        return "%s_%d" % (stem, self.n)

    def write(self, path):
        with open(path, "w") as f:
            f.write("\n".join(self.lines) + "\n")
        return self.gates


def half_adder(net, a, b, s, c):
    net.gate("xor", s, a, b)
    net.gate("and", c, a, b)


def full_adder(net, a, b, cin, s, cout, p):
    """Two half adders and an or. From cin to cout: and, or, 2 delays.
    From a or b to cout: xor, and, or, 3 delays."""
    g, t = p + "g", p + "t"
    net.gate("xor", p + "p", a, b)
    net.gate("xor", s, p + "p", cin)
    net.gate("and", g, a, b)
    net.gate("and", t, p + "p", cin)
    net.gate("or", cout, g, t)


def adder(n):
    net = Net("a %d-bit ripple-carry adder" % n)
    net.input(*["A[%d]" % i for i in range(n)])
    net.input(*["B[%d]" % i for i in range(n)])
    net.input("cin")
    net.output(*["S[%d]" % i for i in range(n)])
    net.output("cout")
    for i in range(n):
        cin = "cin" if i == 0 else "c%d" % i
        cout = "cout" if i == n - 1 else "c%d" % (i + 1)
        full_adder(net, "A[%d]" % i, "B[%d]" % i, cin, "S[%d]" % i, cout,
                   "f%d_" % i)
    return net


def mux(n):
    """y = (a and not sel) or (b and sel): one not for every bit."""
    net = Net("a 2-to-1 multiplexer, %d bit%s wide" % (n, "" if n == 1 else "s"))
    if n == 1:
        a, b, y = ["a"], ["b"], ["y"]
    else:
        a = ["A[%d]" % i for i in range(n)]
        b = ["B[%d]" % i for i in range(n)]
        y = ["Y[%d]" % i for i in range(n)]
    net.input(*a)
    net.input(*b)
    net.input("sel")
    net.output(*y)
    net.gate("not", "nsel", "sel")
    for i in range(n):
        net.gate("and", "pa%d" % i, a[i], "nsel")
        net.gate("and", "pb%d" % i, b[i], "sel")
        net.gate("or", y[i], "pa%d" % i, "pb%d" % i)
    return net


def decoder():
    """Three nots, the four pairs of X[1] X[0], and each pair with X[2]
    or its inverse: 3 + 4 + 8 gates, 3 deep."""
    net = Net("a 3-to-8 decoder")
    x = ["X[%d]" % i for i in range(3)]
    net.input(*x)
    net.output(*["D[%d]" % i for i in range(8)])
    for i in range(3):
        net.gate("not", "n%d" % i, x[i])
    lit = lambda i, bit: x[i] if bit else "n%d" % i
    for k in range(4):
        net.gate("and", "q%d" % k, lit(1, k >> 1), lit(0, k & 1))
    for d in range(8):
        net.gate("and", "D[%d]" % d, lit(2, d >> 2), "q%d" % (d & 3))
    return net


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "build"
    os.makedirs(out, exist_ok=True)
    half = Net("a half adder")
    half.input("a", "b")
    half.output("s", "c")
    half_adder(half, "a", "b", "s", "c")
    full = Net("a full adder")
    full.input("a", "b", "cin")
    full.output("s", "cout")
    full_adder(full, "a", "b", "cin", "s", "cout", "")
    nets = [("half", half), ("full", full), ("add4", adder(4)),
            ("add32", adder(32)), ("mux1", mux(1)), ("mux32", mux(32)),
            ("dec3", decoder())]
    for name, net in nets:
        n = net.write(os.path.join(out, name + ".net"))
        print("%-6s %4d gates" % (name, n))


if __name__ == "__main__":
    main()
