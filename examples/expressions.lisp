(define (print-str s)              ; print a cstr
  (set ps-i 0)
  (loop (!= (aref s ps-i) 0)
    (write-char (aref s ps-i))
    (set ps-i (+ ps-i 1)))
  s)

(define (print-num n)              ; print a number in decimal (recursive)
  (if (< n 0)
      (begin (write-char 45) (print-num (- 0 n)))   ; 45 = '-'
      (begin
        (if (> n 9) (print-num (/ n 10)) 0)
        (write-char (+ 48 (mod n 10)))              ; 48 = '0'
        n)))

; every form returns a value
(set x 1)
(print-str (if (= 1 x) "T\n" "F\n"))          ; if returns a value
(set x (if (= 1 x) 2 3))
(print-num x) (write-char 10)                 ; 2
(set i 0)
(set x (loop (< i 5) (set i (+ i 1))))        ; loop returns its last value
(print-num x) (write-char 10)                 ; 5
(print-num (set x 13)) (write-char 10)        ; set returns the value: 13
(print-num (begin 1 2 3)) (write-char 10)     ; begin returns the last: 3
