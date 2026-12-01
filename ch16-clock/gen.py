"""Write the chapter's netlists into build/: latches, flip-flops, a clock.

    python3 gen.py [dir]

srnor.net    an SR latch of two nors: S R -> Q Qn
srnand.net   the same of two nands, its inputs active low: nS nR -> Q Qn
dlatch.net   a gated D latch: D C -> Q Qn, Q follows D while C is 1
dff.net      an edge-triggered D flip-flop, master and slave: D clk -> Q Qn
ring5.net    a ring oscillator, a nand and four nots: en -> r0 .. r4
count4.net   a 4-bit counter: a register of four flip-flops and chapter
             14's 4-bit adder, adding B (the stimulus sets it to 1) to Q;
             clk rst B[0..3] cin -> Q[0..3]

    python3 gen.py upc prog.hex out.net

writes chapter 15's matrices for the program with a register in front
of them: upc, k flip-flops, whose D is matrix B's next address N (or 0
while rst is 1) and whose Q is the matrices' address U. clk rst take ->
U, A, N.
"""

import os
import sys

import matrix


class Net:
    def __init__(self, title):
        self.lines = ["# " + title]
        self.gates = 0

    def input(self, *names):
        self.lines += ["input " + n for n in names]

    def output(self, *names):
        self.lines += ["output " + n for n in names]

    def gate(self, kind, out, *ins):
        self.lines.append(" ".join((kind, out) + ins))
        self.gates += 1
        return out

    def text(self):
        return "\n".join(self.lines) + "\n"

    def write(self, path):
        with open(path, "w") as f:
            f.write(self.text())
        return self.gates


def sr_nor(net, s, r, q, qn):
    """Q = nor(R, Qn), Qn = nor(S, Q): S sets Q, R resets it, 0 0 holds."""
    net.gate("nor", q, r, qn)
    net.gate("nor", qn, s, q)


def sr_nand(net, ns, nr, q, qn):
    """The same with nands: its inputs act when they are 0."""
    net.gate("nand", q, ns, qn)
    net.gate("nand", qn, nr, q)


def d_latch(net, d, nd, c, q, qn, p):
    """A nand SR latch whose set and reset are D and not D, let through
    only while C is 1. nd is the inverse of d, made here if None."""
    if nd is None:
        nd = net.gate("not", p + "nD", d)
    net.gate("nand", p + "s", d, c)
    net.gate("nand", p + "r", nd, c)
    sr_nand(net, p + "s", p + "r", q, qn)


def dff(net, d, clk, nclk, q, qn, p):
    """Master and slave. The master is open while clk is 0 (nclk is 1),
    the slave while clk is 1; so Q takes D as it was when clk rose. The
    slave takes the master's two outputs, so needs no not of its own."""
    d_latch(net, d, None, nclk, p + "m", p + "mn", p + "m_")
    d_latch(net, p + "m", p + "mn", clk, q, qn, p + "s_")


def full_adder(net, a, b, cin, s, cout, p):
    """Chapter 14's: two half adders and an or."""
    g, t = p + "g", p + "t"
    net.gate("xor", p + "p", a, b)
    net.gate("xor", s, p + "p", cin)
    net.gate("and", g, a, b)
    net.gate("and", t, p + "p", cin)
    net.gate("or", cout, g, t)


def register(net, ds, qs, clk, p="f"):
    """A flip-flop per bit, one not of the clock for them all."""
    nclk = net.gate("not", "nclk", clk)
    for i, (d, q) in enumerate(zip(ds, qs)):
        dff(net, d, clk, nclk, q, "%s%d_Qn" % (p, i), "%s%d_" % (p, i))


def counter(k):
    """Q <- Q + B, or 0 while rst is 1: chapter 14's ripple adder, then an
    and with not rst before each flip-flop."""
    n = Net("a %d-bit counter: a register and chapter 14's adder" % k)
    n.input("clk", "rst", "cin")
    n.input(*["B[%d]" % i for i in range(k)])
    n.output(*["Q[%d]" % i for i in range(k)])
    n.gate("not", "nrst", "rst")
    for i in range(k):
        cin = "cin" if i == 0 else "c%d" % i
        full_adder(n, "Q[%d]" % i, "B[%d]" % i, cin, "S[%d]" % i,
                   "c%d" % (i + 1), "a%d_" % i)
        n.gate("and", "D[%d]" % i, "S[%d]" % i, "nrst")
    register(n, ["D[%d]" % i for i in range(k)], ["Q[%d]" % i for i in range(k)], "clk")
    return n


def upc(words):
    """Chapter 15's netlist with its inputs U replaced by a register's Q."""
    lines, c = matrix.build(words)
    k = c["bits"]
    n = Net("upc, a register of %d flip-flops, before chapter 15's matrices" % k)
    n.input("clk", "rst")
    n.lines += [l for l in lines[1:] if not l.startswith("input U[")]
    n.gates += c["gates"]
    n.output(*["U[%d]" % i for i in range(k)])
    n.gate("not", "nrst", "rst")
    for i in range(k):
        n.gate("and", "D[%d]" % i, "N[%d]" % i, "nrst")
    register(n, ["D[%d]" % i for i in range(k)], ["U[%d]" % i for i in range(k)], "clk")
    return n


def main():
    if sys.argv[1:2] == ["upc"]:
        n = upc(matrix.read_image(sys.argv[2]))
        print("%s: %d gates" % (sys.argv[3], n.write(sys.argv[3])))
        return
    out = sys.argv[1] if len(sys.argv) > 1 else "build"
    os.makedirs(out, exist_ok=True)
    nets = []

    n = Net("an SR latch of two nors")
    n.input("S", "R"); n.output("Q", "Qn")
    sr_nor(n, "S", "R", "Q", "Qn")
    nets.append(("srnor", n))

    n = Net("an SR latch of two nands, its inputs active low")
    n.input("nS", "nR"); n.output("Q", "Qn")
    sr_nand(n, "nS", "nR", "Q", "Qn")
    nets.append(("srnand", n))

    n = Net("a gated D latch")
    n.input("D", "C"); n.output("Q", "Qn")
    d_latch(n, "D", None, "C", "Q", "Qn", "")
    nets.append(("dlatch", n))

    n = Net("an edge-triggered D flip-flop, master and slave")
    n.input("D", "clk"); n.output("Q", "Qn")
    n.gate("not", "nclk", "clk")
    dff(n, "D", "clk", "nclk", "Q", "Qn", "")
    nets.append(("dff", n))

    n = Net("a ring oscillator: a nand to start it, then four nots")
    n.input("en"); n.output("r0")
    n.gate("nand", "r0", "en", "r4")
    for i in range(1, 5):
        n.gate("not", "r%d" % i, "r%d" % (i - 1))
    nets.append(("ring5", n))

    nets.append(("count4", counter(4)))

    for name, net in nets:
        print("%-7s %4d gates" % (name, net.write(os.path.join(out, name + ".net"))))


if __name__ == "__main__":
    main()
