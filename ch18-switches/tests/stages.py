"""Chapter 17's tests/sta.py, the longest path from a flip-flop's Q to a
flip-flop's D, with each gate weighed in stages of switches, as cmos.py
builds it, instead of one delay: a not, nand or nor 1, the rest 2.

    python3 tests/stages.py ../ch17-machine/build/prog.net

The flip-flops are all nands and nots, so clock-to-Q is 3 here too."""

import sys

sys.path.insert(0, "../ch17-machine/tests")
sys.path.insert(0, ".")
import cmos  # noqa: E402
import sta  # noqa: E402


def longest(path):
    """sta.longest, with its gates weighed: a gate of two stages is
    written, for the walk, as itself and a buf after it, into
    build/stages.net."""
    lines = []
    for l in open(path):
        s = l.split()
        if not s or s[0] not in cmos.STAGES or cmos.STAGES[s[0]] == 1:
            lines.append(l.rstrip("\n"))
            continue
        kind, out, ins = s[0], s[1], s[2:]
        # the first stage takes the inputs; the last gives the output
        lines.append("%s %s.w %s" % (kind, out, " ".join(ins)))
        lines.append("buf %s %s.w" % (out, out))
    with open("build/stages.net", "w") as f:
        f.write("\n".join(lines) + "\n")
    t, chain = sta.longest("build/stages.net")
    return t, [(w, at) for w, at in chain if not w.endswith(".w")]


if __name__ == "__main__":
    t, chain = longest(sys.argv[1])
    print("longest path: %d stages" % t)
