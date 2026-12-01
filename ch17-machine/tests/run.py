"""Run the machine in gates, and micro, and set the two side by side.

    python3 tests/run.py prog period [rN=value ...]

prints the machine's cycles in micro -t's form, marks those that differ
from micro's, and gives the first. The functions are the tests' too."""

import re
import subprocess
import sys

T0 = 20                   # the first rising edge
SLOW = 200                # a period far longer than any path
D_WIRE = re.compile(r"^(D\[\d+\]|r\d_\d+D|hD)$")    # every flip-flop's D


def micro(prog, regs):
    """micro -t: a list of (upc, flags, registers) per cycle."""
    out = subprocess.run(["./micro", "-t", "build/%s.hex" % prog, *regs], text=True,
                         capture_output=True, check=True).stdout
    cycles = []
    for line in out.splitlines():
        m = re.match(r"\s*\d+  ([0-9a-f]{2})  .{37} ([Z.][N.][C.])  (.*)$", line)
        if m:
            cycles.append((int(m[1], 16), m[2],
                           tuple(int(v, 16) for v in re.findall(r"r\d=(\w+)", m[3]))))
    return cycles


def machine(prog, period, regs, cycles):
    """The netlist, clocked: clk rises at T0 and every period after, and
    is high for period // 2; rst is 1 until just after the second rising
    edge, so cycle 1 runs from that edge. Before each edge the outputs are
    printed. Returns (status, rows, the output of gates -t), a row per
    cycle: (upc, flags, the registers after its write, halted)."""
    init = {"r%d" % i: 0 for i in range(8)}
    for a in regs:
        r, v = a.split("=")
        init[r] = int(v, 0) & 0xffff
    hi = period // 2
    cmds = [(0, "set clk 0"), (0, "set rst 1"), (0, "set gnd 0")]
    cmds += [(0, "set i%s %d" % (r[1:], v)) for r, v in init.items()]
    names = "U z n c halted " + " ".join("r%d" % i for i in range(8))
    edges = [T0 + e * period for e in range(cycles + 3)]
    for e, t in enumerate(edges):
        cmds += [(t - 1, "print " + names), (t, "set clk 1"), (t + hi, "set clk 0")]
        if e == 1:
            cmds.append((t + 1, "set rst 0"))
    cmds.sort(key=lambda c: c[0])
    stim = "".join("at %d %s\n" % c for c in cmds)
    p = subprocess.run(["./gates", "-t", "-l", str(edges[-1] + period),
                        "build/%s.net" % prog], input=stim, text=True, capture_output=True)
    if p.returncode not in (0, 2):
        sys.exit("gates: %s" % p.stderr.strip())
    prints = [dict(re.findall(r"(\S+)=(\S+)", l)) for l in p.stdout.splitlines()
              if "=" in l and not l.startswith("settled")]

    def val(s):
        return None if s == "x" else int(s, 0)

    def flag(s, c):
        return c if s == "1" else "." if s == "0" else "?"

    rows = []
    # The print before edge e+1 has cycle e's upc and flags; the one
    # before edge e+2 its registers, written at e+1.
    for e in range(2, len(prints) - 1):
        pr, nx = prints[e], prints[e + 1]
        rows.append((val(pr["U"]), flag(pr["z"], "Z") + flag(pr["n"], "N") + flag(pr["c"], "C"),
                     tuple(val(nx["r%d" % i]) for i in range(8)), nx["halted"]))
    return p.returncode, rows, p.stdout


def compare(want, got, flags=True):
    """The first cycle (from 1) where got is not want, or None. After
    micro's halt the machine must stay where it is, and halted be 1.
    Without flags, only the state: upc and the registers."""
    def key(row):
        return row[:3] if flags else (row[0], row[2])
    for i, w in enumerate(want):
        if i >= len(got) or key(got[i]) != key(w):
            return i + 1
    for i in range(len(want), len(got)):
        if key(got[i]) != key(want[-1]) or got[i][3] != "1":
            return i + 1
    return None


def trace(out):
    return [(int(m[1]), m[2], m[3]) for m in
            re.finditer(r"^\s*(\d+)  (\S+) ([01x])$", out, re.M)]


def settle(prog, regs):
    """At a slow clock: for each cycle, the last change of any flip-flop's
    D after its edge, as (time after the edge, wire, value)."""
    want = micro(prog, regs)
    _, _, out = machine(prog, SLOW, regs, len(want))
    tr = trace(out)
    last = []
    for c in range(1, len(want) + 1):
        e = T0 + c * SLOW
        ch = [(t - e, w, v) for t, w, v in tr if e < t < e + SLOW and D_WIRE.match(w)]
        last.append(max(ch, key=lambda x: x[0]) if ch else (0, None, None))
    return last


def path(prog, regs, cycle):
    """The slowest cycle's last change of D, followed back gate by gate:
    at each step the input of the gate that changed one delay before.
    [(time after the edge, wire, value)], from the edge on."""
    drive = {}
    for l in open("build/%s.net" % prog):
        s = l.split()
        if s and s[0] not in ("#", "input", "output"):
            drive[s[1]] = s[2:]
    want = micro(prog, regs)
    _, _, out = machine(prog, SLOW, regs, len(want))
    e = T0 + cycle * SLOW
    ev = [(t - e, w, v) for t, w, v in trace(out) if e <= t < e + SLOW]
    at = {}
    for t, w, v in ev:
        at.setdefault(w, {})[t] = v
    t, w, v = max((x for x in ev if D_WIRE.match(x[1])), key=lambda x: x[0])
    chain = [(t, w, v)]
    while w in drive:
        ins = [i for i in drive[w] if t - 1 in at.get(i, {})]
        if not ins:
            break
        w, t = ins[0], t - 1
        chain.append((t, w, at[w][t]))
    return chain[::-1]


def show(row):
    upc, flags, regs = row[:3]
    return "%s  %s  %s" % ("%02x" % upc if upc is not None else "??", flags,
                           " ".join("r%d=%s" % (i, "%04x" % v if v is not None else "????")
                                    for i, v in enumerate(regs)))


def main():
    prog, period, regs = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    want = micro(prog, regs)
    st, got, _ = machine(prog, period, regs, len(want) + 2)
    for i, g in enumerate(got):
        mark = "" if i < len(want) and g[:3] == want[i] else "   <- micro: " + (
            show(want[i]) if i < len(want) else "halted")
        print("%5d  %s%s" % (i + 1, show(g), mark))
    print("first wrong: %s; in the state alone: %s; gates' status %d"
          % (compare(want, got), compare(want, got, flags=False), st))


if __name__ == "__main__":
    main()
