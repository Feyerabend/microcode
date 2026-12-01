// run.mjs: micro.c, compiled to WebAssembly, run by Node.js as a command,
// so that the tests can hold it to the same outputs as the native micro.
//
//     node run.mjs [micro's arguments...]
//
// Files are read from the current directory, as the native micro reads them.

import { readFileSync, existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { runWasi } from "./wasi.js";

const here = dirname(fileURLToPath(import.meta.url));
const wasm = readFileSync(resolve(here, "micro.wasm"));
const code = await runWasi(wasm, ["micro", ...process.argv.slice(2)], {
  readFile: (path) => (existsSync(path) ? new Uint8Array(readFileSync(path)) : null),
  out: (b) => process.stdout.write(b),
  err: (b) => process.stderr.write(b),
});
process.exitCode = code;
