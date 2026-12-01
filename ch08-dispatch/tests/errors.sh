#!/bin/sh
# Bad microprograms and programs must be refused, by masm.py and by
# micro, with the right message and exit status. Run from the chapter
# folder, after make: sh tests/errors.sh
fail=0
check() {   # expected-status expected-message command...
    want=$1 msg=$2; shift 2
    got=$("$@" 2>&1 >/dev/null); st=$?
    if [ $st -ne $want ] || ! printf '%s' "$got" | grep -qF "$msg"; then
        echo "FAIL: $*: status $st, '$got'"; fail=1
    fi
}
masm() { python3 masm.py "tests/bad/$1.ma" "build/bad-$1.hex"; }
check 1 "table 'opcodes' has no entry for 1, and no 'else'" masm nodefault
check 1 "'32' is not a key of table 'opcodes'" masm opcode
check 1 "key 1 of table 'opcodes' is already given" masm twicedisp
check 1 "600000 does not fit"                  masm bigconst
check 1 "'r16 <- 0' is not an action"          masm reg16
check 1 "an exit status is from 0 to 255"      masm status
check 1 "is not a directive"                   masm badreg
check 1 "'nowhere' is neither a label"         masm dispto
check 1 "'halt' is a word of its own here"     masm halctl
check 1 "say where strings go first"           masm nostrings
check 1 "a call cannot be the last word"       masm lastcall
check 1 "a table's field is 1 to 7 bits"      masm tlen
check 1 "key 1 of table 't' is already given"  masm tdup
check 1 "table 't' has no entry for 0, and no 'else'" masm telse
check 1 "its action cannot have a constant"    masm tconst
check 1 "no dispatch table 'nosuch'"           masm tname
check 1 "table 't' is not wide"                masm tdefault
check 1 "'jumpy' is not a transfer"            masm tkind
check 1 "'4' is not a task from 1 to 3"        masm task4
check 1 "task 1 already has a start"           masm task2x
check 1 "a halt cannot give up the processor"  masm halttask
check 1 "'9' is not a device port from 2 to 6" masm io9
check 1 "at most one control, and 'task'"      masm third
# the machine
python3 masm.py tests/bad/memrange.ma build/bad-memrange.hex
check 3 "memory address 524286 out of range"  ./micro build/bad-memrange.hex
check 3 "not a microword"                      ./micro tests/bad/digits.hex
check 3 "a read must write a register"         ./micro tests/bad/readnowe.hex
check 3 "bad task line"                        ./micro tests/bad/task7.hex
check 3 "undefined output port"                ./micro tests/bad/port.hex
check 3 "a dispatch on a field of no bits"     ./micro tests/bad/dlen0.hex
check 2 "no function NOSUCH"                   ./micro build/lisp.hex lisp/image.lm NOSUCH
check 3 "needs -L 228 or more"                 ./micro -P 6 build/interp.hex build/star.vm
python3 masm.py tests/bad/deep.ma build/bad-deep.hex
check 3 "return stack overflow at 000"         ./micro build/bad-deep.hex
python3 masm.py tests/bad/noret.ma build/bad-noret.hex
check 3 "ret with nothing to return to at 000" ./micro build/bad-noret.hex
check 3 "no halt after 1000 cycles"            ./micro -c 1000 build/interp.hex build/forever.vm
check 2 "tests/bad/notvm.vm: too short to be a program" ./micro build/interp.hex tests/bad/notvm.vm
exit $fail
