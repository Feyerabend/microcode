#!/usr/bin/env python3
"""
Compile programs.lisp with Lantern's own compiler and write what the
microcoded machine needs: an image of the compiled functions (image.lm)
and what Lantern itself gives for each test (expected.txt).

Lantern (../../lantern, a sibling of this repository, or LANTERN=path to
its build/lisp) reads programs.lisp, then prints (%code-parts f) for each
function and the value of each test that does not stop with an error.
The image is laid out for lisp.ma:

  0     ..        the code of every function, one byte to a word
  60000 ..        the function table, 4 words a function: the address of
                  its code, the address of its constants, the number of
                  arguments, the number of local slots
  61000 ..        the constants of every function
  80000 ..        the heap: cons i is the two words at 80000 + 2i; the
                  constant lists come first

A value is 32 bits with Lantern's tags in the low 3 bits: 0 fixnum (the
number shifted left 3), 1 cons (its index shifted left 3, plus 1), 2 a
function (its index in the table shifted, plus 2), 4 a symbol (NIL is
symbol 0, T symbol 1).

    python3 lisp/dump.py      (from the chapter folder; needs Lantern built)
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LISP = os.environ.get("LANTERN", os.path.join(HERE, "..", "..", "..", "lantern", "build", "lisp"))

CODE, FTAB, CONSTS, HEAP = 0, 60000, 61000, 80000
FIXMIN, FIXMAX = -(1 << 28), (1 << 28) - 1
ERRORS = {"test-not-a-list", "test-not-a-number", "test-overflow"}


def read_sexp(text, i=0):
    """A tiny reader for what Lantern prints: lists, vectors, numbers, symbols."""
    while text[i].isspace():
        i += 1
    if text.startswith("#(", i):
        items, i = read_list(text, i + 2)
        return ("vector", items), i
    if text[i] == "(":
        return read_list(text, i + 1)
    m = re.compile(r"[^\s()]+").match(text, i)
    tok = m.group(0)
    if re.fullmatch(r"-?\d+", tok):
        return int(tok), m.end()
    return tok.upper(), m.end()


def read_list(text, i):
    items = []
    while True:
        while text[i].isspace():
            i += 1
        if text[i] == ")":
            return items, i + 1
        if text[i] == "." and text[i + 1].isspace():
            tail, i = read_sexp(text, i + 1)
            while text[i].isspace():
                i += 1
            return ("dotted", items, tail), i + 1
        x, i = read_sexp(text, i)
        items.append(x)


def run_lantern(source, functions, tests):
    lines = [source]
    for f in functions:
        lines.append(f'(progn (princ "@@ {f} ") (prin1 (%code-parts (symbol-function (quote {f})))) (terpri) nil)')
    for t in tests:
        lines.append(f'(progn (princ "== {t} ") (prin1 ({t})) (terpri) nil)')
    p = subprocess.run([LISP], input="\n".join(lines) + "\n", capture_output=True,
                       text=True, timeout=120)
    return p.stdout


class Image:
    def __init__(self):
        self.memory = {}
        self.symbols = {"NIL": 0, "T": 1}
        self.functions = {}
        self.heap = 0

    def symbol(self, name):
        if name not in self.symbols:
            self.symbols[name] = len(self.symbols)
        return self.symbols[name] << 3 | 4

    def value(self, x):
        """A constant as a word, consing lists into the heap."""
        if isinstance(x, int):
            if not FIXMIN <= x <= FIXMAX:
                sys.exit(f"dump.py: {x} is too big for a 29-bit fixnum")
            return (x << 3) & 0xffffffff
        if isinstance(x, str):
            return self.symbol(x)
        if isinstance(x, list) and x[:1] == ["QUOTE"]:
            return self.value(x[1])
        if isinstance(x, list):
            tail = self.symbol("NIL")
            for item in reversed(x):
                tail = self.cons(self.value(item), tail)
            return tail
        sys.exit(f"dump.py: no constant like {x!r} in this subset")

    def cons(self, car, cdr):
        i = self.heap
        self.heap += 1
        self.memory[HEAP + 2 * i] = car
        self.memory[HEAP + 2 * i + 1] = cdr
        return i << 3 | 1


def main():
    source = open(os.path.join(HERE, "programs.lisp")).read()
    functions = re.findall(r"^\(defun (\S+)", source, re.M)
    tests = [f for f in functions if f.startswith("test-")]
    out = run_lantern(source, functions, [t for t in tests if t not in ERRORS])
    parts, expected = {}, {}
    for line in out.splitlines():
        m = re.search(r"@@ (\S+) (\(.*)$", line)
        if m:
            parts[m[1].upper()], _ = read_sexp(m[2])
        m = re.search(r"== (\S+) (.*)$", line)
        if m:
            expected[m[1]] = m[2]
    image = Image()
    for index, f in enumerate(functions):
        image.functions[f.upper()] = index << 3 | 2
    code_at, consts_at = CODE, CONSTS
    for index, f in enumerate(functions):
        code, consts, _, info, _ = parts[f.upper()]
        req, nloc = info & 0xff, (info >> 18) & 0xffff
        if (info >> 8) & 0xff or info & (1 << 16):
            sys.exit(f"dump.py: {f} has optional or rest arguments")
        for k, w in enumerate([code_at, consts_at, req, nloc]):
            image.memory[FTAB + 4 * index + k] = w
        for b in code:
            image.memory[code_at] = b
            code_at += 1
        for c in consts[1]:
            if isinstance(c, str) and c in image.functions:
                w = image.functions[c]        # for GFUNC: linked when loaded
            else:
                w = image.value(c)
            image.memory[consts_at] = w
            consts_at += 1
    if code_at > FTAB or consts_at > HEAP:
        sys.exit("dump.py: the programs do not fit")
    with open(os.path.join(HERE, "image.lm"), "w") as f:
        f.write("# image.lm: programs.lisp compiled by Lantern, laid out for lisp.ma\n")
        f.write(f"# by lisp/dump.py; {len(functions)} functions, {code_at - CODE} bytes of code\n")
        for name, w in image.symbols.items():
            f.write(f"sym {name} {w << 3 | 4:x}\n")
        for name, w in image.functions.items():
            f.write(f"fn {name} {w:x}\n")
        f.write(f"heap {image.heap:x}\n")
        for a in sorted(k for k in image.memory if isinstance(k, int)):
            f.write(f"@{a:x} {image.memory[a]:x}\n")
    with open(os.path.join(HERE, "expected.txt"), "w") as f:
        for t in tests:
            if t in expected:
                f.write(f"{t} {expected[t]}\n")
    print(f"dump.py: {len(functions)} functions, {code_at} bytes, "
          f"{len(expected)} expected values")


if __name__ == "__main__":
    main()
