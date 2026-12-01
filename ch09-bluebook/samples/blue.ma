# blue.ma: the bytecodes of Smalltalk-80 (the Blue Book, chapter 28) in
# microcode, on the object memory of Balloon laid out in M (st/load.py),
# with an escape to the host for the rest.
#
# What the microcode does itself: push and store receiver variables,
# temporaries and literals, in the short forms and the extended ones
# (128-130); push self, true, false, nil, -1, 0, 1, 2; pop and dup; all
# the jumps; the arithmetic and comparison special selectors
# + - < > <= >= = ~= bitAnd: bitOr: on two SmallIntegers that do not
# overflow; and ==. What it hands to the host, by writing the bytecode to
# port 7 ('io 7 u'): every send, every return, the extended bytecodes,
# thisContext, the other special selectors, arithmetic on anything else,
# and a conditional jump on what is not a Boolean. The host does them as
# Balloon's interpreter does, and gives back the registers of whatever
# context is then active.
#
# A SmallInteger is 2v + 1; nil, false and true are 2, 4 and 6. An
# object's body is at M[oop >> 1]. A context keeps its temporaries from
# field 6 and its stack after them; sp is the address of the top.
#
# There are 256 bytecodes, and a dispatch takes at most 7 bits, as on the
# CADR: so a bytecode is dispatched first on its high four bits (table hi),
# and some groups once more on the low bits.

.reg flag  r0       # set by the host: 1 finished, 2 stopped by an error
.reg ip    r1       # the address of the next bytecode
.reg sp    r2       # the address of the top of the stack
.reg cb    r3       # the active context's body (the host's)
.reg hb    r4       # the home context's body: temporaries at hb + 6
.reg rb    r5       # the receiver's body: its variables
.reg lb    r6       # the method's literal 0
.reg rcv   r7       # the receiver
.reg a     r8       # values
.reg b     r9
.reg t     r10      # addresses, offsets
.reg u     r11      # the bytecode
.reg v     r12      # the byte after it
.reg c     r13

.const NIL   2
.const FALSE 4
.const TRUE  6

.table hi       4 4 count       # bits 4 to 7: sixteen groups of sixteen
.table consts   3 0             # 112-119
.table group8   4 0             # 128-143
.table arith    4 0             # 176-191
.table ints     1 0             # the low bit of a & b: both SmallIntegers?
.table extkind  2 6             # an extended bytecode's next byte: its kind

fetch:  u <- M[ip]; dispatch hi

# ---- 0-15 push receiver variable, 16-31 temporary, 32-63 literal, ----------
# ---- 64-95 literal variable (the value of an Association) ------------------

.entry hi 0 pushrv
pushrv: ip <- ip + 1
        t <- u & 15
        t <- rb + t
        a <- M[t]
push:   sp <- sp + 1
        M[sp] <- a; goto fetch

.entry hi 1 pushtemp
pushtemp: ip <- ip + 1
        t <- u & 15
        t <- hb + t
        t <- t + 6
        a <- M[t]; goto push

.entry hi 2 pushlit
.entry hi 3 pushlit
pushlit: ip <- ip + 1
        t <- u & 31
        t <- lb + t
        a <- M[t]; goto push

.entry hi 4 pushlitvar
.entry hi 5 pushlitvar
pushlitvar: ip <- ip + 1
        t <- u & 31
        t <- lb + t
        a <- M[t]                       # the Association
        t <- a >> 1
        t <- M[t]                       # its body
        t <- t + 1
        a <- M[t]; goto push            # its value

# ---- 96-103 pop into receiver variable, 104-111 into temporary --------------

.entry hi 6 popinto
popinto: ip <- ip + 1
        a <- M[sp]
        sp <- sp - 1
        t <- u & 7
        test u & 8; if NZ goto popintotemp
        t <- rb + t
        M[t] <- a; goto fetch
popintotemp: t <- hb + t
        t <- t + 6
        M[t] <- a; goto fetch

# ---- 112-119 push self true false nil -1 0 1 2; 120-127 returns ------------

.entry hi 7 group7
group7: ip <- ip + 1
        test u & 8; if NZ goto escape   # the returns are the host's
        test u; dispatch consts
.entry consts 0 c_self
.entry consts 1 c_true
.entry consts 2 c_false
.entry consts 3 c_nil
.entry consts 4 c_minus1
.entry consts 5 c_0
.entry consts 6 c_1
.entry consts 7 c_2
c_self:  a <- b rcv; goto push
c_true:  a <- TRUE; goto push
c_false: a <- FALSE; goto push
c_nil:   a <- NIL; goto push
c_minus1: a <- -1; goto push            # SmallInteger -1 is 2(-1) + 1
c_0:     a <- 1; goto push
c_1:     a <- 3; goto push
c_2:     a <- 5; goto push

# ---- 128-143: 128-130 extended push, store, pop and store; 135 pop, ------
# ---- 136 dup; the rest are the host's ----------------------------------------
# An extended bytecode's next byte is a kind in its top two bits (receiver
# variable, temporary, literal, literal variable) and an index below.

.entry hi 8 group8
group8: ip <- ip + 1
        test u; dispatch group8
.entry group8 0 extended
.entry group8 1 extended
.entry group8 2 extended
.entry group8 7 popstack
.entry group8 8 dup
.entry group8 else escape
popstack: sp <- sp - 1; goto fetch
dup:    a <- M[sp]; goto push

extended: v <- M[ip]
        ip <- ip + 1
        t <- v & 63
        test v; dispatch extkind
.entry extkind 0 x_rv
.entry extkind 1 x_temp
.entry extkind 2 x_lit
.entry extkind 3 x_litvar
x_rv:   t <- rb + t; goto x_do
x_temp: t <- hb + t
        t <- t + 6; goto x_do
x_lit:  t <- lb + t
        test u - 128; if Z goto x_do
        ip <- ip - 1; goto escape       # a store into a literal: the host's error
x_litvar: t <- lb + t
        a <- M[t]
        t <- a >> 1
        t <- M[t]
        t <- t + 1                      # the Association's value
x_do:   test u - 129; if LT goto x_push # 128
        a <- M[sp]
        M[t] <- a
        test u - 129; if Z goto fetch   # 129 keeps it on the stack
        sp <- sp - 1; goto fetch        # 130 pops it
x_push: a <- M[t]; goto push

# ---- 144-151 short jump, 152-159 short jump if false ------------------------

.entry hi 9 shortjump
shortjump: ip <- ip + 1
        t <- u & 7
        t <- t + 1                      # 1 to 8 bytes on
        test u & 8; if NZ goto ifalse
jump:   ip <- ip + t; goto fetch
ifalse: a <- M[sp]
        test a - FALSE; if Z goto popjump
        test a - TRUE; if NZ goto escape        # not a Boolean
        sp <- sp - 1; goto fetch
popjump: sp <- sp - 1; goto jump

# ---- 160-167 long jump, 168-171 if true, 172-175 if false ------------------
# The offset is (low bits) * 256 + the next byte; 160-167 subtract 4 * 256.

.entry hi 10 longjump
longjump: ip <- ip + 1
        v <- M[ip]
        ip <- ip + 1
        test u & 8; if NZ goto lcond
        t <- u & 7
        t <- t - 4; call shl8
        t <- t + v; goto jump
lcond:  t <- u & 3; call shl8
        t <- t + v
        a <- M[sp]
        test u & 4; if NZ goto liffalse
        test a - TRUE; if Z goto popjump
        test a - FALSE; if NZ goto escape
        sp <- sp - 1; goto fetch
liffalse: test a - FALSE; if Z goto popjump
        test a - TRUE; if NZ goto escape
        sp <- sp - 1; goto fetch

shl8:   t <- t << 1                     # t * 256, a bit at a time
        t <- t << 1
        t <- t << 1
        t <- t << 1
        t <- t << 1
        t <- t << 1
        t <- t << 1
        t <- t << 1; ret

# ---- 176-191 the arithmetic special selectors -------------------------------
# Both must be SmallIntegers: the low bit of a & b. Then, on 2x+1 and 2y+1:
# a + b - 1 is 2(x+y) + 1, a - b + 1 is 2(x-y) + 1, the comparisons are
# those of a and b, and & and | keep the low bit. 32-bit overflow is
# exactly SmallInteger overflow. Anything else is the host's.

.entry hi 11 arithmetic
arithmetic: ip <- ip + 1
        t <- sp - 1
        a <- M[t]
        b <- M[sp]
        c <- a & b; dispatch ints
.entry ints 1 fall escape
.entry ints 0 escape
        test u; dispatch arith
.entry arith 0 add
.entry arith 1 sub
.entry arith 2 lt
.entry arith 3 gt
.entry arith 4 le
.entry arith 5 ge
.entry arith 6 eq
.entry arith 7 ne
.entry arith 14 bitand
.entry arith 15 bitor
.entry arith else escape
add:    c <- b - 1
        a <- a + c; if V goto escape
result: M[t] <- a
        sp <- b t; goto fetch
sub:    a <- a - b; if V goto escape
        a <- a + 1; goto result
lt:     test a - b; if LT goto yes else no
gt:     test b - a; if LT goto yes else no
le:     test b - a; if LT goto no else yes
ge:     test a - b; if LT goto no else yes
eq:     test a - b; if Z goto yes else no
ne:     test a - b; if Z goto no else yes
bitand: a <- a & b; goto result
bitor:  a <- a | b; goto result
yes:    a <- TRUE; goto result
no:     a <- FALSE; goto result

# ---- 192-207: 198 ==; the rest are the host's ------------------------------

.entry hi 12 group12
group12: ip <- ip + 1
        test u - 198; if NZ goto escape
        t <- sp - 1
        a <- M[t]
        b <- M[sp]
        test a - b; if Z goto yes else no

# ---- 208-255 sends: the host's ---------------------------------------------

.entry hi 13 send
.entry hi 14 send
.entry hi 15 send
send:   ip <- ip + 1
escape: io 7 u                          # the host does it
        test flag; if Z goto fetch
        test flag - 1; if Z goto finished
        halt 1                          # the host has written why
finished: halt                          # the host prints the result
