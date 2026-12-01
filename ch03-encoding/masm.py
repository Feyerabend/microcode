#!/usr/bin/env python3
"""
A micro-assembler for the machine of chapter 1, in two encodings.

Its language is the machine's own listing (micro -d), with three things
added for people:

  * labels: 'loop:' names the address of the word that follows it, and
    a branch can say 'goto loop' instead of 'goto 01';
  * a default successor: a word that says nothing about what follows
    goes on to the next word in the file, and 'if C goto x' without an
    'else' goes on to the next word when C does not hold;
  * checks: every register, operation, condition and target is one the
    machine has, every label is defined exactly once, and the program
    fits in the control store.

One microword per line, after any number of labels. '#' starts a comment.

    loop:   test r1; if Z goto done
            r1 <- r1 >> 1; if C goto add else shift
    add:    r2 <- r2 + r0
    shift:  r0 <- r0 << 1; goto loop
    done:   halt

A word is an action, then optionally '; ' and a control:

    action   r<d> <- expr       compute expr, write it to r<d>
             test expr          compute expr only, for its flags
             halt               stop (the same as 'test r0; halt')
    expr     r<a>  |  b r<b>  |  r<a> op r<b>   (op: + - & | ^)
             r<a> << 1  |  r<a> >> 1  |  r<a> + 1  |  r<a> - 1
             ~r<a>  |  0
    control  goto t  |  if COND goto t [else t]  |  halt
    COND     Z NZ C NC N NN

A target t is a label, or else an address in hexadecimal, as the listing
writes them; a label wins if a name is both. Like grow's asm.py it reads
the source twice: the first pass gives every label its address, the
second writes the words.

Chapter 3 adds a second encoding. With -v each source word becomes
vertical words of 16 bits (see micro.c): a compute word if it computes,
then the branches it needs. A word with no action ('goto loop',
'if Z goto done') is allowed only there, since every horizontal word
computes. A branch to the next word is left out, and 'if C goto x else y'
with x next becomes 'if NC goto y'.

    usage: masm.py [-v] [-l] program.ma program.hex

With -l, a listing (address, word, source) is printed on standard output.
"""

import re
import sys

STORE = 128

ALU = {"A": 0, "B": 1, "ADD": 2, "SUB": 3, "AND": 4, "OR": 5, "XOR": 6,
       "SHL": 7, "SHR": 8, "ZERO": 9, "INC": 10, "DEC": 11, "NOT": 12}
COND = {"Z": 1, "NZ": 2, "C": 3, "NC": 4, "N": 5, "NN": 6}
NEVER, HALT = 0, 7
VALWAYS = 0                     # a vertical branch's cond 0: always
INVERSE = {1: 2, 2: 1, 3: 4, 4: 3, 5: 6, 6: 5}   # Z<->NZ, C<->NC, N<->NN
BINARY = {"+": "ADD", "-": "SUB", "&": "AND", "|": "OR", "^": "XOR"}

LABEL = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):\s*")
R = r"r([0-7])"


class Error(Exception):
    pass


def encode(alu, a=0, b=0, dest=0, we=0, cond=NEVER, nxt=0, alt=0):
    """The fields of chapter 1's microword, packed."""
    return (alu << 28) | (a << 25) | (b << 22) | (dest << 19) | (we << 18) \
        | (cond << 15) | (nxt << 7) | alt


def parse_expr(text):
    """An ALU expression: returns (alu, a, b)."""
    t = " ".join(text.split())
    forms = [
        (rf"^{R}$",              lambda m: ("A", int(m[1]), 0)),
        (rf"^b {R}$",            lambda m: ("B", 0, int(m[1]))),
        (rf"^{R} << 1$",         lambda m: ("SHL", int(m[1]), 0)),
        (rf"^{R} >> 1$",         lambda m: ("SHR", int(m[1]), 0)),
        (rf"^{R} \+ 1$",         lambda m: ("INC", int(m[1]), 0)),
        (rf"^{R} - 1$",          lambda m: ("DEC", int(m[1]), 0)),
        (rf"^~ ?{R}$",           lambda m: ("NOT", int(m[1]), 0)),
        (r"^0$",                 lambda m: ("ZERO", 0, 0)),
        (rf"^{R} ([-+&|^]) {R}$", lambda m: (BINARY[m[2]], int(m[1]), int(m[3]))),
    ]
    for pattern, make in forms:
        m = re.match(pattern, t)
        if m:
            alu, a, b = make(m)
            return ALU[alu], a, b
    raise Error(f"'{text.strip()}' is not an expression the ALU can compute")


class Word:
    """One line of source that becomes one microword."""

    def __init__(self, number, text, action, control):
        self.number = number
        self.text = text
        self.action = action
        self.control = control
        self.address = None


def parse(lines):
    """First pass: split the lines, give each word and label an address."""
    words, labels = [], {}
    for number, line in enumerate(lines, 1):
        text = line.split("#", 1)[0].strip()
        try:
            while True:
                m = LABEL.match(text)
                if not m:
                    break
                if m[1] in labels:
                    raise Error(f"label '{m[1]}' is already defined")
                labels[m[1]] = len(words)
                text = text[m.end():]
            if not text:
                continue
            parts = [p.strip() for p in text.split(";")]
            if len(parts) > 2:
                raise Error("a word is an action and at most one control")
            w = Word(number, text, parts[0], parts[1] if len(parts) == 2 else None)
            w.address = len(words)
            words.append(w)
        except Error as e:
            raise Error(f"line {number}: {e}")
    if len(words) > STORE:
        raise Error(f"{len(words)} words do not fit in the control store ({STORE})")
    for name, address in labels.items():
        if address == len(words):
            raise Error(f"label '{name}' is at the end, after the last word")
    return words, labels


def target(name, labels, count):
    if name in labels:
        return labels[name]
    if re.fullmatch(r"[0-9a-fA-F]+", name) and int(name, 16) < count:
        return int(name, 16)
    raise Error(f"'{name}' is neither a label nor an address in the program")


def meaning(w, labels, count):
    """What a source word says, apart from how it is encoded:
    (action, control). action is None or (alu, a, b, dest, we); control is
    ('next',), ('goto', t), ('if', cond, t, else_t or None) or ('halt',),
    with targets as indices of source words."""
    act = " ".join(w.action.split()) if w.action else ""
    action = None
    if act == "halt":
        if w.control is not None:
            raise Error("'halt' takes no control")
        return None, ("halt",)
    m = re.match(rf"^{R} <- (.+)$", act)
    if m:
        alu, a, b = parse_expr(m[2])
        action = (alu, a, b, int(m[1]), 1)
    elif act.startswith("test "):
        alu, a, b = parse_expr(act[5:])
        action = (alu, a, b, 0, 0)
    elif act.startswith(("goto ", "if ")) and w.control is None:
        w.control, action = act, None          # a word that only branches
    else:
        raise Error(f"'{w.action}' is not an action: 'rN <- ...', 'test ...' or 'halt'")

    c = " ".join((w.control or "").split())
    if not c:
        if w.address + 1 >= count:
            raise Error("the last word must say where to go, or halt")
        return action, ("next",)
    if c == "halt":
        return action, ("halt",)
    if (m := re.match(r"^goto (\w+)$", c)):
        return action, ("goto", target(m[1], labels, count))
    if (m := re.match(r"^if (\w+) goto (\w+)(?: else (\w+))?$", c)):
        if m[1] not in COND:
            raise Error(f"'{m[1]}' is not a condition: " + " ".join(COND))
        els = target(m[3], labels, count) if m[3] else None
        if els is None and w.address + 1 >= count:
            raise Error("the last word needs an 'else'")
        return action, ("if", COND[m[1]], target(m[2], labels, count), els)
    raise Error(f"'{w.control}' is not a control: 'goto', 'if ... goto' or 'halt'")


def horizontal(w, action, control):
    """One source word as one horizontal word of 32 bits."""
    if action is None:
        if control != ("halt",):
            raise Error("a horizontal word must compute: give it an action")
        action = (ALU["A"], 0, 0, 0, 0)        # the plain halt word
    alu, a, b, dest, we = action
    f = dict(alu=alu, a=a, b=b, dest=dest, we=we, cond=NEVER, nxt=0, alt=0)
    after = w.address + 1
    if control[0] == "next":
        f["nxt"] = after
    elif control[0] == "goto":
        f["nxt"] = control[1]
    elif control[0] == "if":
        f.update(cond=control[1], alt=control[2],
                 nxt=after if control[3] is None else control[3])
    else:
        f["cond"] = HALT
    return [encode(**f)]


def vertical(w, action, control):
    """One source word as vertical words of 16 bits: a compute word, if it
    computes, and then the branches it needs. A branch whose target is the
    next source word is left out: falling through gets there anyway. The
    targets are source indices still; layout() turns them into addresses."""
    out = []
    after = w.address + 1
    if action is not None:
        out.append(("compute", action))
    if control[0] == "goto" and control[1] != after:
        out.append(("branch", VALWAYS, control[1]))
    elif control[0] == "if":
        _, cond, t, els = control
        if els is None:
            els = after
        if t == after and els != after:
            # 'if C goto add else shift' with add next: 'if NC goto shift'.
            cond, t, els = INVERSE[cond], els, after
        out.append(("branch", cond, t))
        if els != after:
            out.append(("branch", VALWAYS, els))
    elif control[0] == "halt":
        out.append(("branch", HALT, 0))
    return out


def vencode(item, where):
    if item[0] == "compute":
        alu, a, b, dest, we = item[1]
        return (alu << 10) | (a << 7) | (b << 4) | (dest << 1) | we
    _, cond, t = item
    return (1 << 14) | (cond << 11) | (where[t] if cond != HALT else 0)


def assemble(lines, vert=False):
    """Returns [(word, its first address, [the words it became])]."""
    words, labels = parse(lines)
    if not words:
        raise Error("no microwords")
    meanings = []
    for w in words:
        try:
            meanings.append((w, *meaning(w, labels, len(words))))
        except Error as e:
            raise Error(f"line {w.number}: {e}")
    out = []
    if not vert:
        for w, action, control in meanings:
            try:
                out.append((w, w.address, horizontal(w, action, control)))
            except Error as e:
                raise Error(f"line {w.number}: {e}")
        return out
    # Vertical: lay the words out first, since a source word can become
    # none, one, two or three words, and a branch needs its target's address.
    items, where, address = [], {}, 0
    for w, action, control in meanings:
        where[w.address] = address
        its = vertical(w, action, control)
        items.append((w, address, its))
        address += len(its)
    if address > STORE:
        raise Error(f"{address} words do not fit in the control store ({STORE})")
    return [(w, a, [vencode(i, where) for i in its]) for w, a, its in items]


def main(argv):
    listing = vert = False
    while argv[:1] in (["-l"], ["-v"]):
        if argv[0] == "-l":
            listing = True
        else:
            vert = True
        argv = argv[1:]
    if len(argv) != 2:
        print("usage: masm.py [-v] [-l] program.ma program.hex", file=sys.stderr)
        return 1
    source, dest = argv
    try:
        with open(source) as f:
            code = assemble(f.read().splitlines(), vert)
    except (OSError, Error) as e:
        print(f"{source}: {e}", file=sys.stderr)
        return 1
    digits = 4 if vert else 8
    with open(dest, "w") as f:
        f.write(f"# {dest}: assembled by masm.py{' -v' if vert else ''} from {source}\n")
        for w, address, ws in code:
            for k, word in enumerate(ws):
                note = w.text if k == 0 else "  ..."
                f.write(f"{word:0{digits}x}{' ' * (13 - digits)}# {address + k:02x}    {note}\n")
    if listing:
        for w, address, ws in code:
            for k, word in enumerate(ws):
                print(f"{address + k:02x}  {word:0{digits}x}  {w.text if k == 0 else '  ...'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
