; divzero.asm: 7 / 0, which the specification makes a trap.
        PUSH 7
        PUSH 0
        DIV
        PRINT
        HALT
