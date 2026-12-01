CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
# Paths on this machine for the firmware, if any: local.mk, not in git, as
# in chapter 12 (local.mk.example is one for the VS Code Pico extension).
-include local.mk
NINJA ?= ninja
export PICO_SDK_PATH PICO_TOOLCHAIN_PATH

MICRO := $(patsubst samples/%.ma,build/%.hex,$(wildcard samples/*.ma))
SAMPLES := $(patsubst macro/samples/%.asm,build/%.vm,$(wildcard macro/samples/*.asm))

# The cases of the suite that use the heap or CALLI, as in chapter 5.
LATER := $(shell grep -l -E '^\s*[A-Za-z_]*:?\s*(NEW|GETF|SETF|LEN|CALLI)\b|\.word (2[7-9]|3[01])' \
             macro/suite/*.asm | xargs -n1 basename | sed 's/\.asm$$//' | paste -sd, -)

all: micro bench

micro: micro.c machine.c machine.h
	$(CC) $(CFLAGS) -o $@ micro.c machine.c

build/%.hex: samples/%.ma masm.py
	@mkdir -p build
	python3 masm.py $< $@

build/%.vm: macro/samples/%.asm macro/asm.py
	@mkdir -p build
	cd macro && python3 asm.py ../$< ../$@

# The firmware's programs and what they must give, counted by the host.
build/image.c: image.py micro $(MICRO) $(SAMPLES)
	python3 image.py $@

bench: bench.c bench_host.c machine.c machine.h image.h build/image.c
	$(CC) $(CFLAGS) -I. -o $@ bench.c bench_host.c machine.c build/image.c

test: all
	./micro build/mul.hex r0=13 r1=11 | diff -u tests/mul-13x11.out -
	./micro -p build/mul.hex r0=13 r1=11 | diff -u tests/mul-13x11.out -
	cd macro && python3 conform.py --known $(LATER) ../micro ../build/interp.hex
	cd macro && python3 conform.py --known $(LATER) ../micro -p ../build/interp.hex
	python3 tests/same.py
	./bench > build/bench.out || { cat build/bench.out; exit 1; }
	@echo "ch13: ok"

# The same machine on a Pico 2 W: see pico/. RISC-V by default; with the
# Arm toolchain, PLATFORM=rp2350-arm-s.
PLATFORM ?= rp2350-riscv
firmware: build/image.c
	@test -n "$(PICO_SDK_PATH)" || { echo "firmware: set PICO_SDK_PATH (see the README)"; exit 1; }
	cmake -S pico -B build/pico-$(PLATFORM) -G Ninja -DCMAKE_MAKE_PROGRAM=$(NINJA) \
	    $(if $(PICOTOOL_DIR),-Dpicotool_DIR=$(PICOTOOL_DIR)) \
	    -DPICO_PLATFORM=$(PLATFORM) -DPICO_BOARD=pico2_w
	$(NINJA) -C build/pico-$(PLATFORM)
	@echo "build/pico-$(PLATFORM)/micro_pico.uf2"

clean:
	rm -rf micro bench build macro/build

.PHONY: all test clean firmware
.SECONDARY:
SHELL := /bin/bash
