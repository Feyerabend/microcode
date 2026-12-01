;;; programs.lisp: small Lisp programs for the microcoded Lantern of
;;; chapter 8. They use only what Lantern's compiler turns into the
;;; instructions the microcode implements: fixnums, conses, NIL and T,
;;; calls between these functions, and the inline primitives (car, cdr,
;;; cons, eq, not, consp, + and - of two arguments, comparisons, 1+, 1-).

(defun fib (n) (if (< n 2) n (+ (fib (- n 1)) (fib (- n 2)))))

(defun len (l) (if (consp l) (1+ (len (cdr l))) 0))

(defun iota-from (i n acc) (if (< n i) acc (iota-from i (1- n) (cons n acc))))
(defun iota (n) (iota-from 1 n nil))

(defun rev-onto (l acc) (if (consp l) (rev-onto (cdr l) (cons (car l) acc)) acc))
(defun rev (l) (rev-onto l nil))

(defun app (a b) (if (consp a) (cons (car a) (app (cdr a) b)) b))

(defun sum (l) (if (consp l) (+ (car l) (sum (cdr l))) 0))

(defun mem (x l) (if (consp l) (if (eq x (car l)) l (mem x (cdr l))) nil))

(defun biggest (l)
  (let ((best (car l)))
    (while (consp l)
      (when (> (car l) best) (setq best (car l)))
      (setq l (cdr l)))
    best))

(defun count-down (n) (let ((acc nil)) (while (>= n 0) (setq acc (cons n acc)) (setq n (1- n))) acc))

(defun both (a b) (and (consp a) (consp b)))
(defun either (a b) (or (car a) (car b)))

(defun tak (x y z)
  (if (not (< y x)) z
      (tak (tak (1- x) y z) (tak (1- y) z x) (tak (1- z) x y))))

(defun pairs (l) (if (consp l) (cons (cons (car l) (- 0 (car l))) (pairs (cdr l))) nil))

;; The tests: each takes no arguments; the value it returns is printed.
(defun test-fib () (fib 15))
(defun test-len () (len (iota 100)))
(defun test-rev () (rev (iota 10)))
(defun test-app () (app (iota 3) (quote (a b c))))
(defun test-sum () (sum (iota 1000)))
(defun test-mem () (mem 7 (iota 9)))
(defun test-biggest () (biggest (quote (3 141 59 26 535 89 79))))
(defun test-count () (count-down 5))
(defun test-both () (cons (both (quote (1)) (quote (2))) (both (quote (1)) nil)))
(defun test-either () (either nil (quote (x))))
(defun test-tak () (tak 12 8 4))
(defun test-pairs () (pairs (quote (1 2 3))))
(defun test-negative () (- 5 (+ 100 -300)))

;; These must stop with an error.
(defun test-not-a-list () (car 5))
(defun test-not-a-number () (+ 1 (quote x)))
(defun test-overflow () (+ 268435455 1))
