CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
PROGS := mul every div

all: micro gates $(PROGS:%=build/%.net)

micro: micro.c
	$(CC) $(CFLAGS) -o $@ micro.c

gates: gates.c
	$(CC) $(CFLAGS) -o $@ gates.c

build/%.hex: samples/%.ma masm.py
	@mkdir -p build
	python3 masm.py $< $@

build/%.net: build/%.hex matrix.py
	python3 matrix.py $< $@

test: all
	grep -o '^[0-9a-f]\{8\}' build/mul.hex | \
	    diff -u - <(grep -o '^[0-9a-f]\{8\}' ../ch01-matrix/samples/mul.hex)
	python3 tests/check.py
	@echo "ch15: ok"

clean:
	rm -rf micro gates build

.PHONY: all test clean
SHELL := /bin/bash
.SECONDARY:
