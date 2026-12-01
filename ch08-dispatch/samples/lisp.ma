# lisp.ma: part of Lantern's bytecode in microcode, as the CADR ran the
# Lisp Machine's macroinstructions.
#
# The instructions are Lantern's own (lantern/kernel/vm.c), with its
# numbers and its operands: one byte of opcode, then a byte (b), or two
# bytes, low first, unsigned (k) or signed (s, a jump relative to the end
# of the instruction). The code is Lantern's compiler's (lisp/dump.py),
# one byte to a word of M. Values are 32 bits with Lantern's tags in the
# low 3 bits:
#
#   tag 0  a fixnum, the number shifted left 3 (29 bits, not Lantern's 61)
#   tag 1  a cons, its index shifted left 3: the cell is M[80000 + 2i]
#   tag 2  a compiled function: index f, its entry at M[60000 + 4f] is the
#          address of its code, of its constants, its number of arguments
#          and of local slots
#   tag 4  a symbol: NIL is 4, T is 12
#
# A frame is Lantern's: the function, the caller's fp, the caller's pc,
# then the locals from fp up. sp is the next free word, as in vm.c.
#
# The subset: CONST PUSHNIL PUSHT FIX LREF LSET GFUNC POP DUP JMP JMPNIL
# JMPT JMPNIL-KEEP JMPT-KEEP CALL TAILCALL RET CAR CDR CONS EQ NOT CONSP
# ADD SUB LT GT NUMEQ LE GE ADD1 SUB1. No closures, specials, catch, or
# multiple values; fixnums only, and no garbage collector: where Lantern
# would make a bignum or collect, this stops with an error.
#
# Where the CADR shows: every instruction is a dispatch on a byte of the
# code (table ops), and the type checks are dispatches on the tag, the low
# three bits of a value (tables calltag, cartag, consptag, fixtag).

.reg main  r0       # the function to run (the host puts it here)
.reg pc    r1       # the address of the next byte of code
.reg sp    r2       # the next free word of the stack
.reg fp    r3       # the address of local 0
.reg kb    r4       # the address of the current function's constants
.reg hp    r5       # the next free cons (the host puts the first in r1)
.reg e     r6       # a function's entry; a count
.reg a     r7       # values (and the result, at the end)
.reg b     r8
.reg c     r9
.reg t     r10      # addresses
.reg u     r11      # operands
.reg n     r12      # the number of arguments of a call
.reg k     r13      # the number of local slots
.reg s     r14      # CAR or CDR; a source address
.reg base  r15      # where a call's arguments begin

.const NIL   4
.const T     12
.const FTAB1 59999  # the function table, less 1 (see fncall)
.const S0    70000  # the stack
.const STOP  79900  # a call must leave room below here
.const HEAP  80000  # the conses
.const HMAX  25536  # (131072 - 80000) / 2 conses

.strings 66000
.string E_LIST  "error: not a list"
.string E_NUM   "error: not a number"
.string E_OVER  "error: fixnum overflow"
.string E_FN    "error: not a function"
.string E_ARGS  "error: wrong number of arguments"
.string E_STACK "error: stack overflow"
.string E_CONS  "error: out of conses"
.string E_OP    "error: an instruction this machine does not have"

.table ops      6 0 wide count  # the opcode: a byte of code
.table calltag  3 0             # the tags
.table cartag   3 0
.table consptag 3 0
.table fixtag   3 0

# ---- start: call the function in r0 with no arguments ------------------

        hp <- b r1                      # the conses the constants took
        sp <- S0
        fp <- 0                         # the outermost call's caller
        M[sp] <- main
        sp <- sp + 1
        n <- 0; goto docall

fetch:  u <- M[pc]; dispatch ops        # every instruction starts here

# ---- operands -----------------------------------------------------------

# k16: u <- the unsigned 16-bit operand after the opcode; pc past it.
# s16: the same, signed. Lantern stores the low byte first. Each byte is
# a word here, so the high byte is shifted left 8 a bit at a time: the
# CADR's byte hardware did this in one cycle.
s16:    call k16
        test u - 32768; if NC goto ret_
        u <- u - 65536; ret
k16:    pc <- pc + 1
        u <- M[pc]
        pc <- pc + 1
        t <- M[pc]
        pc <- pc + 1
        t <- t << 1
        t <- t << 1
        t <- t << 1
        t <- t << 1
        t <- t << 1
        t <- t << 1
        t <- t << 1
        t <- t << 1
        u <- u | t; ret
ret_:   ret

# u8: u <- the byte after the opcode; pc past it.
u8:     pc <- pc + 1
        u <- M[pc]
        pc <- pc + 1; ret

# ---- 0 CONST k, 8 GFUNC k, 1 PUSHNIL, 2 PUSHT, 3 FIX b ----------------
# GFUNC's constant is a symbol in Lantern, looked up when it runs; here
# dump.py has put the function itself there, linked before it runs.

.entry ops 0 const
.entry ops 8 const
const:  call k16
        t <- kb + u
        a <- M[t]
push:   M[sp] <- a
        sp <- sp + 1; goto fetch

.entry ops 1 pushnil
pushnil: pc <- pc + 1
        M[sp] <- NIL
        sp <- sp + 1; goto fetch

.entry ops 2 pusht
pusht:  pc <- pc + 1
        M[sp] <- T
        sp <- sp + 1; goto fetch

.entry ops 3 fix
fix:    call u8
        test u - 128; if NC goto fix_pos        # a signed byte
        u <- u - 256
fix_pos: u <- u << 1
        u <- u << 1
        a <- u << 1; goto push

# ---- 4 LREF b, 5 LSET b, 14 POP, 15 DUP ---------------------------------

.entry ops 4 lref
lref:   call u8
        t <- fp + u
        a <- M[t]; goto push

.entry ops 5 lset
lset:   call u8
        sp <- sp - 1
        a <- M[sp]
        t <- fp + u
        M[t] <- a; goto fetch

.entry ops 14 pop
pop:    pc <- pc + 1
        sp <- sp - 1; goto fetch

.entry ops 15 dup
dup:    pc <- pc + 1
        t <- sp - 1
        a <- M[t]; goto push

# ---- jumps: 16 JMP s, 17 JMPNIL s, 18 JMPT s, 19, 20 the KEEP ones --------

.entry ops 16 jmp
jmp:    call s16
jump:   pc <- pc + u; goto fetch

.entry ops 17 jmpnil
jmpnil: call s16
        sp <- sp - 1
        a <- M[sp]
        test a - NIL; if Z goto jump else fetch

.entry ops 18 jmpt
jmpt:   call s16
        sp <- sp - 1
        a <- M[sp]
        test a - NIL; if NZ goto jump else fetch

.entry ops 19 jmpnil_keep
jmpnil_keep: call s16
        t <- sp - 1
        a <- M[t]
        test a - NIL; if Z goto jump
        sp <- sp - 1; goto fetch

.entry ops 20 jmpt_keep
jmpt_keep: call s16
        t <- sp - 1
        a <- M[t]
        test a - NIL; if NZ goto jump
        sp <- sp - 1; goto fetch

# ---- 21 CALL b, 22 TAILCALL b, 23 RET -----------------------------------

.entry ops 21 callop
callop: call u8
        n <- b u; goto docall

# docall: call the function under the n arguments on top of the stack,
# as Lantern's vm_call and enter do: check it, move the arguments up two
# to make room for the caller's fp and pc, and fill the other local slots
# with NIL.
docall: base <- sp - n
        t <- base - 1
        a <- M[t]; dispatch calltag     # is it a function?
.entry calltag 2 fncall
.entry calltag else t_fn
fncall: e <- a >> 1                     # the entry: 60000 + 4f = (a >> 1) - 1 + 60000
        e <- e + FTAB1
        t <- e + 2
        u <- M[t]                       # its number of arguments
        test u - n; if NZ goto t_args
        t <- e + 3
        k <- M[t]                       # its local slots
        t <- base + k
        test t - STOP; if C goto t_stack
        s <- base + n                   # move the arguments up two, last first
mv_loop: test n; if Z goto mv_done
        s <- s - 1
        c <- M[s]
        t <- s + 2
        M[t] <- c
        n <- n - 1; goto mv_loop
mv_done: M[base] <- fp
        t <- base + 1
        M[t] <- pc
        fp <- base + 2
        sp <- fp + u
        k <- fp + k
nil_loop: test sp - k; if Z goto enter
        M[sp] <- NIL
        sp <- sp + 1; goto nil_loop
enter:  pc <- M[e]
        t <- e + 1
        kb <- M[t]; goto fetch

.entry ops 22 tailcall
tailcall: call u8                       # as vm.c: the function and its
        n <- b u                        # arguments replace this frame
        t <- fp - 2
        a <- M[t]                       # the caller's fp
        t <- fp - 1
        c <- M[t]                       # the caller's pc
        b <- fp - 3                     # where they go
        s <- sp - n
        s <- s - 1                      # where they are
        e <- n + 1
tc_loop: t <- M[s]
        M[b] <- t
        s <- s + 1
        b <- b + 1
        e <- e - 1; if NZ goto tc_loop
        sp <- b b
        fp <- b a
        pc <- b c; goto docall

.entry ops 23 ret
ret:    t <- sp - 1
        a <- M[t]                       # the value
        t <- fp - 2
        u <- M[t]                       # the caller's fp
        t <- fp - 1
        c <- M[t]                       # the caller's pc
        sp <- fp - 3
        test u; if Z goto finish        # the outermost call: done
        fp <- b u
        pc <- b c
        M[sp] <- a
        sp <- sp + 1
        t <- fp - 3                     # the caller's constants
        e <- M[t]
        e <- e >> 1
        e <- e + FTAB1
        t <- e + 1
        kb <- M[t]; goto fetch
finish: halt                            # the host prints a

# ---- 34 CAR, 35 CDR, 36 CONS --------------------------------------------

.entry ops 34 car
car:    s <- 0; goto car_cdr
.entry ops 35 cdr
cdr:    s <- 1
car_cdr: pc <- pc + 1
        t <- sp - 1
        a <- M[t]; dispatch cartag      # a cons, a symbol, or wrong
.entry cartag 1 car_cons
.entry cartag 4 car_sym
.entry cartag else t_list
car_cons: c <- a >> 1
        c <- c >> 1                     # 2i: the cell's offset
        c <- c + s
        c <- c + HEAP
        a <- M[c]
        M[t] <- a; goto fetch
car_sym: test a - NIL; if NZ goto t_list   # (car nil) is nil
        goto fetch

.entry ops 36 cons
cons:   pc <- pc + 1
        test hp - HMAX; if Z goto t_cons
        sp <- sp - 1
        b <- M[sp]                      # the cdr
        t <- sp - 1
        a <- M[t]                       # the car
        c <- hp << 1
        u <- c + HEAP
        M[u] <- a
        u <- u + 1
        M[u] <- b
        a <- c << 1
        a <- a << 1
        a <- a + 1                      # index << 3, tag 1
        M[t] <- a
        hp <- hp + 1; goto fetch

# ---- 37 EQ, 38 NOT, 39 CONSP ----------------------------------------------

.entry ops 37 eq
eq:     pc <- pc + 1
        sp <- sp - 1
        b <- M[sp]
        t <- sp - 1
        a <- M[t]
        test a - b; if Z goto yes else no
yes:    M[t] <- T; goto fetch
no:     M[t] <- NIL; goto fetch

.entry ops 38 not
not:    pc <- pc + 1
        t <- sp - 1
        a <- M[t]
        test a - NIL; if Z goto yes else no

.entry ops 39 consp
consp:  pc <- pc + 1
        t <- sp - 1
        a <- M[t]; dispatch consptag
.entry consptag 1 yes
.entry consptag else no

# ---- arithmetic on fixnums: 40 ADD, 41 SUB, 42-46 comparisons, 47 48 -------
# Both values must be fixnums: their tags OR'ed must be 0. A fixnum is its
# number shifted left 3, so a + b and a - b are fixnums too, and 32-bit
# overflow is exactly 29-bit fixnum overflow.

two:    pc <- pc + 1                    # pop b; a is the new top, at t
        sp <- sp - 1
        b <- M[sp]
        t <- sp - 1
        a <- M[t]
        c <- a | b; dispatch fixtag
.entry fixtag 0 fall ret_
.entry fixtag else t_num
        ret

.entry ops 40 add
add:    call two
        a <- a + b; if V goto t_over
        M[t] <- a; goto fetch

.entry ops 41 sub
sub:    call two
        a <- a - b; if V goto t_over
        M[t] <- a; goto fetch

.entry ops 42 lt
lt:     call two
        test a - b; if LT goto yes else no
.entry ops 43 gt
gt:     call two
        test b - a; if LT goto yes else no
.entry ops 44 numeq
numeq:  call two
        test a - b; if Z goto yes else no
.entry ops 45 le
le:     call two
        test b - a; if LT goto no else yes
.entry ops 46 ge
ge:     call two
        test a - b; if LT goto no else yes

.entry ops 47 add1
add1:   s <- 8; goto one
.entry ops 48 sub1
sub1:   s <- -8
one:    pc <- pc + 1
        t <- sp - 1
        a <- M[t]; dispatch fixtag      # falls through for a fixnum
        a <- a + s; if V goto t_over
        M[t] <- a; goto fetch

# ---- errors ---------------------------------------------------------------

.entry ops else t_op
t_op:    c <- E_OP; goto error
t_list:  c <- E_LIST; goto error
t_num:   c <- E_NUM; goto error
t_over:  c <- E_OVER; goto error
t_fn:    c <- E_FN; goto error
t_args:  c <- E_ARGS; goto error
t_stack: c <- E_STACK; goto error
t_cons:  c <- E_CONS; goto error
error:   u <- M[c]; if Z goto err_end
         err u
         c <- c + 1; goto error
err_end: err 10
         halt 1
