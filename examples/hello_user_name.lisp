(define (print-str s)              ; print a cstr
  (set ps-i 0)
  (loop (!= (aref s ps-i) 0)
    (write-char (aref s ps-i))
    (set ps-i (+ ps-i 1)))
  s)

(defarray name 32)

(define (read-line buf)
  (set rl-i 0)
  (set rl-c (read-char))
  (loop (!= rl-c 10)
    (aset buf rl-i rl-c)
    (set rl-i (+ rl-i 1))
    (set rl-c (read-char)))
  (aset buf rl-i 0))

(print-str "What is your name?\n")
(read-line name)
(print-str "Hello, ")
(print-str name)
(print-str "!\n")
