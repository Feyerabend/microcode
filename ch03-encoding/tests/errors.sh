#!/bin/sh
# Bad programs must be refused, by masm.py and by micro, with the right
# message and exit status. Run from the chapter folder: sh tests/errors.sh
fail=0
check() {   # expected-status expected-message command...
    want=$1 msg=$2; shift 2
    got=$("$@" 2>&1 >/dev/null); st=$?
    if [ $st -ne $want ] || ! printf '%s' "$got" | grep -qF "$msg"; then
        echo "FAIL: $*: status $st, '$got'"; fail=1
    fi
}
masm() { python3 masm.py "tests/bad/$1.ma" build/bad.hex; }
check 1 "line 2: label 'loop' is already defined"    masm twice
check 1 "'nowhere' is neither a label nor an address" masm nolabel
check 1 "'r8 <- r0' is not an action"                masm reg
check 1 "'r0 * r2' is not an expression"             masm expr
check 1 "'V' is not a condition"                     masm cond
check 1 "the last word must say where to go"         masm fallsoff
check 1 "label 'end' is at the end"                  masm endlabel
check 1 "no microwords"                              masm empty
check 1 "129 words do not fit"                       masm big
check 1 "a horizontal word must compute"             masm noaction
# the machine itself, as in chapter 1
check 1 "not a microword"              ./micro tests/bad/nothex.hex
check 1 "undefined field"              ./micro tests/bad/alu.hex
check 2 "upc 07 is outside"            ./micro tests/bad/off.hex
check 2 "no halt after 100 cycles"     ./micro -c 100 tests/bad/loop.hex
# vertical words
check 1 "undefined field"              ./micro -v tests/bad/vkind.hex
check 1 "undefined field"              ./micro -v tests/bad/vspare.hex
check 1 "undefined field"              ./micro -v samples/../build/mul.hex
exit $fail
