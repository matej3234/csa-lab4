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

; input: format line, then one number per line for each %d
; supports %d, %5d (right-aligned), %-5d (left-aligned)
(defarray fmt 33)

(define (read-line buf)            ; keeps at most 32 characters + the final 0
  (set rl-i 0)
  (set rl-c (read-char))
  (loop (!= rl-c 10)
    (if (< rl-i 32)
        (begin (aset buf rl-i rl-c) (set rl-i (+ rl-i 1)))
        0)
    (set rl-c (read-char)))
  (aset buf rl-i 0))

(define (num-len n)                 ; how many characters print-num will output
  (if (< n 0) (+ 1 (num-len (- 0 n)))
      (if (> n 9) (+ 1 (num-len (/ n 10))) 1)))

(define (spaces k)
  (loop (> k 0) (write-char 32) (set k (- k 1))))

(read-line fmt)
(set p 0)
(loop (!= (aref fmt p) 0)
  (if (= (aref fmt p) 37)                       ; 37 = '%'
      (begin
        (set p (+ p 1))
        (set left 0)
        (if (= (aref fmt p) 45) (begin (set left 1) (set p (+ p 1))) 0)   ; '-'
        (set width 0)
        (loop (if (> (aref fmt p) 47) (< (aref fmt p) 58) 0)             ; digit
          (set width (+ (* width 10) (- (aref fmt p) 48)))
          (set p (+ p 1)))
        (set v (read-num))
        (set pad (- width (num-len v)))
        (if (= left 0) (spaces pad) 0)
        (print-num v)
        (if (= left 1) (spaces pad) 0))
      (write-char (aref fmt p)))
  (set p (+ p 1)))
