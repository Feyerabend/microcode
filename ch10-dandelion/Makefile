CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
DISPLAY := -P 5 -L 224

# The cases of the suite that use the heap or CALLI (see chapter 5).
LATER := $(shell grep -l -E '^\s*[A-Za-z_]*:?\s*(NEW|GETF|SETF|LEN|CALLI)\b|\.word (2[7-9]|3[01])' \
             macro/suite/*.asm | xargs -n1 basename | sed 's/\.asm$$//' | paste -sd, -)

all: micro build/interp.hex build/star.vm build/samples-fib.vm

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

# The emulator's output must not depend on how the processor is shared:
# the suite and the samples run with each of the four ways, and fib's
# display must be shown in full and in time with three of them.
test: all
	./micro -d build/interp.hex | diff -u tests/interp.list -
	bash tests/roundtrip.sh
	./micro -t -R -H $(DISPLAY) build/interp.hex build/star.vm 2>&1 | diff -u tests/star-rounds.trace -
	for o in "-H" "-R -H"; do \
	    ./micro -s $$o $(DISPLAY) build/interp.hex build/samples-fib.vm 2>&1 >/dev/null | \
	        grep -o '^display.*lost' | diff -u tests/fib-hardware.out - || exit 1; \
	done
	cd macro && python3 conform.py --known $(LATER) ../micro ../build/interp.hex
	cd macro && python3 conform.py --known $(LATER) ../micro -R -H $(DISPLAY) ../build/interp.hex
	cd macro && python3 conform.py --known $(LATER) ../micro -R $(DISPLAY) ../build/interp.hex
	python3 tests/samples.py -H $(DISPLAY)
	python3 tests/samples.py -R -H $(DISPLAY)
	@echo "ch10: ok"

clean:
	rm -rf micro build

.PHONY: all test clean
SHELL := /bin/bash
