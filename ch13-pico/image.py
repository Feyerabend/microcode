#!/usr/bin/env python3
"""
Write build/image.c: what the firmware has instead of files.

The microprograms (build/interp.hex and build/mul.hex, from masm.py) as
arrays of words, dispatch entries and data, and the sample programs of
Growing a Machine (build/*.vm) as arrays of code, each with what it must
print and what the host's machine counted for it: its micro-cycles and
its macro instructions. The chip has to come out with the same.

    python3 image.py build/image.c      (from the chapter folder, after make)
"""
import os
import re
import struct
import subprocess
import sys

SAMPLES = sorted(f[:-4] for f in os.listdir("macro/samples") if f.endswith(".asm"))


def image(path):
    words, disp, data = [], [], []
    for line in open(path):
        line = line.split("#")[0].strip()
        if not line:
            continue
        if line.startswith("m "):
            a, w = line[2:].split()
            data.append((int(a, 16), int(w, 16)))
        elif line.startswith("d "):
            disp.append(int(line[2:], 16))
        else:
            words.append(int(line, 16))
    return words, disp, data


def counts(args):
    p = subprocess.run(["./micro", "-s"] + args, capture_output=True,
                       stdin=subprocess.DEVNULL)
    m = re.search(rb"(\d+) cycles, (\d+) instructions", p.stderr)
    return p.returncode, p.stdout, int(m[1]), int(m[2])


def c_string(b):
    return '"' + "".join(chr(c) if 32 <= c < 127 and c not in b'"\\' else f"\\{c:03o}"
                         for c in b) + '"'


def microprogram(out, name, path):
    words, disp, data = image(path)
    out.append(f"static const uint64_t {name}_words[] = {{")
    out += [f"    0x{w:016x}ull," for w in words]
    out.append("};")
    out.append(f"static const uint16_t {name}_dispatch[] = {{ " +
               ", ".join(str(d) for d in disp or [0]) + " };")
    out.append(f"static const uint32_t {name}_data[][2] = {{")
    out += [f"    {{ {a}, 0x{w:08x} }}," for a, w in data or [(0, 0)]]
    out.append("};")
    out.append(f"const struct microprogram {name} = {{ \"{name}\", {name}_words, "
               f"{len(words)}, {name}_dispatch, {len(disp)}, {name}_data, {len(data)} }};")
    out.append("")


def main():
    out = ["/* Made by image.py from the chapter's build: do not edit. */",
           '#include "image.h"', ""]
    microprogram(out, "interp", "build/interp.hex")
    microprogram(out, "mul", "build/mul.hex")
    entries = []
    for name in SAMPLES:
        vm = f"build/{name}.vm"
        raw = open(vm, "rb").read()
        n = struct.unpack("<i", raw[4:8])[0]
        code = struct.unpack(f"<{n}I", raw[8:8 + 4 * n])
        status, printed, cyc, ins = counts(["build/interp.hex", vm])
        cname = name.replace("-", "_")
        out.append(f"static const uint32_t {cname}_code[] = {{")
        for i in range(0, n, 8):
            out.append("    " + " ".join(f"0x{w:08x}," for w in code[i:i + 8]))
        out.append("};")
        entries.append(f'    {{ "{name}", &interp, {cname}_code, {n}, {{ 0 }}, '
                       f'{c_string(printed)}, {len(printed)}, {status}, {cyc}ul, {ins}ul }},')
    # Chapter 1's multiplication: no program, 13 and 11 in r0 and r1, the
    # product in r2; it prints nothing.
    status, printed, cyc, ins = counts(["build/mul.hex", "r0=13", "r1=11"])
    entries.append(f'    {{ "mul 13 x 11", &mul, 0, 0, {{ 13, 11 }}, "", 0, {status}, {cyc}ul, {ins}ul }},')
    out.append("const struct program programs[] = {")
    out += entries
    out.append("};")
    out.append(f"const int nprograms = {len(entries)};")
    with open(sys.argv[1], "w") as f:
        f.write("\n".join(out) + "\n")


main()
