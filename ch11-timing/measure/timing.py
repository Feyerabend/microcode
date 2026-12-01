#!/usr/bin/env python3
"""
The table in the README: real clock rates, from place and route.

Each circuit is synthesised by Yosys for an iCE40 and placed and routed by
nextpnr-ice40 on the largest iCE40, the HX8K (7680 logic cells, 32 block
RAMs), with three seeds, since placement varies. nextpnr's timing analysis
gives the highest clock each layout allows. As in chapter 6, every memory
is cut to 16 words and the control store to 256, holding the interpreter.

  chapter 6     ../ch06-hardwired/micro.v: one microword a clock, read,
                run and its successor chosen in the same cycle
  chapter 11    micro.v: both successors read ahead, from two copies
  grow's CPU    grow/cpu.v with its 32-cycle divider: does it fit?

Then each machine's time for the samples: cycles / clock rate.

It also writes measure/path.out: for each run that fits, nextpnr's
critical path report for the clock, its start, its end, the delay of
each step, and the total split into logic and routing.

    python3 measure/timing.py      (from the chapter folder; it runs make
                                    here and in chapter 6 if needed; needs
                                    Yosys and nextpnr-ice40, minutes)
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHAPTER = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(CHAPTER, "grow"))
from size import fit                                    # noqa: E402
from build import div                                   # noqa: E402
sys.path.insert(0, CHAPTER)
from vrun import split                                  # noqa: E402

SEEDS = [1, 2, 3]


def micro(path, work):
    """micro.v with 16 words of M and its microprogram in 256 words of
    control store (in both copies, where there are two)."""
    v = open(path).read()
    v = v.replace("parameter STORE = 1024", "parameter STORE = 256")
    v = v.replace("parameter MBITS = 17", "parameter MBITS = 4")
    words, dispatch, _ = split(os.path.join(CHAPTER, "build", "interp.hex"))
    s, d = os.path.join(work, "s.hex"), os.path.join(work, "d.hex")
    open(s, "w").writelines(f"{w:016x}\n" for w in words + [0] * (256 - len(words)))
    open(d, "w").writelines(f"{a:03x}\n" for a in dispatch)
    init = f'    initial $readmemh("{s}", store);\n    initial $readmemh("{d}", dispatch);\n'
    if "store_b" in v:
        init += f'    initial $readmemh("{s}", store_b);\n'
    return v.replace("    reg [31:0] M        [0:(1 << MBITS)-1];",
                     "    reg [31:0] M        [0:(1 << MBITS)-1];\n" + init)


def local(line):
    """A report line without this machine's paths: Yosys's own cell
    libraries as yosys/..., the designs written to the temporary folder by
    their names alone."""
    line = re.sub(r"/\S*/share/yosys/", "yosys/", line)
    return re.sub(r"(?<!\S)/\S*/([^/\s]+\.v:)", r"\1", line)


def critical(log, name, seed):
    """nextpnr's report of the critical path for the clock (posedge to
    posedge), from its heading to its 'ns logic, ns routing' line, with
    the 'Info: ' prefixes dropped. Stops loudly if the log has none."""
    lines = [local(l[6:] if l.startswith("Info: ") else l) for l in log.splitlines()]
    for i, line in enumerate(lines):
        if line.startswith("Critical path report for clock") and "posedge -> posedge" in line:
            for j in range(i + 1, len(lines)):
                m = re.search(r"([\d.]+) ns logic, ([\d.]+) ns routing", lines[j])
                if m:
                    return lines[i:j + 1], float(m[1]), float(m[2])
    sys.exit(f"{name}, seed {seed}: no critical path report in nextpnr's log:\n"
             + "\n".join(lines[-40:]))


def place(verilog, top, work, name):
    src, js = os.path.join(work, name + ".v"), os.path.join(work, name + ".json")
    open(src, "w").write(verilog)
    subprocess.run(["yosys", "-q", "-p", f"read_verilog -sv {src}; synth_ice40 -top {top} -json {js}"],
                   check=True, capture_output=True)
    results = []
    for seed in SEEDS:
        p = subprocess.run(["nextpnr-ice40", "--hx8k", "--package", "ct256", "--json", js,
                            "--asc", os.path.join(work, f"{name}-{seed}.asc"),
                            "--freq", "10", "--seed", str(seed)],
                           capture_output=True, text=True)
        log = p.stderr + p.stdout
        cells = re.search(r"ICESTORM_LC:\s+(\d+)/\s*(\d+)", log)
        rams = re.search(r"ICESTORM_RAM:\s+(\d+)/", log)
        mhz = re.findall(r"Max frequency for clock '[^']*': ([\d.]+) MHz", log)
        results.append((int(cells[1]) if cells else None, int(rams[1]) if rams else None,
                        float(mhz[-1]) if p.returncode == 0 and mhz else None,
                        critical(log, name, seed) if p.returncode == 0 else None))
        if p.returncode != 0:
            break                           # does not fit: no need for more seeds
    return results


def cycles(hexfile, args):
    total = 0
    for name in sorted(f[:-4] for f in os.listdir(os.path.join(CHAPTER, "macro/samples"))
                       if f.endswith(".asm")):
        vm = os.path.join("build", f"samples-{name}.vm")
        subprocess.run([sys.executable, "asm.py", f"samples/{name}.asm", os.path.join("..", vm)],
                       cwd=os.path.join(CHAPTER, "macro"), check=True)
        p = subprocess.run([*args, hexfile, vm], capture_output=True, text=True,
                           cwd=CHAPTER, stdin=subprocess.DEVNULL)
        total += int(re.search(r"^(\d+) cycles", p.stderr, re.M)[1])
    return total


def need():
    """Build what the run needs if it is missing, and check for the tools,
    before minutes of placing."""
    for folder, files in ((CHAPTER, ("build/interp.hex", "micro")),
                          (os.path.join(CHAPTER, "..", "ch06-hardwired"), ("micro",))):
        if not all(os.path.exists(os.path.join(folder, f)) for f in files):
            print(f"building {os.path.relpath(folder, CHAPTER)}: make", file=sys.stderr)
            if subprocess.run(["make", "-C", folder], stdout=sys.stderr).returncode:
                sys.exit(f"make in {os.path.relpath(folder, CHAPTER)} failed; "
                         "it needs a C compiler and Python 3")
    tools = [t for t in ("yosys", "nextpnr-ice40") if not shutil.which(t)]
    if tools:
        sys.exit("not on the PATH: " + ", ".join(tools))


def main():
    need()
    with tempfile.TemporaryDirectory() as work:
        rows = [("chapter 6", place(micro(os.path.join(CHAPTER, "..", "ch06-hardwired", "micro.v"), work),
                                    "micro", work, "ch06")),
                ("chapter 11", place(micro(os.path.join(CHAPTER, "micro.v"), work), "micro", work, "ch11"))]
        cpu = open(os.path.join(CHAPTER, "grow", "cpu.v")).read()
        tb = open(os.path.join(CHAPTER, "grow", "tb.v")).read()
        rows.append(("grow's CPU", place(fit(div(cpu, tb)[0]), "cpu", work, "cpu")))
    print(f"{'':12} {'logic cells':>12} {'BRAM':>5} {'MHz, seeds ' + ','.join(map(str, SEEDS)):>24}")
    best = {}
    for name, res in rows:
        cells, rams = res[0][:2]
        mhz = [r[2] for r in res]
        text = "  ".join(f"{m:.1f}" if m else "does not fit" for m in mhz)
        print(f"{name:12} {str(cells) + '/7680':>12} {rams if rams is not None else '-':>5} {text:>24}")
        if all(mhz):
            best[name] = max(mhz)
    with open(os.path.join(HERE, "path.out"), "w") as f:
        for name, res in rows:
            for seed, r in zip(SEEDS, res):
                if r[3]:
                    report, logic, routing = r[3]
                    f.write(f"== {name}, seed {seed}: {r[2]:.1f} MHz, a period of {1000 / r[2]:.1f} ns;"
                            f" path {logic + routing:.1f} ns = {logic:.1f} logic + {routing:.1f} routing\n")
                    f.write("\n".join(report) + "\n\n")
    ch06 = cycles("build/interp.hex", [os.path.join(CHAPTER, "..", "ch06-hardwired", "micro"), "-s"])
    ch11 = cycles("build/interp.hex", ["./micro", "-s"])
    print()
    print(f"{'':12} {'cycles, samples':>16} {'best MHz':>9} {'time, ms':>9}")
    for name, n in [("chapter 6", ch06), ("chapter 11", ch11)]:
        print(f"{name:12} {n:>16} {best[name]:>9.1f} {n / best[name] / 1000:>9.1f}")


if __name__ == "__main__":
    main()
