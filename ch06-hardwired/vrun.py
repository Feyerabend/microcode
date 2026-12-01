#!/usr/bin/env python3
"""
Run a .vm file on micro.v, in simulation, with a microprogram, as if the
circuit were a machine like the others: the program's output goes to
standard output, a trap message to standard error, and the exit status
is the specification's. So grow's conform.py can test the circuit, as
grow/ch24-metal's vrun.py lets it test grow's.

A damaged program file is reported exactly as micro.c reports it, before
any simulation starts.

    usage: vrun.py [-c] interp.hex program.vm

-c also prints the number of cycles, on standard error.
"""

import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "macro"))
import vmfile                                       # noqa: E402


def split(interp):
    """The assembled microprogram: (words, dispatch, {address: data})."""
    words, dispatch, data = [], [], {}
    for line in open(interp):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("d "):
            dispatch.append(int(line[2:], 16))
        elif line.startswith("m "):
            a, v = line[2:].split()
            data[int(a, 16)] = int(v, 16)
        else:
            words.append(int(line, 16))
    return words, dispatch, data


def main():
    args = sys.argv[1:]
    cycles = args[:1] == ["-c"]
    if cycles:
        args = args[1:]
    if len(args) != 2:
        sys.exit("usage: vrun.py [-c] interp.hex program.vm")
    interp, path = args
    try:
        code = vmfile.read(path)
    except OSError:
        print(f"{path}: cannot open", file=sys.stderr)
        sys.exit(2)
    except vmfile.FormatError as e:
        print(f"{path}: {e}", file=sys.stderr)
        sys.exit(2)
    words, dispatch, data = split(interp)
    with tempfile.TemporaryDirectory() as work:
        s, d, m = (os.path.join(work, f) for f in ("s.hex", "d.hex", "m.hex"))
        with open(s, "w") as f:
            f.writelines(f"{w:016x}\n" for w in words + [0] * (1024 - len(words)))
        with open(d, "w") as f:
            f.writelines(f"{a:03x}\n" for a in dispatch)
        with open(m, "w") as f:
            f.writelines(f"{w & 0xffffffff:08x}\n" for w in code)
            for a, v in sorted(data.items()):
                f.write(f"@{a:x}\n{v:08x}\n")
        p = subprocess.run(["vvp", "-n", os.path.join(HERE, "sim"),
                            f"+store={s}", f"+dispatch={d}", f"+memory={m}",
                            f"+length={len(code)}"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    sys.stdout.buffer.write(p.stdout)
    sys.stdout.buffer.flush()
    status = 3
    for line in p.stderr.decode("latin-1").splitlines(keepends=True):
        m = re.fullmatch(r"(status|cycles) (\d+)\n?", line)
        if m and m[1] == "status":
            status = int(m[2])
        elif m and not cycles:
            continue
        elif re.match(r"VCD info|WARNING: .*readmem", line):
            continue
        else:
            sys.stderr.write(line)
    sys.exit(status)


if __name__ == "__main__":
    main()
