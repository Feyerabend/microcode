# interp.ma: the stack machine of Growing a Machine, specification
# version 2, in microcode. This chapter's version runs programs that
# follow the specification; it makes none of its checks, and a program
# that would trap does something undefined. Chapter 5 adds the checks.
#
# The macro machine lives in M, one word per value:
#
#   0     .. 65535   the program's code, loaded by the host (length in r0)
#   65536 .. 69631   memory, LOADM and STOREM addresses 0 to 4095
#   69632 .. 69887   the stack, 256 values
#   69888 .. 70399   the frames, 256 of two words: return address, fp
#   70400 .. 70415   scratch, for the digits of PRINT
#
# sp is the address of the top value, so the stack is empty when sp is
# S0 - 1. fp is the address of local 0. frp is the address of the next
# free frame.

.reg n   r0         # the length of the code (the host puts it here)
.reg pc  r1         # the macro program counter
.reg sp  r2         # the address of the top of the stack
.reg fp  r3         # the address of local 0 of the current call
.reg frp r4         # the address of the next free frame
.reg op  r5         # the opcode just read
.reg a   r6         # operands and results
.reg b   r7
.reg c   r8
.reg t   r9         # addresses and other temporaries
.reg u   r10
.reg q   r11        # division: dividend, then quotient
.reg rem r12        # division: remainder
.reg k   r13        # loop counters
.reg s   r14        # signs

.const D0  65536    # memory address 0
.const S0  69632    # the bottom of the stack
.const F0  69888    # the first frame
.const SCR 70400    # scratch

# ---- start, and the fetch that every instruction returns to -----------

        sp <- 69631                     # S0 - 1: the stack is empty
        fp <- S0
        frp <- F0
        pc <- 0
fetch:  op <- M[pc]; dispatch           # read the opcode, go to its microcode

.dispatch default bad
bad:    halt 1                          # unknown instruction: chapter 5 traps

# ---- 0 HALT, 1 PUSH n -------------------------------------------------

.dispatch 0 halt
halt:   halt

.dispatch 1 push
push:   pc <- pc + 1
        a <- M[pc]
        pc <- pc + 1
        sp <- sp + 1
        M[sp] <- a; goto fetch

# ---- the binary operators: pop b, pop a, push a op b -----------------

.dispatch 2 add
add:    pc <- pc + 1
        b <- M[sp]
        sp <- sp - 1
        a <- M[sp]
        a <- a + b
        M[sp] <- a; goto fetch

.dispatch 3 sub
sub:    pc <- pc + 1
        b <- M[sp]
        sp <- sp - 1
        a <- M[sp]
        a <- a - b
        M[sp] <- a; goto fetch

.dispatch 21 and
and:    pc <- pc + 1
        b <- M[sp]
        sp <- sp - 1
        a <- M[sp]
        a <- a & b
        M[sp] <- a; goto fetch

.dispatch 22 or
or:     pc <- pc + 1
        b <- M[sp]
        sp <- sp - 1
        a <- M[sp]
        a <- a | b
        M[sp] <- a; goto fetch

.dispatch 23 xor
xor:    pc <- pc + 1
        b <- M[sp]
        sp <- sp - 1
        a <- M[sp]
        a <- a ^ b
        M[sp] <- a; goto fetch

.dispatch 13 lt
lt:     pc <- pc + 1
        b <- M[sp]
        sp <- sp - 1
        a <- M[sp]
        test a - b; if LT goto true
false:  M[sp] <- 0; goto fetch
true:   M[sp] <- 1; goto fetch

.dispatch 14 eq
eq:     pc <- pc + 1
        b <- M[sp]
        sp <- sp - 1
        a <- M[sp]
        test a - b; if Z goto true else false

# ---- 4 MUL: shift and add, as in chapter 1, on 32 bits ---------------
# The low 32 bits of a product do not depend on the signs.

.dispatch 4 mul
mul:    pc <- pc + 1
        b <- M[sp]
        sp <- sp - 1
        a <- M[sp]
        c <- 0
m_loop: test b; if Z goto m_done
        b <- b >> 1; if NC goto m_shift
        c <- c + a
m_shift: a <- a << 1; goto m_loop
m_done: M[sp] <- c; goto fetch

# ---- 19 DIV and 20 MOD: signs, then unsigned division -----------------
# Both take |a| and |b|, divide as chapter 2 does, on 32 bits, and give
# the quotient the sign of a ^ b and the remainder the sign of a. The
# low bit of s says which of the two is wanted; bit 1 and bit 2 hold the
# signs of the quotient and the remainder.

.dispatch 19 div
div:    s <- 0; goto d_start
.dispatch 20 mod
mod:    s <- 1
d_start: pc <- pc + 1
        b <- M[sp]
        sp <- sp - 1
        q <- M[sp]
        test q ^ b; if NN goto d_sa     # the quotient's sign
        s <- s | 2
d_sa:   test q; if NN goto d_sb
        s <- s | 4                      # the remainder's sign: a's
        q <- ~q
        q <- q + 1                      # |a|, unsigned
d_sb:   test b; if NN goto d_go
        b <- ~b
        b <- b + 1                      # |b|, unsigned
d_go:   rem <- 0
        k <- 32
d_loop: rem <- rem << 1; if C goto d_big
        q <- q << 1; if NC goto d_cmp
        rem <- rem + 1
d_cmp:  test rem - b; if NC goto d_next # C: rem >= b, no borrow
        rem <- rem - b
        q <- q + 1
d_next: k <- k - 1; if NZ goto d_loop
        test s & 1; if NZ goto d_mod
        test s & 2; if Z goto d_put
        q <- ~q
        q <- q + 1
d_put:  M[sp] <- q; goto fetch
d_mod:  test s & 4; if Z goto d_rput
        rem <- ~rem
        rem <- rem + 1
d_rput: M[sp] <- rem; goto fetch
d_big:  q <- q << 1; if NC goto d_bsub  # rem needed 33 bits: rem >= b
        rem <- rem + 1
d_bsub: rem <- rem - b
        q <- q + 1; goto d_next

# ---- 5 PRINT: decimal, by dividing by 10 -------------------------------

.dispatch 5 print
print:  pc <- pc + 1
        a <- M[sp]
        sp <- sp - 1
        test a; if NN goto p_pos
        out 45                          # '-'
        a <- ~a
        a <- a + 1                      # |a|, unsigned
p_pos:  t <- SCR
p_digit: rem <- 0                       # a <- a / 10, rem <- a % 10
        k <- 32
p_loop: rem <- rem << 1
        a <- a << 1; if NC goto p_cmp
        rem <- rem + 1
p_cmp:  test rem - 10; if NC goto p_next
        rem <- rem - 10
        a <- a + 1
p_next: k <- k - 1; if NZ goto p_loop
        rem <- rem + 48                 # '0'
        M[t] <- rem
        t <- t + 1
        test a; if NZ goto p_digit
p_out:  t <- t - 1                      # the digits came out last first
        u <- M[t]
        out u
        test t - SCR; if NZ goto p_out
        out 10; goto fetch              # newline

# ---- 6 JMP t, 7 JZ t ---------------------------------------------------

.dispatch 6 jmp
jmp:    pc <- pc + 1
        pc <- M[pc]; goto fetch

.dispatch 7 jz
jz:     pc <- pc + 1
        t <- M[pc]
        pc <- pc + 1
        a <- M[sp]
        sp <- sp - 1
        test a; if NZ goto fetch
        pc <- b t; goto fetch

# ---- stack operations ---------------------------------------------------

.dispatch 8 dup
dup:    pc <- pc + 1
        a <- M[sp]
        sp <- sp + 1
        M[sp] <- a; goto fetch

.dispatch 9 drop
drop:   pc <- pc + 1
        sp <- sp - 1; goto fetch

.dispatch 10 swap
swap:   pc <- pc + 1
        b <- M[sp]
        t <- sp - 1
        a <- M[t]
        M[t] <- b
        M[sp] <- a; goto fetch

.dispatch 11 over
over:   pc <- pc + 1
        t <- sp - 1
        a <- M[t]
        sp <- sp + 1
        M[sp] <- a; goto fetch

.dispatch 12 rot
rot:    pc <- pc + 1                    # a b c -> b c a
        c <- M[sp]
        t <- sp - 1
        b <- M[t]
        u <- t - 1
        a <- M[u]
        M[u] <- b
        M[t] <- c
        M[sp] <- a; goto fetch

# ---- 15 LOAD k, 16 STORE k ----------------------------------------------

.dispatch 15 load
load:   pc <- pc + 1
        k <- M[pc]
        pc <- pc + 1
        t <- fp + k
        a <- M[t]
        sp <- sp + 1
        M[sp] <- a; goto fetch

.dispatch 16 store
store:  pc <- pc + 1
        k <- M[pc]
        pc <- pc + 1
        a <- M[sp]
        sp <- sp - 1
        t <- fp + k
        M[t] <- a; goto fetch

# ---- 17 CALL t n, 18 RET ------------------------------------------------

.dispatch 17 call
call:   pc <- pc + 1
        t <- M[pc]                      # the address called
        pc <- pc + 1
        k <- M[pc]                      # n, the number of arguments
        pc <- pc + 1
        M[frp] <- pc                    # the frame: return address ...
        frp <- frp + 1
        M[frp] <- fp                    # ... and the caller's fp
        frp <- frp + 1
        fp <- sp - k
        fp <- fp + 1                    # the deepest argument is local 0
        pc <- b t; goto fetch

.dispatch 18 ret
ret:    a <- M[sp]                      # the value returned
        frp <- frp - 1
        u <- M[frp]                     # the caller's fp
        frp <- frp - 1
        pc <- M[frp]                    # the return address
        sp <- fp - 1                    # drop the whole call
        fp <- b u
        sp <- sp + 1
        M[sp] <- a; goto fetch

# ---- 24 LOADM, 25 STOREM, 26 EMIT -----------------------------------------

.dispatch 24 loadm
loadm:  pc <- pc + 1
        a <- M[sp]
        t <- a + D0
        a <- M[t]
        M[sp] <- a; goto fetch

.dispatch 25 storem
storem: pc <- pc + 1
        b <- M[sp]                      # the value
        sp <- sp - 1
        a <- M[sp]                      # the address, under it
        sp <- sp - 1
        t <- a + D0
        M[t] <- b; goto fetch

.dispatch 26 emit
emit:   pc <- pc + 1
        a <- M[sp]
        sp <- sp - 1
        out a; goto fetch
