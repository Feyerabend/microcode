#!/bin/sh
# What chapter 9 adds must be refused or stopped with the right message.
# (The refusals of chapters 2 to 8 are those chapters' tests.)
# Run from the chapter folder, after make: sh tests/errors.sh
fail=0
check() {   # expected-status expected-message command...
    want=$1 msg=$2; shift 2
    got=$("$@" 2>&1 >/dev/null); st=$?
    if [ $st -ne $want ] || ! printf '%s' "$got" | grep -qF "$msg"; then
        echo "FAIL: $*: status $st, '$got'"; fail=1
    fi
}
check 2 "no selector testNothing"              ./micro build/blue.hex build/bench.bm testNothing
check 2 "Bench class does not understand testing" ./micro build/blue.hex build/bench.bm testing
check 1 "error: message not understood"        ./micro build/blue.hex build/bench.bm testError
python3 masm.py tests/bad/port8.ma build/bad-port8.hex 2>/dev/null
check 1 "'8' is not a device port from 2 to 7" python3 masm.py tests/bad/port8.ma build/bad-port8.hex
exit $fail
