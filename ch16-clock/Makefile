CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
NETS := srnor srnand dlatch dff ring5 count4

all: gates $(NETS:%=build/%.net) build/upc_mul.net build/upc_div.net

gates: gates.c
	$(CC) $(CFLAGS) -o $@ gates.c

$(NETS:%=build/%.net) &: gen.py
	python3 gen.py build

build/%.hex: samples/%.ma masm.py
	@mkdir -p build
	python3 masm.py $< $@

build/upc_%.net: build/%.hex gen.py matrix.py
	python3 gen.py upc $< $@

test: all
	python3 tests/check.py
	@echo "ch16: ok"

clean:
	rm -rf gates build

.PHONY: all test clean
SHELL := /bin/bash
.SECONDARY:
