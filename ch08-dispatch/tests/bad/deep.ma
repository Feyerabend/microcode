# calls itself for ever: the return stack overflows
x: r1 <- 0; call x
halt
