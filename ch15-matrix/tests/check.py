"""The matrices of every sample against micro's own listing, for every
address and both values of take; the read time against the depth counted
by hand; the diodes against the 1-bits; a trace of one read. Run from the
chapter folder, after `make`: python3 tests/check.py"""

import re
import subprocess
import sys

sys.path.insert(0, ".")
import matrix  # noqa: E402

fails = 0
GAP = 40            # time units between two settings of U: far more than a read


def fail(msg):
    global fails
    print("FAIL " + msg)
    fails += 1


def gates(net, stimulus, *flags):
    p = subprocess.run(["./gates", *flags, net], input=stimulus, text=True,
                       capture_output=True)
    if p.returncode:
        fail("%s: status %d: %s" % (net, p.returncode, p.stderr.strip()))
    return p.stdout


def listing(prog):
    """micro -d: address -> (word, {take: next address or None for halt})."""
    out = subprocess.run(["./micro", "-d", "build/%s.hex" % prog], text=True,
                         capture_output=True, check=True).stdout
    words = {}
    for line in out.splitlines():
        a, w, text = line.split(None, 2)
        a, w = int(a, 16), int(w, 16)
        if m := re.search(r"if \w+ goto (\w+) else (\w+)$", text):
            succ = {1: int(m[1], 16), 0: int(m[2], 16)}
        elif m := re.search(r"goto (\w+)$", text):
            succ = {0: int(m[1], 16), 1: int(m[1], 16)}
        elif text.endswith("halt"):
            succ = {0: None, 1: None}
        else:
            sys.exit("cannot read listing line: " + line)
        words[a] = (w, succ)
    return words


def outputs(net):
    a = [int(m) for m in re.findall(r"^output A\[(\d+)\]", open(net).read(), re.M)]
    k = len(re.findall(r"^input U\[", open(net).read(), re.M))
    return a, k


def depth(m):
    """The levels of a balanced tree of two-input ors over m diodes, or a buf."""
    return max(1, (m - 1).bit_length())


def hand(words, k):
    """The read time counted by hand: the decoder, then the deepest column
    of matrix A, or of matrix B after the branch and."""
    dec = 1 + (k - 1).bit_length()
    ta = max(depth(sum(w >> b & 1 for w in words)) for b in range(15, 32)
             if any(w >> b & 1 for w in words))
    src = []
    for w in words:
        cond = matrix.field(w, 17, 15)
        nxt, alt = matrix.field(w, 13, 7), matrix.field(w, 6, 0)
        src += [(1, alt), (1, nxt)] if 1 <= cond <= 6 else [(0, nxt)]
    tb = max(depth(sum(1 for _, t in src if t >> i & 1)) +
             max(s for s, t in src if t >> i & 1) for i in range(k))
    return dec, ta, tb, dec + max(ta, tb)


def check(prog):
    net = "build/%s.net" % prog
    lst = listing(prog)
    words = matrix.read_image("build/%s.hex" % prog)
    n = len(words)
    abits, k = outputs(net)
    if [lst[a][0] for a in range(n)] != words:
        fail("%s: the listing's words are not the image's" % prog)
    names = ["A[%d]" % b for b in abits] + ["N"]

    # Every ordered pair of addresses, for take 0 and 1: U = u, then U = v,
    # and the outputs printed just before the next pair.
    stim, cases, t = [], [], GAP
    for take in (0, 1):
        stim.append("at %d set take %d" % (t, take))
        for u in range(n):
            for v in range(n):
                if u == v:
                    continue
                stim.append("at %d set U %d" % (t, u))
                stim.append("at %d set U %d" % (t + GAP, v))
                stim.append("at %d print %s" % (t + 2 * GAP - 1, " ".join(names)))
                cases.append((t + GAP, u, v, take))
                t += 2 * GAP
    out = gates(net, "\n".join(stim) + "\n", "-t")
    changes = []           # (time, wire) of every output change
    rises = []             # (time, word) of every row line that goes to 1
    outs = set(names[:-1]) | {"N[%d]" % i for i in range(k)}
    for line in out.splitlines():
        m = re.match(r"\s*(\d+)  (\S+) [01]$", line)
        if m and m[2] in outs:
            changes.append((int(m[1]), m[2]))
        m = re.match(r"\s*(\d+)  row(\d+) 1$", line)
        if m:
            rises.append((int(m[1]), int(m[2])))
    prints = [dict(re.findall(r"(\S+)=(\S+)", line)) for line in out.splitlines()
              if "=" in line and not line.startswith("settled")]
    if len(prints) != len(cases):
        fail("%s: %d prints for %d cases" % (prog, len(prints), len(cases)))

    wrong, worst, worst_case, stray = 0, 0, None, 0
    for (t0, u, v, take), row in zip(cases, prints):
        w, succ = lst[v]
        got_a = sum(int(row["A[%d]" % b]) << b for b in abits)
        want_n = succ[take]
        if want_n is None:                 # halt: matrix B carries next
            want_n = matrix.field(w, 13, 7)
        if got_a != w & ~((1 << 15) - 1) or int(row["N"], 0) != want_n:
            wrong += 1
        late = max([tt - t0 for tt, _ in changes if t0 <= tt < t0 + GAP] or [0])
        if any(t0 <= tt < t0 + GAP and r not in (u, v) for tt, r in rises):
            stray += 1
        if late > worst:
            worst, worst_case = late, (u, v, take)
    if wrong:
        fail("%s: %d of %d reads wrong" % (prog, wrong, len(cases)))

    # take alone: on each word with a condition, take goes 0 -> 1 -> 0.
    stim, t, worst_take = [], GAP, 0
    tcases = []
    for a, w in enumerate(words):
        if 1 <= matrix.field(w, 17, 15) <= 6:
            stim += ["at %d set take 0" % t, "at %d set U %d" % (t, a),
                     "at %d set take 1" % (t + GAP), "at %d set take 0" % (t + 2 * GAP)]
            tcases += [t + GAP, t + 2 * GAP]
            t += 3 * GAP
    out = gates(net, "\n".join(stim) + "\n", "-t")
    tch = [int(m[1]) for m in re.finditer(r"^\s*(\d+)  (N\[\d+\]) [01]$", out, re.M)]
    for t0 in tcases:
        worst_take = max([worst_take] + [tt - t0 for tt in tch if t0 <= tt < t0 + GAP])

    dec, ta, tb, formula = hand(words, k)
    if worst != formula:
        fail("%s: worst read %d, by hand %d" % (prog, worst, formula))
    c = matrix.build(words)[1]
    if c["diodes"] + c["unused"] != c["ones"]:
        fail("%s: %d diodes and %d unused 1-bits, but %d 1-bits"
             % (prog, c["diodes"], c["unused"], c["ones"]))
    print("%-6s %3d words  k=%d  %3d gates  %3d diodes = %3d 1-bits  "
          "read %2d = %d + max(%d, %d), worst %s  take->N %d  %d reads right, "
          "%d with a stray row"
          % (prog, n, k, c["gates"], c["diodes"], c["ones"], worst, dec, ta, tb,
             "%02x->%02x take %d" % worst_case, worst_take, len(cases) - wrong, stray))
    if worst_take != 1 + tb:
        fail("%s: take -> N %d, by hand 1 + %d" % (prog, worst_take, tb))


def trace():
    """mul, U from 01 to 02 with take 1: the read of word 02."""
    out = gates("build/mul.net",
                "at 0 set U 1\nat 0 set take 1\nat 100 set U 2\n"
                "at 120 print U N\n", "-t")
    lines = [l for l in out.splitlines() if l[:6].strip().isdigit() and int(l.split()[0]) >= 100]
    want = open("tests/read.trace").read().splitlines()
    if lines != want:
        fail("the read trace differs from tests/read.trace:\n" + "\n".join(lines))


for prog in ("mul", "every", "div"):
    check(prog)
trace()
if fails:
    sys.exit("%d failures" % fails)
