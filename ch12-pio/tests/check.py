#!/usr/bin/env python3
"""
The simulated PIO against what each program says it does.

  ws2812     the Pico SDK's own program: the colour 0xa50f3c must come out
             as 24 bits, top first, each 10 cycles: a 1 is 6 high and 4
             low, a 0 is 3 high and 7 low, as its comments give T1, T2, T3;
             and the line must stay low once the FIFO is empty
  multiply   13 x 11 and 255 x 255, counted by the second machine and read
             out by exec, must be 143 and 65025, as must the edges seen
  stream     the pin must be up 4 cycles and down 2, from the instructions
             the CPU wrote, and the CPU must read back the 5 it had set

    python3 tests/check.py      (from the chapter folder, after make)
"""
import subprocess
import sys


def run(script):
    return subprocess.run(["./pio", script], capture_output=True, text=True, check=True).stdout


bad = 0


def check(name, ok, detail=""):
    global bad
    if not ok:
        print(f"FAIL {name} {detail}")
        bad += 1


# ws2812: decode the trace of pin 2
levels = "".join(line.split()[1] for line in run("run/ws2812.pio-run").splitlines())
i = levels.index("1")
bits, timing_ok = [], True
for _ in range(24):
    hi = len(levels[i:]) - len(levels[i:].lstrip("1"))
    lo = len(levels[i + hi:]) - len(levels[i + hi:].lstrip("0"))
    if (hi, lo) == (6, 4):
        bits.append(1)
    elif (hi, lo) == (3, 7):
        bits.append(0)
    elif i + hi + lo == len(levels) and hi in (3, 6):
        bits.append(1 if hi == 6 else 0)        # the last bit: low to the end
    else:
        bits.append(None)
        timing_ok = False
    i += hi + lo
value = sum(b << (23 - k) for k, b in enumerate(bits) if b is not None)
check("ws2812", timing_ok and value == 0xa50f3c and "1" not in levels[i:], f"{bits} {value:#x}")

# multiply
out = run("run/multiply.pio-run").split()
check("multiply", out.count("143") == 2 and out.count("65025") == 2, " ".join(out))

# stream
lines = run("run/stream.pio-run").splitlines()
pin = "".join(line.split()[1] for line in lines if not line.startswith("rx"))
check("stream", pin.startswith("01111100") and "rx 0 5" in lines, pin)

print(f"pio: {3 - bad} of 3 programs do what they say")
sys.exit(1 if bad else 0)
