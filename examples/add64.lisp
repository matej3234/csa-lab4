; 64-bit addition: each number is two 32-bit words (hi, lo)
; input/output in hex, 16 digits
(define (top-nibble x)              ; upper 4 bits of a 32-bit word
  (if (< x 0)
      (+ 8 (/ (- x -2147483648) 268435456))
      (/ x 268435456)))

(define (hex-digit c)               ; '0'-'9', 'a'-'f' -> 0..15
  (if (< c 97) (- c 48) (- c 87)))

(define (read-hex64)                ; sets hi and lo
  (set hi 0)
  (set lo 0)
  (set c (read-char))
  (loop (!= c 10)
    (set hi (+ (* hi 16) (top-nibble lo)))    ; shift (hi,lo) left by 4 bits
    (set lo (+ (* lo 16) (hex-digit c)))
    (set c (read-char)))
  lo)

(define (print-hex32 x)
  (set k 0)
  (loop (< k 8)
    (set d (top-nibble x))
    (write-char (if (< d 10) (+ d 48) (+ d 87)))
    (set x (* x 16))
    (set k (+ k 1))))

(read-hex64) (set a-hi hi) (set a-lo lo)
(read-hex64) (set b-hi hi) (set b-lo lo)

(set r-lo (+ a-lo b-lo))
(set r-hi (+ (+ a-hi b-hi) (carry a-lo b-lo)))   ; high words + carry from low

(print-hex32 r-hi)
(print-hex32 r-lo)
(write-char 10)
