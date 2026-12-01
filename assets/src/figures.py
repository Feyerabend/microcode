#!/usr/bin/env python3
"""
The figures of the chapters, as SVG, into assets/:

  fig-matrix.svg    chapter 1: Wilkes's matrices, as our microword's fields
  fig-formats.svg   chapter 3: the three encodings of the same word
  fig-dispatch.svg  chapter 4: fetch, the dispatch table, and back
  fig-sharing.svg   chapters 7 and 10: one scan line of the Alto's way and
                    of the Dandelion's, drawn from micro -t itself
  fig-decoding.svg  chapter 13: a micro-cycle in core cycles, decoded each
                    cycle or once, from the runs in the chapter's README
  fig-ripple.svg    chapter 14: the 4-bit ripple adder's waveform, from
                    gates -t itself
  fig-setup.svg     chapter 16: the flip-flop's D changed before, at and
                    after the clock's edge, from gates -t itself
  fig-diodes.svg    chapter 15: mul's control store as Wilkes's two
                    matrices, drawn from the netlist matrix.py writes
  fig-wired.svg     chapter 6: grow's cpu.v beside micro.v, from the
                    Verilog, with measure/size.out and speed.out
  fig-cadr.svg      chapter 8: two of lisp.ma's dispatches through the
                    dispatch memory, from micro -d's listing
  fig-readahead.svg chapter 11: logic cells, clock and time, from
                    measure/timing.out, the numbers the README gives
  fig-path.svg      chapter 17: the slowest cycle of slow.ma and mul.ma
                    in the machine built from gates, edge to D, from
                    gates -t itself, through the chapter's tests/run.py
  fig-adder.svg     chapter 14: the full adder's gates, and four in a row
  fig-flipflop.svg  chapter 16: the master-slave flip-flop's ten gates
  fig-machine.svg   chapter 17: the machine's parts and wires, with the
                    gates of each for mul.ma
  fig-cmos.svg      chapter 18: not, nand and nor as pmos and nmos switches
  fig-ws2812.svg    chapter 12: the pin of the SDK's ws2812.pio, from
                    the PIO simulator's trace of run/ws2812.pio-run

    python3 assets/src/figures.py      (from the repository, after make check)

fig-sharing.svg runs chapter 10's micro on Growing a Machine's fib, and
colours each cycle of scan line 10 by the task that ran it.
fig-diodes.svg reads chapter 15's build/mul.net and micro -d's listing,
and puts a dot wherever a row line goes into a column's tree of ors.
"""
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
ROOT = os.path.dirname(OUT)

BG, INK, MUTED, LINE, ACCENT = "#fbfaf7", "#1d1d1b", "#6b6a65", "#d9d5cb", "#b5532c"
TASK = {0: "#d4cfc4", 1: "#5f86d6", 2: "#c2659f", 3: "#3f9e86"}
SANS = "Helvetica Neue, Helvetica, Arial, sans-serif"
MONO = "Menlo, Consolas, monospace"


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.parts = w, h, []

    def rect(self, x, y, w, h, fill="none", stroke=INK, sw=1.2, rx=3):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
                          f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def text(self, x, y, s, size=13, anchor="start", fill=INK, font=SANS, weight="normal"):
        s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.parts.append(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" '
                          f'text-anchor="{anchor}" fill="{fill}" font-weight="{weight}">{s}</text>')

    def line(self, x1, y1, x2, y2, stroke=INK, sw=1.4, arrow=False, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        m = ' marker-end="url(#a)"' if arrow else ""
        self.parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" '
                          f'stroke-width="{sw}"{d}{m}/>')

    def path(self, d, stroke=INK, sw=1.4, arrow=False):
        m = ' marker-end="url(#a)"' if arrow else ""
        self.parts.append(f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{sw}"{m}/>')

    def save(self, name):
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}">'
                '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
                f'markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{INK}"/>'
                '</marker></defs>'
                f'<rect width="{self.w}" height="{self.h}" fill="{BG}"/>')
        with open(os.path.join(OUT, name), "w") as f:
            f.write(head + "\n" + "\n".join(self.parts) + "\n</svg>\n")
        print(f"figures.py: assets/{name}")


def matrix():
    s = Svg(900, 430)
    s.text(450, 26, "A microprogrammed control, after Wilkes (1951), with chapter 1's fields",
           15, "middle", weight="bold")
    # upc and the store
    s.rect(30, 263, 80, 44, "#fff")
    s.text(70, 290, "upc", 14, "middle", font=MONO)
    s.line(110, 285, 168, 285, arrow=True)
    s.text(138, 276, "selects", 11, "middle", MUTED)
    x0, y0, rows = 170, 92, 6
    a_w, b_w, c_w = 300, 80, 150
    s.text(x0 + a_w / 2, y0 - 10, "matrix A: what the cycle does", 13, "middle", ACCENT)
    s.text(x0 + a_w + b_w / 2, y0 - 10, "branch", 13, "middle", ACCENT)
    s.text(x0 + a_w + b_w + c_w / 2, y0 - 10, "matrix B: what comes next", 13, "middle", ACCENT)
    for i in range(rows):
        y = y0 + i * 34
        cur = i == rows - 1
        fill = "#fff1c9" if cur else "#fff"
        s.rect(x0, y, a_w, 30, fill, rx=0)
        s.rect(x0 + a_w, y, b_w, 30, fill, rx=0)
        s.rect(x0 + a_w + b_w, y, c_w, 30, fill, rx=0)
        if cur:
            for k, f in enumerate(["alu", "a", "b", "dest", "we"]):
                s.text(x0 + 30 + k * 60, y + 20, f, 12, "middle", font=MONO)
            s.text(x0 + a_w + b_w / 2, y + 20, "cond", 12, "middle", font=MONO)
            s.text(x0 + a_w + b_w + 40, y + 20, "next", 12, "middle", font=MONO)
            s.text(x0 + a_w + b_w + 110, y + 20, "alt", 12, "middle", font=MONO)
        else:
            s.text(x0 + a_w / 2, y + 20, "· · ·", 12, "middle", MUTED)
    xc = x0 + a_w + b_w + c_w + 14
    s.text(xc, y0 + 2 * 34 + 4, "the control store:", 12, "start", MUTED)
    s.text(xc, y0 + 2 * 34 + 20, "a row a microword,", 12, "start", MUTED)
    s.text(xc, y0 + 2 * 34 + 36, "a microword a cycle", 12, "start", MUTED)
    # data path
    s.rect(240, 345, 230, 60, "#fff")
    s.text(355, 370, "data path", 14, "middle", weight="bold")
    s.text(355, 390, "r0 … r7, the ALU", 12, "middle", MUTED)
    s.line(355, y0 + (rows - 1) * 34 + 30, 355, 343, arrow=True)
    s.text(365, 328, "control signals", 11, "start", MUTED)
    # the choice
    s.rect(660, 345, 200, 60, "#fff")
    s.text(760, 368, "next or alt?", 14, "middle", weight="bold")
    s.text(760, 388, "cond, on this cycle's flags", 12, "middle", MUTED)
    s.line(x0 + a_w + b_w + c_w / 2, y0 + (rows - 1) * 34 + 30, 760, 343, arrow=True)
    s.line(470, 380, 658, 380, arrow=True)
    s.text(565, 372, "Z N C", 12, "middle", font=MONO)
    s.path("M 860 375 L 885 375 L 885 58 L 70 58 L 70 261", arrow=True)
    s.text(800, 52, "the next upc", 12, "middle", MUTED)
    s.save("fig-matrix.svg")


def formats():
    s = Svg(900, 330)
    s.text(450, 28, "Chapter 3: one microword, three encodings", 15, "middle", weight="bold")
    unit = 13

    def bar(y, label, fields, note):
        s.text(30, y - 8, label, 13, weight="bold")
        s.text(870, y - 8, note, 12, "end", MUTED)
        x = 30
        for name, bits in fields:
            w = bits * unit
            s.rect(x, y, w, 30, "#fff", rx=0)
            if w >= 26 or len(name) <= 2:
                s.text(x + w / 2, y + 20, name, 11, "middle", font=MONO)
            x += w
        return x

    bar(70, "unencoded (counted, not built): a line per control signal",
        [("ALU ops", 13), ("A", 8), ("B", 8), ("dest", 8), ("cond", 7), ("next", 7), ("alt", 7)],
        "58 bits")
    bar(160, "horizontal (chapters 1, 2): encoded fields, both successors",
        [("alu", 4), ("a", 3), ("b", 3), ("dest", 3), ("w", 1), ("cond", 3), ("", 1),
         ("next", 7), ("alt", 7)], "32 bits")
    bar(240, "vertical (-v): compute or branch, the next word implied",
        [("00", 2), ("alu", 4), ("a", 3), ("b", 3), ("dest", 3), ("w", 1)], "16 bits")
    bar(285, "",
        [("01", 2), ("cond", 3), ("", 4), ("target", 7)], "")
    s.text(870, 315, "mul: 192 bits and 18 cycles horizontal, 144 bits and 31 cycles vertical",
           12, "end", ACCENT)
    s.save("fig-formats.svg")


def dispatch():
    s = Svg(900, 420)
    s.text(450, 28, "Chapter 4: fetch, dispatch, and back", 15, "middle", weight="bold")
    s.rect(40, 70, 250, 50, "#fff1c9")
    s.text(165, 92, "fetch:", 12, "middle", MUTED)
    s.text(165, 110, "op <- M[pc]; dispatch", 13, "middle", font=MONO)
    s.line(290, 95, 368, 95, arrow=True)
    s.text(330, 86, "op", 12, "middle", font=MONO)
    # table
    s.text(445, 62, "dispatch table", 13, "middle", ACCENT)
    entries = ["0 halt", "1 push", "2 add", "3 sub", "…", "26 emit", "else"]
    for i, e in enumerate(entries):
        y = 70 + i * 30
        s.rect(370, y, 150, 28, "#fff", rx=0)
        s.text(445, y + 19, e, 12, "middle", font=MONO)
    # routines
    routines = [("push", "pc <- pc + 1 / a <- M[pc] / …", 1), ("add", "pc <- pc + 1 / b <- M[sp] / …", 2),
                ("sub", "…", 3), ("emit", "… / out a; goto fetch", 5), ("bad", "halt 1 (chapter 5: a trap)", 6)]
    for k, (name, body, row) in enumerate(routines):
        y = 70 + k * 62
        s.rect(610, y, 250, 50, "#fff")
        s.text(620, y + 20, name + ":", 12, font=MONO, weight="bold")
        s.text(620, y + 38, body, 11, font=MONO, fill=MUTED)
        s.line(520, 70 + row * 30 + 14, 608, y + 25, arrow=True)
    s.path("M 860 120 C 890 120 890 395 830 395 L 120 395 C 80 395 60 160 100 122", arrow=True)
    s.text(470, 388, "every instruction's microcode ends: goto fetch", 12, "middle", MUTED)
    s.text(165, 160, "M: the program, its stack,", 12, "middle", MUTED)
    s.text(165, 177, "its memory and frames", 12, "middle", MUTED)
    s.save("fig-dispatch.svg")


def tasks_of(args):
    micro = os.path.join(ROOT, "ch10-dandelion", "micro")
    p = subprocess.run([micro, "-t", "-c", "2600", *args, "build/interp.hex", "build/samples-fib.vm"],
                       capture_output=True, text=True, cwd=os.path.join(ROOT, "ch10-dandelion"))
    tasks = {}
    for line in p.stderr.splitlines():
        m = re.search(r"( *\d+) (\d) [0-9a-f]{3}  ", line)
        if m:
            tasks[int(m[1])] = int(m[2])
    return tasks


def sharing():
    s = Svg(900, 300)
    s.text(450, 28, "Who runs each cycle of one scan line (224 cycles), fib, the display at the Alto's timing",
           14, "middle", weight="bold")
    first = 10 * 224 + 1                    # scan line 10
    rows = [("Alto (chapter 7): priorities, tasks give up with '; task',",
             "the data task moves every word", ["-P", "5", "-L", "224"]),
            ("Dandelion (chapter 10): rounds of five 3-cycle clicks, click 4 the display's,",
             "the controller reads the bitmap itself", ["-R", "-H", "-P", "5", "-L", "224"])]
    for r, (a, b, args) in enumerate(rows):
        tasks = tasks_of(args)
        y = 75 + r * 100
        s.text(30, y - 22, a, 12)
        s.text(30, y - 7, b, 12, fill=MUTED)
        for c in range(224):
            t = tasks.get(first + c, 0)
            s.parts.append(f'<rect x="{30 + c * 3.75:.2f}" y="{y}" width="3.75" height="34" '
                           f'fill="{TASK[t]}"/>')
        share = 100 * sum(1 for c in range(224) if tasks.get(first + c, 0) == 0) / 224
        s.text(870, y + 52, f"the emulator: {share:.0f}% of this line", 12, "end", ACCENT)
    x = 30
    for t, name in [(0, "emulator"), (1, "line task"), (2, "data task"), (3, "line task (-H)")]:
        s.parts.append(f'<rect x="{x}" y="265" width="14" height="14" fill="{TASK[t]}"/>')
        s.text(x + 20, 277, name, 12)
        x += 150
    s.save("fig-sharing.svg")


def diodes():
    """Chapter 15: the decoder, matrix A, the branch split and matrix B,
    a dot per diode, from the netlist itself."""
    ch = os.path.join(ROOT, "ch15-matrix")
    gates, drivers = 0, {}
    for line in open(os.path.join(ch, "build", "mul.net")):
        w = line.split()
        if w and w[0] in ("not", "buf", "and", "or"):
            gates += 1
            drivers[w[1]] = (w[0], w[2:])

    def leaves(wire):              # the row lines under a column's ors
        kind, ins = drivers[wire]
        if re.fullmatch(r"row\d+[TF]?", wire):
            return [wire]
        return [x for i in ins for x in leaves(i)]

    listing = subprocess.run([os.path.join(ch, "micro"), "-d", "build/mul.hex"], cwd=ch,
                             capture_output=True, text=True, check=True).stdout.splitlines()
    nrows = len(listing)
    a_cols = [b for b in range(31, 14, -1)]
    b_cols = sorted((int(m) for w in drivers for m in re.findall(r"^N\[(\d+)\]$", w)),
                    reverse=True)
    dots = {}
    for b in a_cols:
        dots[("A", b)] = set(leaves("A[%d]" % b)) if "A[%d]" % b in drivers else set()
    for i in b_cols:
        dots[("N", i)] = set(leaves("N[%d]" % i))
    branch = sorted({int(x[3:-1]) for d in dots.values() for x in d if x[-1] in "TF"})
    ndiodes = sum(len(d) for d in dots.values())

    dec_not = sum(1 for w, (k, _) in drivers.items() if k == "not" and w != "ntake")
    dec_and = sum(1 for w, (k, _) in drivers.items()
                  if k == "and" and not re.fullmatch(r"row\d+[TF]", w))
    s = Svg(1060, 440)
    s.text(530, 26, "Chapter 15: mul's six microwords as Wilkes's two matrices, in gates",
           15, "middle", weight="bold")
    y0, dy = 100, 44
    ya = lambda r: y0 + r * dy
    # the decoder
    s.rect(30, y0 - 22, 100, (nrows - 1) * dy + 44, "#fff")
    s.text(80, y0 + (nrows - 1) * dy / 2 - 6, "decoder", 13, "middle", weight="bold")
    s.text(80, y0 + (nrows - 1) * dy / 2 + 12, f"{dec_not} nots, {dec_and} ands", 11, "middle", MUTED)
    s.line(80, 50, 80, y0 - 24, arrow=True)
    s.text(90, 62, "upc: U[2..0]", 12, "start", font=MONO)
    xa, cw = 190, 21
    xs, xb = xa + len(a_cols) * cw + 20, xa + len(a_cols) * cw + 110
    ybot = ya(nrows - 1) + 36
    # columns
    for k, b in enumerate(a_cols):
        x = xa + k * cw + cw / 2
        empty = not dots[("A", b)]
        s.line(x, y0 - 22, x, ybot, LINE if empty else MUTED, 1)
        s.text(x, ybot + 14, str(b), 10, "middle", MUTED, MONO)
    for k, i in enumerate(b_cols):
        x = xb + k * 30 + 15
        s.line(x, y0 - 22, x, ybot, MUTED, 1)
        s.text(x, ybot + 14, "N%d" % i, 10, "middle", MUTED, MONO)
    s.text(xa + len(a_cols) * cw / 2, y0 - 34, "matrix A: a column per bit of the word",
           13, "middle", ACCENT)
    s.text(xs + 45, y0 - 34, "branch", 13, "middle", ACCENT)
    s.text(xb + len(b_cols) * 15, y0 - 34, "matrix B", 13, "middle", ACCENT)
    # fields under matrix A
    for name, hi, lo in [("alu", 31, 28), ("a", 27, 25), ("b", 24, 22), ("dest", 21, 19),
                         ("we", 18, 18), ("cond", 17, 15)]:
        x1 = xa + (31 - hi) * cw + 3
        x2 = xa + (31 - lo) * cw + cw - 3
        s.line(x1, ybot + 22, x2, ybot + 22, INK, 1)
        s.text((x1 + x2) / 2, ybot + 37, name, 11, "middle", font=MONO)
    s.text(xb + len(b_cols) * 15, ybot + 37, "next upc", 11, "middle", font=MONO)
    # rows, the split, the dots
    def dot(x, y):
        s.parts.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="{ACCENT}"/>')
    for r in range(nrows):
        y = ya(r)
        s.text(136, y - 5, "row%d" % r, 10, "start", MUTED, MONO)
        s.line(130, y, xs, y, INK, 1.4)
        for k, b in enumerate(a_cols):
            if "row%d" % r in dots[("A", b)]:
                dot(xa + k * cw + cw / 2, y)
        lines = [("row%d" % r, y)]
        if r in branch:
            s.rect(xs + 10, y - 13, 26, 26, "#fff1c9", rx=3)
            s.text(xs + 23, y + 4, "&", 12, "middle", font=MONO)
            s.line(xs, y, xs + 10, y, INK, 1.4)
            lines = [("row%dT" % r, y - 9), ("row%dF" % r, y + 9)]
            s.text(xs + 42, y - 12, "take", 9, "start", MUTED, MONO)
            s.text(xs + 42, y + 20, "not take", 9, "start", MUTED, MONO)
            for _, yy in lines:
                s.line(xs + 36, yy, xb + len(b_cols) * 30 + 10, yy, INK, 1.4)
        else:
            s.line(xs, y, xb + len(b_cols) * 30 + 10, y, INK, 1.4)
        for name, yy in lines:
            for k, i in enumerate(b_cols):
                if name in dots[("N", i)]:
                    dot(xb + k * 30 + 15, yy)
        text = listing[r].split(None, 2)[2]
        s.text(xb + len(b_cols) * 30 + 22, y + 4, "%02x  %s" % (r, text), 11, "start", font=MONO)
    s.text(1030, ybot + 37, "each column a tree of ors over its dots", 11, "end", MUTED)
    s.text(530, ybot + 68, f"mul: {ndiodes} diodes, one per 1-bit of the six words; {gates} gates; "
           "a read settles 6 gate delays after upc changes", 12, "middle", ACCENT)
    s.save("fig-diodes.svg")


def decoding():
    """Chapter 13: cycles of a core per micro-cycle, decoded each cycle or
    once, from the "all samples" lines of the runs in the chapter."""
    text = open(os.path.join(ROOT, "ch13-pico", "README.md")).read()
    runs = []
    for core in ("Hazard3", "Cortex-M33"):
        block = text[text.index("micro_pico: clk_sys 150000000 Hz, %s cycles" % core):]
        w = re.search(r"^all samples .*$", block, re.M)[0].split()
        runs.append((core, float(w[4]), float(w[6])))
    s = Svg(900, 330)
    s.text(450, 28, "Chapter 13: a micro-cycle on each core of the RP2350, all samples",
           15, "middle", weight="bold")
    x0, ybase, top, scale = 110, 270, 80, 2.4        # 2.4 px a core cycle, from 0
    for v in range(0, 80, 10):
        y = ybase - v * scale
        s.line(x0 - 6, y, 840, y, LINE, 1)
        s.text(x0 - 12, y + 4, str(v), 11, "end", MUTED)
    s.text(x0 - 12, top - 12, "core cycles per micro-cycle", 12, "start", MUTED)
    bw = 110
    for g, (core, each, once) in enumerate(runs):
        gx = x0 + 60 + g * 360
        for k, (v, fill, label) in enumerate([(each, TASK[0], "decoded each cycle"),
                                              (once, TASK[1], "decoded once")]):
            x = gx + k * (bw + 20)
            s.rect(x, ybase - v * scale, bw, v * scale, fill, "none", 0, 0)
            s.text(x + bw / 2, ybase - v * scale - 8, "%.2f" % v, 13, "middle", font=MONO)
            s.text(x + bw / 2, ybase + 16, label, 11, "middle", MUTED)
        change = 100 * (once - each) / each
        s.text(gx + bw + 10, ybase + 40, "%s: decoding once %s %.1f%%"
               % (core, "saves" if change < 0 else "costs", abs(change)),
               13, "middle", ACCENT, weight="bold")
    s.line(x0 - 6, ybase, 840, ybase, INK, 1.2)
    s.save("fig-decoding.svg")


def ripple():
    """Chapter 14: the 4-bit ripple adder from 0 + 0 to 15 + 1, from the
    trace of gates -t itself, a lane per wire."""
    ch = os.path.join(ROOT, "ch14-gates")
    p = subprocess.run([os.path.join(ch, "gates"), "-t", "build/add4.net"], cwd=ch,
                       input="at 100 set A 15\nat 100 set B 1\nat 120 print A B S cout\n",
                       capture_output=True, text=True, check=True)
    ch_ = {}
    for line in p.stdout.splitlines():
        m = re.match(r"\s*(\d+)  (\S+) ([01])$", line)
        if m:
            ch_.setdefault(m[2], []).append((int(m[1]), int(m[3])))
    t0, t1 = 99, 110
    s = Svg(900, 470)
    s.text(450, 28, "Chapter 14: 0 + 0 becomes 15 + 1 at time 100, in the 4-bit ripple adder",
           15, "middle", weight="bold")
    xl, x0, unit = 30, 120, 66
    tx = lambda t: x0 + (t - t0) * unit
    for t in range(100, t1):
        s.line(tx(t), 50, tx(t), 432, LINE, 1)
        s.text(tx(t), 448, str(t), 11, "middle", MUTED, MONO)
    s.text(tx(t1) - 4, 448, "time", 11, "end", MUTED)
    y = 70
    for bus, old, new in [("A", 0, 15), ("B", 0, 1)]:
        s.text(xl, y + 5, "%s[3..0]" % bus, 12, font=MONO)
        x = tx(100)
        s.path(f"M {x0} {y - 10} L {x - 5} {y - 10} L {x} {y} L {x - 5} {y + 10} L {x0} {y + 10}",
               INK, 1.2)
        s.path(f"M {tx(t1)} {y - 10} L {x + 5} {y - 10} L {x} {y} L {x + 5} {y + 10} L {tx(t1)} {y + 10}",
               INK, 1.2)
        s.text((x0 + x) / 2, y + 4, "%x" % old, 11, "middle", font=MONO)
        s.text((x + tx(t1)) / 2, y + 4, "%x" % new, 11, "middle", font=MONO)
        y += 36
    y += 6
    for wire in ["S[0]", "S[1]", "S[2]", "S[3]", "c1", "c2", "c3", "cout"]:
        ev = [(t, v) for t, v in ch_.get(wire, []) if t >= 100]
        glitch = len(ev) > 1
        s.text(xl, y + 5, wire, 12, font=MONO, fill=ACCENT if glitch else INK)
        v, d = 0, f"M {x0} {y + 10}"
        for t, nv in ev:
            d += f" L {tx(t)} {y + 10 - 20 * v} L {tx(t)} {y + 10 - 20 * nv}"
            v = nv
        d += f" L {tx(t1)} {y + 10 - 20 * v}"
        s.path(d, ACCENT if glitch else INK, 1.6)
        if glitch:
            (ta, _), (tb, _) = ev[0], ev[1]
            s.text((tx(ta) + tx(tb)) / 2, y - 14, "wrong", 10, "middle", ACCENT)
        y += 40
    s.text(870, 464, "the sum reads 14 at 102 and is right at 107; the carry out at 108",
           12, "end", ACCENT)
    s.save("fig-ripple.svg")


def setup_hold():
    """Chapter 16: the flip-flop's D rising 2 before the clock's edge, at
    it, and 1 after, from the trace of gates -t itself, a lane per wire."""
    ch = os.path.join(ROOT, "ch16-clock")
    t0, t1, edge = 96, 114, 100
    lanes = ["clk", "D", "nclk", "m", "mn", "Q"]
    cases = [(-2, "D 2 before the edge: Q takes the new 1, at +2"),
             (0, "D at the edge: the latches fight, and Q never settles"),
             (1, "D 1 after the edge: Q keeps the old 0")]
    s = Svg(900, 40 + len(cases) * (len(lanes) * 25 + 46) + 24)
    s.text(450, 28, "Chapter 16: when D changes against the clock's edge, "
           "in the master-slave flip-flop", 15, "middle", weight="bold")
    xl, x0, unit = 30, 110, 38
    tx = lambda t: x0 + (t - t0) * unit
    y = 56
    for delta, title in cases:
        stim = sorted([(0, "set clk 0"), (0, "set D 0"), (30, "set clk 1"), (60, "set clk 0"),
                       (edge, "set clk 1"), (edge + delta, "set D 1"), (140, "set clk 0")])
        p = subprocess.run([os.path.join(ch, "gates"), "-t", "-l", "160", "build/dff.net"],
                           cwd=ch, input="".join("at %d %s\n" % c for c in stim),
                           capture_output=True, text=True)
        val, ev = {}, {}
        for line in p.stdout.splitlines():
            m = re.match(r"\s*(\d+)  (\S+) ([01])$", line)
            if m:
                t, w, v = int(m[1]), m[2], int(m[3])
                if t < t0:
                    val[w] = v
                elif t <= t1:
                    ev.setdefault(w, []).append((t, v))
        bad = delta == 0
        s.text(xl, y, title, 12, fill=ACCENT if bad else INK, weight="bold")
        y += 14
        top = y
        for wire in lanes:
            h = 14
            s.text(xl, y + h, wire, 12, font=MONO)
            v = val.get(wire, 0)
            d = f"M {x0} {y + h - h * v}"
            for t, nv in ev.get(wire, []):
                d += f" L {tx(t)} {y + h - h * v} L {tx(t)} {y + h - h * nv}"
                v = nv
            d += f" L {tx(t1 + 1)} {y + h - h * v}"
            s.path(d, ACCENT if bad and wire in ("m", "mn", "Q") else INK, 1.5)
            y += 25
        s.line(tx(edge), top - 4, tx(edge), y - 2, ACCENT, 1, dash="3 3")
        y += 32
    for t in range(t0, t1 + 1, 2):
        s.text(tx(t), y - 22, str(t), 11, "middle", MUTED, MONO)
    s.text(tx(t1 + 1), y - 22, "time", 11, "end", MUTED)
    s.save("fig-setup.svg")


def ws2812():
    """Chapter 12: the pin of the SDK's ws2812.pio, sending 0xa50f3c, from
    the simulator's own trace of run/ws2812.pio-run."""
    ch = os.path.join(ROOT, "ch12-pio")
    out = subprocess.run([os.path.join(ch, "pio"), "run/ws2812.pio-run"], cwd=ch,
                         capture_output=True, text=True, check=True).stdout
    pin, stall = {}, set()
    for line in out.splitlines():
        m = re.match(r"\s*(\d+)  ([01])  sm0 \w+( \w+)?$", line)
        if m:
            pin[int(m[1])] = int(m[2])
            if m[3] and m[3].strip() == "stall":
                stall.add(int(m[1]))
    last = max(pin)
    colour = 0xa50f3c
    s = Svg(900, 330)
    s.text(450, 28, "Chapter 12: the SDK's ws2812.pio sends the colour 0xa50f3c, "
           "its pin from the simulator", 15, "middle", weight="bold")

    def wave(x0, y, unit, c0, c1, h=26):
        d, v = f"M {x0} {y + h}", 0
        for c in range(c0, c1 + 1):
            nv = pin.get(c, 0)
            x = x0 + (c - c0) * unit
            if nv != v:
                d += f" L {x:.1f} {y + h - h * v} L {x:.1f} {y + h - h * nv}"
                v = nv
        d += f" L {x0 + (c1 - c0 + 1) * unit:.1f} {y + h - h * v}"
        s.path(d, INK, 1.4)

    # the whole of it, small
    x0, unit = 60, 780 / last
    y = 70
    s.text(x0, y - 8, f"all {last} cycles: 24 bits of 10 cycles, then the FIFO is empty "
           "and the stalled out holds the pin low", 12, fill=MUTED)
    first_stall = min(stall)
    s.rect(x0 + (first_stall - 1) * unit, y - 2, (last - first_stall + 1) * unit, 30,
           "#efece4", "none", 0, 0)
    wave(x0, y, unit, 1, last)
    for b in range(25):
        x = x0 + b * 10 * unit
        s.line(x, y + 32, x, y + 38, MUTED, 1)
    for byte, name in enumerate(["a5", "0f", "3c"]):
        s.text(x0 + (byte * 80 + 40) * unit, y + 52, f"0x{name}", 11, "middle", font=MONO)
    s.text(x0 + (first_stall + (last - first_stall) / 2) * unit, y + 52, "stall", 11,
           "middle", MUTED)
    # the first byte, large
    unit, y = 9.6, 200
    s.text(x0, y - 52, "the first byte, 0xa5, a cycle at a time:", 12, fill=MUTED)
    for c in range(1, 81):
        if c % 10 == 1:
            bit = colour >> (23 - c // 10) & 1
            x = x0 + (c - 1) * unit
            s.line(x, y - 10, x, y + 44, LINE, 1)
            s.text(x + 5 * unit, y - 20, str(bit), 14, "middle", ACCENT, MONO, "bold")
    s.line(x0 + 80 * unit, y - 10, x0 + 80 * unit, y + 44, LINE, 1)
    wave(x0, y, unit, 1, 80)
    for c in range(0, 81, 10):
        s.text(x0 + c * unit, y + 60, str(c), 10, "middle", MUTED, MONO)
    s.text(x0 + 80 * unit + 8, y + 64, "cycle", 10, "start", MUTED)

    # T1, T2, T3 on the first two bits: the low part comes first in a bit
    def span(c0, c1, yy, label):
        xa, xb = x0 + (c0 - 1) * unit, x0 + c1 * unit
        s.line(xa, yy, xb, yy, ACCENT, 1)
        s.line(xa, yy - 4, xa, yy + 4, ACCENT, 1)
        s.line(xb, yy - 4, xb, yy + 4, ACCENT, 1)
        s.text((xa + xb) / 2, yy + 16, label, 11, "middle", ACCENT, MONO)
    span(1, 4, y + 86, "T3")
    span(5, 7, y + 86, "T1")
    span(8, 10, y + 86, "T2")
    span(11, 14, y + 86, "T3")
    span(15, 17, y + 86, "T1")
    span(18, 20, y + 86, "T2")
    s.text(x0 + 20 * unit + 16, y + 90, "the program's delays: each bit is T3 low, T1 high, then T2 high for a 1 or low for a 0", 11, fill=MUTED)
    s.text(x0, y + 120, f"a 1: {sum(1 for c in range(1, 11) if pin.get(c))} cycles up, "
           f"{sum(1 for c in range(1, 11) if not pin.get(c))} down;  a 0: "
           f"{sum(1 for c in range(11, 21) if pin.get(c))} up, "
           f"{sum(1 for c in range(11, 21) if not pin.get(c))} down;  T1 = 3, T2 = 3, T3 = 4",
           12, fill=ACCENT)
    s.save("fig-ws2812.svg")


def readahead():
    """Chapter 11: the place-and-route results of measure/timing.out, as the
    README quotes them: logic cells, clock, and time on the samples."""
    text = open(os.path.join(ROOT, "ch11-timing", "measure", "timing.out")).read()
    rows = {}
    for name in ("chapter 6", "chapter 11", "grow's CPU"):
        m = re.search(r"^%s\s+(\d+)/(\d+)\s+(\d+)\s+(.*)$" % re.escape(name), text, re.M)
        mhz = [float(x) for x in re.findall(r"\d+\.\d+", m[4])]
        rows[name] = dict(cells=int(m[1]), chip=int(m[2]), mhz=mhz)
    for name in ("chapter 6", "chapter 11"):
        m = re.search(r"^%s\s+(\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)$" % name, text, re.M)
        rows[name].update(cycles=int(m[1]), ms=float(m[3]))
    s = Svg(900, 360)
    s.text(450, 28, "Chapter 11: reading the next microword ahead, on an iCE40 HX8K",
           15, "middle", weight="bold")
    names = ["chapter 6", "chapter 11", "grow's CPU"]
    fills = {"chapter 6": TASK[0], "chapter 11": TASK[1], "grow's CPU": TASK[2]}
    labels = {"chapter 6": "ch. 6", "chapter 11": "ch. 11, ahead", "grow's CPU": "grow's CPU"}

    def panel(x, title, items, vmax, ticks, fmt, note=None, cap=None):
        w, ybase, h = 240, 280, 180
        s.text(x, 70, title, 13, weight="bold")
        for t in ticks:
            y = ybase - h * t / vmax
            s.line(x, y, x + w, y, LINE, 1)
            s.text(x - 6, y + 4, fmt(t), 10, "end", MUTED)
        if cap:
            y = ybase - h * cap[0] / vmax
            s.line(x, y, x + w, y, ACCENT, 1.4, dash="4 3")
            s.text(x + 4, y - 5, cap[1], 10, "start", ACCENT)
        bw = w / len(items) - 16
        for i, (name, v, lab) in enumerate(items):
            bx = x + 8 + i * (bw + 16)
            if v is None:
                s.text(bx + bw / 2, ybase - 22, "does not", 10, "middle", MUTED)
                s.text(bx + bw / 2, ybase - 8, "fit", 10, "middle", MUTED)
            else:
                hh = h * min(v, vmax) / vmax
                s.rect(bx, ybase - hh, bw, hh, fills[name], "none", 0, 0)
                s.text(bx + bw / 2, ybase - hh - 6, lab, 11, "middle", font=MONO)
            s.text(bx + bw / 2, ybase + 16, labels[name], 10, "middle", MUTED)
        s.line(x, ybase, x + w, ybase, INK, 1.2)
        if note:
            s.text(x + w / 2, ybase + 40, note, 11, "middle", ACCENT)

    chip = rows["chapter 6"]["chip"]
    panel(70, "logic cells", [(n, rows[n]["cells"], str(rows[n]["cells"])) for n in names],
          12000, range(0, 12001, 3000), str, "grow's CPU: %d%% of the chip"
          % round(100 * rows["grow's CPU"]["cells"] / chip), (chip, "the HX8K: %d" % chip))
    panel(370, "clock, best of three seeds",
          [(n, max(rows[n]["mhz"]) if rows[n]["mhz"] else None,
            "%.1f MHz" % max(rows[n]["mhz"]) if rows[n]["mhz"] else "") for n in names],
          40, range(0, 41, 10), str, "a megahertz faster")
    a, b = rows["chapter 6"], rows["chapter 11"]
    panel(670 - 30, "the samples, at that clock",
          [(n, rows[n]["ms"], "%.1f ms" % rows[n]["ms"]) for n in names[:2]],
          120, range(0, 121, 30), str,
          "%.1f%% more cycles, %.0f%% slower" % (100 * (b["cycles"] / a["cycles"] - 1),
                                                100 * (b["ms"] / a["ms"] - 1)))
    s.text(450, 345, "from nextpnr-ice40, as chapter 11's measure/timing.out and README give them",
           11, "middle", MUTED)
    s.save("fig-readahead.svg")


def cadr():
    """Chapter 8: two dispatches of lisp.ma, through the dispatch memory to
    their targets, from micro -d's listing and the sample's .entry lines."""
    ch = os.path.join(ROOT, "ch08-dispatch")
    lst = subprocess.run([os.path.join(ch, "micro"), "-d", "build/lisp.hex"], cwd=ch,
                         capture_output=True, text=True, check=True).stdout
    words, dmem = {}, {}
    for line in lst.splitlines():
        m = re.match(r"([0-9a-f]{3})  [0-9a-f]{16}  (.*)$", line)
        if m:
            words[int(m[1], 16)] = m[2]
        m = re.match(r"\s*\.dmem ([0-9a-f]+) (\d) ([0-9a-f]+)$", line)
        if m:
            dmem[int(m[1], 16)] = (int(m[2]), int(m[3], 16))
    src = open(os.path.join(ch, "samples", "lisp.ma")).read()
    TYPE = {0: "jump", 1: "call", 2: "fall"}
    s = Svg(1000, 500)
    s.text(500, 28, "Chapter 8: a dispatch through the dispatch memory, two of lisp.ma's",
           15, "middle", weight="bold")
    xw, xm, xt = 30, 420, 610
    s.text(xw, 62, "the dispatch word", 13, weight="bold")
    s.text(xm, 62, "dispatch memory", 13, weight="bold")
    s.text(xt, 62, "where control goes", 13, weight="bold")
    y = 90
    for addr, table in [(0x098, "cartag"), (0x0c5, "fixtag")]:
        m = re.search(r"dispatch @([0-9a-f]+):(\d+):(\d+):", words[addr])
        base, width, shift = int(m[1], 16), int(m[2]), int(m[3])
        entries = dict(re.findall(r"^\.entry %s (\S+) (?:(?:jump|call|fall) )?(\w+)" % table,
                                  src, re.M))
        top = y
        s.rect(xw, y, 330, 46, "#fff1c9")
        s.text(xw + 10, y + 19, "%03x  %s" % (addr, words[addr].split("; ")[0]), 11, font=MONO)
        s.text(xw + 10, y + 36, "; dispatch %s" % table, 11, font=MONO, fill=ACCENT)
        s.text(xw, y + 68, "the result's bits %d..%d, the tag," % (shift + width - 1, shift),
               11, fill=MUTED)
        s.text(xw, y + 84, "ORed with the base %03x" % base, 11, fill=MUTED)
        s.line(xw + 330, y + 23, xm - 4, y + 23, arrow=True)
        targets, falls = {}, set()
        for k in range(1 << width):
            ty, ta = dmem[base + k]
            yy = y + k * 22
            s.rect(xm, yy, 150, 20, "#fff", rx=0)
            s.text(xm - 6, yy + 14, "%03x" % (base + k), 10, "end", MUTED, MONO)
            s.text(xm + 8, yy + 14, "%d" % k, 11, font=MONO, fill=MUTED)
            dest = addr + 1 if ty == 2 else ta
            if ty == 2:
                falls.add(dest)
            s.text(xm + 30, yy + 14, "%s %03x" % (TYPE[ty], ta) if ty != 2 else "fall", 11,
                   font=MONO, fill=ACCENT if ty == 2 else INK)
            targets.setdefault(dest, []).append((k, yy + 10))
        ty_ = y
        for dest, srcs in sorted(targets.items(), key=lambda d: min(k for k, _ in d[1])):
            keys = [k for k, _ in srcs]
            label = next((lab for key, lab in entries.items()
                          if key != "else" and int(key) in keys), entries.get("else", ""))
            if dest in falls:
                label = "the next word"
            for _, yy in srcs:
                s.path(f"M {xm + 150} {yy} C {xm + 175} {yy} {xt - 30} {ty_ + 12} {xt - 4} {ty_ + 12}",
                       MUTED, 1, arrow=False)
            s.rect(xt, ty_, 360, 34, "#fff")
            s.text(xt + 8, ty_ + 14, "%03x  %s" % (dest, label), 11, font=MONO, weight="bold")
            s.text(xt + 8, ty_ + 28, words[dest], 10, font=MONO, fill=MUTED)
            ty_ += 46
        y = top + (1 << width) * 22 + 36
    s.text(xw, 488, "jump: goto the entry's address; call: and return after the dispatch; "
           "fall: go on to the next word, as if there were no dispatch", 11, fill=MUTED)
    s.save("fig-cadr.svg")


def wired():
    """Chapter 6: grow's cpu.v, where each instruction is its own logic,
    beside micro.v, one data path that a microword drives; read from the
    Verilog, with the counts of measure/size.out and speed.out."""
    ch = os.path.join(ROOT, "ch06-hardwired")
    cpu = open(os.path.join(ch, "grow", "cpu.v")).read()
    mv = open(os.path.join(ch, "micro.v")).read()
    ops = re.findall(r"(\w+) = \d+", re.search(r"// The instruction codes\.\s*localparam(.*?);",
                                                   cpu, re.S)[1])
    fields = re.findall(r"wire\s+(?:\[\d+:\d+\])?\s*(\w+)\s*=\s*w\[(\d+)(?::(\d+))?\];", mv)
    size = open(os.path.join(ch, "measure", "size.out")).read()
    speed = open(os.path.join(ch, "measure", "speed.out")).read()
    lut = lambda name: int(re.search(r"^%s\s+(\d+)" % re.escape(name), size, re.M)[1])
    ratio = re.search(r"^all\s+\d+\s+\d+\s+([\d.]+)", speed, re.M)[1]
    s = Svg(960, 470)
    s.text(480, 28, "Chapter 6: the instruction set as the circuit, and as words in a memory",
           15, "middle", weight="bold")
    # hardwired
    x0 = 30
    s.text(x0, 64, "hardwired: grow's cpu.v", 13, weight="bold")
    s.text(x0, 80, "one case arm per instruction, every one built", 11, fill=MUTED)
    s.rect(x0, 96, 90, 34, "#fff")
    s.text(x0 + 45, 118, "code[pc]", 11, "middle", font=MONO)
    cols, bw, bh = 4, 78, 22
    gx, gy = x0 + 120, 96
    for i, op in enumerate(ops):
        x, y = gx + (i % cols) * (bw + 6), gy + (i // cols) * (bh + 5)
        s.rect(x, y, bw, bh, "#e6eefb", "none", 0, 2)
        s.text(x + bw / 2, y + 15, op, 10, "middle", font=MONO)
    rowsn = (len(ops) + cols - 1) // cols
    gbot = gy + rowsn * (bh + 5)
    s.line(x0 + 90, 113, gx - 4, 113, arrow=True)
    s.rect(gx, gbot + 12, cols * (bw + 6) - 6, 30, "#fff1c9")
    s.text(gx + (cols * (bw + 6)) / 2, gbot + 32, "case (op): keep one result", 11, "middle", font=MONO)
    s.rect(gx, gbot + 62, cols * (bw + 6) - 6, 30, "#fff")
    s.text(gx + (cols * (bw + 6)) / 2, gbot + 82, "stack, pc, sp, fp, memory", 11, "middle", font=MONO)
    s.line(gx + (cols * (bw + 6)) / 2, gbot + 42, gx + (cols * (bw + 6)) / 2, gbot + 60, arrow=True)
    s.text(x0, gbot + 120, f"{len(ops)} instructions, one clock each, / and % 32;", 12, fill=ACCENT)
    s.text(x0, gbot + 136, f"{lut('grow cpu, 32-cycle /')} LUT4 with grow's 32-cycle divider",
           12, fill=ACCENT)
    # microcoded
    x1 = 500
    s.text(x1, 64, "microcoded: micro.v", 13, weight="bold")
    s.text(x1, 80, "one data path; the instruction set is in the store", 11, fill=MUTED)
    s.rect(x1, 96, 60, 30, "#fff")
    s.text(x1 + 30, 116, "upc", 12, "middle", font=MONO)
    s.rect(x1 + 90, 96, 130, 30, "#e6eefb")
    s.text(x1 + 155, 116, "store[upc]", 12, "middle", font=MONO)
    s.line(x1 + 60, 111, x1 + 88, 111, arrow=True)
    # the word's fields, from the wires of micro.v
    wx, wy, unit = x1, 150, 440 / 64
    for name, hi, lo in fields:
        hi, lo = int(hi), int(lo or hi)
        x = wx + (63 - hi) * unit
        w = (hi - lo + 1) * unit
        s.rect(x, wy, w, 24, "#fff", rx=0)
        if w > 18:
            s.text(x + w / 2, wy + 16, name, 10, "middle", font=MONO)
    s.text(wx, wy + 40, "the microword, 64 bits, as micro.v's wires take it apart", 10, fill=MUTED)
    s.line(x1 + 155, 126, x1 + 155, wy - 2, arrow=True)
    yb = 230
    s.line(x1 + 110, wy + 48, x1 + 110, yb - 2, arrow=True)
    boxes = [(x1, "r[fa]", "#fff"), (x1 + 100, "r[fb] or konst", "#fff")]
    for bx, lab, f in boxes:
        s.rect(bx, yb, 90 if bx == x1 else 120, 30, f)
        s.text(bx + (45 if bx == x1 else 60), yb + 20, lab, 11, "middle", font=MONO)
    s.rect(x1 + 40, yb + 60, 140, 30, "#e6eefb")
    s.text(x1 + 110, yb + 80, "one ALU: res", 11, "middle", font=MONO)
    s.line(x1 + 45, yb + 30, x1 + 80, yb + 58, arrow=True)
    s.line(x1 + 160, yb + 30, x1 + 140, yb + 58, arrow=True)
    s.rect(x1, yb + 120, 110, 30, "#fff")
    s.text(x1 + 55, yb + 140, "r[dest], M", 11, "middle", font=MONO)
    s.line(x1 + 80, yb + 90, x1 + 60, yb + 118, arrow=True)
    s.rect(x1 + 150, yb + 120, 140, 30, "#fff1c9")
    s.text(x1 + 220, yb + 140, "cond: take?", 11, "middle", font=MONO)
    s.line(x1 + 140, yb + 90, x1 + 200, yb + 118, arrow=True)
    s.rect(x1 + 305, yb + 120, 145, 30, "#fff1c9")
    s.text(x1 + 377, yb + 140, "next / alt / dispatch", 10, "middle", font=MONO)
    s.line(x1 + 290, yb + 135, x1 + 303, yb + 135, arrow=True)
    s.path(f"M {x1 + 377} {yb + 150} L {x1 + 377} {yb + 166} L {x1 - 10} {yb + 166} "
           f"L {x1 - 10} 111 L {x1 - 2} 111", arrow=True)
    s.text(x1, yb + 186, f"one ALU, {lut('micro, ROM in BRAM')} LUT4 and 4 block RAMs;", 12,
           fill=ACCENT)
    s.text(x1, yb + 202, f"{ratio} microwords per instruction", 12, fill=ACCENT)
    s.text(480, 458, "LUT4 counts from Yosys, measure/size.out; microwords per instruction "
           "from measure/speed.out, over the samples", 11, "middle", MUTED)
    s.save("fig-wired.svg")


def machine_path():
    """Chapter 17: the slowest cycle of slow.ma and of mul.ma, followed
    back from the last D to change to the clock's edge, gate by gate, from
    gates -t itself (the chapter's tests/run.py), a bar of parts each."""
    import sys
    ch = os.path.join(ROOT, "ch17-machine")
    sys.path.insert(0, os.path.join(ch, "tests"))
    import run
    here = os.getcwd()
    os.chdir(ch)
    try:
        runs = [("slow.ma, cycle 2: test r1 - r2 with r1 = r2 = ffff", run.path("slow", ["r2=0xffff"], 2),
                 [(62, "the last D at 61, the fastest clock that runs right"), (66, "longest path, by hand")]),
                ("mul.ma, cycle 17: test r1; if Z", run.path("mul", ["r0=13", "r1=11"], 17),
                 [(32, "the last D at 31, the fastest clock"), (64, "longest path, by hand")])]
    finally:
        os.chdir(here)
    parts = [(r"^(clk|u\d+_.*|U\[\d+\]|nU_\d+)$", "upc"),
             (r"^(nU\d+|d\d+_\d+_\d+|row\d+|a\d\d_\d+|A\[\d+\])$", "matrix A"),
             (r"^([xy](sel.*|\d_\d+|_\d+_\d+|\[\d+\]))$", "read"),
             (r"^(yi|ya)\d+$|^Y\[", "y in"),
             (r"^(a\d+_[pt]|k\d+|s\[\d+\])$", "the adder"),
             (r"^(t[A-Z]+\d+|res_.*|res\[\d+\])$", "result"),
             (r"^(z_\d+|z|nz)$", "z"),
             (r"^(tk\d|take_\d+|take|ntake)$", "take"),
             (r"^(row\d+[TF]|b\d+_\d+|N\[\d+\])$", "matrix B"),
             (r"^D\[", "D")]
    shade = {"upc": "#d4cfc4", "matrix A": "#5f86d6", "read": "#8fb0e8", "y in": "#c9d6ef",
             "the adder": ACCENT, "result": "#e3a184", "z": "#c2659f", "take": "#3f9e86",
             "matrix B": "#5f86d6", "D": "#d4cfc4"}

    def part(w):
        for pat, name in parts:
            if re.match(pat, w):
                return name
        raise SystemExit("figures.py: no part for %s" % w)

    s = Svg(900, 330)
    s.text(450, 28, "Chapter 17: the slowest cycle, from the clock's edge to the last D, "
           "gate by gate", 15, "middle", weight="bold")
    x0, unit = 40, 11.5
    tx = lambda t: x0 + t * unit
    for t in range(0, 71, 5):
        s.line(tx(t), 50, tx(t), 292, LINE, 1)
        s.text(tx(t), 308, str(t), 11, "middle", MUTED, MONO)
    s.text(tx(70), 322, "gate delays after the edge", 11, "end", MUTED)
    y = 70
    for title, chain, marks in runs:
        s.text(x0, y, title, 12, weight="bold")
        y += 10
        segs = []
        for t, w, _ in chain:
            p = part(w)
            if segs and segs[-1][0] == p:
                segs[-1][2] = t
            else:
                segs.append([p, t, t])
        for i, (p, a, b) in enumerate(segs):
            x, wd = tx(a), (b - a + 1) * unit
            s.rect(x, y, wd, 26, shade[p], BG, 1, 0)
            name = p[-1] if p.startswith("matrix") else p
            if wd > 6.2 * len(name) + 4:
                s.text(x + wd / 2, y + 17, name, 11, "middle",
                       "#ffffff" if p in ("matrix A", "matrix B", "the adder", "z", "take") else INK)
        for j, (t, label) in enumerate(marks):
            s.line(tx(t), y - 4, tx(t), y + 50 + 14 * j, ACCENT if j == 0 else MUTED, 1.2, dash="3 3")
            s.text(tx(t) - 4, y + 50 + 14 * j, "%d: %s" % (t, label), 10, "end",
                   ACCENT if j == 0 else MUTED)
        y += 112
    s.text(x0, 322, "A and B: chapter 15's matrices; read: x = r[a], y = r[b]; "
           "y in: y, ~y or 0 into the adder", 11, fill=MUTED)
    s.save("fig-path.svg")


# Gate symbols for the schematics: each 40 wide and 30 high at (x, y),
# inputs at (x, y + 8) and (x, y + 22) (one input: y + 15), the output at
# (x + 40, y + 15).

def gate_symbol(s, kind, x, y, label=None):
    if kind in ("and", "nand"):
        s.path(f"M {x} {y} L {x + 18} {y} A 15 15 0 0 1 {x + 18} {y + 30} L {x} {y + 30} Z", INK, 1.4)
    elif kind in ("or", "nor", "xor"):
        s.path(f"M {x} {y} Q {x + 22} {y} {x + 34} {y + 15} Q {x + 22} {y + 30} {x} {y + 30} "
               f"Q {x + 9} {y + 15} {x} {y}", INK, 1.4)
        if kind == "xor":
            s.path(f"M {x - 5} {y} Q {x + 4} {y + 15} {x - 5} {y + 30}", INK, 1.4)
    elif kind in ("not", "buf"):
        s.path(f"M {x} {y} L {x + 30} {y + 15} L {x} {y + 30} Z", INK, 1.4)
    tip = {"and": 33, "nand": 33, "or": 34, "nor": 34, "xor": 34, "not": 30, "buf": 30}[kind]
    if kind in ("nand", "nor", "not"):
        s.parts.append(f'<circle cx="{x + tip + 3.5}" cy="{y + 15}" r="3.5" fill="{BG}" '
                       f'stroke="{INK}" stroke-width="1.4"/>')
        tip += 7
    s.line(x + tip, y + 15, x + 40, y + 15, INK, 1.4)
    if label:
        s.text(x + 18, y - 6, label, 11, "middle", ACCENT, MONO)


def wire(s, *pts, dot=None):
    s.path("M " + " L ".join(f"{x} {y}" for x, y in pts), INK, 1.2)
    for x, y in dot or []:
        s.parts.append(f'<circle cx="{x}" cy="{y}" r="2.6" fill="{INK}"/>')


def flipflop_schematic():
    """Chapter 16: the master-slave flip-flop, its ten gates as gen.py
    writes them: a not on D, and two gated nand latches, the master open
    while clk is 0, the slave while it is 1."""
    s = Svg(900, 330)
    s.text(450, 28, "Chapter 16: the flip-flop, ten gates: a gated latch open while clk "
           "is 0, and one open while it is 1", 15, "middle", weight="bold")
    s.rect(150, 52, 260, 222, "#f1eee6", LINE, 1, 6)
    s.rect(450, 52, 260, 222, "#f1eee6", LINE, 1, 6)
    s.text(280, 70, "master: follows D while clk is 0", 12, "middle", MUTED)
    s.text(580, 70, "slave: follows the master while clk is 1", 12, "middle", MUTED)
    # gates: (kind, x, y, name)
    G = {"nD": ("not", 90, 175), "ms": ("nand", 190, 90), "mr": ("nand", 190, 190),
         "m": ("nand", 320, 90), "mn": ("nand", 320, 190),
         "ss": ("nand", 490, 90), "sr": ("nand", 490, 190),
         "Q": ("nand", 620, 90), "Qn": ("nand", 620, 190), "nclk": ("not", 90, 280)}
    for name, (k, x, y) in G.items():
        gate_symbol(s, k, x, y, name)
    i1 = lambda g: (G[g][1], G[g][2] + 8)
    i2 = lambda g: (G[g][1], G[g][2] + 22)
    io = lambda g: (G[g][1], G[g][2] + 15)
    out = lambda g: (G[g][1] + 40, G[g][2] + 15)
    s.text(22, 103, "D", 14, font=MONO, weight="bold")
    wire(s, (36, 98), i1("ms"))
    wire(s, (60, 98), (60, io("nD")[1]), io("nD"), dot=[(60, 98)])
    wire(s, out("nD"), (150, out("nD")[1]), (150, i1("mr")[1]), i1("mr"))
    s.text(22, 299, "clk", 14, font=MONO, weight="bold")
    wire(s, (50, 295), io("nclk"))
    wire(s, (70, 295), (70, 316), (470, 316), (470, i2("sr")[1]), i2("sr"), dot=[(70, 295)])
    wire(s, (470, 230), (470, i2("ss")[1]) , i2("ss"), dot=[(470, i2("sr")[1])])
    wire(s, out("nclk"), (170, 295), (170, i2("mr")[1]), i2("mr"))
    wire(s, (170, i2("mr")[1]), (170, i2("ms")[1]), i2("ms"), dot=[(170, i2("mr")[1])])
    s.text(140, 290, "nclk", 11, fill=MUTED, font=MONO)
    for a, b, latch in (("ms", "m", "mn"), ("mr", "mn", "m"), ("ss", "Q", "Qn"), ("sr", "Qn", "Q")):
        wire(s, out(a), i1(b))
    for g, other in (("m", "mn"), ("mn", "m"), ("Q", "Qn"), ("Qn", "Q")):
        ox, oy = out(g)
        tx, ty = i2(other)
        wire(s, (ox, oy), (ox + 8, oy), (tx - 12, ty - (12 if ty < oy else -12) * 0 + (0)), (tx - 12, ty), (tx, ty),
             dot=[(ox + 8, oy)])
    wire(s, (out("m")[0] + 8, out("m")[1]), (455, out("m")[1]), (455, i1("ss")[1]), i1("ss"))
    wire(s, (out("mn")[0] + 8, out("mn")[1]), (440, out("mn")[1]), (440, i1("sr")[1]), i1("sr"))
    wire(s, (out("Q")[0] + 8, out("Q")[1]), (760, out("Q")[1]))
    wire(s, (out("Qn")[0] + 8, out("Qn")[1]), (760, out("Qn")[1]))
    s.text(768, out("Q")[1] + 5, "Q", 14, font=MONO, weight="bold")
    s.text(768, out("Qn")[1] + 5, "Qn", 14, font=MONO, weight="bold")
    s.text(780, 160, "setup 3, hold 1,", 11, "middle", MUTED)
    s.text(780, 175, "clock-to-Q 3", 11, "middle", MUTED)
    s.save("fig-flipflop.svg")


def adder_schematic():
    """Chapter 14: the full adder, two half adders and an or, and four of
    them in a ripple chain."""
    s = Svg(900, 300)
    s.text(450, 28, "Chapter 14: the full adder, two half adders and an or; four in a row "
           "make the 4-bit adder", 15, "middle", weight="bold")
    G = {"p": ("xor", 120, 60), "s": ("xor", 260, 70), "g": ("and", 120, 150),
         "t": ("and", 260, 170), "cout": ("or", 380, 160)}
    for name, (k, x, y) in G.items():
        gate_symbol(s, k, x, y, name)
    i1 = lambda g: (G[g][1], G[g][2] + 8)
    i2 = lambda g: (G[g][1], G[g][2] + 22)
    out = lambda g: (G[g][1] + 40, G[g][2] + 15)
    for name, y in (("a", 68), ("b", 82), ("cin", 240)):
        s.text(20, y + 5, name, 13, font=MONO, weight="bold")
    wire(s, (50, 68), i1("p"))
    wire(s, (50, 82), i2("p"))
    wire(s, (80, 68), (80, i1("g")[1]), i1("g"), dot=[(80, 68)])
    wire(s, (95, 82), (95, i2("g")[1]), i2("g"), dot=[(95, 82)])
    wire(s, out("p"), (200, out("p")[1]), (200, i1("s")[1]), i1("s"))
    wire(s, (200, i1("s")[1]), (200, i1("t")[1]), i1("t"), dot=[(200, i1("s")[1])])
    wire(s, (50, 240), (230, 240), (230, i2("t")[1]), i2("t"))
    wire(s, (230, i2("t")[1]), (230, i2("s")[1]), i2("s"), dot=[(230, i2("t")[1])])
    wire(s, out("g"), (340, out("g")[1]), (340, i1("cout")[1]), i1("cout"))
    wire(s, out("t"), (340, out("t")[1]), (340, i2("cout")[1]), i2("cout"))
    wire(s, out("s"), (460, out("s")[1]))
    wire(s, out("cout"), (460, out("cout")[1]))
    s.text(466, out("s")[1] + 5, "s", 13, font=MONO, weight="bold")
    s.text(466, out("cout")[1] + 5, "cout", 13, font=MONO, weight="bold")
    s.text(150, 285, "s = a ^ b ^ cin", 12, "middle", MUTED, MONO)
    s.text(370, 285, "cout = a & b | (a ^ b) & cin", 12, "middle", MUTED, MONO)
    # the chain, cout of each into cin of the next
    x0, y0 = 560, 90
    for i in range(4):
        y = y0 + (3 - i) * 0
        x = x0 + (3 - i) * 82
        s.rect(x, y, 56, 56, "#f1eee6", INK, 1.2, 4)
        s.text(x + 28, y + 33, "FA%d" % i, 12, "middle", font=MONO)
        s.line(x + 18, y - 26, x + 18, y, INK, 1.2, arrow=True)
        s.line(x + 38, y - 26, x + 38, y, INK, 1.2, arrow=True)
        s.text(x + 18, y - 30, "A%d" % i, 10, "middle", MUTED, MONO)
        s.text(x + 38, y - 30, "B%d" % i, 10, "middle", MUTED, MONO)
        s.line(x + 28, y + 56, x + 28, y + 82, INK, 1.2, arrow=True)
        s.text(x + 28, y + 96, "S%d" % i, 10, "middle", MUTED, MONO)
        s.line(x, y + 40, x - 26, y + 40, ACCENT, 1.4, arrow=True)
        s.text(x - 13, y + 54, "c%d" % (i + 1) if i < 3 else "cout", 9, "middle", ACCENT, MONO)
    s.line(x0 + 3 * 82 + 56 + 24, y0 + 40, x0 + 3 * 82 + 56, y0 + 40, ACCENT, 1.4, arrow=True)
    s.text(x0 + 3 * 82 + 70, y0 + 32, "0", 10, "middle", ACCENT, MONO)
    s.text(720, 238, "the carry ripples right to left,", 12, "middle", ACCENT)
    s.text(720, 254, "2 gates (and, or) per bit", 12, "middle", ACCENT)
    s.save("fig-adder.svg")


def mos(s, kind, cx, y, gate):
    """A transistor between (cx, y) and (cx, y + 50); its gate, named, to
    the left. A pmos has a bubble on its gate."""
    s.path(f"M {cx} {y} L {cx} {y + 12} L {cx - 12} {y + 12} M {cx - 12} {y + 38} "
           f"L {cx} {y + 38} L {cx} {y + 50}", INK, 1.2)
    s.line(cx - 12, y + 9, cx - 12, y + 41, INK, 2.2)
    s.line(cx - 19, y + 12, cx - 19, y + 38, INK, 1.6)
    lead = cx - 19
    if kind == "pmos":
        s.parts.append(f'<circle cx="{cx - 23}" cy="{y + 25}" r="3.5" fill="{BG}" '
                       f'stroke="{INK}" stroke-width="1.4"/>')
        lead = cx - 26.5
    s.line(lead, y + 25, cx - 44, y + 25, INK, 1.2)
    s.text(cx - 50, y + 29, gate, 13, "end", ACCENT, MONO, "bold")
    s.text(cx + 8, y + 29, kind, 10, "start", MUTED, MONO)


def rail(s, x1, x2, y, name):
    s.line(x1, y, x2, y, INK, 2.2)
    s.text(x1 - 6, y + 4, name, 11, "end", MUTED, MONO)


def ground(s, x, y):
    for i, w in enumerate((14, 9, 4)):
        s.line(x - w, y + 4 * i, x + w, y + 4 * i, INK, 1.4)


def cmos_schematic():
    """Chapter 18: not, nand and nor as CMOS switches."""
    s = Svg(900, 400)
    s.text(450, 28, "Chapter 18: not, nand and nor as switches. A pmos closes on 0 and "
           "pulls up to vdd; an nmos closes on 1 and pulls down to gnd", 14, "middle",
           weight="bold")
    # not
    cx = 110
    rail(s, cx - 40, cx + 30, 70, "vdd")
    wire(s, (cx, 70), (cx, 85))
    mos(s, "pmos", cx, 85, "a")
    wire(s, (cx, 135), (cx, 165))
    mos(s, "nmos", cx, 165, "a")
    wire(s, (cx, 215), (cx, 240))
    ground(s, cx, 240)
    wire(s, (cx, 150), (cx + 60, 150), dot=[(cx, 150)])
    s.text(cx + 66, 155, "y", 13, font=MONO, weight="bold")
    s.text(cx, 340, "not: 2 transistors", 13, "middle")
    # nand: two pmos in parallel, two nmos in series
    p1, p2, n = 330, 460, 400
    rail(s, p1 - 40, p2 + 20, 70, "vdd")
    for x, g in ((p1, "a"), (p2, "b")):
        wire(s, (x, 70), (x, 85))
        mos(s, "pmos", x, 85, g)
        wire(s, (x, 135), (x, 150))
    wire(s, (p1, 150), (p2, 150), (p2 + 50, 150), dot=[(n, 150), (p2, 150)])
    s.text(p2 + 56, 155, "y", 13, font=MONO, weight="bold")
    wire(s, (n, 150), (n, 165))
    mos(s, "nmos", n, 165, "a")
    wire(s, (n, 215), (n, 235), dot=[(n, 225)])
    s.text(n + 8, 229, "y.s", 11, "start", ACCENT, MONO)
    mos(s, "nmos", n, 235, "b")
    wire(s, (n, 285), (n, 300))
    ground(s, n, 300)
    s.text(n, 340, "nand: 4 transistors; up through either", 13, "middle")
    s.text(n, 358, "pmos, down only through both nmos", 13, "middle")
    # nor: two pmos in series, two nmos in parallel
    p, n1, n2 = 730, 660, 800
    rail(s, p - 40, p + 30, 70, "vdd")
    wire(s, (p, 70), (p, 85))
    mos(s, "pmos", p, 85, "a")
    wire(s, (p, 135), (p, 155), dot=[(p, 145)])
    s.text(p + 8, 149, "y.s", 11, "start", ACCENT, MONO)
    mos(s, "pmos", p, 155, "b")
    wire(s, (p, 205), (p, 220))
    wire(s, (n1, 220), (n2, 220), (n2 + 40, 220), dot=[(p, 220), (n2, 220)])
    s.text(n2 + 46, 225, "y", 13, font=MONO, weight="bold")
    for x, g in ((n1, "a"), (n2, "b")):
        wire(s, (x, 220), (x, 235))
        mos(s, "nmos", x, 235, g)
        wire(s, (x, 285), (x, 300))
    wire(s, (n1, 300), (n2, 300), dot=[(p, 300)])
    ground(s, p, 300)
    s.text(p, 340, "nor: 4 transistors; the same,", 13, "middle")
    s.text(p, 358, "with up and down swapped", 13, "middle")
    s.text(450, 388, "each is one stage, one delay; an and is a nand and a not, 6 "
           "transistors and two stages", 12, "middle", MUTED)
    s.save("fig-cmos.svg")


def machine_schematic():
    """Chapter 17: chapter 1's machine as gen.py builds it, a block per
    part with its gates for mul, and the wires between them."""
    s = Svg(900, 470)
    s.text(450, 28, "Chapter 17: chapter 1's machine in gates, its parts and their wires "
           "(gates for mul.ma)", 15, "middle", weight="bold")
    blue, warm, green = "#dfe7f7", "#f6e3d9", "#dcefe8"

    def box(x, y, w, h, title, sub, fill):
        s.rect(x, y, w, h, fill, INK, 1.2, 6)
        s.text(x + w / 2, y + h / 2 - 2, title, 13, "middle", weight="bold")
        s.text(x + w / 2, y + h / 2 + 15, sub, 11, "middle", MUTED)

    def arrow(*pts, label=None, at=0, dx=0, dy=-5, color=INK, anchor="middle"):
        d = "M " + " L ".join(f"{x} {y}" for x, y in pts)
        s.parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.4" '
                       f'marker-end="url(#a)"/>')
        if label:
            (xa, ya), (xb, yb) = pts[at], pts[at + 1]
            s.text((xa + xb) / 2 + dx, (ya + yb) / 2 + dy, label, 11, anchor, color, MONO)

    box(30, 200, 100, 70, "upc", "3 flip-flops, 32", blue)
    box(165, 200, 100, 70, "decoder", "a row line per word", blue)
    box(300, 70, 150, 120, "matrix A", "bits 15..31 of the word", blue)
    box(300, 290, 150, 90, "matrix B", "take ? alt : next", blue)
    s.text(375, 212, "control store: 40", 11, "middle", MUTED)
    box(560, 60, 160, 90, "registers", "r0..r7, 128 flip-flops, 1825", warm)
    box(560, 200, 160, 60, "read", "x = r[a], y = r[b]; 510", warm)
    box(760, 200, 115, 60, "ALU", "ripple adder; 492", warm)
    box(760, 310, 115, 55, "flags", "z n c", green)
    box(560, 310, 160, 55, "cond", "take; flags and cond 60", green)
    arrow((130, 235), (165, 235))
    arrow((265, 220), (282, 220), (282, 130), (300, 130), label="rows", at=1, dx=-14, dy=0)
    arrow((265, 250), (282, 250), (282, 335), (300, 335))
    arrow((300, 360), (80, 360), (80, 270), label="N, the next upc", at=0, dy=16)
    arrow((450, 92), (560, 92), label="dest, we", at=0)
    arrow((450, 125), (520, 125), (520, 222), (560, 222), label="a, b", at=0)
    arrow((450, 172), (500, 172), (500, 182), (817, 182), (817, 200), label="alu", at=2, dx=-80)
    arrow((450, 182), (480, 182), (480, 330), (560, 330), label="cond", at=2)
    arrow((640, 150), (640, 200))
    arrow((720, 230), (760, 230), label="x y", at=0)
    arrow((875, 220), (890, 220), (890, 110), (720, 110), label="res", at=1, dx=-14, dy=0)
    arrow((817, 260), (817, 310))
    arrow((760, 338), (720, 338))
    arrow((560, 352), (450, 352), label="take", at=0, dy=14, color=ACCENT)
    s.text(450, 420, "On every rising edge of clk, upc takes N and the register named by "
           "dest takes res,", 12, "middle", MUTED)
    s.text(450, 437, "so one micro-instruction is one clock period: the time from upc "
           "through all of it, round to the D of a flip-flop.", 12, "middle", MUTED)
    s.text(450, 454, "The data path, 2887 gates, is the same for every program; "
           "only the control store and upc follow the program.", 12, "middle", MUTED)
    s.save("fig-machine.svg")


if __name__ == "__main__":
    matrix()
    formats()
    dispatch()
    sharing()
    diodes()
    decoding()
    ripple()
    setup_hold()
    wired()
    cadr()
    readahead()
    machine_path()
    adder_schematic()
    flipflop_schematic()
    machine_schematic()
    cmos_schematic()
    ws2812()
