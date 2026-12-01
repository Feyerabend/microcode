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
check 1 "needs a '.dispatch default'"          masm nodefault
check 1 "'32' is not an opcode from 0 to 31"   masm opcode
check 1 "opcode 1 is already dispatched"       masm twicedisp
check 1 "600000 does not fit"                  masm bigconst
check 1 "'r16 <- 0' is not an action"          masm reg16
check 1 "an exit status is from 0 to 255"      masm status
check 1 "is not a directive"                   masm badreg
check 1 "'nowhere' is neither a label"         masm dispto
check 1 "'halt' is a word of its own here"     masm halctl
check 1 "say where strings go first"           masm nostrings
check 1 "a call cannot be the last word"       masm lastcall
check 1 "'4' is not a task from 1 to 3"        masm task4
check 1 "task 1 already has a start"           masm task2x
check 1 "a halt cannot give up the processor"  masm halttask
check 1 "'9' is not a device port from 2 to 5" masm io9
check 1 "at most one control, and 'task'"      masm third
# the machine
python3 masm.py tests/bad/memrange.ma build/bad-memrange.hex
check 3 "memory address 524286 out of range"  ./micro build/bad-memrange.hex
check 3 "not a microword"                      ./micro tests/bad/digits.hex
check 3 "a read must write a register"         ./micro tests/bad/readnowe.hex
check 3 "needs 33 entries, not 1"              ./micro tests/bad/fewdisp.hex
check 3 "bad task line"                        ./micro tests/bad/task7.hex
check 3 "undefined output port"                ./micro tests/bad/port.hex
check 3 "needs -L 228 or more"                 ./micro -P 6 build/interp.hex build/star.vm
python3 masm.py tests/bad/deep.ma build/bad-deep.hex
check 3 "return stack overflow at 000"         ./micro build/bad-deep.hex
python3 masm.py tests/bad/noret.ma build/bad-noret.hex
check 3 "ret with nothing to return to at 000" ./micro build/bad-noret.hex
check 3 "no halt after 1000 cycles"            ./micro -c 1000 build/interp.hex build/forever.vm
check 2 "tests/bad/notvm.vm: too short to be a program" ./micro build/interp.hex tests/bad/notvm.vm
exit $fail
