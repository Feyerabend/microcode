CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
NAMES := $(patsubst samples/%.ma,%,$(wildcard samples/*.ma))
HEX := $(NAMES:%=build/%.hex) $(NAMES:%=build/%.v.hex)

all: micro $(HEX)

micro: micro.c
	$(CC) $(CFLAGS) -o $@ micro.c

build/%.v.hex: samples/%.ma masm.py
	@mkdir -p build
	python3 masm.py -v $< $@

build/%.hex: samples/%.ma masm.py
	@mkdir -p build
	python3 masm.py $< $@

test: all
	grep -o '^[0-9a-f]\{8\}' build/mul.hex | \
	    diff -u - <(grep -o '^[0-9a-f]\{8\}' ../ch01-matrix/samples/mul.hex)
	./micro -t build/mul.hex r0=13 r1=11 | diff -u ../ch01-matrix/tests/mul-13x11.trace -
	./micro -v -t build/mul.v.hex r0=13 r1=11 | diff -u tests/mul-13x11.v.trace -
	./micro -v -d build/mul.v.hex | diff -u tests/mul.v.list -
	bash tests/roundtrip.sh
	sh tests/errors.sh
	python3 tests/mul.py
	python3 tests/div.py
	@echo "ch03: ok"

clean:
	rm -rf micro build

.PHONY: all test clean
SHELL := /bin/bash
