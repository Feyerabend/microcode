# every.ma: every ALU operation and every condition once, for the round
# trip of tests/roundtrip.sh. It is not meant to compute anything, but
# it runs, and halts.

        r1 <- r0
        r2 <- b r3
        r3 <- r1 + r2; if Z goto w4
w4:     r4 <- r3 - r1; if NZ goto w5 else w5
w5:     r5 <- r4 & r2; if C goto w6
w6:     r6 <- r5 | r1; if NC goto w7
w7:     r7 <- r6 ^ r5; if N goto w8
w8:     r0 <- r7 << 1; if NN goto w9
w9:     r1 <- r0 >> 1
        r2 <- 0
        r3 <- r2 + 1
        r4 <- r3 - 1
        r5 <- ~r4
        test r5; halt
