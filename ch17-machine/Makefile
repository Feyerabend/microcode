CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
PROGS := mul div every slow

all: gates micro $(PROGS:%=build/%.net)

gates: gates.c
	$(CC) $(CFLAGS) -o $@ gates.c

micro: micro.c
	$(CC) $(CFLAGS) -o $@ micro.c

build/%.hex: samples/%.ma masm.py
	@mkdir -p build
	python3 masm.py $< $@

build/%.net: build/%.hex gen.py matrix.py
	python3 gen.py $< $@

test: all
	python3 tests/check.py
	@echo "ch17: ok"

clean:
	rm -rf gates micro build

.PHONY: all test clean
SHELL := /bin/bash
.SECONDARY:
