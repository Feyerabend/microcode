"""The gates as switches, against the gates: every gate's table with x,
against chapter 16's; the adders, value for value, and their carry in
stages; the flip-flop, delay for delay; the machine, cycle for cycle
against micro, and its fastest clock; the charge and the fight. Run from
the chapter folder, after `make`: python3 tests/check.py"""

import itertools
import random
import re
import subprocess
import sys

sys.path.insert(0, ".")
sys.path.insert(0, "tests")
import cmos  # noqa: E402
import run  # noqa: E402
import stages  # noqa: E402

SWITCHES = "./switches"
GATES14 = "../ch14-gates/gates"
GATES16 = "../ch16-clock/gates"
fails = 0


def fail(msg):
    global fails
    print("FAIL " + msg)
    fails += 1


def sim(binary, net, stimulus, *flags):
    p = subprocess.run([binary, *flags, net], input=stimulus, text=True,
                       capture_output=True)
    if p.returncode != 0:
        fail("%s %s: status %d: %s" % (binary, net, p.returncode, p.stderr.strip()))
    return p.stdout


def prints(out):
    return [dict(re.findall(r"(\S+)=(\S+)", l)) for l in out.splitlines()
            if "=" in l and not l.startswith("settled")]


def summary(out):
    m = re.search(r"the last set, at \d+: (\d+) later, (\d+) events.*?"
                  r"(?:; (\d+) switches, (\d+) fights?)?$", out.strip().splitlines()[-1])
    return {"later": int(m[1]), "switches": int(m[3] or 0), "fights": int(m[4] or 0)}


def write(path, lines):
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def cells():
    """Each gate alone: its transistors, its table over 0, 1 and x
    against chapter 16's gates, and its stages: the worst change of its
    inputs settles in 1 or 2 delays."""
    kinds = ["not", "buf", "and", "or", "nand", "nor", "xor", "xnor"]
    for k in kinds:
        ins = "a" if k in ("not", "buf") else "ab"
        net = ["input %s" % i for i in ins] + ["output y", "%s y %s" % (k, " ".join(ins))]
        sw, _ = cmos.convert(net)
        write("build/cell.net", net)
        write("build/cell_s.net", sw.lines)
        if sw.count != cmos.SIZE[k]:
            fail("%s: %d transistors, not %d" % (k, sw.count, cmos.SIZE[k]))
        row = []
        for case in itertools.product("01x", repeat=len(ins)):
            stim = "".join("at 0 set %s %s\n" % (n, v) for n, v in zip(ins, case) if v != "x")
            stim += "at 50 print y\n"
            g = prints(sim(GATES16, "build/cell.net", stim))[0]["y"]
            s = prints(sim(SWITCHES, "build/cell_s.net", stim))[0]["y"]
            if g != s:
                fail("%s %s: switches %s, gates %s" % (k, "".join(case), s, g))
            row.append("%s=%s" % ("".join(case), s))
        worst = 0
        for x, y in itertools.product(itertools.product("01", repeat=len(ins)), repeat=2):
            if x != y:
                stim = "".join("at 0 set %s %s\n" % kv for kv in zip(ins, x))
                stim += "".join("at 100 set %s %s\n" % kv for kv in zip(ins, y))
                worst = max(worst, summary(sim(SWITCHES, "build/cell_s.net", stim))["later"])
        if worst != cmos.STAGES[k]:
            fail("%s: settles in %d, not %d stages" % (k, worst, cmos.STAGES[k]))
        print("%-5s %2d transistors, %d stage%s  %s" % (k, sw.count, worst,
              " " if worst == 1 else "s", " ".join(row)))


def table(binary, net, cases, inputs, outputs, gap=40):
    lines = []
    for k, case in enumerate(cases):
        lines += ["at %d set %s %d" % (k * gap, n, v) for n, v in zip(inputs, case)]
        lines.append("at %d print %s" % (k * gap + gap - 1, " ".join(outputs)))
    return prints(sim(binary, net, "\n".join(lines) + "\n"))


def settle(binary, net, before, after):
    lines = ["at 0 set %s %d" % kv for kv in before.items()]
    lines += ["at 1000 set %s %d" % kv for kv in after.items()]
    return summary(sim(binary, net, "\n".join(lines) + "\n"))


def adders():
    """full and add4, every case, the same in both; the carry through n
    bits, 2n delays in gates, 4n stages in switches; add16 with its carry
    of nands, 2n in both."""
    cases = list(itertools.product((0, 1), repeat=3))
    g = table(GATES14, "../ch14-gates/build/full.net", cases, ["a", "b", "cin"], ["s", "cout"])
    s = table(SWITCHES, "build/full.net", cases, ["a", "b", "cin"], ["s", "cout"])
    if g != s:
        fail("full: switches and gates differ")
    cases = [(a, b, c) for a in range(16) for b in range(16) for c in (0, 1)]
    g = table(GATES14, "../ch14-gates/build/add4.net", cases, ["A", "B", "cin"], ["S", "cout"])
    s = table(SWITCHES, "build/add4.net", cases, ["A", "B", "cin"], ["S", "cout"])
    want = [{"S": hex((a + b + c) & 15), "cout": str((a + b + c) >> 4)} for a, b, c in cases]
    if g != s or s != want:
        fail("add4: switches and gates differ, or the sums are wrong")
    print("full, add4: all %d cases the same as gates" % (8 + len(cases)))

    rng = random.Random(18)
    cases = [(rng.getrandbits(16), rng.getrandbits(16), rng.getrandbits(1)) for _ in range(200)]
    cases += [(0xffff, 1, 0), (0xffff, 0, 1), (0x8000, 0x8000, 1)]
    want = [{"S": hex((a + b + c) & 0xffff), "cout": str((a + b + c) >> 16)} for a, b, c in cases]
    rows = []
    for name, bits, want_g, want_s, want_t in (
            ("../ch14-gates/build/add4", 4, 8, 16, 168),
            ("build/gates/add16", 16, 32, 64, 672),
            ("build/gates/add16n", 16, 32, 32, 576)):
        snet = "build/%s.net" % name.split("/")[-1]
        top = (1 << bits) - 1
        ga = settle(GATES14, name + ".net", {"A": top, "B": 0, "cin": 0}, {"B": 1})
        sa = settle(SWITCHES, snet, {"A": top, "B": 0, "cin": 0}, {"B": 1})
        if (ga["later"], sa["later"], sa["switches"]) != (want_g, want_s, want_t):
            fail("%s: carry %d in gates, %d in switches, %d transistors; not %d, %d, %d"
                 % (snet, ga["later"], sa["later"], sa["switches"], want_g, want_s, want_t))
        if bits == 16 and table(SWITCHES, snet, cases, ["A", "B", "cin"], ["S", "cout"],
                                gap=100) != want:
            fail("%s: a sum is wrong" % snet)
        rows.append("%-7s %3d transistors: 0x%x + 1 in %2d delays in gates, %2d stages in switches"
                    % (snet.split("/")[-1][:-4], sa["switches"], top, ga["later"],
                       sa["later"]))
    print("\n".join(rows))


def flipflop():
    """Chapter 16's flip-flop is nands and a not, one stage each: the
    same trace in both, delay for delay, every node the gates have."""
    lines, t = ["at 0 set clk 0", "at 0 set D 0"], 10
    rng = random.Random(16)
    for _ in range(40):
        lines.append("at %d set D %d" % (t + rng.randrange(0, 4), rng.getrandbits(1)))
        lines += ["at %d set clk 1" % (t + 6), "at %d set clk 0" % (t + 12)]
        t += 20
    stim = "\n".join(sorted(lines, key=lambda l: int(l.split()[1]))) + "\n"
    g = [l for l in sim(GATES16, "../ch16-clock/build/dff.net", stim, "-t").splitlines()
         if not l.startswith("settled")]
    s = [l for l in sim(SWITCHES, "build/dff.net", stim, "-t").splitlines()
         if not l.startswith("settled") and "." not in l.split()[1]]
    if g != s:
        fail("dff: the traces differ")
    print("dff: 36 transistors, the trace of %d changes the same as gates'" % len(g))


# As in chapter 17's check: the program, its registers, the slowest cycle
# (its number, the last change of a D after the edge, its new value), the
# fastest period that runs right, and at one less the first wrong cycle.
# The transistors, and the longest path in stages.
PROGRAMS = [
    ("mul", ["r0=13", "r1=11"], (17, 56, "1"), 57, 18, 15306, 121),
    ("div", ["r0=1000", "r1=7"], (69, 120, "1"), 121, 70, 16184, 132),
    ("every", ["r0=0x1234", "r3=0x00ff"], (12, 93, "0"), 95, 13, 16002, 132),
    ("slow", ["r2=0xffff"], (2, 116, "1"), 117, 3, 15192, 124),
]
SETUP = {"1": 1, "0": 2}  # chapter 16's, the same in switches: nands and a not
PARTS = {"read": 3036, "the ALU": 3256, "flags and cond": 312, "the registers": 8362}
SLOW = 150                # a period far longer than any path in switches


def parts(prog):
    """The transistors of each of chapter 17's parts, by its comments."""
    counts, part = {}, None
    for line in open("../ch17-machine/build/%s.net" % prog):
        if line.startswith("# "):
            title = line[2:].split(":")[0].strip()
            if title in ("the control store", "upc") or title in PARTS:
                part = title
            continue
        body = line.split()
        if body and part and body[0] in cmos.SIZE:
            counts[part] = counts.get(part, 0) + cmos.SIZE[body[0]]
    return counts


def machine(prog, regs, slowest, fastest, wrong, transistors, longest):
    want = run.micro(prog, regs)
    n = sum(1 for l in open("build/%s.net" % prog) if l.startswith(("nmos", "pmos")))
    if n != transistors:
        fail("%s: %d transistors, not %d" % (prog, n, transistors))
    p = parts(prog)
    for k, v in PARTS.items():
        if p.get(k) != v:
            fail("%s: %s has %s transistors, not %d" % (prog, k, p.get(k), v))
    if sum(p.values()) != n:
        fail("%s: the parts add to %d, not %d" % (prog, sum(p.values()), n))

    got, _ = stages.longest("../ch17-machine/build/%s.net" % prog)
    if got != longest:
        fail("%s: the longest path is %d stages, not %d" % (prog, got, longest))
    if fastest > longest + 4:
        fail("%s: the fastest clock %d is beyond the longest path" % (prog, fastest))

    last = run.settle(prog, regs)
    c = max(range(len(last)), key=lambda i: last[i][0])
    got = (c + 1, last[c][0], last[c][2])
    if got != slowest:
        fail("%s: slowest cycle %s, not %s" % (prog, got, slowest))
    if fastest != last[c][0] + SETUP[last[c][2]]:
        fail("%s: fastest %d is not the slowest settle + setup" % (prog, fastest))
    # Slow, right, flags too, and it stays halted; at the fastest, the state.
    st, got, _ = run.machine(prog, SLOW, regs, len(want) + 3)
    if st or run.compare(want, got) is not None:
        fail("%s at %d: wrong at cycle %s" % (prog, SLOW, run.compare(want, got)))
    st, got, _ = run.machine(prog, fastest, regs, len(want) + 3)
    if run.compare(want, got, flags=False) is not None:
        fail("%s at %d: the state is wrong at cycle %s"
             % (prog, fastest, run.compare(want, got, flags=False)))
    st, got, _ = run.machine(prog, fastest - 1, regs, len(want) + 3)
    first = run.compare(want, got, flags=False)
    if first != wrong:
        fail("%s at %d: first wrong cycle %s, not %s" % (prog, fastest - 1, first, wrong))
    print("%-6s %5d transistors (control %4d, upc %3d)  longest %d stages;  "
          "slowest cycle %d, D at %d;  right at %d, at %d cycle %s wrong"
          % (prog, n, p["the control store"], p["upc"], longest, slowest[0],
             slowest[1], fastest, fastest - 1, first))


def samples():
    out = sim(SWITCHES, "samples/dlatch.net", open("samples/dlatch.stim").read())
    if [r["q"] for r in prints(out)] != ["x", "0", "1", "1"]:
        fail("dlatch: q is %s" % [r["q"] for r in prints(out)])
    out = sim(SWITCHES, "samples/fight.net", open("samples/fight.stim").read())
    if [r["y"] for r in prints(out)] != ["1", "x", "0"] or summary(out)["fights"] != 1:
        fail("fight: y is %s, %d fights" % ([r["y"] for r in prints(out)],
                                            summary(out)["fights"]))
    print("dlatch: q holds by charge; fight: y is x while a and b differ, 1 fight")


cells()
adders()
flipflop()
samples()
for args in PROGRAMS:
    machine(*args)
if fails:
    sys.exit("%d failures" % fails)
