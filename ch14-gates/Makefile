CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2

all: gates nets

gates: gates.c
	$(CC) $(CFLAGS) -o $@ gates.c

# All of gen.py's netlists at once, and a stamp to say they are made.
nets: build/nets.made

build/nets.made: gen.py
	python3 gen.py build
	@touch $@

test: all
	python3 tests/check.py
	@echo "ch14: ok"

clean:
	rm -rf gates build

.PHONY: all nets test clean
