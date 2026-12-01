# writes far past the end of M
r1 <- 524287
r1 <- r1 << 1
M[r1] <- 0
halt
