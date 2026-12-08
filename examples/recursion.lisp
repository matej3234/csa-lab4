(define (print-num n)              ; print a number in decimal (recursive)
  (if (< n 0)
      (begin (write-char 45) (print-num (- 0 n)))   ; 45 = '-'
      (begin
        (if (> n 9) (print-num (/ n 10)) 0)
        (write-char (+ 48 (mod n 10)))              ; 48 = '0'
        n)))

(define (fact n)
  (if (= n 0) 1 (* n (fact (- n 1)))))

(define (fib n)
  (if (< n 2) n (+ (fib (- n 1)) (fib (- n 2)))))

(print-num (fact 10)) (write-char 10)
(print-num (fib 10))  (write-char 10)
