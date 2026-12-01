# interp.ma: the stack machine of Growing a Machine, specification
# version 2, in microcode, with every check the specification makes,
# as the emulator task of a machine shared with a display.
#
# Chapter 7: the interpreter of chapter 5 is task 0, the lowest. It gives
# up the processor ('; task') at every fetch and on the way round every
# loop, so that no device waits long. The display's two tasks are at the
# end of this file. They use only their own r12 to r14 and the device
# ports, so the emulator's registers survive every switch.
#
# Chapter 4's interpreter, with micro-subroutines for what most
# instructions share: taking an operand, taking an address, popping one
# or two values. Each check that fails goes to a trap: a word that names
# its message and jumps to 'trap', which writes
#
#     trap: <reason> at <start>
#
# to standard error and halts with status 1, as section 6 of the
# specification says.
#
# M is laid out as in chapter 4:
#
#   0     .. 65535   the program's code (its length in r0, from the host)
#   65536 .. 69631   memory, LOADM and STOREM addresses 0 to 4095
#   69632 .. 69887   the stack, 256 values
#   69888 .. 70399   the frames, 256 of two words: return address, fp
#   70400 .. 70415   scratch, for decimal digits
#   70416 ..         the messages, put there with the microprogram

.reg n     r0       # the length of the code (the host puts it here)
.reg pc    r1       # the macro program counter
.reg sp    r2       # the address of the top of the stack
.reg fp    r3       # the address of local 0 of the current call
.reg frp   r4       # the address of the next free frame
.reg start r5       # pc - n, at the fetch: so the instruction's start is start + n
.reg a     r6       # operands and results
.reg b     r7
.reg c     r8
.reg t     r9       # addresses and other temporaries
.reg u     r10      # what operand and address return
.reg q     r11      # division: dividend, then quotient
.reg rem   r12      # division: remainder
.reg k     r13      # loop counters
.reg s     r14      # signs
.reg base  r15      # fp - 1: the stack is empty for this call when sp = base

.const D0   65536   # memory address 0
.const S0   69632   # the bottom of the stack
.const STOP 69887   # the top of the stack: full when sp is here
.const F0   69888   # the first frame
.const FEND 70400   # past the last frame
.const SCR  70400   # scratch

.strings 70416
.string S_TRAP     "trap: "
.string S_AT       " at "
.string M_RUNOFF   "ran off the end of the program"
.string M_UNKNOWN  "unknown instruction"
.string M_MISSING  "missing operand"
.string M_JUMP     "jump out of program"
.string M_OVER     "stack overflow"
.string M_UNDER    "stack underflow"
.string M_LOCAL    "no such local"
.string M_ARGS     "not enough arguments"
.string M_DEEP     "too many nested calls"
.string M_RET      "return without call"
.string M_DIVZERO  "division by zero"
.string M_MEMORY   "no such memory address"
.string M_CHAR     "not a character"

# ---- start, and the fetch that every instruction returns to -----------

        sp <- 69631                     # S0 - 1: the stack is empty
        base <- 69631
        fp <- S0
        frp <- F0
        pc <- 0
fetch:  start <- pc - n; if C goto t_runoff; task   # pc >= n: not in the code
        t <- M[pc]; dispatch            # read the opcode, go to its microcode

# ---- the micro-subroutines ----------------------------------------------

# operand: u <- the value at pc, and pc moves past it.
operand: test pc - n; if C goto t_missing
        u <- M[pc]
        pc <- pc + 1; ret

# address: an operand that must be an address in the code.
address: test pc - n; if C goto t_missing
        u <- M[pc]
        test u - n; if C goto t_jump    # unsigned: a negative u is huge
        pc <- pc + 1; ret

# pop1: a <- pop.
pop1:   test sp - base; if Z goto t_under
        a <- M[sp]
        sp <- sp - 1; ret

# pop2: b <- pop, a <- pop. To save a cycle, sp is left at a's place,
# which is where most callers put their result.
pop2:   test sp - base; if Z goto t_under
        b <- M[sp]
        sp <- sp - 1
        test sp - base; if Z goto t_under
        a <- M[sp]; ret

# divu: q <- q / b, rem <- q % b, unsigned, 32 bits: chapter 2's division.
divu:   rem <- 0
        k <- 32
dv_loop: rem <- rem << 1; if C goto dv_big
        q <- q << 1; if NC goto dv_cmp
        rem <- rem + 1
dv_cmp: test rem - b; if NC goto dv_next  # C: rem >= b, no borrow
        rem <- rem - b
        q <- q + 1
dv_next: k <- k - 1; if NZ goto dv_loop; task
        ret
dv_big: q <- q << 1; if NC goto dv_bsub   # rem needed 33 bits: rem >= b
        rem <- rem + 1
dv_bsub: rem <- rem - b
        q <- q + 1; goto dv_next

# digits: the decimal digits of q, unsigned, into M from SCR up, last
# digit first; t ends one past the first digit.
digits: t <- SCR
        b <- 10
dg_loop: call divu
        rem <- rem + 48                 # '0'
        M[t] <- rem
        t <- t + 1
        test q; if NZ goto dg_loop; task
        ret

# errs: write the string at c to standard error.
errs:   u <- M[c]; if Z goto es_done
        err u
        c <- c + 1; goto errs; task
es_done: ret

# push a, then fetch: the end of every instruction that pushes.
pushf:  test sp - STOP; if Z goto t_over
        sp <- sp + 1
        M[sp] <- a; goto fetch

# ---- the traps ----------------------------------------------------------

.dispatch default t_unknown
t_runoff:  c <- M_RUNOFF; goto trap
t_unknown: c <- M_UNKNOWN; goto trap
t_missing: c <- M_MISSING; goto trap
t_jump:    c <- M_JUMP; goto trap
t_over:    c <- M_OVER; goto trap
t_under:   c <- M_UNDER; goto trap
t_local:   c <- M_LOCAL; goto trap
t_args:    c <- M_ARGS; goto trap
t_deep:    c <- M_DEEP; goto trap
t_ret:     c <- M_RET; goto trap
t_divzero: c <- M_DIVZERO; goto trap
t_mem:     c <- M_MEMORY; goto trap
t_char:    c <- M_CHAR; goto trap

trap:   k <- b c                        # the reason, for later
        c <- S_TRAP; call errs
        c <- b k; call errs
        c <- S_AT; call errs
        q <- start + n; call digits     # the instruction's start address
tr_out: t <- t - 1
        u <- M[t]
        err u
        test t - SCR; if NZ goto tr_out; task
        err 10
        halt 1

# ---- 0 HALT, 1 PUSH n -------------------------------------------------

.dispatch 0 halt
halt:   halt

.dispatch 1 push
push:   pc <- pc + 1; call operand
        a <- b u; goto pushf

# ---- the binary operators: pop b, pop a, push a op b -----------------

.dispatch 2 add
add:    pc <- pc + 1; call pop2
        a <- a + b
        M[sp] <- a; goto fetch

.dispatch 3 sub
sub:    pc <- pc + 1; call pop2
        a <- a - b
        M[sp] <- a; goto fetch

.dispatch 21 and
and:    pc <- pc + 1; call pop2
        a <- a & b
        M[sp] <- a; goto fetch

.dispatch 22 or
or:     pc <- pc + 1; call pop2
        a <- a | b
        M[sp] <- a; goto fetch

.dispatch 23 xor
xor:    pc <- pc + 1; call pop2
        a <- a ^ b
        M[sp] <- a; goto fetch

.dispatch 13 lt
lt:     pc <- pc + 1; call pop2
        test a - b; if LT goto true
false:  M[sp] <- 0; goto fetch
true:   M[sp] <- 1; goto fetch

.dispatch 14 eq
eq:     pc <- pc + 1; call pop2
        test a - b; if Z goto true else false

# ---- 4 MUL: shift and add ----------------------------------------------

.dispatch 4 mul
mul:    pc <- pc + 1; call pop2
        c <- 0
m_loop: test b; if Z goto m_done
        b <- b >> 1; if NC goto m_shift
        c <- c + a
m_shift: a <- a << 1; goto m_loop; task
m_done: M[sp] <- c; goto fetch

# ---- 19 DIV and 20 MOD -----------------------------------------------
# |a| / |b| by divu; the quotient takes the sign of a ^ b, the remainder
# the sign of a. Bit 0 of s: MOD; bit 1: negate the quotient; bit 2:
# negate the remainder.

.dispatch 19 div
div:    s <- 0; goto d_start
.dispatch 20 mod
mod:    s <- 1
d_start: pc <- pc + 1; call pop2
        test b; if Z goto t_divzero
        q <- b a
        test q ^ b; if NN goto d_sa
        s <- s | 2
d_sa:   test q; if NN goto d_sb
        s <- s | 4
        q <- ~q
        q <- q + 1
d_sb:   test b; if NN goto d_go
        b <- ~b
        b <- b + 1
d_go:   call divu
        test s & 1; if NZ goto d_mod
        test s & 2; if Z goto d_put
        q <- ~q
        q <- q + 1
d_put:  M[sp] <- q; goto fetch
d_mod:  test s & 4; if Z goto d_rput
        rem <- ~rem
        rem <- rem + 1
d_rput: M[sp] <- rem; goto fetch

# ---- 5 PRINT --------------------------------------------------------------

.dispatch 5 print
print:  pc <- pc + 1; call pop1
        test a; if NN goto p_pos
        out 45                          # '-'
        a <- ~a
        a <- a + 1
p_pos:  q <- b a; call digits
p_out:  t <- t - 1                      # the digits came out last first
        u <- M[t]
        out u
        test t - SCR; if NZ goto p_out; task
        out 10; goto fetch

# ---- 6 JMP t, 7 JZ t --------------------------------------------------

.dispatch 6 jmp
jmp:    pc <- pc + 1; call address
        pc <- b u; goto fetch

.dispatch 7 jz
jz:     pc <- pc + 1; call address      # the address before the pop
        call pop1
        test a; if NZ goto fetch
        pc <- b u; goto fetch

# ---- stack operations ---------------------------------------------------

.dispatch 8 dup
dup:    pc <- pc + 1
        test sp - base; if Z goto t_under
        a <- M[sp]; goto pushf          # pop a, push a, push a

.dispatch 9 drop
drop:   pc <- pc + 1
        test sp - base; if Z goto t_under
        sp <- sp - 1; goto fetch

.dispatch 10 swap
swap:   pc <- pc + 1; call pop2
        M[sp] <- b
        sp <- sp + 1
        M[sp] <- a; goto fetch

.dispatch 11 over
over:   pc <- pc + 1; call pop2         # push a (it is there), b, a
        sp <- sp + 1
        M[sp] <- b; goto pushf

.dispatch 12 rot
rot:    pc <- pc + 1; call pop2         # a b c -> b c a
        c <- b b
        b <- b a
        t <- sp - 1
        test t - base; if Z goto t_under
        a <- M[t]
        M[t] <- b
        M[sp] <- c
        sp <- sp + 1
        M[sp] <- a; goto fetch

# ---- 15 LOAD k, 16 STORE k ----------------------------------------------

.dispatch 15 load
load:   pc <- pc + 1; call operand
        test u; if N goto t_local
        t <- fp + u
        test sp - t; if NC goto t_local # sp < t: past the top
        a <- M[t]; goto pushf

.dispatch 16 store
store:  pc <- pc + 1; call operand
        call pop1                       # pop before the check
        test u; if N goto t_local
        t <- fp + u
        test sp - t; if NC goto t_local
        M[t] <- a; goto fetch

# ---- 17 CALL t n, 18 RET ------------------------------------------------

.dispatch 17 call
call:   pc <- pc + 1; call address
        c <- b u                        # the address called
        call operand                    # u: n, the number of arguments
        test u; if N goto t_args
        t <- sp - base                  # the locals of the current call
        test t - u; if NC goto t_args
        test frp - FEND; if Z goto t_deep
        M[frp] <- pc                    # the frame: return address ...
        frp <- frp + 1
        M[frp] <- fp                    # ... and the caller's fp
        frp <- frp + 1
        base <- sp - u
        fp <- base + 1                  # the deepest argument is local 0
        pc <- b c; goto fetch

.dispatch 18 ret
ret:    test frp - F0; if Z goto t_ret
        call pop1                       # the value returned
        sp <- b base                    # drop the whole call
        frp <- frp - 1
        fp <- M[frp]                    # the caller's fp
        frp <- frp - 1
        pc <- M[frp]                    # the return address
        base <- fp - 1
        sp <- sp + 1
        M[sp] <- a; goto fetch

# ---- 24 LOADM, 25 STOREM, 26 EMIT -----------------------------------------

.dispatch 24 loadm
loadm:  pc <- pc + 1; call pop1
        test a - 4096; if C goto t_mem  # unsigned: negative is huge too
        t <- a + D0
        a <- M[t]
        sp <- sp + 1
        M[sp] <- a; goto fetch

.dispatch 25 storem
storem: pc <- pc + 1; call pop2         # b: the value, a: the address
        sp <- sp - 1
        test a - 4096; if C goto t_mem
        t <- a + D0
        M[t] <- b; goto fetch

.dispatch 26 emit
emit:   pc <- pc + 1; call pop1
        test a - 256; if C goto t_char
        out a; goto fetch

# ---- the display: task 1, the line task, and task 2, the data task ------
#
# Every scan line, the display asks for the line task, which wakes the
# data task. The data task moves the line's 38 words from the bitmap in M
# to the display's FIFO, two words at each wakeup, as the Alto's display
# data task moves a doubleword; then it sleeps until the next line.

.reg dp r12         # the data task's: the next word of the bitmap
.reg dn r13         #   the words still to send on this line
.reg dv r14         #   a word on its way

.const BMAP 72000   # the bitmap: 808 lines of 38 words
.const BEND 102704

.task 1 line
line:   io 4 0                          # wake the data task
        io 5 0; goto line; task         # done with this line

.task 2 data
data:   dp <- BMAP                      # the first time only
        dn <- 38
dword:  dv <- M[dp]
        io 2 dv
        dp <- dp + 1
        dv <- M[dp]
        io 2 dv
        dn <- dn - 2; if Z goto dend
        dp <- dp + 1; goto dword; task
dend:   dp <- dp + 1
        dn <- 38
        test dp - BEND; if NZ goto dsleep
        dp <- BMAP                      # the end of the bitmap: back to its top
dsleep: io 3 0; goto dword; task        # sleep until the next line

# ---- chapter 10: the display the Dandelion's way: task 3 -----------------
#
# With micro -H the display controller reads the bitmap itself. Its
# microcode only gives it each line's address and goes back to sleep: three
# words a line, where the Alto's way (tasks 1 and 2) moves every word.

.reg lp r12         # task 3's: the next line of the bitmap

# Under micro -R a task runs in whole clicks of three words, and nothing
# but its next click can stop it, so it must not run on into the next
# line's work: both ways through are exactly six words, two clicks. (The
# Dandelion's microcoders aligned their code to the clicks in the same way.)

.const LINE1 72038  # BMAP + 38: the second line

.task 3 dline_first
dline_first: io 8 BMAP                  # the first time: line 0, in six words too
        lp <- LINE1
        test r0
        test r0; goto dl_last
dline:  io 8 lp                         # this line's words begin here
        lp <- lp + 38
        test lp - BEND; if NZ goto dl_same
        lp <- BMAP; goto dl_last        # the end of the bitmap: back to its top
dl_same: test r0                        # words that do nothing, to fill the click
dl_last: test r0
        io 9 0; goto dline; task        # done until the next line
