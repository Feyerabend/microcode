// test-trace.mjs: the stepper's reading of a trace (trace.js) against the
// machine. For every example, every line of micro -t must be read as a
// step, one for each cycle; and where the machine prints its registers at
// the end (the examples without a program), the registers the stepper
// rebuilds from the trace must be those.

import { readFileSync } from "node:fs";
import { execFileSync, spawnSync } from "node:child_process";
import { parseTrace, replay, fields } from "./trace.js";

const demos = JSON.parse(execFileSync("python3", ["-c",
  "import json, build; print(json.dumps([dict(args=d['args'], init=d['init'], name=d['name']) for d in build.DEMOS]))"]));
let bad = 0;
for (const d of demos) {
  const p = spawnSync("../ch10-dandelion/micro", ["-t", ...d.args], { encoding: "latin1" });
  const { steps, rest } = parseTrace(p.stderr);
  const cycles = steps.length ? steps[steps.length - 1].cycle : 0;
  const traceLike = rest.filter((l) => /^\s*\d+ \d [0-9a-f]{3}  /.test(l));
  if (steps.length !== cycles || traceLike.length) {
    console.log(`FAIL ${d.name}: ${steps.length} steps for ${cycles} cycles, ${traceLike.length} lines not read`);
    bad++;
  }
  const regs = p.stdout.match(/^r0=.*$/m);
  if (regs) {
    const last = replay(steps, d.init)[steps.length - 1];
    const mine = [...last.shared, ...last.bank].map((v, i) => `r${i}=${v.toString(16).padStart(8, "0")}`).join(" ");
    if (mine !== regs[0]) { console.log(`FAIL ${d.name}: registers\n  ${mine}\n  ${regs[0]}`); bad++; }
  }
}
const f = Object.fromEntries(fields("9001400040000000"));
if (f.alu !== "9 ZERO" || f.dest !== "r2" || f.we !== 1) { console.log("FAIL fields", f); bad++; }
console.log(`trace: ${demos.length - bad} of ${demos.length} examples read back as the machine ran them`);
process.exitCode = bad ? 1 : 0;
