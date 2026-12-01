"""Every circuit of gen.py against its truth table, its settling time
against the depth counted by hand, the glitch trace, the VCD, and the
netlists and stimuli that must be refused. Run from the chapter folder,
after `make`: python3 tests/check.py"""

import os
import random
import re
import subprocess
import sys

GATES = "./gates"
fails = 0


def fail(msg):
    global fails
    print("FAIL " + msg)
    fails += 1


def run(net, stimulus, *flags, status=0):
    p = subprocess.run([GATES, *flags, net], input=stimulus, text=True,
                       capture_output=True)
    if p.returncode != status:
        fail("%s: status %d: %s" % (net, p.returncode, p.stderr.strip()))
    return p


def prints(out):
    """The print lines, as a list of dicts of name -> value."""
    rows = []
    for line in out.splitlines():
        if line.startswith("settled"):
            continue
        rows.append({k: int(v, 0) for k, v in re.findall(r"(\S+)=(\S+)", line)})
    return rows


def summary(out):
    m = re.search(r"settled at (\d+), (\d+) events; the last set, at (\d+): "
                  r"(\d+) later, (\d+) events, (\d+) outputs? glitched", out)
    return dict(zip(("at", "events", "set", "later", "since", "glitched"),
                    map(int, m.groups())))


def table(net, cases, inputs, outputs, gap=20):
    """Apply each case at k*gap, print the outputs at k*gap + gap - 1."""
    lines = []
    for k, case in enumerate(cases):
        for name, v in zip(inputs, case):
            lines.append("at %d set %s %d" % (k * gap, name, v))
        lines.append("at %d print %s" % (k * gap + gap - 1, " ".join(outputs)))
    return prints(run(net, "\n".join(lines) + "\n").stdout)


def check(name, rows, want):
    bad = [(r, w) for r, w in zip(rows, want) if r != w]
    if len(rows) != len(want) or bad:
        fail("%s: %d of %d wrong, first %s" % (name, len(bad), len(want),
                                              bad[:1]))
    return len(want)


def settle(net, before, after, gap=1000):
    """Settle `before`, change to `after`; how long, how many events."""
    lines = ["at 0 set %s %d" % kv for kv in before.items()]
    lines += ["at %d set %s %d" % (gap, k, v) for k, v in after.items()]
    return summary(run(net, "\n".join(lines) + "\n").stdout)


def main():
    counts = {}
    for name in ("half", "full", "add4", "add32", "mux1", "mux32", "dec3"):
        with open("build/%s.net" % name) as f:
            counts[name] = sum(1 for l in f if l.split() and l.split()[0] in
                               ("not", "buf", "and", "or", "nand", "nor",
                                "xor", "xnor"))

    # Truth tables.
    n = 0
    cases = [(a, b) for a in (0, 1) for b in (0, 1)]
    n += check("half", table("build/half.net", cases, "ab", ["s", "c"]),
               [{"s": a ^ b, "c": a & b} for a, b in cases])
    cases = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
    n += check("full", table("build/full.net", cases, ["a", "b", "cin"],
                             ["s", "cout"]),
               [{"s": (a + b + c) & 1, "cout": (a + b + c) >> 1}
                for a, b, c in cases])
    cases = [(a, b, c) for a in range(16) for b in range(16) for c in (0, 1)]
    n += check("add4", table("build/add4.net", cases, ["A", "B", "cin"],
                             ["S", "cout"]),
               [{"S": (a + b + c) & 15, "cout": (a + b + c) >> 4}
                for a, b, c in cases])
    M = 0xFFFFFFFF
    edges = [0, 1, 2, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFE, M, 0x55555555,
             0xAAAAAAAA, 0x0000FFFF, 0xFFFF0000]
    rng = random.Random(14)
    cases = [(a, b, c) for a in edges for b in edges for c in (0, 1)]
    cases += [(rng.getrandbits(32), rng.getrandbits(32), rng.getrandbits(1))
              for _ in range(300)]
    n += check("add32", table("build/add32.net", cases, ["A", "B", "cin"],
                              ["S", "cout"], gap=100),
               [{"S": (a + b + c) & M, "cout": (a + b + c) >> 32}
                for a, b, c in cases])
    cases = [(a, b, s) for a in (0, 1) for b in (0, 1) for s in (0, 1)]
    n += check("mux1", table("build/mux1.net", cases, ["a", "b", "sel"], ["y"]),
               [{"y": b if s else a} for a, b, s in cases])
    cases = [(a, b, s) for a in edges[:7] for b in edges[:7] for s in (0, 1)]
    cases += [(rng.getrandbits(32), rng.getrandbits(32), rng.getrandbits(1))
              for _ in range(200)]
    n += check("mux32", table("build/mux32.net", cases, ["A", "B", "sel"], ["Y"]),
               [{"Y": b if s else a} for a, b, s in cases])
    cases = [(x,) for x in range(8)]
    n += check("dec3", table("build/dec3.net", cases, ["X"], ["D"]),
               [{"D": 1 << x} for x, in cases])
    print("truth tables: %d cases, all right" % n if not fails else
          "truth tables: %d cases" % n)

    # Settling, from a settled state, in gate delays.
    print("%-6s %5s  %s" % ("net", "gates", "settling after one change, in gate delays"))
    rows = []
    for bits in (4, 32):
        net = "build/add%d.net" % bits
        top = (1 << bits) - 1
        # the carry generated in bit 0, through and and or in every bit
        a = settle(net, {"A": top, "B": 0, "cin": 0}, {"B": 1})
        # the carry killed in bit 0: xor, and, or, then and and or
        b = settle(net, {"A": top, "B": 0, "cin": 1}, {"A": top - 1})
        if a["later"] != 2 * bits:
            fail("add%d: 0x%x + 1 settled in %d, not 2n = %d"
                 % (bits, top, a["later"], 2 * bits))
        if b["later"] != 2 * bits + 1:
            fail("add%d: 0x%x + 0 + 1 settled in %d, not 2n + 1 = %d"
                 % (bits, top - 1, b["later"], 2 * bits + 1))
        rows.append(("add%d" % bits, counts["add%d" % bits],
                     "0x%x + 1: %d (2n), %d events; with cin, A to 0x%x: %d (2n + 1)"
                     % (top, a["later"], a["since"], top - 1, b["later"])))
    sel = settle("build/mux32.net", {"A": M, "B": 0, "sel": 0}, {"sel": 1})
    dat = settle("build/mux32.net", {"A": 0, "B": 0, "sel": 0}, {"A": M})
    if (sel["later"], dat["later"]) != (3, 2):
        fail("mux32: sel %d, data %d, not 3 and 2" % (sel["later"], dat["later"]))
    rows.append(("mux32", counts["mux32"], "sel: %d, %d events; data: %d"
                 % (sel["later"], sel["since"], dat["later"])))
    small = [("half", ["a", "b"], 1), ("full", ["a", "b", "cin"], 3),
             ("mux1", ["a", "b", "sel"], 3), ("dec3", ["X"], 3)]
    for name, ins, want in small:
        values = range(8) if name == "dec3" else range(1 << len(ins))
        unpack = ((lambda v: {"X": v}) if name == "dec3" else
                  (lambda v: {k: v >> i & 1 for i, k in enumerate(ins)}))
        changes = [(x, y) for x in values for y in values if x != y]
        worst = max(settle("build/%s.net" % name, unpack(x), unpack(y))["later"]
                    for x, y in changes)
        if worst != want:
            fail("%s: worst %d, not %d" % (name, worst, want))
        rows.append((name, counts[name], "worst over all %d changes: %d"
                     % (len(changes), worst)))
    for r in rows:
        print("%-6s %5d  %s" % r)

    # The worst case of the 4-bit adder over every change of its inputs:
    # all 512 x 511 of them, in one run, 32 apart, read from the trace.
    lines, starts = [], []
    t = 0
    for x in range(512):
        for y in range(512):
            if x == y:
                continue
            for v, at in ((x, t), (y, t + 16)):
                lines.append("at %d set A %d" % (at, v & 15))
                lines.append("at %d set B %d" % (at, v >> 4 & 15))
                lines.append("at %d set cin %d" % (at, v >> 8))
            starts.append(t + 16)
            t += 32
    out = run("build/add4.net", "\n".join(lines) + "\n", "-t",
              "-l", str(t + 1000)).stdout
    last, seen, glitchy = {}, {}, set()
    for line in out.splitlines():
        if line.startswith("settled"):
            continue
        tt, name, _ = line.split()
        tt = int(tt)
        if tt % 32 >= 16:
            last[tt // 32] = tt
            if name.startswith("S[") or name == "cout":
                key = (tt // 32, name)
                seen[key] = seen.get(key, 0) + 1
                if seen[key] == 2:
                    glitchy.add(tt // 32)
    worst = max(last.get(i, s) - s for i, s in enumerate(starts))
    if worst != 9:
        fail("add4: worst over every change %d, not 2n + 1 = 9" % worst)
    if len(glitchy) != 194192:
        fail("add4: %d changes glitch, not 194192" % len(glitchy))
    print("add4: the worst of all %d changes: %d gate delays (2n + 1); "
          "%d of them glitch" % (len(starts), worst, len(glitchy)))

    # The glitches: 0 + 0 becomes 15 + 1 at once.
    p = run("build/add4.net", "at 100 set A 15\nat 100 set B 1\n"
            "at 120 print A B S cout\n", "-t")
    trace = "\n".join(l for l in p.stdout.splitlines()
                      if l.startswith("settled") or int(l.split()[0]) >= 100)
    with open("tests/glitch.trace") as f:
        if trace + "\n" != f.read():
            fail("add4: the glitch trace differs from tests/glitch.trace")
    s = summary(p.stdout)
    if s["glitched"] != 3:
        fail("add4: %d outputs glitched, not 3" % s["glitched"])
    print("add4: 0 + 0 -> 15 + 1: %d events, %d outputs glitched"
          % (s["since"], s["glitched"]))

    # The VCD: every wire declared once, every change to a declared wire,
    # times going up.
    os.makedirs("build", exist_ok=True)
    run("build/add4.net", "at 10 set A 15\nat 10 set B 1\n", "-v", "build/add4.vcd")
    with open("build/add4.vcd") as f:
        vcd = f.read()
    head, _, body = vcd.partition("$enddefinitions $end")
    ids = re.findall(r"\$var wire 1 (\S+) ", head)
    with open("build/add4.net") as f:
        names = {w for l in f for w in l.split("#")[0].split()[1:]}
    times, ok = [], len(ids) == len(set(ids)) == len(names)
    for line in body.split():
        if line.startswith("#"):
            times.append(int(line[1:]))
        elif line[0] in "01" and line[1:] not in ids:
            ok = False
    if not ok or times != sorted(set(times)):
        fail("add4.vcd is not as it should be")

    # Bad netlists and stimuli.
    bad = [
        ("frob y a b\n", "", 1, "'frob' is not a gate"),
        ("input a\nnot y a b\n", "", 1, "not takes an output and 1 input"),
        ("input a\nnot y a\nnot y a\n", "", 1, "y has two drivers"),
        ("input a\nand y a b\n", "", 1, "b is neither an input nor driven"),
        ("input a\nnot a a\n", "", 1, "a is an input and driven"),
        ("delay 0\n", "", 1, "delay takes a number"),
        ("input a\nnot y a\n", "at 1 set y 1\n", 1, "y is not an input"),
        ("input a\nnot y a\n", "at 1 set a 2\n", 1, "2 does not fit in a"),
        ("input a\nnot y a\n", "at 5 set a 1\nat 4 set a 0\n", 1,
         "times must not go back"),
        ("input a\nnot y a\n", "at 1 print z\n", 1, "no wire or bus named z"),
        ("not a c\nnot b a\nnot c b\n", "", 2, "still changing at 1000"),
    ]
    for i, (net, stim, status, msg) in enumerate(bad):
        path = "build/bad%d.net" % i
        with open(path, "w") as f:
            f.write(net)
        flags = ("-l", "1000") if status == 2 else ()
        p = run(path, stim, *flags, status=status)
        if msg not in p.stderr:
            fail("%r: %r, not %r" % (net, p.stderr.strip(), msg))
    print("refused: %d bad netlists and stimuli" % len(bad))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
