# micro: the code.  make check runs all of it.

CHAPTERS := $(sort $(wildcard ch*))

check:
	@for d in $(CHAPTERS); do \
	    if [ -f $$d/Makefile ] && grep -q '^test:' $$d/Makefile; then \
	        $(MAKE) -s -C $$d test || exit 1; \
	    fi; \
	done
	@echo "all: ok"

# The figures (need chapters 8, 10, 12, 14, 15, 16 and 17 built; 12 needs the Pico SDK's
# pioasm), and the stepper (needs clang for
# wasm32-wasip1, a WASI sysroot and Node.js): not part of check.
figures:
	python3 assets/src/figures.py

stepper:
	$(MAKE) -s -C stepper test

clean:
	@for d in $(CHAPTERS); do $(MAKE) -s -C $$d clean; done

.PHONY: check clean figures stepper
