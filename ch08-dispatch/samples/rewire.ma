# rewire.ma: the dispatch memory is writable while the machine runs, as
# the CADR's was. The same dispatch goes one way, then, after 'io 6'
# rewrites its entry, another. It writes "ab" and a newline.

.table way 1 0                  # a table of two entries, at 0 in the dispatch memory
.entry way 0 first
.entry way 1 second

        r1 <- 0
again:  test r1; dispatch way
first:  out 97                  # 'a'
        io 6 &second            # entry 0 now jumps to second
        goto again
second: out 98                  # 'b'
        out 10
        halt
