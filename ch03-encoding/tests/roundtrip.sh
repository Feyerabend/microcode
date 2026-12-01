#!/bin/bash
# For each sample and each encoding: assemble it, list the words with
# micro -d, assemble the listing again (without its address and word
# columns), and the words must be the same. Then both encodings must
# leave the same registers. Run from the chapter folder, after make.
fail=0
words() { grep -o '^[0-9a-f]\+' "$1"; }
for src in samples/*.ma; do
    name=$(basename "$src" .ma)
    for enc in h v; do
        if [ $enc = h ]; then flag=; out=build/$name.hex; cols=15
        else flag=-v; out=build/$name.v.hex; cols=11; fi
        python3 masm.py $flag "$src" "$out" || { fail=1; continue; }
        ./micro $flag -d "$out" | cut -c $cols- > "build/$name.$enc.list.ma"
        python3 masm.py $flag "build/$name.$enc.list.ma" "build/$name.$enc.again.hex" ||
            { fail=1; continue; }
        if ! diff -q <(words "$out") <(words "build/$name.$enc.again.hex") >/dev/null; then
            echo "FAIL: $name ($enc): the listing does not assemble to the same words"
            fail=1
        fi
    done
    if [ "$(./micro build/$name.hex r0=1234 r1=56 r3=7 | tail -1)" != \
         "$(./micro -v build/$name.v.hex r0=1234 r1=56 r3=7 | tail -1)" ]; then
        echo "FAIL: $name: the two encodings end with different registers"; fail=1
    fi
done
exit $fail
