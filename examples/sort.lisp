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

; numbers one per line, the list ends with 0 (like a cstr); at most 64 are kept
(defarray nums 64)

(set n 0)
(set x (read-num))
(loop (!= x 0)
  (if (< n 64)
      (begin (aset nums n x) (set n (+ n 1)))
      0)
  (set x (read-num)))

; bubble sort
(set i 0)
(loop (< i n)
  (set j 0)
  (loop (< j (- (- n i) 1))
    (if (> (aref nums j) (aref nums (+ j 1)))
        (begin
          (set tmp (aref nums j))
          (aset nums j (aref nums (+ j 1)))
          (aset nums (+ j 1) tmp))
        0)
    (set j (+ j 1)))
  (set i (+ i 1)))

(set i 0)
(loop (< i n)
  (print-num (aref nums i))
  (write-char 32)
  (set i (+ i 1)))
(write-char 10)
