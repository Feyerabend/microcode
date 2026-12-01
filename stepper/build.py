#!/usr/bin/env python3
"""
Make the stepper: demos.js (the machine and the examples, as base64) and
index.html, one file with everything in it, which opens from disk. Its
source is page.html, with app.js, trace.js and wasi.js beside it; that
page needs a web server, since a browser will not load scripts from disk
as modules.

    python3 build.py          (from stepper/, after make has assembled the examples)

Each example names the files it needs, as micro's command line names
them, and the registers the host sets before the first cycle (the trace
shows only what each cycle writes).
"""
import base64
import json
import re
import struct

def b64(path):
    return base64.b64encode(open(path, "rb").read()).decode()

def vm_length(path):
    return struct.unpack_from("<I", open(path, "rb").read(), 4)[0]

def image_regs(path, fn):
    text = open(path).read()
    main = int(re.search(rf"^fn {fn.upper()} ([0-9a-f]+)$", text, re.M)[1], 16)
    heap = int(re.search(r"^heap ([0-9a-f]+)$", text, re.M)[1], 16)
    return {0: main, 1: heap}

DEMOS = [
    dict(name="Chapter 1: multiplying, 13 x 11",
         about="Wilkes's idea: the microprogram is the program. r2 <- r0 * r1 by shifting "
               "and adding, as in chapter 1 (assembled for this machine's 64-bit words).",
         args=["build/mul.hex", "r0=13", "r1=11"], files=["build/mul.hex"],
         init={0: 13, 1: 11}),
    dict(name="Chapter 2: dividing, 100 / 7",
         about="Chapter 2's division by shifting and subtracting: r2 is the quotient, r3 the remainder.",
         args=["build/div.hex", "r0=100", "r1=7"], files=["build/div.hex"],
         init={0: 100, 1: 7}),
    dict(name="Chapters 4-5: PUSH 40, PUSH 2, ADD, EMIT",
         about="The microprogram as an interpreter: each instruction of Growing a Machine's "
               "stack machine is fetched and dispatched, and runs as a few microwords and "
               "micro-subroutines. It writes '*'.",
         args=["build/interp.hex", "build/star.vm"], files=["build/interp.hex", "build/star.vm"],
         init={0: vm_length("build/star.vm")}),
    dict(name="Chapter 5: a trap, 7 / 0",
         about="The specification's checks are microcode too: a division by zero goes to a "
               "trap, which writes its message to standard error and halts with status 1.",
         args=["build/interp.hex", "build/divzero.vm"], files=["build/interp.hex", "build/divzero.vm"],
         init={0: vm_length("build/divzero.vm")}),
    dict(name="Chapter 7: the Alto's display takes over",
         about="With a display at the Alto's timing (-P 5 -L 224), the line task (1) and the data "
               "task (2) take the processor whenever the emulator gives it up with '; task'.",
         args=["-P", "5", "-L", "224", "build/interp.hex", "build/star.vm"],
         files=["build/interp.hex", "build/star.vm"], init={0: vm_length("build/star.vm")}),
    dict(name="Chapter 10: the Dandelion's rounds",
         about="Rounds of five clicks of three cycles (-R): click 4 is the display's, and its "
               "task (3) only gives the controller each line's address, since the controller "
               "reads the bitmap itself (-H).",
         args=["-R", "-H", "-P", "5", "-L", "224", "build/interp.hex", "build/star.vm"],
         files=["build/interp.hex", "build/star.vm"], init={0: vm_length("build/star.vm")}),
    dict(name="Chapter 8: Lisp, (- 5 (+ 100 -300))",
         about="Lantern's own bytecode, compiled by Lantern, in microcode: every instruction is a "
               "dispatch on a byte, and the type checks are dispatches on the tag.",
         args=["build/lisp.hex", "build/image.lm", "test-negative"],
         files=["build/lisp.hex", "build/image.lm"],
         init=image_regs("build/image.lm", "test-negative")),
]

def main():
    out = []
    for d in DEMOS:
        e = {k: v for k, v in d.items() if k != "files"}
        e["files"] = {p: b64(p) for p in d["files"]}
        e["hex"] = d["files"][0]
        out.append(e)
    js = ("// demos.js: made by build.py: the machine and the examples, as base64.\n"
          f"export const WASM = \"{b64('micro.wasm')}\";\n"
          f"export const DEMOS = {json.dumps(out)};\n")
    open("demos.js", "w").write(js)
    # One file: the page, with its three modules made into one script.
    def strip(text):
        text = re.sub(r"^import .*?;\n", "", text, flags=re.M)
        return re.sub(r"^export ", "", text, flags=re.M)
    script = "\n".join(strip(open(f).read()) for f in ["wasi.js", "demos.js", "trace.js", "app.js"])
    # A plain script, not a module: a page opened from disk runs it in every
    # browser. Wrapped in a function, so that its names stay its own; the
    # tests (test-page.mjs) reach in through __STEPPER_TEST__. Errors are
    # caught by a small script before it, so that even one that stops the
    # big script from being read at all is shown on the page.
    catcher = ("<script>\nfunction stepperFailed(m) { var p = document.getElementById('about');"
               " if (p) { p.style.color = '#b5532c'; p.textContent = 'The stepper stopped: ' + m; } }\n"
               "window.addEventListener('error', function (e) { stepperFailed(e.message); });\n"
               "window.addEventListener('unhandledrejection', function (e) {"
               " stepperFailed(e.reason && e.reason.message || e.reason); });\n</script>\n")
    hook = ("\nif (globalThis.__STEPPER_TEST__) globalThis.__stepper ="
            " { load, show, DEMOS, get state() { return state; } };")
    page = open("page.html").read()
    page = re.sub(r'<p id="about">.*?</p>', '<p id="about">Loading the machine…</p>', page)
    page = page.replace(
        '<script type="module" src="app.js"></script>',
        catcher + "<script>\n(function () {\n" + script + hook + "\n})();\n</script>")
    open("index.html", "w").write(page)
    print(f"build.py: index.html, {len(page)} bytes, {len(DEMOS)} examples")

if __name__ == "__main__":
    main()
