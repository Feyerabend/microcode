CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
IVERILOG ?= iverilog

# The cases of the suite that use the heap or CALLI, versions 3 and 4,
# which neither machine here implements (see chapter 5).
LATER := $(shell grep -l -E '^\s*[A-Za-z_]*:?\s*(NEW|GETF|SETF|LEN|CALLI)\b|\.word (2[7-9]|3[01])' \
             macro/suite/*.asm | xargs -n1 basename | sed 's/\.asm$$//' | paste -sd, -)

all: micro sim grow/sim build/interp.hex

micro: micro.c
	$(CC) $(CFLAGS) -o $@ micro.c

# The micro-machine, and grow's hardwired CPU beside it, as simulations.
sim: tb.v micro.v
	$(IVERILOG) -g2012 -Wall -o $@ tb.v micro.v

grow/sim: grow/tb.v grow/cpu.v
	$(IVERILOG) -g2012 -o $@ grow/tb.v grow/cpu.v

build/%.hex: samples/%.ma masm.py
	@mkdir -p build
	python3 masm.py $< $@

# 1. The circuit passes the conformance suite, as micro.c does.
# 2. The circuit and micro.c are the same machine: every program of the
#    suite and every sample gives the same output, status and cycles.
test: all
	cd macro && python3 conform.py --known $(LATER) python3 ../vrun.py ../build/interp.hex
	python3 tests/same.py
	@echo "ch06: ok"

clean:
	rm -rf micro sim grow/sim build

.PHONY: all test clean
