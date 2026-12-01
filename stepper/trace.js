// trace.js: what the stepper knows about the machine, apart from the page:
// the fields of a microword, and the trace of micro -t, read back into
// steps and registers. tests/trace.mjs holds it to the native machine.

// ---- the microword ----------------------------------------------------------

export const ALU = ["A", "B", "ADD", "SUB", "AND", "OR", "XOR", "SHL", "SHR", "ZERO", "INC", "DEC", "NOT"];
const MEM = ["none", "read M[A]", "write M[A] <- B", "out / io"];
const COND = ["never", "Z", "NZ", "C", "NC", "N", "NN", "LT", "GE", "dispatch", "call", "ret",
              "V", "NV", "?", "halt"];

export function fields(hex) {
  const w = BigInt("0x" + hex);
  const f = (hi, lo) => Number((w >> BigInt(lo)) & ((1n << BigInt(hi - lo + 1)) - 1n));
  let konst = f(18, 0);
  if (konst & 0x40000) konst -= 0x80000;
  return [
    ["alu", `${f(63, 60)} ${ALU[f(63, 60)] || "?"}`],
    ["a", `r${f(59, 56)}`],
    ["b", f(51, 51) ? "(the constant)" : `r${f(55, 52)}`],
    ["k", f(51, 51)],
    ["dest", `r${f(50, 47)}`],
    ["we", f(46, 46)],
    ["mem", `${f(45, 44)} ${MEM[f(45, 44)]}`],
    ["cond", `${f(43, 40)} ${COND[f(43, 40)]}`],
    ["next", f(39, 30).toString(16).padStart(3, "0")],
    ["alt", f(29, 20).toString(16).padStart(3, "0")],
    ["task", f(19, 19)],
    ["const", konst],
  ];
}

// ---- the trace ----------------------------------------------------------------

// A line of micro -t. Bytes the machine writes to standard error (a
// trap's message) come before the trace line of the cycle that wrote
// them, on the same line: they are the prefix.
export const LINE = /^(.*?)( *\d+) (\d) ([0-9a-f]{3})  (.*?) ([Z.][N.][C.][V.])(?:  (?:r(\d+)=([0-9a-f]{8})|M\[(\d+)\]=([0-9a-f]{8})))?$/;

export function parseTrace(err) {
  const steps = [], rest = [];
  for (const line of err.split("\n")) {
    const m = line.match(LINE);
    if (m) {
      // The cycle is right-aligned in 8 characters (printf's %8ld), so a
      // prefix of spaces belongs to the prefix, not to the field.
      const both = m[1] + m[2], width = Math.max(8, m[2].trim().length);
      m[1] = both.slice(0, both.length - width);
    }
    if (m) steps.push({ err: m[1], cycle: +m[2], task: +m[3], upc: m[4], text: m[5].trim(),
                        flags: m[6], reg: m[7] !== undefined ? +m[7] : null, val: m[8],
                        addr: m[9], mval: m[10] });
    else if (line) rest.push(line);
  }
  return { steps, rest };
}

// The registers after each step: r0 to r11 shared, r12 to r15 one bank a task.
export function replay(steps, init) {
  const shared = new Uint32Array(12), banks = [0, 1, 2, 3].map(() => new Uint32Array(4));
  for (const [r, v] of Object.entries(init)) {
    if (+r < 12) shared[+r] = v >>> 0;
    else banks[0][+r - 12] = v >>> 0;
  }
  return steps.map((s) => {
    if (s.reg !== null) {
      const v = parseInt(s.val, 16) >>> 0;
      if (s.reg < 12) shared[s.reg] = v;
      else banks[s.task][s.reg - 12] = v;
    }
    return { shared: shared.slice(), bank: banks[s.task].slice() };
  });
}

