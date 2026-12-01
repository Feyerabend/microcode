# div.ma: r2 <- r0 / r1 and r3 <- r0 % r1, 16 bits without sign,
# by shifting and subtracting (chapter 1, exercise 1).
#
# Each turn moves the top bit of the dividend r0 into the bottom of the
# remainder r3, and subtracts the divisor r1 from r3 if it goes; the
# quotient r2 gets a 1 if it did and a 0 if not. r4 holds one bit,
# shifted left each turn; after 16 turns it falls out as the carry.
#
# r3 can need 17 bits for a moment, after its shift, when the divisor
# is above 0x7fff. The bit that falls out is then the carry of the
# shift, and the program takes the path at 'big': a remainder of 2^16
# or more is certainly at least r1, and r3 - r1 is right in 16 bits.
#
# A divisor of 0 gives a quotient of ffff and the dividend as the
# remainder, since every subtraction "goes".

        r2 <- 0
        r3 <- 0
        r4 <- 0
        r4 <- r4 + 1                    # the turn counter: one bit
loop:   r3 <- r3 << 1; if C goto big
        r0 <- r0 << 1; if NC goto cmp
        r3 <- r3 + 1                    # the dividend's bit was 1
cmp:    test r3 - r1; if NC goto zero   # C: r3 >= r1, no borrow
        r3 <- r3 - r1
one:    r2 <- r2 << 1
        r2 <- r2 + 1; goto next
zero:   r2 <- r2 << 1
next:   r4 <- r4 << 1; if C goto done else loop
big:    r0 <- r0 << 1; if NC goto bsub
        r3 <- r3 + 1
bsub:   r3 <- r3 - r1; goto one
done:   halt
