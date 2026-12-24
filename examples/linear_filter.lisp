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

; input: N, then N numbers (one per line)
; output: Y[i] = 3*X[i] + 2*X[i-1] + X[i-2], with X[-1] = X[-2] = 0
; xs keeps two zeros in front, so X[i] is stored at xs[i+2]
(defarray xs 66)

(set n (read-num))
(if (> n 64) (set n 64) 0)            ; xs holds at most 64 values (+ 2 zeros)
(set i 0)
(loop (< i n)
  (aset xs (+ i 2) (read-num))
  (set i (+ i 1)))

(set i 0)
(loop (< i n)
  (print-num (+ (+ (* 3 (aref xs (+ i 2))) (* 2 (aref xs (+ i 1)))) (aref xs i)))
  (write-char 32)
  (set i (+ i 1)))
(write-char 10)
