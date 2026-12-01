"Bench.st: small Smalltalk-80 programs for the microcoded Blue Book of
chapter 9. They use what the microcode does itself (pushes, stores,
jumps, SmallInteger arithmetic and comparison, ==) and sends, which the
host does; ifTrue:, whileTrue: and the like are inlined by the compiler.
Each test is a method of Bench's class, with no arguments."!

Object subclass: #Bench
	instanceVariableNames: 'count total'
	classVariableNames: ''
	poolDictionaries: ''
	category: 'Tests'!

!Bench class methodsFor: 'programs'!
fib: n
	n < 2 ifTrue: [^n].
	^(self fib: n - 1) + (self fib: n - 2)!
sumTo: n
	| i sum |
	i := 1. sum := 0.
	[i <= n] whileTrue: [sum := sum + i. i := i + 1].
	^sum!
gcd: a with: b
	| x y t |
	x := a. y := b.
	[y = 0] whileFalse: [t := y. y := x - (x // y * y). x := t].
	^x!
max: a with: b
	^a > b ifTrue: [a] ifFalse: [b]!
tak: x with: y with: z
	y < x ifFalse: [^z].
	^self tak: (self tak: x - 1 with: y with: z)
		with: (self tak: y - 1 with: z with: x)
		with: (self tak: z - 1 with: x with: y)!
squares: n
	| a i |
	a := Array new: n.
	i := 1.
	[i <= n] whileTrue: [a at: i put: i * i. i := i + 1].
	^a! !

!Bench class methodsFor: 'tests'!
testFib
	^self fib: 15!
testSum
	^self sumTo: 1000!
testGcd
	^self gcd: 1071 with: 462!
testMax
	^(self max: 3 with: 7) - (self max: -2 with: -9)!
testTak
	^self tak: 12 with: 8 with: 4!
testSquares
	^self squares: 6!
testCounter
	| b |
	b := self new.
	^b countTo: 50!
testIdentity
	^(3 == 3) & (nil == nil) & (self == Bench)!
testNegative
	^5 - (100 + -300)!
testError
	"Not in st/eval.txt: Bench does not understand frobnicate, and the
	 microcoded machine stops with an error (tests/errors.sh)."
	^self frobnicate! !

!Bench methodsFor: 'counting'!
countTo: n
	count := 0. total := 0.
	[count < n] whileTrue: [count := count + 1. total := total + count].
	^total! !
