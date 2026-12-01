#!/usr/bin/env python3
"""
The size table in the book (chapter 6): grow's hardwired CPU and this chapter's
microcoded machine, synthesised by Yosys for an iCE40, as exercise 24.3
of Growing a Machine does (grow/size.py, copied with grow/build.py).

Both are measured with memories of 16 words, so that they fit and can be
compared; what is left is the logic of the machine itself. The micro-
machine is measured with its microprogram in the control store, cut to
256 words (it needs 219), three ways:

  micro, ROM in BRAM   the control store and the dispatch table in the
                       iCE40's block RAMs, as Yosys chooses
  micro, ROM as logic  the same, with -nobram: the microprogram becomes
                       LUTs, as a PLA would make it
  micro, writable      the control store and dispatch table written
                       from outside, through a port: a writable control
                       store, as the CADR had, in block RAM

For each: LUT4s, carry cells, flip-flops, block RAMs, and the longest
path in cells (Yosys's ltp -noff), a rough measure of the clock period.

    python3 measure/size.py      (from the chapter folder, after make;
                                  needs Yosys, and takes minutes)
"""
import os
import re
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


def synthesise(verilog, top, work, nobram=False):
    source = os.path.join(work, top + ".v")
    open(source, "w").write(verilog)
    stat, ltp = os.path.join(work, top + ".stat"), os.path.join(work, top + ".ltp")
    flags = " -nobram" if nobram else ""
    subprocess.run(["yosys", "-q", "-p",
                    f"read_verilog -sv {source}; synth_ice40{flags} -top {top}; "
                    f"tee -q -o {stat} stat; tee -q -o {ltp} ltp -noff"],
                   check=True, capture_output=True)
    text = open(stat).read()

    def count(cell):
        return sum(int(n) for n in re.findall(r"^\s*(\d+)\s+" + cell + r"\s*$", text, re.M))
    flops = count(r"SB_DFF\w*")
    levels = re.search(r"Longest topological path in \S+ \(length=(\d+)\)", open(ltp).read())
    return (count("SB_LUT4"), count("SB_CARRY"), flops, count(r"SB_RAM40_4K\w*"),
            int(levels.group(1)) if levels else 0)


def micro(work, rom):
    """micro.v with 16 words of M, 256 of control store, and, if rom,
    the microprogram in it."""
    v = open(os.path.join(CHAPTER, "micro.v")).read()
    v = v.replace("parameter STORE = 1024", "parameter STORE = 256")
    v = v.replace("parameter MBITS = 17", "parameter MBITS = 4")
    if rom:
        words, dispatch, _ = split(os.path.join(CHAPTER, "build", "interp.hex"))
        s, d = os.path.join(work, "s.hex"), os.path.join(work, "d.hex")
        open(s, "w").writelines(f"{w:016x}\n" for w in words + [0] * (256 - len(words)))
        open(d, "w").writelines(f"{a:03x}\n" for a in dispatch)
        v = v.replace("    reg [31:0] M        [0:(1 << MBITS)-1];",
                      "    reg [31:0] M        [0:(1 << MBITS)-1];\n"
                      f'    initial $readmemh("{s}", store);\n'
                      f'    initial $readmemh("{d}", dispatch);')
    else:
        # The contents come from outside, through a port, as grow's fit()
        # gives cpu.v a port to write its code.
        v = v.replace("    input  wire [31:0] code_len,    // put in r0 at reset\n",
                      "    input  wire [31:0] code_len,    // put in r0 at reset\n"
                      "    input  wire        store_write,\n"
                      "    input  wire  [7:0] store_address,\n"
                      "    input  wire [63:0] store_word,\n"
                      "    input  wire  [9:0] dispatch_word,\n")
        v = v.replace("    always @(posedge clock) begin\n        out_valid <= 0;\n",
                      "    always @(posedge clock) begin\n        out_valid <= 0;\n"
                      "        if (store_write) begin\n"
                      "            store[store_address] <= store_word;\n"
                      "            dispatch[store_address[5:0]] <= dispatch_word;\n"
                      "        end\n")
    return v


def main():
    rows = []
    with tempfile.TemporaryDirectory() as work:
        cpu = open(os.path.join(CHAPTER, "grow", "cpu.v")).read()
        tb = open(os.path.join(CHAPTER, "grow", "tb.v")).read()
        rows.append(("grow cpu, / and %", synthesise(fit(cpu), "cpu", work)))
        rows.append(("grow cpu, 32-cycle /", synthesise(fit(div(cpu, tb)[0]), "cpu", work)))
        rows.append(("micro, ROM in BRAM", synthesise(micro(work, True), "micro", work)))
        rows.append(("micro, ROM as logic", synthesise(micro(work, True), "micro", work, True)))
        rows.append(("micro, writable", synthesise(micro(work, False), "micro", work)))
    print(f"{'':22} {'LUT4':>6} {'carry':>6} {'flops':>6} {'BRAM':>5} {'levels':>7}")
    for name, (lut, carry, flops, bram, levels) in rows:
        print(f"{name:22} {lut:6} {carry:6} {flops:6} {bram:5} {levels:7}")


if __name__ == "__main__":
    main()
