"""Write chapter 1's machine, for one microprogram, as a netlist of gates.

    python3 gen.py prog.hex out.net

The netlist, for gates, has

    inputs   clk, rst    the clock; rst, held over two rising edges, puts
                         upc at 0 and loads the registers from i0..i7
             i0..i7      16 bits each: the registers' first values,
                         micro's r0=... on its command line
             gnd         held at 0: the columns of matrix A that the
                         program never sets
    outputs  U           upc
             r0..r7      the registers
             res, z, n, c
                         this cycle's ALU result and flags
             take, halted

and in between

    upc        chapter 16's register, before chapter 15's matrices. A
               halt word's next is made its own address, so that the
               machine stays on it;
    registers  eight registers of 16 flip-flops. Each bit's D is the
               result where this word writes this register, the
               register's own Q where it does not, and i while rst is 1;
    read       two selectors, x = r[a] and y = r[b]: a decoder of the
               field, an and of each line with its register, a tree of
               ors over the eight;
    ALU        chapter 14's ripple adder, 16 bits, for add, sub, inc and
               dec; and, or, xor, not and the shifts beside it; the
               operation's line from a decoder of alu picks one;
    flags      z from a tree of ors over the result, n its bit 15, c the
               adder's carry or the bit a shift lets fall;
    cond       a decoder of cond: take is the or of each line with its
               flag. Line 7 is halt; the flip-flop halted, loaded with it,
               stops the writes.

It prints the gate count, part by part.
"""

import sys

import matrix

ALU = ("A", "B", "ADD", "SUB", "AND", "OR", "XOR", "SHL", "SHR", "ZERO",
       "INC", "DEC", "NOT")
HALT = 7
W = 16                    # the width of a register


class Net:
    def __init__(self, title):
        self.lines = ["# " + title]
        self.gates = 0
        self.parts = {}
        self.part = None

    def input(self, *names):
        self.lines += ["input " + n for n in names]

    def output(self, *names):
        self.lines += ["output " + n for n in names]

    def begin(self, part):
        self.part = part
        self.lines.append("# " + part)

    def gate(self, kind, out, *ins):
        self.lines.append(" ".join((kind, out) + ins))
        self.gates += 1
        self.parts[self.part] = self.parts.get(self.part, 0) + 1
        return out

    def text(self):
        return "\n".join(self.lines) + "\n"


def bus(name, n=W):
    return ["%s[%d]" % (name, i) for i in range(n)]


def d_latch(net, d, nd, c, q, qn, p):
    """Chapter 16's: a nand SR latch whose set and reset are D and not D,
    let through only while C is 1."""
    if nd is None:
        nd = net.gate("not", p + "nD", d)
    net.gate("nand", p + "s", d, c)
    net.gate("nand", p + "r", nd, c)
    net.gate("nand", q, p + "s", qn)
    net.gate("nand", qn, p + "r", q)


def dff(net, d, q, qn, p):
    """Chapter 16's master and slave: Q takes D as it was when clk rose."""
    d_latch(net, d, None, "nclk", p + "m", p + "mn", p + "m_")
    d_latch(net, p + "m", p + "mn", "clk", q, qn, p + "s_")


def full_adder(net, a, b, cin, s, cout, p):
    """Chapter 14's: two half adders and an or."""
    net.gate("xor", p + "p", a, b)
    net.gate("xor", s, p + "p", cin)
    net.gate("and", p + "g", a, b)
    net.gate("and", p + "t", p + "p", cin)
    net.gate("or", cout, p + "g", p + "t")


def or_tree(net, out, ins, stem, last="or"):
    """A balanced tree of two-input ors, its root named out (a nor when
    last is "nor")."""
    if len(ins) == 1:
        return net.gate("buf" if last == "or" else "not", out, ins[0])
    level, n = list(ins), 0
    while len(level) > 2:
        nxt = []
        for i in range(0, len(level) - 1, 2):
            n += 1
            nxt.append(net.gate("or", "%s_%d" % (stem, n), level[i], level[i + 1]))
        if len(level) % 2:
            nxt.append(level[-1])
        level = nxt
    return net.gate(last, out, level[0], level[1])


def decoder(net, bits, stem):
    """All 2^k lines of the k wires bits (lowest first), as a list: a not
    of each bit, then ands, two at a time, of the lines of the two halves,
    as chapter 15's decoder. Depth 1 + ceil(log2 k)."""
    def lines(bs, name):
        if len(bs) == 1:
            return [net.gate("not", "%s_n%s" % (stem, name), bs[0]), bs[0]]
        h = len(bs) // 2
        lo, hi = lines(bs[:h], name + "l"), lines(bs[h:], name + "h")
        out = []
        for v in range(1 << len(bs)):
            nm = "%s%d" % (stem, v) if name == "" else "%s_%s%d" % (stem, name, v)
            out.append(net.gate("and", nm, lo[v & ((1 << h) - 1)], hi[v >> h]))
        return out
    return lines(bits, "")


def field(columns, hi, lo):
    """The wires of bits lo..hi of the word, lowest first: matrix A's
    column, or gnd where the program has none."""
    return ["A[%d]" % b if b in columns else "gnd" for b in range(lo, hi + 1)]


def halt_on_itself(words):
    """A halt word's next made its own address: upc stays on it, and the
    machine with it."""
    return [w if matrix.field(w, 17, 15) != HALT else
            (w & ~(0x7f << 7)) | (a << 7) for a, w in enumerate(words)]


def machine(words):
    n = len(words)
    words = halt_on_itself(words)
    lines, c = matrix.build(words)
    k = c["bits"]
    columns = {b for b in range(15, 32) if any(w >> b & 1 for w in words)}

    net = Net("chapter 1's machine, %d words of control store, in gates" % n)
    net.input("clk", "rst", "gnd")
    for r in range(8):
        net.input(*bus("i%d" % r))
    net.output(*bus("U", k))
    for r in range(8):
        net.output(*bus("r%d" % r))
    net.output(*bus("res"))
    net.output("z", "n", "c", "take", "halted")

    net.begin("the control store: chapter 15's matrices")
    net.lines += [l for l in lines[1:] if not l.startswith(("input ", "output "))]
    net.gates += c["gates"]
    net.parts[net.part] = c["gates"]

    net.begin("upc: chapter 16's register, 0 while rst")
    net.gate("not", "nclk", "clk")
    net.gate("not", "nrst", "rst")
    for i in range(k):
        net.gate("and", "D[%d]" % i, "N[%d]" % i, "nrst")
        dff(net, "D[%d]" % i, "U[%d]" % i, "nU_%d" % i, "u%d_" % i)

    net.begin("read: x = r[a], y = r[b]")
    for name, (hi, lo) in (("x", (27, 25)), ("y", (24, 22))):
        sel = decoder(net, field(columns, hi, lo), name + "sel")
        for i in range(W):
            terms = [net.gate("and", "%s%d_%d" % (name, r, i), sel[r], "r%d[%d]" % (r, i))
                     for r in range(8)]
            or_tree(net, "%s[%d]" % (name, i), terms, "%s_%d" % (name, i))

    net.begin("the ALU")
    op = decoder(net, field(columns, 31, 28), "op")
    o = {name: op[v] for v, name in enumerate(ALU)}
    net.gate("or", "addsub", o["ADD"], o["SUB"])
    net.gate("or", "incdec", o["INC"], o["DEC"])
    net.gate("or", "arith", "addsub", "incdec")
    net.gate("or", "cin", o["SUB"], o["INC"])
    x, y = bus("x"), bus("y")
    for i in range(W):
        # the adder's second input: y, ~y, 0 or ffff
        net.gate("xor", "yi%d" % i, y[i], o["SUB"])
        net.gate("and", "ya%d" % i, "yi%d" % i, "addsub")
        net.gate("or", "Y[%d]" % i, "ya%d" % i, o["DEC"])
        full_adder(net, x[i], "Y[%d]" % i, "cin" if i == 0 else "k%d" % i,
                   "s[%d]" % i, "k%d" % (i + 1), "a%d_" % i)
    for i in range(W):
        t = [net.gate("and", "tA%d" % i, o["A"], x[i]),
             net.gate("and", "tB%d" % i, o["B"], y[i]),
             net.gate("and", "tS%d" % i, "arith", "s[%d]" % i),
             net.gate("and", "tAND%d" % i, o["AND"], net.gate("and", "and%d" % i, x[i], y[i])),
             net.gate("and", "tOR%d" % i, o["OR"], net.gate("or", "or%d" % i, x[i], y[i])),
             net.gate("and", "tXOR%d" % i, o["XOR"], net.gate("xor", "xor%d" % i, x[i], y[i])),
             net.gate("and", "tNOT%d" % i, o["NOT"], net.gate("not", "not%d" % i, x[i]))]
        if i > 0:
            t.append(net.gate("and", "tSHL%d" % i, o["SHL"], x[i - 1]))
        if i < W - 1:
            t.append(net.gate("and", "tSHR%d" % i, o["SHR"], x[i + 1]))
        or_tree(net, "res[%d]" % i, t, "res_%d" % i)

    net.begin("flags and cond")
    net.gate("and", "cA", "arith", "k16")
    net.gate("and", "cL", o["SHL"], x[W - 1])
    net.gate("and", "cR", o["SHR"], x[0])
    or_tree(net, "c", ["cA", "cL", "cR"], "c")
    or_tree(net, "z", bus("res"), "z", last="nor")
    net.gate("buf", "n", "res[15]")
    net.gate("not", "nz", "z")
    net.gate("not", "nc", "c")
    net.gate("not", "nn", "n")
    cond = decoder(net, field(columns, 17, 15), "cnd")
    flags = {1: "z", 2: "nz", 3: "c", 4: "nc", 5: "n", 6: "nn"}
    or_tree(net, "take", [net.gate("and", "tk%d" % v, cond[v], f)
                          for v, f in flags.items()], "take")
    net.gate("and", "hD", cond[HALT], "nrst")
    dff(net, "hD", "halted", "nhalted", "h_")

    net.begin("the registers: D is res, Q or i")
    net.gate("and", "we", "A[18]" if 18 in columns else "gnd", "nhalted")
    net.gate("and", "wen", "we", "nrst")
    dest = decoder(net, field(columns, 21, 19), "dst")
    for r in range(8):
        w = net.gate("and", "w%d" % r, dest[r], "wen")
        keep = net.gate("nor", "keep%d" % r, w, "rst")
        for i in range(W):
            p = "r%d_%d" % (r, i)
            net.gate("and", p + "q", "r%d[%d]" % (r, i), keep)
            net.gate("and", p + "i", "i%d[%d]" % (r, i), "rst")
            net.gate("and", p + "w", "res[%d]" % i, w)
            net.gate("or", p + "qi", p + "q", p + "i")
            net.gate("or", p + "D", p + "qi", p + "w")
            dff(net, p + "D", "r%d[%d]" % (r, i), p + "_Qn", p + "_")
    return net


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: gen.py prog.hex out.net")
    net = machine(matrix.read_image(sys.argv[1]))
    with open(sys.argv[2], "w") as f:
        f.write(net.text())
    print("%s: %d gates: %s" % (sys.argv[2], net.gates, ", ".join(
        "%s %d" % (p.split(":")[0], g) for p, g in net.parts.items())))


if __name__ == "__main__":
    main()
