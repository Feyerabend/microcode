# The stepper: micro.c of chapter 10, unchanged, compiled to WebAssembly,
# and a page that steps through what it does.

CH := ../ch10-dandelion
CLANG ?= $(shell test -x /opt/homebrew/opt/llvm/bin/clang && echo /opt/homebrew/opt/llvm/bin/clang || echo clang)
WASI_SYSROOT ?= /opt/homebrew/share/wasi-sysroot
NODE ?= node

EXAMPLES := build/mul.hex build/div.hex build/interp.hex build/lisp.hex build/image.lm \
            build/star.vm build/divzero.vm

all: index.html

micro.wasm: $(CH)/micro.c
	$(CLANG) --target=wasm32-wasip1 --sysroot=$(WASI_SYSROOT) -std=c99 -O2 -Wall -Wextra \
	    -o $@ $(CH)/micro.c

# The examples, assembled by chapter 10's assembler for its machine.
build/mul.hex: ../ch02-asm/samples/mul.ma $(CH)/masm.py
	@mkdir -p build
	python3 $(CH)/masm.py $< $@
build/div.hex: ../ch02-asm/samples/div.ma $(CH)/masm.py
	@mkdir -p build
	python3 $(CH)/masm.py $< $@
build/interp.hex: $(CH)/samples/interp.ma $(CH)/masm.py
	@mkdir -p build
	python3 $(CH)/masm.py $< $@
build/lisp.hex: ../ch08-dispatch/samples/lisp.ma $(CH)/masm.py
	@mkdir -p build
	python3 $(CH)/masm.py $< $@
build/image.lm: ../ch08-dispatch/lisp/image.lm
	@mkdir -p build
	cp $< $@
build/%.vm: prog/%.asm
	@mkdir -p build
	cd $(CH)/macro && python3 asm.py $(CURDIR)/$< $(CURDIR)/$@

index.html: micro.wasm page.html app.js wasi.js trace.js build.py $(EXAMPLES)
	python3 build.py

# The machine in WebAssembly must be the native one: the same output,
# standard error (the trace included) and status for every example, and
# the whole conformance suite, run through Node.js.
test: index.html
	$(MAKE) -s -C $(CH) micro
	python3 test.py
	$(NODE) test-trace.mjs
	$(NODE) test-page.mjs
	@echo "stepper: ok"

clean:
	rm -rf build micro.wasm demos.js index.html

.PHONY: all test clean
