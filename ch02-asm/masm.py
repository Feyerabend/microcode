#!/usr/bin/env python3
"""
A micro-assembler for the machine of chapter 1.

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

    usage: masm.py [-l] program.ma program.hex

With -l, a listing (address, word, source) is printed on standard output.
"""

import re
import sys

STORE = 128

ALU = {"A": 0, "B": 1, "ADD": 2, "SUB": 3, "AND": 4, "OR": 5, "XOR": 6,
       "SHL": 7, "SHR": 8, "ZERO": 9, "INC": 10, "DEC": 11, "NOT": 12}
COND = {"Z": 1, "NZ": 2, "C": 3, "NC": 4, "N": 5, "NN": 6}
NEVER, HALT = 0, 7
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


def assemble_word(w, labels, count):
    """Second pass: one word's fields."""
    f = {"we": 0, "dest": 0}
    act = " ".join(w.action.split())
    m = re.match(rf"^{R} <- (.+)$", act)
    if act == "halt":
        f.update(alu=ALU["A"], a=0, b=0)
        if w.control is not None:
            raise Error("'halt' takes no control")
        f.update(cond=HALT, nxt=0, alt=0)
        return encode(**f)
    elif m:
        f["dest"], f["we"] = int(m[1]), 1
        f["alu"], f["a"], f["b"] = parse_expr(m[2])
    elif act.startswith("test "):
        f["alu"], f["a"], f["b"] = parse_expr(act[5:])
    else:
        raise Error(f"'{w.action}' is not an action: 'rN <- ...', 'test ...' or 'halt'")

    after = w.address + 1                      # the default successor
    c = " ".join((w.control or "").split())
    if not c:
        if after >= count:
            raise Error("the last word must say where to go, or halt")
        f.update(cond=NEVER, nxt=after, alt=0)
    elif c == "halt":
        f.update(cond=HALT, nxt=0, alt=0)
    elif (m := re.match(r"^goto (\w+)$", c)):
        f.update(cond=NEVER, nxt=target(m[1], labels, count), alt=0)
    elif (m := re.match(r"^if (\w+) goto (\w+)(?: else (\w+))?$", c)):
        if m[1] not in COND:
            raise Error(f"'{m[1]}' is not a condition: " + " ".join(COND))
        alt = target(m[2], labels, count)
        if m[3]:
            nxt = target(m[3], labels, count)
        elif after < count:
            nxt = after
        else:
            raise Error("the last word needs an 'else'")
        f.update(cond=COND[m[1]], nxt=nxt, alt=alt)
    else:
        raise Error(f"'{w.control}' is not a control: 'goto', 'if ... goto' or 'halt'")
    return encode(**f)


def assemble(lines):
    words, labels = parse(lines)
    if not words:
        raise Error("no microwords")
    out = []
    for w in words:
        try:
            out.append((w, assemble_word(w, labels, len(words))))
        except Error as e:
            raise Error(f"line {w.number}: {e}")
    return out


def main(argv):
    listing = False
    if argv[:1] == ["-l"]:
        listing, argv = True, argv[1:]
    if len(argv) != 2:
        print("usage: masm.py [-l] program.ma program.hex", file=sys.stderr)
        return 1
    source, dest = argv
    try:
        with open(source) as f:
            code = assemble(f.read().splitlines())
    except (OSError, Error) as e:
        print(f"{source}: {e}", file=sys.stderr)
        return 1
    with open(dest, "w") as f:
        f.write(f"# {dest}: assembled by masm.py from {source}\n")
        for w, word in code:
            f.write(f"{word:08x}     # {w.address:02x}    {w.text}\n")
    if listing:
        for w, word in code:
            print(f"{w.address:02x}  {word:08x}  {w.text}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
