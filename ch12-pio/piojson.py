#!/usr/bin/env python3
"""
pioasm's JSON output (pioasm -o json) as the plain program file pio.c
reads: for each program, its name, its wrap, its side-set, and its words.
pioasm 2.3 gives each word its disassembly too, kept as a comment; 2.2
gives the word alone.

    python3 piojson.py program.json program.piohex
"""
import json
import sys

def main(src, dest):
    d = json.load(open(src))
    with open(dest, "w") as f:
        f.write(f"# {dest}: from {src}, by piojson.py\n")
        for p in d["programs"]:
            ss = p["sideset"] or {"size": 0, "optional": False, "pindirs": False}
            f.write(f"program {p['name']}\n")
            f.write(f"wrap {p['wrapTarget']} {p['wrap']}\n")
            f.write(f"sideset {ss['size']} {int(ss['optional'])} {int(ss['pindirs'])}\n")
            for i in p["instructions"]:
                text = i.get("instruction")
                f.write(f"{i['hex'].lower()}     # {text}\n" if text else f"{i['hex'].lower()}\n")

if __name__ == "__main__":
    main(*sys.argv[1:])
