// app.js: the stepper. It runs the machine, micro.c compiled to
// WebAssembly, once for each example: with -d for the listing of the
// control store, and with -t for the trace. Then it steps through the
// trace, forward and back, rebuilding the registers from the value each
// cycle wrote, and decoding each microword's fields from its 64 bits.

import { runWasi } from "./wasi.js";
import { WASM, DEMOS } from "./demos.js";
import { fields, parseTrace, replay } from "./trace.js";

const $ = (id) => document.getElementById(id);

// Anything that goes wrong is shown on the page, not only in the console.
function fail(e) {
  const p = document.getElementById("about");
  if (p) { p.style.color = "#b5532c"; p.textContent = "The stepper stopped: " + (e && e.message || e); }
}
window.addEventListener("error", (e) => fail(e.error || e.message));
window.addEventListener("unhandledrejection", (e) => fail(e.reason));
const wasm = Uint8Array.from(atob(WASM), (c) => c.charCodeAt(0));

// ---- running the machine ----------------------------------------------------

async function run(demo, args) {
  const files = {};
  for (const [path, b64] of Object.entries(demo.files))
    files[path] = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const dec = new TextDecoder("latin1");
  let err = "", lines = 0;
  const out = [];                 // [trace lines before it, text]
  const code = await runWasi(wasm, ["micro", ...args], {
    readFile: (p) => files[p] || null,
    out: (b) => out.push([lines, dec.decode(b)]),
    err: (b) => { const t = dec.decode(b); err += t; lines += (t.match(/\n/g) || []).length; },
  });
  return { code, out, err };
}

// ---- the page -----------------------------------------------------------------

let state = null;

async function load(demo) {
  $("about").textContent = demo.about;
  $("listing").textContent = "running the machine...";
  const listing = await run(demo, ["-d", demo.hex]);
  const traced = await run(demo, ["-t", "-c", "20000", ...demo.args]);
  const { steps, rest } = parseTrace(traced.err);
  const words = {};
  const box = $("listing");
  box.textContent = "";
  const rows = {};
  for (const line of listing.out.map(([, t]) => t).join("").split("\n")) {
    if (!line) continue;
    const div = document.createElement("div");
    const m = line.match(/^([0-9a-f]{3})  ([0-9a-f]{16})  (.*)$/);
    if (m) {
      words[m[1]] = m[2];
      div.innerHTML = `<span class="addr">${m[1]}</span>  ${escape(m[3])}`;
      rows[m[1]] = div;
    } else {
      div.textContent = line.trim();
      div.className = "addr";
    }
    box.appendChild(div);
  }
  state = { demo, steps, rest, words, rows, regs: replay(steps, demo.init || {}),
            out: traced.out, code: traced.code, at: 0 };
  $("slider").max = Math.max(0, steps.length - 1);
  show(0);
}

function escape(s) {
  return s.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);
}

function show(i) {
  const { steps, rows, words, regs } = state;
  if (!steps.length) return;
  i = Math.max(0, Math.min(steps.length - 1, i));
  state.at = i;
  $("slider").value = i;
  const s = steps[i];
  $("where").textContent = `cycle ${s.cycle} of ${steps[steps.length - 1].cycle}`;
  for (const r of Object.values(rows)) r.className = "";
  const row = rows[s.upc];
  if (row) {
    row.className = "cur" + (s.task ? ` task${s.task}` : "");
    row.scrollIntoView({ block: "nearest" });
  }
  const hex = words[s.upc] || "";
  $("word").innerHTML =
    `<div class="text">${s.upc}: ${escape(s.text)}</div>` +
    `<div class="text">${hex}</div><table>` +
    fields(hex || "0").map(([k, v]) => `<tr><td class="k">${k}</td><td>${v}</td></tr>`).join("") +
    "</table>";
  const r = regs[i];
  $("regs").innerHTML = [...Array(16).keys()].map((n) => {
    const v = n < 12 ? r.shared[n] : r.bank[n - 12];
    const changed = s.reg === n ? "changed" : "";
    return `<div class="${changed}">r${n} ${v.toString(16).padStart(8, "0")}</div>`;
  }).join("");
  $("status").textContent =
    `task ${s.task}${s.task ? " (r12-r15 its own)" : ""}   flags ${s.flags}` +
    (s.addr !== undefined ? `   wrote M[${s.addr}] = ${s.mval}` : "");
  const end = i === steps.length - 1;
  // What was written before this cycle's trace line; at the end, all of it.
  const text = state.out.filter(([n]) => end || n <= i).map(([, t]) => t).join("");
  const errText = steps.slice(0, i + 1).map((t) => t.err).join("");
  $("out").innerHTML = escape(text) +
    (errText ? `<span class="err">${escape(errText)}</span>` : "") +
    (end ? state.rest.map((l) => `<div class="err">${escape(l)}</div>`).join("") +
           `<div class="err">exit status ${state.code}</div>` : "");
}

for (const [k, d] of DEMOS.entries()) {
  const o = document.createElement("option");
  o.value = k;
  o.textContent = d.name;
  $("demo").appendChild(o);
}
$("demo").onchange = () => load(DEMOS[+$("demo").value]);
$("first").onclick = () => show(0);
$("back").onclick = () => show(state.at - 1);
$("step").onclick = () => show(state.at + 1);
$("ten").onclick = () => show(state.at + 10);
$("last").onclick = () => show(state.steps.length - 1);
$("slider").oninput = () => show(+$("slider").value);
document.addEventListener("keydown", (e) => {
  if (e.target.tagName === "SELECT") return;
  if (e.key === "ArrowRight") show(state.at + 1);
  if (e.key === "ArrowLeft") show(state.at - 1);
});
load(DEMOS[0]);
