CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
MICRO := $(patsubst samples/%.ma,build/%.hex,$(wildcard samples/*.ma))

# The cases of the suite that use the heap or CALLI, versions 3 and 4 of
# the specification, which this machine does not implement. Found from
# the cases themselves, as grow/ch24-metal does, so the list cannot drift.
LATER := $(shell grep -l -E '^\s*[A-Za-z_]*:?\s*(NEW|GETF|SETF|LEN|CALLI)\b|\.word (2[7-9]|3[01])' \
             macro/suite/*.asm | xargs -n1 basename | sed 's/\.asm$$//' | paste -sd, -)

all: micro $(MICRO) build/star.vm build/forever.vm build/samples-fib.vm

micro: micro.c
	$(CC) $(CFLAGS) -o $@ micro.c

build/%.hex: samples/%.ma masm.py
	@mkdir -p build
	python3 masm.py $< $@

build/samples-%.vm: macro/samples/%.asm macro/asm.py
	@mkdir -p build
	cd macro && python3 asm.py ../$< ../$@

build/%.vm: tests/prog/%.asm macro/asm.py
	@mkdir -p build
	cd macro && python3 asm.py ../$< ../$@

test: all
	./micro build/mul.hex r0=13 r1=11 | diff -u tests/mul-13x11.out -
	./micro -t build/interp.hex build/star.vm 2>&1 | diff -u tests/star.trace -
	./micro -t -P 5 -L 224 build/interp.hex build/star.vm 2>&1 | diff -u tests/star-display.trace -
	./micro -s -P 5 -L 224 build/interp.hex build/samples-fib.vm 2>&1 >/dev/null | \
	    grep '^display' | diff -u tests/fib-display.out -
	./micro -d build/interp.hex | diff -u tests/interp.list -
	./micro -d build/lisp.hex | diff -u tests/lisp.list -
	./micro build/rewire.hex | diff -u tests/rewire.out -
	./micro -t build/lisp.hex lisp/image.lm test-negative 2>&1 | diff -u tests/negative.trace -
	python3 tests/lisp.py
	bash tests/roundtrip.sh
	cd macro && python3 conform.py --known $(LATER) ../micro ../build/interp.hex
	cd macro && python3 conform.py --known $(LATER) ../micro -P 5 -L 224 ../build/interp.hex
	python3 tests/samples.py
	python3 tests/samples.py -P 5 -L 224
	sh tests/errors.sh
	@echo "ch08: ok"

# Compile lisp/programs.lisp again with Lantern (a sibling checkout, built),
# writing lisp/image.lm and lisp/expected.txt. Not part of the test, which
# uses the files as they are, so that it runs without Lantern.
image:
	python3 lisp/dump.py

clean:
	rm -rf micro build

.PHONY: all test clean image
SHELL := /bin/bash
