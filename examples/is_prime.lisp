(define (print-num n)              ; print a number in decimal (recursive)
  (if (< n 0)
      (begin (write-char 45) (print-num (- 0 n)))   ; 45 = '-'
      (begin
        (if (> n 9) (print-num (/ n 10)) 0)
        (write-char (+ 48 (mod n 10)))              ; 48 = '0'
        n)))

(define (read-num)                 ; read digits until Enter
  (set rn-n 0)
  (set rn-sign 1)
  (set rn-c (read-char))
  (if (= rn-c 45) (begin (set rn-sign -1) (set rn-c (read-char))) 0)
  (loop (!= rn-c 10)
    (set rn-n (+ (* rn-n 10) (- rn-c 48)))
    (set rn-c (read-char)))
  (* rn-n rn-sign))

(define (is-prime n)
  (if (< n 1) -1
  (if (= n 1) 0
      (begin
        (set i 2)
        (set prime 1)
        (loop (if (< (* i i) (+ n 1)) (= prime 1) 0)   ; i*i <= n and still prime
          (if (= (mod n i) 0) (set prime 0) 0)
          (set i (+ i 1)))
        prime))))

(print-num (is-prime (read-num)))
(write-char 10)
