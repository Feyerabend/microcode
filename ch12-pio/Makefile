CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
# Paths on this machine, if any: local.mk, not in git (local.mk.example
# is one for the Raspberry Pi Pico extension for VS Code). Without it the
# Pico SDK's own conventions hold: PICO_SDK_PATH and, if the compiler is
# not on the PATH, PICO_TOOLCHAIN_PATH from the environment; pioasm and
# ninja on the PATH.
-include local.mk
PIOASM ?= pioasm
NINJA ?= ninja
export PICO_SDK_PATH PICO_TOOLCHAIN_PATH

PROGRAMS := build/multiply.piohex build/stream.piohex build/ws2812.piohex

all: pio $(PROGRAMS)

pio: pio.c
	$(CC) $(CFLAGS) -o $@ pio.c

# PIO programs are assembled by the Pico SDK's own assembler, pioasm.
build/%.json: programs/%.pio
	@mkdir -p build
	$(PIOASM) -o json $< $@

# The SDK's program for the status LED, as it is in the SDK.
build/ws2812.json: $(PICO_SDK_PATH)/src/rp2_common/pico_status_led/ws2812.pio
	@mkdir -p build
	$(PIOASM) -o json $< $@

build/%.piohex: build/%.json piojson.py
	python3 piojson.py $< $@

# Without the Pico SDK and its pioasm there is nothing to assemble the
# programs with: the test says so and stops, so that make check can go on.
test:
	@if [ -z "$(PICO_SDK_PATH)" ]; then echo "ch12: skipped, no PICO_SDK_PATH (see the README)"; \
	elif ! command -v "$(PIOASM)" >/dev/null; then echo "ch12: skipped, no pioasm at $(PIOASM) (see the README)"; \
	else $(MAKE) -s all && python3 tests/check.py && echo "ch12: ok"; fi

# The same programs on a Pico 2 W: see pico/. RISC-V by default; with the
# Arm toolchain, PLATFORM=rp2350-arm-s. Without PIOASM_DIR and PICOTOOL_DIR
# the SDK builds its pioasm and fetches and builds picotool itself.
PLATFORM ?= rp2350-riscv
firmware:
	@test -n "$(PICO_SDK_PATH)" || { echo "firmware: set PICO_SDK_PATH (see the README)"; exit 1; }
	cmake -S pico -B build/pico-$(PLATFORM) -G Ninja -DCMAKE_MAKE_PROGRAM=$(NINJA) \
	    $(if $(PIOASM_DIR),-Dpioasm_DIR=$(PIOASM_DIR)) $(if $(PICOTOOL_DIR),-Dpicotool_DIR=$(PICOTOOL_DIR)) \
	    -DPICO_PLATFORM=$(PLATFORM) -DPICO_BOARD=pico2_w
	$(NINJA) -C build/pico-$(PLATFORM)
	@echo "build/pico-$(PLATFORM)/pio_micro.uf2"

clean:
	rm -rf pio build

.PHONY: all test clean firmware
.SECONDARY:
