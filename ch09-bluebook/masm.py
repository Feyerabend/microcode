#!/usr/bin/env python3
"""
The micro-assembler of chapter 7, with what chapter 8 adds: dispatch
tables in a dispatch memory of 1024 entries, after the CADR's.

    .table NAME LEN SHIFT [wide] [count]
        a table for a field of LEN bits (1 to 7) from bit SHIFT of a
        result; 'wide': a value too wide for the field goes to the
        table's default entry; 'count': each dispatch through it is a
        macro instruction, for micro -s
    .entry NAME KEY [call|fall] LABEL
        KEY is a number, 'default' (wide tables) or 'else' (every key
        not given); 'call' calls LABEL, returning to the word after the
        dispatch; 'fall' goes on to that word instead, as if there had
        been no dispatch
    ...; dispatch NAME
        dispatch through table NAME on this word's result
    .dmem INDEX TYPE ADDRESS
        one raw entry, as micro -d lists them (and '; dispatch
        @BASE:LEN:SHIFT:FLAGS' a raw dispatch word)

Chapter 4's '.dispatch N label' and '; dispatch' still work: they use a
table 'opcodes' of 5 bits, wide and counted, made when first used. A
dispatch word's constant field holds the dispatch, so its action cannot
have a constant. 'io 6 B' writes a dispatch entry while the machine runs;
'io 6 &label' writes entry 0 to jump to label.

What chapter 7 added:

  * '; task' at the end of a word gives up the processor after it (the
    word's bit 19, which the constant field gave up: constants are now
    -262144 to 262143);
  * 'io N B' writes B to device port N (2 to 5), a task-specific
    function of the display;
  * '.task N label' says where task N (1 to 3) starts.

What chapter 5 added:

  * micro-subroutines: '; call pop2' goes to pop2 and, when it says
    '; ret', comes back to the word after the call;
  * a word may be only a control ('call pop2', 'goto fetch'); it then
    computes nothing that matters ('test r0');
  * 'err B' writes a byte to standard error, as 'out B' does to standard
    output;
  * constant data in M: '.strings 70416' says where strings go, and
    '.string NAME "text"' puts one there, a character per word with a 0
    after it, and lets NAME stand for its address. '.data A V' puts the
    number V at address A (the listing gives the data this way).

What chapter 4 added:

What is new since chapter 2:

  * names: '.reg pc r1' lets 'pc' stand for r1, and '.const D0 65536'
    lets D0 stand for a number, anywhere after the line that defines it;
  * constants: the B input can be a number, as in 'r3 <- r2 + 65536' or
    'r4 <- 32' (any number from -524288 to 524287);
  * memory and output: 'rD <- M[rA]' reads, 'M[rA] <- rB' or
    'M[rA] <- 7' writes, 'out rB' or 'out 10' writes a byte;
  * dispatch: a word that ends '; dispatch' sends control to the
    microcode for the opcode it has just computed. '.dispatch 2 add'
    says where opcode 2 goes, and '.dispatch default bad' where every
    opcode goes that has no line of its own (and every value outside 0 to
    31);
  * 'halt 1' halts with exit status 1; 'halt' with 0;
  * two more conditions, LT and GE, for signed comparison after a
    subtraction (N differs from V, or not).

As before, a word is an action, then optionally '; ' and a control:

    action   rD <- expr  |  test expr  |  rD <- M[rA]  |  M[rA] <- B
             |  out B  |  halt [n]
    expr     rA  |  b rB  |  K  |  rA op B  (op: + - & | ^)
             |  rA << 1  |  rA >> 1  |  rA + 1  |  rA - 1  |  ~rA  |  0
    B        a register, or a number K
    control  goto t  |  if COND goto t [else u]  |  dispatch  |  halt [n]
    COND     Z NZ C NC N NN LT GE

'rA + 1' and 'rA - 1' are the ALU's own INC and DEC; any other number
goes in the constant field.

    usage: masm.py [-l] program.ma program.hex
"""

import re
import sys

STORE = 1024
DMEM = 1024                     # entries of dispatch memory
TYPES = {"jump": 0, "call": 1, "fall": 2}
KMIN, KMAX = -(1 << 18), (1 << 18) - 1
NTASK = 4

ALU = {"A": 0, "B": 1, "ADD": 2, "SUB": 3, "AND": 4, "OR": 5, "XOR": 6,
       "SHL": 7, "SHR": 8, "ZERO": 9, "INC": 10, "DEC": 11, "NOT": 12}
COND = {"Z": 1, "NZ": 2, "C": 3, "NC": 4, "N": 5, "NN": 6, "LT": 7, "GE": 8,
        "V": 12, "NV": 13}
NEVER, DISPATCH, CALL, RET, HALT = 0, 9, 10, 11, 15
MEMSIZE = 1 << 17
NOMEM, READ, WRITE, OUT = 0, 1, 2, 3
BINARY = {"+": "ADD", "-": "SUB", "&": "AND", "|": "OR", "^": "XOR"}

LABEL = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):\s*")
NAME = r"[A-Za-z_][A-Za-z0-9_]*"


class Error(Exception):
    pass


def encode(alu=0, a=0, b=0, k=0, dest=0, we=0, mem=NOMEM, cond=NEVER,
           nxt=0, alt=0, const=0, task=0):
    return (alu << 60) | (a << 56) | (b << 52) | (k << 51) | (dest << 47) \
        | (we << 46) | (mem << 44) | (cond << 40) | (nxt << 30) | (alt << 20) \
        | (task << 19) | (const & 0x7ffff)


class Names:
    """Register and constant names, as defined so far."""

    def __init__(self):
        self.regs, self.consts = {}, {}

    def reg(self, text):
        t = text.strip()
        if t in self.regs:
            return self.regs[t]
        m = re.fullmatch(r"r(1[0-5]|[0-9])", t)
        if m:
            return int(m[1])
        raise Error(f"'{t}' is not a register")

    def is_reg(self, text):
        try:
            self.reg(text)
            return True
        except Error:
            return False

    def number(self, text):
        t = text.strip()
        if t in self.consts:
            return self.consts[t]
        if re.fullmatch(r"-?(0x[0-9a-fA-F]+|[0-9]+)", t):
            n = int(t, 0)
            if not KMIN <= n <= KMAX:
                raise Error(f"{t} does not fit in the constant field")
            return n
        raise Error(f"'{t}' is neither a register nor a number")

    def operand_b(self, text):
        """The B input: (b, k, const)."""
        if self.is_reg(text):
            return self.reg(text), 0, 0
        return 0, 1, self.number(text)


def parse_expr(text, names):
    """An ALU expression: returns the fields it sets."""
    t = " ".join(text.split())
    if t == "0":
        return dict(alu=ALU["ZERO"])
    m = re.fullmatch(r"b (\S+)", t)
    if m:
        return dict(alu=ALU["B"], b=names.reg(m[1]))
    m = re.fullmatch(r"~ ?(\S+)", t)
    if m:
        return dict(alu=ALU["NOT"], a=names.reg(m[1]))
    m = re.fullmatch(r"(\S+) (<<|>>) 1", t)
    if m and names.is_reg(m[1]):
        return dict(alu=ALU["SHL" if m[2] == "<<" else "SHR"], a=names.reg(m[1]))
    m = re.fullmatch(r"(\S+) ([-+&|^]) (\S+)", t)
    if m and names.is_reg(m[1]):
        a = names.reg(m[1])
        if m[2] in "+-" and m[3] == "1":
            return dict(alu=ALU["INC" if m[2] == "+" else "DEC"], a=a)
        b, k, const = names.operand_b(m[3])
        return dict(alu=ALU[BINARY[m[2]]], a=a, b=b, k=k, const=const)
    if names.is_reg(t):
        return dict(alu=ALU["A"], a=names.reg(t))
    if t in names.consts or re.fullmatch(r"-?(0x[0-9a-fA-F]+|[0-9]+)", t):
        return dict(alu=ALU["B"], k=1, const=names.number(t))
    raise Error(f"'{text.strip()}' is not an expression the ALU can compute")


class Word:
    def __init__(self, number, text, action, control, names):
        self.number, self.text = number, text
        self.action, self.control = action, control
        self.names = names              # the names defined when it was read
        self.address = None


def copy_names(names):
    n = Names()
    n.regs, n.consts = dict(names.regs), dict(names.consts)
    return n


def parse(lines):
    """First pass: directives, labels and addresses."""
    words, labels, tables, raw = [], {}, {}, {}
    names = Names()
    data, strings, tasks = {}, None, {}
    for number, line in enumerate(lines, 1):
        text = line.split("#", 1)[0].strip()
        if line.lstrip().startswith(".string "):
            text = line.strip()             # '#' may be in the string
        try:
            if text.startswith(".string "):
                m = re.fullmatch(rf'\.string\s+({NAME})\s+"([^"\\]*)"', text)
                if not m:
                    raise Error('a string is: .string NAME "text"')
                if strings is None:
                    raise Error("say where strings go first: .strings ADDRESS")
                names.consts[m[1]] = strings
                for ch in m[2] + "\0":
                    data[strings] = ord(ch)
                    strings += 1
                if strings > MEMSIZE:
                    raise Error("the strings run past the end of M")
                continue
            if text.startswith("."):
                parts = text.split()
                if parts[0] == ".strings" and len(parts) == 2:
                    strings = names.number(parts[1]) if parts[1] in names.consts \
                        else int(parts[1], 0)
                elif parts[0] == ".data" and len(parts) == 3:
                    a, v = int(parts[1], 0), int(parts[2], 0)
                    if not 0 <= a < MEMSIZE or not 0 <= v < 1 << 32:
                        raise Error("a data word is .data ADDRESS VALUE, both unsigned")
                    data[a] = v
                elif parts[0] == ".reg" and len(parts) == 3 and re.fullmatch(NAME, parts[1]):
                    names.regs[parts[1]] = names.reg(parts[2])
                elif parts[0] == ".const" and len(parts) == 3 and re.fullmatch(NAME, parts[1]):
                    names.consts[parts[1]] = names.number(parts[2])
                elif parts[0] == ".task" and len(parts) == 3:
                    if not re.fullmatch(r"[1-3]", parts[1]):
                        raise Error(f"'{parts[1]}' is not a task from 1 to {NTASK - 1}")
                    if int(parts[1]) in tasks:
                        raise Error(f"task {parts[1]} already has a start")
                    tasks[int(parts[1])] = (parts[2], number)
                elif parts[0] == ".table" and 4 <= len(parts) <= 6:
                    make_table(tables, parts[1], parts[2], parts[3], parts[4:])
                elif parts[0] == ".entry" and len(parts) in (4, 5):
                    add_entry(tables, parts[1], parts[2], parts[3:], number)
                elif parts[0] == ".dispatch" and len(parts) == 3:
                    opcodes(tables)
                    if parts[1] == "default":
                        add_entry(tables, "opcodes", "default", parts[2:], number)
                        add_entry(tables, "opcodes", "else", parts[2:], number)
                    else:
                        add_entry(tables, "opcodes", parts[1], parts[2:], number)
                elif parts[0] == ".dmem" and len(parts) == 4:
                    ix, ty = int(parts[1], 16), int(parts[2])
                    if not 0 <= ix < DMEM or ty not in TYPES.values():
                        raise Error("a raw entry is .dmem INDEX TYPE ADDRESS")
                    raw[ix] = (ty, parts[3], number)
                else:
                    raise Error(f"'{text}' is not a directive")
                continue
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
            gives_up = len(parts) > 1 and " ".join(parts[-1].split()) == "task"
            if gives_up:
                parts = parts[:-1]
            if len(parts) > 2:
                raise Error("a word is an action, at most one control, and 'task'")
            w = Word(number, text, parts[0], parts[1] if len(parts) == 2 else None,
                     copy_names(names))
            w.task = 1 if gives_up else 0
            w.address = len(words)
            words.append(w)
        except Error as e:
            raise Error(f"line {number}: {e}")
    if len(words) > STORE:
        raise Error(f"{len(words)} words do not fit in the control store ({STORE})")
    for name, address in labels.items():
        if address == len(words):
            raise Error(f"label '{name}' is at the end, after the last word")
    return words, labels, (tables, raw), data, tasks


def make_table(tables, name, length, shift, flags):
    if not re.fullmatch(NAME, name) or name in tables:
        raise Error(f"'{name}' is not a new table name")
    if not re.fullmatch(r"[1-7]", length):
        raise Error("a table's field is 1 to 7 bits")
    if not re.fullmatch(r"[0-9]|1[0-5]", shift):
        raise Error("a table's field starts at bit 0 to 15")
    if any(f not in ("wide", "count") for f in flags):
        raise Error("a table's flags are 'wide' and 'count'")
    base = sum(t["size"] for t in tables.values())
    size = (1 << int(length)) + ("wide" in flags)
    if base + size > DMEM:
        raise Error("the tables do not fit in the dispatch memory")
    tables[name] = dict(base=base, len=int(length), shift=int(shift), size=size,
                        wide="wide" in flags, count="count" in flags, entries={})


def opcodes(tables):
    if "opcodes" not in tables:
        make_table(tables, "opcodes", "5", "0", ["wide", "count"])


def add_entry(tables, name, key, rest, number):
    if name not in tables:
        raise Error(f"no table '{name}'")
    t = tables[name]
    if key == "default" and not t["wide"]:
        raise Error(f"table '{name}' is not wide: it has no default")
    if key not in ("default", "else"):
        if not re.fullmatch(r"[0-9]+", key) or int(key) >= 1 << t["len"]:
            raise Error(f"'{key}' is not a key of table '{name}', 0 to {(1 << t['len']) - 1}")
        key = int(key)
    if key in t["entries"]:
        raise Error(f"key {key} of table '{name}' is already given")
    kind = rest[0] if len(rest) == 2 else "jump"
    if kind not in TYPES:
        raise Error(f"'{kind}' is not a transfer: jump, call or fall")
    t["entries"][key] = (TYPES[kind], rest[-1], number)


def target(name, labels, count):
    if name in labels:
        return labels[name]
    if re.fullmatch(r"[0-9a-fA-F]+", name) and int(name, 16) < count:
        return int(name, 16)
    raise Error(f"'{name}' is neither a label nor an address in the program")


def assemble_word(w, labels, count, tables=None):
    names = w.names
    f = {}
    act = " ".join(w.action.split())
    if (m := re.fullmatch(r"halt(?: (\S+))?", act)):
        if w.control is not None:
            raise Error("'halt' takes no control")
        status = names.number(m[1]) if m[1] else 0
        if not 0 <= status <= 255:
            raise Error("an exit status is from 0 to 255")
        if w.task:
            raise Error("a halt cannot give up the processor")
        return encode(cond=HALT, const=status)
    if (m := re.fullmatch(r"(\S+) <- M\[(\S+)\]", act)):
        f.update(mem=READ, dest=names.reg(m[1]), we=1, a=names.reg(m[2]))
    elif (m := re.fullmatch(r"M\[(\S+)\] <- (\S+)", act)):
        b, k, const = names.operand_b(m[2])
        f.update(mem=WRITE, a=names.reg(m[1]), b=b, k=k, const=const)
    elif (m := re.fullmatch(r"(out|err) (\S+)", act)):
        b, k, const = names.operand_b(m[2])
        f.update(mem=OUT, a=1 if m[1] == "err" else 0, b=b, k=k, const=const)
    elif (m := re.fullmatch(r"io (\S+) (\S+)", act)):
        p = names.number(m[1])
        if not 2 <= p <= 7:
            raise Error(f"'{m[1]}' is not a device port from 2 to 7")
        if m[2].startswith("&"):            # a label's address, for io 6
            b, k, const = 0, 1, target(m[2][1:], labels, count)
        else:
            b, k, const = names.operand_b(m[2])
        f.update(mem=OUT, a=p, b=b, k=k, const=const)
    elif re.fullmatch(r"(goto|call) \w+|ret|dispatch( \S+)?", act) and w.control is None:
        w.control = act                     # a word that is only a control
        f.update(alu=ALU["A"], a=0)
    elif (m := re.fullmatch(r"(\S+) <- (.+)", act)) and names.is_reg(m[1]):
        f.update(parse_expr(m[2], names), dest=names.reg(m[1]), we=1)
    elif act.startswith("test "):
        f.update(parse_expr(act[5:], names))
    else:
        raise Error(f"'{w.action}' is not an action")

    after = w.address + 1
    c = " ".join((w.control or "").split())
    if not c:
        if after >= count:
            raise Error("the last word must say where to go, or halt")
        f.update(cond=NEVER, nxt=after)
    elif c == "dispatch" or c.startswith("dispatch "):
        if f.get("k"):
            raise Error("a dispatch word's constant field holds the dispatch: "
                        "its action cannot have a constant")
        name = c[9:] or "opcodes"
        m = re.fullmatch(r"@([0-9a-fA-F]{1,3}):([1-7]):([0-9]|1[0-5]):(w?)(c?)", name)
        if m:
            raw = int(m[1], 16) | int(m[2]) << 10 | int(m[3]) << 13 \
                | bool(m[4]) << 17 | bool(m[5]) << 18
        elif name in tables:
            t = tables[name]
            raw = t["base"] | t["len"] << 10 | t["shift"] << 13 \
                | t["wide"] << 17 | t["count"] << 18
        else:
            raise Error(f"no dispatch table '{name}'")
        # 'fall' and 'call' entries go on, or come back, to the next word.
        f.update(cond=DISPATCH, const=raw, nxt=after if after < count else 0)
    elif c == "ret":
        f.update(cond=RET)
    elif (m := re.fullmatch(r"call (\w+)", c)):
        if after >= count:
            raise Error("a call cannot be the last word: it returns to the next")
        f.update(cond=CALL, nxt=after, alt=target(m[1], labels, count))
    elif (m := re.fullmatch(r"halt(?: (\S+))?", c)):
        raise Error("'halt' is a word of its own here")
    elif (m := re.fullmatch(r"goto (\w+)", c)):
        f.update(cond=NEVER, nxt=target(m[1], labels, count))
    elif (m := re.fullmatch(r"if (\w+) goto (\w+)(?: else (\w+))?", c)):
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
        raise Error(f"'{w.control}' is not a control")
    return encode(task=w.task, **f)


def assemble(lines):
    words, labels, (tables, raw), data, tasks = parse(lines)
    if not words:
        raise Error("no microwords")
    code = []
    for w in words:
        try:
            code.append((w, assemble_word(w, labels, len(words), tables)))
        except Error as e:
            raise Error(f"line {w.number}: {e}")
    table = {}                          # dispatch memory: index -> (type, address)
    for name, t in tables.items():
        keys = list(range(1 << t["len"])) + (["default"] if t["wide"] else [])
        for key in keys:
            entry = t["entries"].get(key, t["entries"].get("else"))
            if entry is None:
                raise Error(f"table '{name}' has no entry for {key}, and no 'else'")
            kind, label, number = entry
            index = t["base"] + (key if key != "default" else 1 << t["len"])
            try:
                table[index] = (kind, target(label, labels, len(words)))
            except Error as e:
                raise Error(f"line {number}: {e}")
    for index, (kind, label, number) in raw.items():
        try:
            table[index] = (kind, target(label, labels, len(words)))
        except Error as e:
            raise Error(f"line {number}: {e}")
    starts = {}
    for t, (name, number) in tasks.items():
        try:
            starts[t] = target(name, labels, len(words))
        except Error as e:
            raise Error(f"line {number}: {e}")
    return code, table, data, starts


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
            code, table, data, starts = assemble(f.read().splitlines())
    except (OSError, Error) as e:
        print(f"{source}: {e}", file=sys.stderr)
        return 1
    with open(dest, "w") as f:
        f.write(f"# {dest}: assembled by masm.py from {source}\n")
        for w, word in code:
            f.write(f"{word:016x}     # {w.address:03x}    {w.text}\n")
        for t, address in sorted(starts.items()):
            f.write(f"t {t} {address:03x}          # task {t} starts here\n")
        for address, value in sorted(data.items()):
            f.write(f"m {address:05x} {value:08x}   # data\n")
        for index, (kind, address) in sorted(table.items()):
            f.write(f"d {index:03x} {kind} {address:03x}        # dispatch entry\n")
    if listing:
        for w, word in code:
            print(f"{w.address:03x}  {word:016x}  {w.text}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
