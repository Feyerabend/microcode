"""The latches, the flip-flop, the ring and the clocked circuits, against
what the chapter counts by hand. Run from the chapter folder, after
`make`: python3 tests/check.py"""

import re
import subprocess
import sys

sys.path.insert(0, ".")
import matrix  # noqa: E402

fails = 0


def fail(msg):
    global fails
    print("FAIL " + msg)
    fails += 1


def gates(net, stimulus, limit=100000):
    """(status, the trace as (time, wire, value), the printed values)."""
    p = subprocess.run(["./gates", "-t", "-l", str(limit), net], input=stimulus,
                       text=True, capture_output=True)
    if p.returncode not in (0, 2):
        fail("%s: status %d: %s" % (net, p.returncode, p.stderr.strip()))
    trace = [(int(m[1]), m[2], m[3]) for m in
             re.finditer(r"^\s*(\d+)  (\S+) ([01x])$", p.stdout, re.M)]
    prints = [dict(re.findall(r"(\S+)=(\S+)", l)) for l in p.stdout.splitlines()
              if "=" in l and not l.startswith("settled")]
    return p.returncode, trace, prints


def stim(cmds):
    """Commands (time, text), put in order of time."""
    return "".join("at %d %s\n" % c for c in sorted(cmds, key=lambda c: c[0]))


# x: the gates of chapter 14, with a value not yet known.
def check_x():
    net = "build/xtest.net"
    with open(net, "w") as f:
        f.write("input a\ninput b\n" + "".join(
            "output %s\n%s %s a b\n" % (g, g, g) if g not in ("not", "buf")
            else "output %s\n%s %s a\n" % (g, g, g)
            for g in ("not", "buf", "and", "or", "nand", "nor", "xor", "xnor")))
    want = {  # a b -> not buf and or nand nor xor xnor
        ("x", "x"): "xxxxxxxx", ("0", "x"): "100x1xxx", ("1", "x"): "01x1x0xx",
        ("x", "0"): "xx0x1xxx", ("x", "1"): "xxx1x0xx"}
    names = ("not", "buf", "and", "or", "nand", "nor", "xor", "xnor")
    for (a, b), w in want.items():
        cmds = [(10, "print " + " ".join(names))]
        if a != "x":
            cmds.append((0, "set a " + a))
        if b != "x":
            cmds.append((0, "set b " + b))
        got = "".join(gates(net, stim(cmds))[2][0][n] for n in names)
        if got != w:
            fail("x: a=%s b=%s gives %s, not %s" % (a, b, got, w))


# The SR latches.
def check_sr():
    st, tr, pr = gates("build/srnor.net", stim([
        (0, "set S 0"), (0, "set R 0"), (10, "print Q Qn"),
        (20, "set S 1"), (30, "set S 0"), (40, "print Q Qn"),
        (50, "set R 1"), (60, "set R 0"), (70, "print Q Qn")]))
    if [(p["Q"], p["Qn"]) for p in pr] != [("x", "x"), ("1", "0"), ("0", "1")]:
        fail("srnor: hold x, set, reset: %s" % pr)
    first = {w: t for t, w, v in reversed(tr) if t >= 20}
    if (first.get("Qn"), first.get("Q")) != (21, 22):
        fail("srnor: S to Qn 1, to Q 2: %s" % first)
    st, tr, pr = gates("build/srnand.net", stim([
        (0, "set nS 1"), (0, "set nR 1"), (10, "print Q Qn"),
        (20, "set nS 0"), (30, "set nS 1"), (40, "print Q Qn"),
        (50, "set nR 0"), (60, "set nR 1"), (70, "print Q Qn")]))
    if [(p["Q"], p["Qn"]) for p in pr] != [("x", "x"), ("1", "0"), ("0", "1")]:
        fail("srnand: hold x, set, reset: %s" % pr)

    # Both, then both released at once: it never settles, period 2.
    st, tr, pr = gates("build/srnor.net", stim([
        (0, "set S 1"), (0, "set R 1"), (10, "print Q Qn"),
        (20, "set S 0"), (20, "set R 0")]), limit=1000)
    if pr[0] != {"Q": "0", "Qn": "0"}:
        fail("srnor: S and R together should give Q = Qn = 0: %s" % pr[0])
    q = [(t, v) for t, w, v in tr if w == "Q" and t > 20]
    if st != 2 or q[:4] != [(21, "1"), (22, "0"), (23, "1"), (24, "0")] or len(q) != 980:
        fail("srnor: released together: status %d, %s, %d changes of Q"
             % (st, q[:4], len(q)))
    # One delay apart, it settles, on the side released last.
    for first, second, want in (("S", "R", "0"), ("R", "S", "1")):
        st, tr, pr = gates("build/srnor.net", stim([
            (0, "set S 1"), (0, "set R 1"), (20, "set %s 0" % first),
            (21, "set %s 0" % second), (30, "print Q")]))
        if st or pr[0]["Q"] != want:
            fail("srnor: %s released before %s: status %d, Q=%s" % (first, second, st, pr[0]["Q"]))


# The D latch: Q follows D while C is 1, and holds it while C is 0.
def check_dlatch():
    st, tr, pr = gates("build/dlatch.net", stim([
        (0, "set C 0"), (0, "set D 0"), (10, "print Q"), (20, "set C 1"), (30, "print Q"),
        (40, "set D 1"), (50, "print Q"), (60, "set C 0"), (70, "set D 0"), (80, "print Q"),
        (90, "set C 1"), (100, "print Q")]))
    if [p["Q"] for p in pr] != ["x", "0", "1", "1", "0"]:
        fail("dlatch: %s" % [p["Q"] for p in pr])
    q = [t for t, w, v in tr if w == "Q" and 40 <= t < 50]
    if q != [42]:
        fail("dlatch: D up to Q: %s" % q)


# The flip-flop: the data change swept across the clock edge.
EDGE = 100


def dff_case(old, new, delta):
    """Q is old; clk rises at EDGE; D goes to new at EDGE + delta."""
    st, tr, pr = gates("build/dff.net", stim([
        (0, "set clk 0"), (0, "set D %d" % old), (30, "set clk 1"), (60, "set clk 0"),
        (EDGE, "set clk 1"), (EDGE + delta, "set D %d" % new),
        (EDGE + 39, "print Q"), (EDGE + 40, "set clk 0")]), limit=EDGE + 60)
    q = [t - EDGE for t, w, v in tr if w == "Q" and t >= EDGE]
    if st == 2:
        return "never settles", q
    if pr[-1]["Q"] == str(old) and not q:
        return "old", q
    if pr[-1]["Q"] == str(new) and len(q) == 1:
        return "new", q
    return "wrong", q


def sweep():
    """For each direction: delta -> (what Q took, the times Q changed)."""
    return {(o, n): {d: dff_case(o, n, d) for d in range(-6, 5)}
            for o, n in ((0, 1), (1, 0))}


# By hand, from the netlist: clk to Q through the slave's nand and Q's own
# nand, 2, and through Qn first when Q falls, 3. D must reach the master's
# output the slave reads before the edge: m by 2 nands for a 1, mn by the
# not and 2 nands for a 0. And D must hold until the master's nands see
# nclk fall, the 1 delay of clk's not.
CLK_TO_Q = {1: 2, 0: 3}
SETUP = {1: 2, 0: 3}
HOLD = {1: 1, 0: 0}


def check_dff(sw):
    for (o, n), row in sw.items():
        for d, (what, q) in row.items():
            if d <= -SETUP[n]:
                want = ("new", [CLK_TO_Q[n]])
            elif d >= HOLD[n]:
                want = ("old", [])
            else:
                want = None
            if want and (what, q) != want:
                fail("dff %d->%d at %+d: %s %s, want %s" % (o, n, d, what, q, want))
            if not want and what == "old":
                fail("dff %d->%d at %+d: in the window, but Q kept the old value" % (o, n, d))
    # Inside the window: one step late, then never settling.
    if sw[0, 1][-1] != ("new", [3]) or sw[0, 1][0][0] != "never settles":
        fail("dff 0->1 window: %s %s" % (sw[0, 1][-1], sw[0, 1][0]))
    if sw[1, 0][-2] != ("new", [4]) or sw[1, 0][-1][0] != "never settles":
        fail("dff 1->0 window: %s %s" % (sw[1, 0][-2], sw[1, 0][-1]))


# A glitch: D, at 0, goes to 1 and back, 2 wide, ending at EDGE + end.
# The master took the 1 and must give it up again: nD, m_r, mn, m, 4.
def check_glitch():
    for end, want in ((-5, []), (-4, []), (-3, [2, 3])):
        st, tr, pr = gates("build/dff.net", stim([
            (0, "set clk 0"), (0, "set D 0"), (30, "set clk 1"), (60, "set clk 0"),
            (EDGE + end - 2, "set D 1"), (EDGE + end, "set D 0"), (EDGE, "set clk 1"),
            (EDGE + 39, "print Q"), (EDGE + 40, "set clk 0")]), limit=EDGE + 60)
        q = [t - EDGE for t, w, v in tr if w == "Q" and t >= EDGE]
        if st or pr[-1]["Q"] != "0" or q != want:
            fail("dff: a glitch ending at %+d: Q changes at %s, not %s" % (end, q, want))


# The ring: a period of 2 x 5 gate delays once enabled.
def check_ring():
    st, tr, pr = gates("build/ring5.net", "at 0 set en 0\nat 10 print r0\nat 50 set en 1\n",
                       limit=200)
    ups = [t for t, w, v in tr if w == "r0" and v == "1" and t > 50]
    periods = {b - a for a, b in zip(ups, ups[1:])}
    if st != 2 or pr[0]["r0"] != "1" or periods != {10}:
        fail("ring5: status %d, r0 %s, periods %s" % (st, pr[0]["r0"], periods))


# The clocked circuits: a register sampled once a period.
def clocked(net, period, cycles, sets):
    """clk high for period // 2 of each period, rst for the first two
    edges. What the register held just before each edge, from the third
    on, and its runts: a bit of it that changes more than once between two
    edges."""
    out = "Q" if "count" in net else "U"
    hi, t0, cmds = period // 2, 20, [(0, "set clk 0"), (0, "set rst 1")]
    cmds += [(0, "set " + s) for s in sets]
    edges = [t0 + c * period for c in range(cycles)]
    for c, e in enumerate(edges):
        cmds += [(e - 1, "print " + out), (e, "set clk 1"), (e + hi, "set clk 0")]
        if c == 1:
            cmds.append((e + 1, "set rst 0"))
    st, tr, pr = gates(net, stim(cmds))
    vals = [int(v, 16) if v != "x" else None for p in pr for v in p.values()]
    runts = 0
    for e in edges[2:]:
        n = {}
        for t, w, v in tr:
            if e < t <= e + period and w.startswith(out + "["):
                n[w] = n.get(w, 0) + 1
        runts += sum(1 for c in n.values() if c > 1)
    return st, vals[2:], runts, tr


def first_wrong(got, want):
    for i, (g, w) in enumerate(zip(got, want)):
        if g != w:
            return i
    return None


# By hand: Q[0] falls 3 after the edge; with B = 1 the carry goes and, or
# into c1, and, or for each bit after it, and an xor into S[3]: 2 + 2 + 2
# + 1 = 7; the and with not rst, 1. And then the master must have settled,
# both m and mn, before the edge: not, nand, nand, nand, 4. A change on D
# that is a glitch can leave the master holding the other value, so the
# setup of the sweep, 3 from a quiet master, is not enough.
MASTER = 4
COUNT_PERIOD = 3 + 7 + 1 + MASTER


def check_counter():
    want = [i % 16 for i in range(38)]
    res = {}
    for p in range(COUNT_PERIOD + 1, COUNT_PERIOD - 4, -1):
        st, got, runts, _ = clocked("build/count4.net", p, 40, ["B 1", "cin 0"])
        res[p] = (st, got, runts)
    for p in (COUNT_PERIOD + 1, COUNT_PERIOD):
        if res[p] != (0, want, 0):
            fail("count4 at %d: %s" % (p, res[p]))
    for p in (COUNT_PERIOD - 1, COUNT_PERIOD - 2):     # right, with runts
        if res[p][:2] != (0, want) or not res[p][2]:
            fail("count4 at %d: right with runts? %s" % (p, res[p]))
    got = res[COUNT_PERIOD - 3][1]
    i = first_wrong(got, want)
    if i != 8 or got[7:9] != [7, 0]:
        fail("count4 at %d: first wrong at %s: %s" % (COUNT_PERIOD - 3, i, got))
    return res


def succ(w, take):
    c = matrix.field(w, 17, 15)
    return matrix.field(w, 6, 0) if 1 <= c <= 6 and take else matrix.field(w, 13, 7)


# By hand: clock to Q, the read of chapter 15, the and with not rst, the
# master. The programs run faster: they make only their own changes of U.
READ = {"mul": 6, "div": 9}
UPC_BOUND = {p: 3 + READ[p] + 1 + MASTER for p in READ}
UPC_CLEAN = {"mul": 12, "div": 15}      # the fastest with no runt
UPC_RIGHT = {"mul": 11, "div": 15}      # the fastest that runs right


def check_upc():
    out = {}
    for prog in ("mul", "div"):
        words = matrix.read_image("build/%s.hex" % prog)
        net = "build/upc_%s.net" % prog
        right = clean = None
        stray_at = {}
        for period in range(UPC_BOUND[prog] + 1, 7, -1):
            ok, runts, stray = True, 0, 0
            for take in (0, 1):
                want = [0]
                while len(want) < 28:
                    want.append(succ(words[want[-1]], take))
                st, got, r, tr = clocked(net, period, 30, ["take %d" % take])
                ok = ok and st == 0 and got == want
                runts += r
                # Rows that come on but are neither the word left nor the
                # word arrived at: chapter 15's stray rows.
                rises = [(t, int(w[3:])) for t, w, v in tr
                         if re.fullmatch(r"row\d+", w) and v == "1" and t > 60]
                stray += sum(1 for t, row in rises
                             if row not in (want[min((t - 20) // period - 2, 27)],
                                            want[min((t - 20) // period - 1, 27)]))
            stray_at[period] = stray
            if ok and not runts and clean in (None, period + 1):
                clean = period
            if not ok:
                break
            right = period
        if (clean, right) != (UPC_CLEAN[prog], UPC_RIGHT[prog]):
            fail("upc %s: clean down to %s, right down to %s" % (prog, clean, right))
        out[prog] = (clean, right, stray_at[right])
    return out


check_x()
check_sr()
check_dlatch()
sw = sweep()
check_dff(sw)
check_glitch()
for (o, n), row in sw.items():
    print("dff %d->%d: " % (o, n) + "  ".join("%+d %s" % (d, {"old": "old", "new": "new%s" % row[d][1],
          "never settles": "osc", "wrong": "wrong"}[row[d][0]]) for d in sorted(row)))
check_ring()
res = check_counter()
print("count4: by hand %d; " % COUNT_PERIOD + ", ".join(
    "at %d %s" % (p, "wrong: " + " ".join("%x" % g for g in res[p][1][:12]) if res[p][1] != list(
        i % 16 for i in range(38)) else "right, %d runts" % res[p][2]) for p in sorted(res, reverse=True)))
for prog, (clean, right, stray) in check_upc().items():
    print("upc %s: by hand %d; clean down to %d, right down to %d, wrong at %d; "
          "%d stray rows at %d" % (prog, UPC_BOUND[prog], clean, right, right - 1, stray, right))
if fails:
    sys.exit("%d failures" % fails)
