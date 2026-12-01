# mul.ma: r2 <- r0 * r1, by shifting and adding: chapter 1's program,
# unchanged, on the wider machine of chapter 4.

        r2 <- 0
loop:   test r1; if Z goto done
        r1 <- r1 >> 1; if C goto add else shift
add:    r2 <- r2 + r0
shift:  r0 <- r0 << 1; goto loop
done:   halt
