#!/bin/bash
# For each microprogram: list it with micro -d, assemble the listing
# again (without its address and word columns), and the words and the
# dispatch table must be the same. Run from the chapter folder, after make.
fail=0
for src in samples/*.ma; do
    name=$(basename "$src" .ma)
    ./micro -d "build/$name.hex" | cut -c 24- > "build/$name.list.ma"
    python3 masm.py "build/$name.list.ma" "build/$name.again.hex" || { fail=1; continue; }
    if ! diff -q <(grep -v '^#' "build/$name.hex" | cut -c 1-16) \
                 <(grep -v '^#' "build/$name.again.hex" | cut -c 1-16) >/dev/null; then
        echo "FAIL: $name: the listing does not assemble to the same words"; fail=1
    fi
done
exit $fail
