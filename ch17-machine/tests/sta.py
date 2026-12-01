"""The longest path of a machine's netlist, from a flip-flop's Q to a
flip-flop's D, every gate one delay: what the clock must wait for if any
path at all could be the slow one. Not a simulation: the gates are walked
in order, each output at 1 + the later of its inputs.

    python3 tests/sta.py build/prog.net

The flip-flops are found by their shape, chapter 16's master and slave:
a slave's Q and Qn are the nands that take its s and r, and start at
clock-to-Q, 3; a master's D is what its not takes."""

import re
import sys

CLK_TO_Q = 3


def longest(path):
    gates = [l.split() for l in open(path)
             if l.strip() and not l.startswith(("#", "input", "output"))]
    q, d, inside = set(), set(), set()
    for kind, out, *ins in gates:
        if re.search(r"_[ms]_(nD|s|r)$|_(m|mn)$", out):
            inside.add(out)
        if kind == "nand" and any(re.search(r"_s_[sr]$", i) for i in ins):
            q.add(out)
        if kind == "not" and out.endswith("_m_nD"):
            d.add(ins[0])
    drive = {out: ins for kind, out, *ins in gates if out not in inside | q}
    at = {w: (CLK_TO_Q, None) for w in q}

    def arrive(w):
        stack = [w]
        while stack:
            v = stack[-1]
            if v in at:
                stack.pop()
                continue
            todo = [i for i in drive.get(v, []) if i not in at]
            if todo:
                stack += todo
                continue
            if v not in drive:              # an input: clk, rst, gnd, i
                at[v] = (0, None)
            else:
                t, src = max((at[i][0], i) for i in drive[v])
                at[v] = (t + 1, src)
            stack.pop()
        return at[w][0]

    end = max(d, key=lambda w: (arrive(w), w))
    chain, w = [], end
    while w is not None:
        chain.append((w, at[w][0]))
        w = at[w][1]
    return at[end][0], chain[::-1]


if __name__ == "__main__":
    t, chain = longest(sys.argv[1])
    print("%d: %s" % (t, " ".join("%s@%d" % c for c in chain)))
