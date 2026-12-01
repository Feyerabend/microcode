# slow.ma: the machine's longest path, on purpose (chapter 17). Run it
# with r2=0xffff. Word 01 subtracts two equal numbers that the word before
# has just made: every bit of the adder propagates, the carry runs through
# all sixteen, and only after the last one is the result 0, Z known and
# the branch decided.

        r1 <- ~r0
        test r1 - r2; if Z goto done
        r3 <- r3 + 1
done:   halt
