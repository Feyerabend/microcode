"""The machine in gates against micro, cycle for cycle; its longest path
against the count by hand; the slowest cycle and the fastest clock that
runs right; one period less, and the first cycle that goes wrong. Run
from the chapter folder, after `make`: python3 tests/check.py"""

import sys

sys.path.insert(0, ".")
sys.path.insert(0, "tests")
import gen  # noqa: E402
import matrix  # noqa: E402
import run  # noqa: E402
import sta  # noqa: E402

fails = 0


def fail(msg):
    global fails
    print("FAIL " + msg)
    fails += 1


# program, its registers, and what was measured: the slowest cycle (its
# number, the time of the last change of a D after the edge, that D's
# new value), the fastest period that runs right, and at one less the
# first cycle whose state is wrong.
PROGRAMS = [
    ("mul", ["r0=13", "r1=11"], (17, 31, "1"), 32, 18),
    ("div", ["r0=1000", "r1=7"], (69, 62, "1"), 63, 70),
    ("every", ["r0=0x1234", "r3=0x00ff"], (12, 48, "0"), 50, 12),
    ("slow", ["r2=0xffff"], (2, 61, "1"), 62, 4),
]
DATA_PATH = 2887          # read, the ALU, flags and cond, the registers
MASTER = 4                # chapter 16: the setup from a disturbed master
SETUP = {"1": 1, "0": 2}  # chapter 16's sweep: right but late at -1, -2


def depth(m):
    """A balanced tree of two-input ors over m wires, or a buf."""
    return max(1, (m - 1).bit_length())


def hand(words):
    """The longest path, counted by hand in three parts.

    front: clock-to-Q 3, chapter 15's decoder 1 + ceil(log2 k), the
           column of a bit of a or b; then the selector's decoder, a not
           and two ands from the field's upper bits but a not and one and
           from its lowest; the and with the register, three ors; y then
           goes through xor, and, or to become the adder's input.
    ALU:   the adder: p, 15 carries of and and or, s[15]; the and of
           arith and its or tree of 8 terms; z, a tree of 16 with a nor
           at its root; nz, a not.
    back:  the and of IFNZ and nz, take's tree of 6, chapter 15's take
           to N (not, the split row's and, B's column), and with not rst.
    """
    words = gen.halt_on_itself(words)
    k = max(2, (len(words) - 1).bit_length())
    col = {b: sum(w >> b & 1 for w in words) for b in range(15, 32)}
    dec = 1 + (k - 1).bit_length()
    front = 3 + max(dec + depth(col[b]) + (2 if b in (22, 25) else 3) + 1 + 3 +
                    (3 if b < 25 else 0) for b in range(22, 28) if col[b])
    alu = 1 + 2 * 15 + 1 + 1 + depth(8) + depth(16) + 1
    src = []
    for w in words:
        nxt, alt = matrix.field(w, 13, 7), matrix.field(w, 6, 0)
        if 1 <= matrix.field(w, 17, 15) <= 6:
            src += [(1, alt), (2, nxt)]
        else:
            src += [(0, nxt)]
    tb = max(depth(sum(1 for _, t in src if t >> i & 1)) +
             max(s for s, t in src if t >> i & 1) for i in range(k)
             if any(s and t >> i & 1 for s, t in src))
    back = 1 + depth(6) + tb + 1
    return front, alu, back


def check(prog, regs, slowest, fastest, wrong):
    net = "build/%s.net" % prog
    words = matrix.read_image("build/%s.hex" % prog)
    want = run.micro(prog, regs)

    g = gen.machine(words)
    data = sum(v for p, v in g.parts.items() if not p.startswith(("the control", "upc")))
    if data != DATA_PATH:
        fail("%s: the data path is %d gates, not %d" % (prog, data, DATA_PATH))

    longest, chain = sta.longest(net)
    front, alu, back = hand(words)
    if longest != front + alu + back:
        fail("%s: longest path %d, by hand %d + %d + %d" % (prog, longest, front, alu, back))

    # At the bound, longest + MASTER: right, flags too, and it stays halted.
    bound = longest + MASTER
    st, got, _ = run.machine(prog, bound, regs, len(want) + 3)
    if st or run.compare(want, got) is not None:
        fail("%s at %d: wrong at cycle %s" % (prog, bound, run.compare(want, got)))

    last = run.settle(prog, regs)
    c = max(range(len(last)), key=lambda i: last[i][0])
    got_slow = (c + 1, last[c][0], last[c][2])
    if got_slow != slowest:
        fail("%s: slowest cycle %s, not %s" % (prog, got_slow, slowest))
    if fastest != last[c][0] + SETUP[last[c][2]]:
        fail("%s: fastest %d is not the slowest settle %d + setup %d"
             % (prog, fastest, last[c][0], SETUP[last[c][2]]))

    for p in range(bound, fastest - 1, -1):
        st, got, _ = run.machine(prog, p, regs, len(want) + 3)
        if run.compare(want, got, flags=False) is not None:
            fail("%s at %d: the state is wrong at cycle %s"
                 % (prog, p, run.compare(want, got, flags=False)))
            break
    st, got, _ = run.machine(prog, fastest - 1, regs, len(want) + 3)
    first = run.compare(want, got, flags=False)
    if first != wrong:
        fail("%s at %d: first wrong cycle %s, not %s" % (prog, fastest - 1, first, wrong))

    print("%-6s %3d cycles  %4d gates (control %3d, upc %2d)  longest %d = %d + %d + %d, "
          "bound %d;  slowest cycle %d, D at %d;  right down to %d, at %d cycle %d wrong"
          % (prog, len(want), g.gates, g.parts[next(iter(g.parts))],
             g.parts["upc: chapter 16's register, 0 while rst"], longest, front, alu, back,
             bound, slowest[0], slowest[1], fastest, fastest - 1, first))


def check_path():
    """slow's cycle 2, the path as it happened, against tests/slow.path."""
    got = ["%3d  %s %s" % c for c in run.path("slow", ["r2=0xffff"], 2)]
    want = open("tests/slow.path").read().splitlines()
    if got != want:
        fail("the path of slow's cycle 2 differs from tests/slow.path:\n" + "\n".join(got))


for args in PROGRAMS:
    check(*args)
check_path()
if fails:
    sys.exit("%d failures" % fails)
