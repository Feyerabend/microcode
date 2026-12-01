#!/bin/bash
# For each sample: assemble it, list the words with micro -d, assemble
# the listing again (without its address and word columns), and the
# words must be the same. Run from the chapter folder, after make.
fail=0
for src in samples/*.ma; do
    name=$(basename "$src" .ma)
    python3 masm.py "$src" "build/$name.hex" || { fail=1; continue; }
    ./micro -d "build/$name.hex" | cut -c 15- > "build/$name.list.ma"
    python3 masm.py "build/$name.list.ma" "build/$name.again.hex" || { fail=1; continue; }
    if ! diff -q <(grep -o '^[0-9a-f]\{8\}' "build/$name.hex") \
                 <(grep -o '^[0-9a-f]\{8\}' "build/$name.again.hex") >/dev/null; then
        echo "FAIL: $name: the listing does not assemble to the same words"; fail=1
    fi
done
exit $fail
