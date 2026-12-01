CC ?= cc
CFLAGS ?= -std=c99 -Wall -Wextra -O2
CH14 := ../ch14-gates
CH16 := ../ch16-clock
CH17 := ../ch17-machine
PROGS := mul div every slow
# The netlists of gates, from the chapters before and from gen.py.
FROM := $(CH14)/build/full $(CH14)/build/add4 $(CH16)/build/dff \
        $(PROGS:%=$(CH17)/build/%) build/gates/add16 build/gates/add16n
NETS := $(foreach n,$(FROM),build/$(notdir $(n)).net)

all: switches $(NETS)

switches: switches.c
	$(CC) $(CFLAGS) -o $@ switches.c

# The chapters before, built: their gates, micro and netlists.
build/others.made:
	$(MAKE) -C $(CH14)
	$(MAKE) -C $(CH16)
	$(MAKE) -C $(CH17)
	@mkdir -p build
	@touch $@

$(filter-out build/gates/%,$(FROM:%=%.net)): build/others.made ;

build/gates/add16.net build/gates/add16n.net &: gen.py
	python3 gen.py build/gates

define switch_net
build/$(notdir $(1)).net: $(1).net cmos.py build/others.made
	python3 cmos.py $$< $$@
endef
$(foreach n,$(FROM),$(eval $(call switch_net,$(n))))

test: all
	python3 tests/check.py
	@echo "ch18: ok"

clean:
	rm -rf switches build

.PHONY: all test clean
