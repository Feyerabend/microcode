# The stepper

[`index.html`](index.html) is the microprogrammed machine in a web
page, one file that opens from disk. Choose an example, then step through
it a cycle at a time, forward or back (or with the arrow keys). You can
see:

- the control store, with the microword being run marked, coloured by
  its task;
- that microword's 64 bits taken apart into their fields;
- the sixteen registers, with the one just written marked (r12 to r15
  are the running task's own), the flags, and any memory word written;
- what the program has written so far, including a trap's message, as it
  is written.

The examples come from the chapters:
- multiplying (1) and dividing (2);
- the interpreter of *Growing a Machine*'s instruction set running a
  short program (4, 5), and a trap (5);
- the same with the Alto's display (7), and with the Dandelion's rounds
  (10);
- Lantern's bytecode, compiled by Lantern (8).

## The machine in it is the real one

The page does not imitate the machine. It runs `ch10-dandelion/micro.c`,
unchanged, compiled to WebAssembly with clang for WASI. [`wasi.js`](wasi.js)
supplies the few system calls it makes: its arguments, reading its files,
writing its output. For each example the page runs it once with `-d` for
the listing and once with `-t` for the trace. Then it steps through that
trace, rebuilding the registers from what each cycle wrote, and decoding
each microword from its bits ([`trace.js`](trace.js)).

`make test` holds this to the native machine:

- each example, run by Node.js through [`run.mjs`](run.mjs), must give
  the native `micro` byte for byte the same output, standard error (the
  trace included) and status, with `-t`, `-s` and neither: 21 runs;
- *Growing a Machine*'s conformance suite must pass through Node.js as it
  does natively: 49 of 71, with the display under rounds;
- the stepper's reading of each trace must find one step for every cycle,
  and, where the machine prints its registers at the end, rebuild those
  very registers ([`test-trace.mjs`](test-trace.mjs));
- the page's own script, run in Node.js against a stand-in for the
  document, must load every example and step it to the end, showing what
  the machine wrote ([`test-page.mjs`](test-page.mjs)).

That last test sees what the others cannot: the output at the halt, and
a trap's message with its spaces.

The tests hold what the page computes, not how it looks.

## Building

```
make            # micro.wasm, the examples, and index.html
make test
```

It needs clang with the wasm32-wasip1 target and a WASI sysroot (on
macOS, `brew install llvm wasi-libc`, or set `CLANG` and `WASI_SYSROOT`),
Node.js, and chapter 10 built. `index.html` is in the repository, so
nothing needs building to use it.
