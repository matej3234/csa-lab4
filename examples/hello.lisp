(define (print-str s)              ; print a cstr
  (set ps-i 0)
  (loop (!= (aref s ps-i) 0)
    (write-char (aref s ps-i))
    (set ps-i (+ ps-i 1)))
  s)

(print-str "Hello, World!\n")
