CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
BALLOON ?= ../../balloon

all: micro build/blue.hex build/bench.bm

micro: micro.c
	$(CC) $(CFLAGS) -o $@ micro.c

build/%.hex: samples/%.ma masm.py
	@mkdir -p build
	python3 masm.py $< $@

# Balloon's image, laid out in M.
build/bench.bm: st/bench.image.gz st/load.py
	@mkdir -p build
	python3 st/load.py st/bench.image.gz $@

test: all
	python3 tests/blue.py
	./micro -t build/blue.hex build/bench.bm testNegative 2>&1 | diff -u tests/negative.trace -
	./micro -d build/blue.hex | diff -u tests/blue.list -
	bash tests/roundtrip.sh
	sh tests/errors.sh
	@echo "ch09: ok"

# Make st/bench.image.gz again from a sibling checkout of Balloon (built,
# for build/Font.st), with Balloon's own compiler; and check st/eval.txt
# against Balloon itself, with its TestRunner. Neither is part of the
# test, which uses the files as they are, so that it runs without Balloon.
KERNEL = st/kernel/Object.st st/kernel/Behavior.st st/kernel/Magnitude.st st/kernel/Numbers.st \
         st/kernel/Collection.st st/kernel/Streams.st st/kernel/Files.st st/kernel/Methods.st \
         st/kernel/Processes.st st/kernel/Compiler.st st/kernel/System.st \
         st/graphics/Graphics.st build/Font.st st/mvc/MVC.st st/mvc/Tools.st \
         st/star/Text.st st/star/Star.st st/star/Records.st st/star/Paint.st st/star/Cards.st
HERE := $(CURDIR)

image:
	cd $(BALLOON) && python3 -I tools/stc.py -o $(HERE)/build/bench.image --start Bench:testFib \
	    $(KERNEL) $(HERE)/st/Bench.st
	gzip -9 -n -c build/bench.image > st/bench.image.gz

balloon:
	cd $(BALLOON) && python3 -I tools/stc.py -o $(HERE)/build/check.image \
	    --eval $(HERE)/st/eval.txt $(KERNEL) tests/st/TestRunner.st $(HERE)/st/Bench.st
	cd $(BALLOON) && ./build/balloon $(HERE)/build/check.image

clean:
	rm -rf micro build

.PHONY: all test clean image balloon
SHELL := /bin/bash
