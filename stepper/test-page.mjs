// test-page.mjs: the page's own script (from index.html) run in Node.js
// against a stand-in for the document, for every example: it must load,
// step from the first cycle to the last without an error, and show at the
// end what the machine wrote. (How it looks is for a browser to show.)

import { readFileSync } from "node:fs";

const page = readFileSync("index.html", "utf8");
const script = page.match(/<script>\n(\(function[\s\S]*?)\n<\/script>/)[1];
const els = {};
const el = (id) => (els[id] ??= {
  id, textContent: "", innerHTML: "", className: "", value: "0", max: "0", children: [],
  appendChild(c) { this.children.push(c); }, scrollIntoView() {},
});
let options = 0;
globalThis.document = {
  getElementById: el,
  createElement: () => { options++; return { className: "", textContent: "", innerHTML: "", scrollIntoView() {} }; },
  addEventListener() {},
};
globalThis.window = { addEventListener() {} };
globalThis.atob = (s) => Buffer.from(s, "base64").toString("latin1");
globalThis.__STEPPER_TEST__ = true;
(0, eval)(script);
await new Promise((r) => setTimeout(r, 100));
const { load, show, DEMOS } = globalThis.__stepper;
let bad = 0;
for (const d of DEMOS) {
  await load(d);
  const s = globalThis.__stepper.state;
  for (let i = 0; i < s.steps.length; i++) show(i);
  const out = els.out.innerHTML;
  const want = d.name.includes("trap") ? "division by zero" : d.name.includes("Lisp") ? "205"
             : d.name.includes("13 x 11") ? "r2=0000008f" : d.name.includes("100 / 7") ? "r2=0000000e" : "*";
  if (!s.steps.length || !out.includes(want) || !out.includes("exit status")) {
    console.log(`FAIL ${d.name}: ${s.steps.length} steps; output ${JSON.stringify(out.slice(-200))}`);
    bad++;
  }
}
console.log(`page: ${DEMOS.length - bad} of ${DEMOS.length} examples load and step to the end`);
process.exitCode = bad ? 1 : 0;
