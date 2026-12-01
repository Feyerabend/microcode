"""Turn a netlist of gates, chapter 14's, into one of switches: each gate
as the CMOS transistors that make it.

    python3 cmos.py gates.net switches.net

Every gate keeps its output's name, so a print or a trace of the gates is
one of the switches too. The nodes inside a gate are named after its
output and a '.', which no gate's name can have: OUT.s for the node
between two switches in series, OUT.n for the output of the first of two
stages, OUT.na and OUT.nb for an xor's inverted inputs. A bus's bit
S[3] gives S_3.s.

    gate         transistors   stages   as
    not               2           1     a pmos up, an nmos down
    nand, nor         4           1     two in parallel, two in series
    and, or           6           2     nand or nor, then not
    buf               4           2     not, not
    xor, xnor        12           2     not a, not b, then one stage of 8

It prints the transistors, gate kind by gate kind.
"""

import re
import sys

SIZE = {"not": 2, "nand": 4, "nor": 4, "and": 6, "or": 6, "buf": 4, "xor": 12, "xnor": 12}
STAGES = {"not": 1, "nand": 1, "nor": 1, "and": 2, "or": 2, "buf": 2, "xor": 2, "xnor": 2}


def stem(name):
    """The stem of the names inside a gate: S[3] gives S_3."""
    return re.sub(r"\[(\d+)\]", r"_\1", name)


class Switches:
    def __init__(self):
        self.lines = []
        self.count = 0

    def t(self, kind, g, a, b):
        self.lines.append("%s %s %s %s" % (kind, g, a, b))
        self.count += 1

    # The cells. y is the output; p a stem for the nodes inside.

    def inv(self, y, a):
        self.t("pmos", a, "vdd", y)
        self.t("nmos", a, y, "gnd")

    def nand(self, y, a, b, p):
        self.t("pmos", a, "vdd", y)
        self.t("pmos", b, "vdd", y)
        self.t("nmos", a, y, p + ".s")
        self.t("nmos", b, p + ".s", "gnd")

    def nor(self, y, a, b, p):
        self.t("pmos", a, "vdd", p + ".s")
        self.t("pmos", b, p + ".s", y)
        self.t("nmos", a, y, "gnd")
        self.t("nmos", b, y, "gnd")

    def xor(self, y, a, b, p, invert=False):
        """not a, not b, then one stage: down to 0 when a = b (or, for
        xnor, when a != b), up to 1 when not."""
        na, nb = p + ".na", p + ".nb"
        self.inv(na, a)
        self.inv(nb, b)
        if invert:
            a, na = na, a           # xnor: the same with a and not a swapped
        # up, the pmos close on 0: a = 0 and b = 1, or a = 1 and b = 0
        self.t("pmos", a, "vdd", p + ".u1")
        self.t("pmos", nb, p + ".u1", y)
        self.t("pmos", na, "vdd", p + ".u2")
        self.t("pmos", b, p + ".u2", y)
        # down, the nmos close on 1: a = 1 and b = 1, or a = 0 and b = 0
        self.t("nmos", a, y, p + ".d1")
        self.t("nmos", b, p + ".d1", "gnd")
        self.t("nmos", na, y, p + ".d2")
        self.t("nmos", nb, p + ".d2", "gnd")

    def gate(self, kind, y, ins):
        p = stem(y)
        if kind == "not":
            self.inv(y, ins[0])
        elif kind == "buf":
            self.inv(p + ".n", ins[0])
            self.inv(y, p + ".n")
        elif kind in ("nand", "nor"):
            getattr(self, kind)(y, ins[0], ins[1], p)
        elif kind in ("and", "or"):
            getattr(self, "n" + kind)(p + ".n", ins[0], ins[1], p)
            self.inv(y, p + ".n")
        elif kind in ("xor", "xnor"):
            self.xor(y, ins[0], ins[1], p, kind == "xnor")
        else:
            raise ValueError("no CMOS cell for %s" % kind)


def convert(lines):
    """The gate netlist's lines, as a switch netlist's, and the count of
    each kind of gate."""
    out, kinds, names = Switches(), {}, set()
    for line in lines:
        body = line.split("#")[0].split()
        if not body:
            if line.startswith("#"):
                out.lines.append(line.rstrip("\n"))
            continue
        if body[0] == "input" and body[1] in ("vdd", "gnd"):
            continue        # chapter 17's input gnd, held at 0: the rail
        if body[0] in ("input", "output"):
            out.lines.append(" ".join(body))
            continue
        if body[0] == "delay":
            if body[1] != "1":
                raise ValueError("every switch is one delay: delay %s" % body[1])
            continue
        kind, y, ins = body[0], body[1], body[2:]
        if stem(y) in names:
            raise ValueError("two gates make the same node names: %s" % y)
        names.add(stem(y))
        out.gate(kind, y, ins)
        kinds[kind] = kinds.get(kind, 0) + 1
    return out, kinds


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: cmos.py gates.net switches.net")
    with open(sys.argv[1]) as f:
        net, kinds = convert(f)
    with open(sys.argv[2], "w") as f:
        f.write("\n".join(net.lines) + "\n")
    print("%s: %d gates, %d transistors: %s" % (
        sys.argv[2], sum(kinds.values()), net.count,
        ", ".join("%s %d" % (k, kinds[k]) for k in SIZE if k in kinds)))


if __name__ == "__main__":
    main()
