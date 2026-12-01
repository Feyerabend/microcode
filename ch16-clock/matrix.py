"""Write chapter 1's control store as Wilkes's two matrices, in gates.

    python3 matrix.py prog.hex out.net

prog.hex is a microprogram for chapter 1's machine, one 32-bit word a
line, as masm.py writes it. out.net is a netlist for gates, chapter 14's
simulator, with

    inputs   U[0..k-1]   the address of the word, upc, in k bits
             take        the condition of the word holds (micro.c's take)
    outputs  A[15..31]   matrix A: bit i of the word at U
             N[0..k-1]   matrix B: the next address, take ? alt : next

and in between

    a decoder  from U to one row line per word, row0, row1, ...: a not
               for each bit, then and gates, two at a time, from the two
               halves of the bits; only the lines of words that exist;
    matrix A   one column per bit of the word, from 15 up (14 is always 0
               and 13..0 are the addresses, matrix B's). A diode is a row
               line that goes into a column: the rows whose word has that
               bit set. A column is a balanced tree of two-input ors over
               its diodes, a buf when it has one, and absent when it has
               none: that bit is 0 in every word;
    matrix B   one column per address bit. A word with a condition (cond
               1 to 6) has its row line split, as Wilkes split it, into
               rowT = row and take, which carries alt, and rowF = row and
               not take, which carries next. Any other word, a plain goto
               or a halt, carries next on its row line.

It prints the counts: words, address bits, gates, diodes, 1-bits.
"""

import sys

FIRST_A = 15          # matrix A: bits 15..31; 14 is spare, 13..0 matrix B
COND_HI, COND_LO = 17, 15
NEXT_LO, ALT_LO, ADDR_BITS = 7, 0, 7


def field(w, hi, lo):
    return (w >> lo) & ((1 << (hi - lo + 1)) - 1)


def read_image(path):
    words = []
    for line in open(path):
        line = line.split("#")[0].strip()
        if line:
            words.append(int(line, 16))
    return words


class Net:
    def __init__(self):
        self.lines = []
        self.gates = 0

    def gate(self, kind, out, *ins):
        self.lines.append(" ".join((kind, out) + ins))
        self.gates += 1
        return out


def decoder(net, bits, values, top=False):
    """The lines for the values (of the address bits `bits`, lowest first)
    that are needed, as a dict value -> wire. One bit: the wire itself and
    its not. More: the lines of the two halves, anded in pairs."""
    if len(bits) == 1:
        lines = {}
        if 1 in values:
            lines[1] = "U[%d]" % bits[0]
        if 0 in values:
            lines[0] = net.gate("not", "nU%d" % bits[0], "U[%d]" % bits[0])
        return lines
    h = len(bits) // 2
    lo, hi = bits[:h], bits[h:]
    lo_lines = decoder(net, lo, {v & ((1 << h) - 1) for v in values})
    hi_lines = decoder(net, hi, {v >> h for v in values})
    lines = {}
    for v in sorted(values):
        name = "row%d" % v if top else "d%d_%d_%d" % (bits[0], bits[-1], v)
        lines[v] = net.gate("and", name, lo_lines[v & ((1 << h) - 1)],
                            hi_lines[v >> h])
    return lines


def or_tree(net, out, ins, stem):
    """A balanced tree of two-input ors, its root named out."""
    if len(ins) == 1:
        return net.gate("buf", out, ins[0])
    level, n = list(ins), 0
    while len(level) > 2:
        nxt = []
        for i in range(0, len(level) - 1, 2):
            n += 1
            nxt.append(net.gate("or", "%s_%d" % (stem, n), level[i], level[i + 1]))
        if len(level) % 2:
            nxt.append(level[-1])
        level = nxt
    return net.gate("or", out, level[0], level[1])


def build(words):
    n = len(words)
    k = max(2, (n - 1).bit_length())
    for a, w in enumerate(words):
        for name, lo in (("next", NEXT_LO), ("alt", ALT_LO)):
            t = field(w, lo + ADDR_BITS - 1, lo)
            if t >= n and (name == "next" or 1 <= field(w, COND_HI, COND_LO) <= 6):
                sys.exit("word %02x: %s %02x is past the last word" % (a, name, t))
    net = Net()
    head = ["# Wilkes's matrices for %d words: a decoder, matrix A, matrix B" % n]
    head += ["input U[%d]" % i for i in range(k)] + ["input take"]
    head += ["output A[%d]" % b for b in range(FIRST_A, 32)
             if any(w >> b & 1 for w in words)]
    head += ["output N[%d]" % i for i in range(k)]

    net.lines.append("# the decoder: one row line per word")
    lines = decoder(net, list(range(k)), set(range(n)), top=True)
    rows = [lines[a] for a in range(n)]

    net.lines.append("# matrix A: a column per bit of the word, a diode per 1")
    diodes_a = 0
    for b in range(FIRST_A, 32):
        ins = [rows[a] for a, w in enumerate(words) if w >> b & 1]
        diodes_a += len(ins)
        if ins:
            or_tree(net, "A[%d]" % b, ins, "a%d" % b)

    net.lines.append("# matrix B: the rows of the words with a condition, split")
    branches = [a for a, w in enumerate(words) if 1 <= field(w, COND_HI, COND_LO) <= 6]
    if branches:
        net.gate("not", "ntake", "take")
    src = []                     # (line, address it carries)
    for a, w in enumerate(words):
        nxt, alt = field(w, NEXT_LO + 6, NEXT_LO), field(w, ALT_LO + 6, ALT_LO)
        if a in branches:
            src.append((net.gate("and", "row%dT" % a, rows[a], "take"), alt))
            src.append((net.gate("and", "row%dF" % a, rows[a], "ntake"), nxt))
        else:
            src.append((rows[a], nxt))
    diodes_b = 0
    for i in range(k):
        ins = [line for line, t in src if t >> i & 1]
        diodes_b += len(ins)
        if ins:
            or_tree(net, "N[%d]" % i, ins, "b%d" % i)
        else:                    # no address has this bit: hold it at 0
            sys.exit("address bit %d is never 1" % i)
    ones = sum(bin(w).count("1") for w in words)
    unused = sum(bin(field(w, ALT_LO + 6, ALT_LO)).count("1")
                 for a, w in enumerate(words) if a not in branches)
    counts = dict(words=n, bits=k, gates=net.gates, diodes=diodes_a + diodes_b,
                  diodes_a=diodes_a, diodes_b=diodes_b, ones=ones, unused=unused,
                  branches=len(branches))
    return head + net.lines, counts


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: matrix.py prog.hex out.net")
    lines, c = build(read_image(sys.argv[1]))
    with open(sys.argv[2], "w") as f:
        f.write("\n".join(lines) + "\n")
    print("%s: %d words, %d address bits, %d branches, %d gates, "
          "%d diodes (A %d, B %d), %d 1-bits, %d of them in unused alt fields"
          % (sys.argv[2], c["words"], c["bits"], c["branches"], c["gates"],
             c["diodes"], c["diodes_a"], c["diodes_b"], c["ones"], c["unused"]))


if __name__ == "__main__":
    main()
