#!/bin/sh
# Each bad program must be refused, or stopped, with the right message
# and exit status. Run from the chapter folder: sh tests/errors.sh
fail=0
check() {   # expected-status expected-message command...
    want=$1 msg=$2; shift 2
    got=$("$@" 2>&1 >/dev/null); st=$?
    if [ $st -ne $want ] || ! printf '%s' "$got" | grep -qF "$msg"; then
        echo "FAIL: $*: status $st, '$got'"; fail=1
    fi
}
check 1 "not a microword"              ./micro tests/bad/nothex.hex
check 1 "undefined field"              ./micro tests/bad/alu.hex
check 1 "no microwords"                ./micro tests/bad/empty.hex
check 2 "upc 07 is outside"            ./micro tests/bad/off.hex
check 2 "no halt after 100 cycles"     ./micro -c 100 tests/bad/loop.hex
check 1 "usage"                        ./micro samples/mul.hex r9=1
check 1 "usage"                        ./micro samples/mul.hex r0=70000
exit $fail
