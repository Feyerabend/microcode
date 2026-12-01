# mul.ma: r2 <- r0 * r1, by shifting and adding.
# The program of chapter 1's mul.hex, now with names.

        r2 <- 0
loop:   test r1; if Z goto done
        r1 <- r1 >> 1; if C goto add else shift
add:    r2 <- r2 + r0
shift:  r0 <- r0 << 1; goto loop
done:   halt
