CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2

micro: micro.c
	$(CC) $(CFLAGS) -o $@ micro.c

test: micro
	./micro -t samples/mul.hex r0=13 r1=11 | diff -u tests/mul-13x11.trace -
	./micro -d samples/mul.hex | diff -u tests/mul.list -
	sh tests/errors.sh
	python3 tests/mul.py
	@echo "ch01: ok"

clean:
	rm -f micro

.PHONY: test clean
