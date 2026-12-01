CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
MICRO := $(patsubst samples/%.ma,build/%.hex,$(wildcard samples/*.ma))

all: micro $(MICRO) build/star.vm build/forever.vm

micro: micro.c
	$(CC) $(CFLAGS) -o $@ micro.c

build/%.hex: samples/%.ma masm.py
	@mkdir -p build
	python3 masm.py $< $@

build/%.vm: tests/prog/%.asm macro/asm.py
	@mkdir -p build
	cd macro && python3 asm.py ../$< ../$@

test: all
	./micro build/mul.hex r0=13 r1=11 | diff -u tests/mul-13x11.out -
	./micro -t build/interp.hex build/star.vm 2>&1 | diff -u tests/star.trace -
	./micro -d build/interp.hex | diff -u tests/interp.list -
	bash tests/roundtrip.sh
	python3 tests/suite.py
	python3 tests/samples.py
	sh tests/errors.sh
	@echo "ch04: ok"

clean:
	rm -rf micro build

.PHONY: all test clean
SHELL := /bin/bash
