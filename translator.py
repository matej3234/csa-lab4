"""Translator: our Lisp -> machine code (instruction memory) + data memory image.

Usage: python translator.py <source.lisp> <target>
Writes <target> (instruction memory), <target>.data (data memory image)
and <target>.lst (listing: address - HEXCODE - mnemonic).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

from isa import (
    DATA_MEM_SIZE,
    DATA_START,
    POLY_MAX,
    PORT_IN,
    PORT_OUT,
    SP,
    Instr,
    Mode,
    Op,
    Operand,
    idx,
    imm,
    mem,
    off,
    reg,
)

# ---------------------------------------------------------------- parsing


@dataclass(frozen=True)
class Str:
    text: str


Expr = int | str | Str | list["Expr"]


ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "0": "\0"}


def read_string(src: str, i: int) -> tuple[Str, int]:
    """Read a string literal starting after the opening quote; return it and the index after the closing quote."""
    text = ""
    while i < len(src) and src[i] != '"':
        if src[i] == "\\":
            i += 1
            if i >= len(src) or src[i] not in ESCAPES:
                raise SyntaxError("bad escape in string")
            text += ESCAPES[src[i]]
        else:
            text += src[i]
        i += 1
    if i >= len(src):
        raise SyntaxError("unterminated string")
    return Str(text), i + 1


def tokenize(src: str) -> list[str | Str]:
    tokens: list[str | Str] = []
    i = 0
    while i < len(src):
        c = src[i]
        if c.isspace():
            i += 1
        elif c == ";":
            while i < len(src) and src[i] != "\n":
                i += 1
        elif c in "()":
            tokens.append(c)
            i += 1
        elif c == '"':
            s, i = read_string(src, i + 1)
            tokens.append(s)
        else:
            j = i
            while j < len(src) and not src[j].isspace() and src[j] not in '();"':
                j += 1
            tokens.append(src[i:j])
            i = j
    return tokens


def parse(src: str) -> list[Expr]:
    stack: list[list[Expr]] = [[]]
    for t in tokenize(src):
        if t == "(":
            stack.append([])
        elif t == ")":
            assert len(stack) > 1, "unexpected )"
            done = stack.pop()
            stack[-1].append(done)
        elif isinstance(t, Str):
            stack[-1].append(t)
        else:
            try:
                stack[-1].append(int(t))
            except ValueError:
                stack[-1].append(t)
    assert len(stack) == 1, "missing )"
    return stack[0]


# ---------------------------------------------------------------- code generation

CMP_FALSE_JUMP = {"=": Op.BNE, "!=": Op.BEQ, "<": Op.BGE, ">": Op.BGE}
CMP_TRUE_JUMP = {"=": Op.BEQ, "!=": Op.BNE, "<": Op.BLT, ">": Op.BLT}
ARITH = {"+": Op.ADD, "-": Op.SUB, "*": Op.MUL, "/": Op.DIV, "mod": Op.MOD}


@dataclass
class Function:
    params: list[str]
    body: list[Expr]


@dataclass
class Translator:
    code: list[Instr | str] = field(default_factory=list)  # str = label
    data: list[int] = field(default_factory=list)  # data memory words from DATA_START
    data_notes: list[tuple[int, str]] = field(default_factory=list)
    globals_: dict[str, int] = field(default_factory=dict)  # variable -> address
    arrays: dict[str, int] = field(default_factory=dict)  # array name -> address
    strings: dict[str, int] = field(default_factory=dict)
    functions: dict[str, Function] = field(default_factory=dict)
    params: list[str] = field(default_factory=list)
    depth: int = 0  # words pushed since function entry
    labels: int = 0

    # --- helpers
    def emit(self, op: Op, *args: Operand, comment: str = "") -> None:
        self.code.append(Instr(op, list(args), comment))
        if op == Op.PUSH:
            self.depth += 1
        elif op == Op.POP:
            self.depth -= 1

    def label(self, hint: str) -> str:
        self.labels += 1
        return f".{hint}{self.labels}"

    def place(self, lab: str) -> None:
        self.code.append(lab)

    def alloc(self, words: list[int], note: str) -> int:
        addr = DATA_START + 4 * len(self.data)
        self.data += words
        self.data_notes.append((addr, note))
        return addr

    def string(self, text: str) -> int:
        if text not in self.strings:
            self.strings[text] = self.alloc([ord(c) for c in text] + [0], repr(text))
        return self.strings[text]

    def var(self, name: str) -> int:
        if name not in self.globals_:
            self.globals_[name] = self.alloc([0], f"var {name}")
        return self.globals_[name]

    # --- simple operands: things a CISC instruction can use directly
    def simple(self, e: Expr) -> Operand | None:
        if isinstance(e, int):
            return imm(e)
        if isinstance(e, Str):
            return imm(self.string(e.text))
        if isinstance(e, str):
            if e in self.params:
                i = self.params.index(e)
                return off(SP, 4 + 4 * i + 4 * self.depth)
            if e in self.arrays:
                return imm(self.arrays[e])
            if e in self.globals_:
                return mem(self.globals_[e])
            raise SyntaxError(f"unknown name: {e}")
        return None

    # --- program
    def program(self, forms: list[Expr]) -> None:
        # pass 1: collect globals, arrays and functions (so order does not matter)
        for f in forms:
            self.collect(f, [])
        self.emit(Op.MOV, imm(DATA_MEM_SIZE), reg(SP), comment="stack at the top")
        for f in forms:
            if isinstance(f, list) and f and f[0] in ("define", "defarray"):
                continue
            self.expr(f)
        self.emit(Op.HALT)
        for name, fn in self.functions.items():
            self.place(name)
            self.params, self.depth = fn.params, 0
            for e in fn.body:
                self.expr(e)
            self.emit(Op.RET)
        self.params = []

    def collect(self, e: Expr, params: list[str]) -> None:
        if not isinstance(e, list) or not e:
            return
        head = e[0]
        if head == "defarray":
            name, size = e[1], e[2]
            assert isinstance(name, str) and isinstance(size, int)
            self.arrays[name] = self.alloc([0] * size, f"array {name}[{size}]")
            return
        if head == "define":
            sig = e[1]
            assert isinstance(sig, list) and all(isinstance(p, str) for p in sig)
            name = sig[0]
            assert isinstance(name, str)
            fn = Function([str(p) for p in sig[1:]], e[2:])
            self.functions[name] = fn
            for x in fn.body:
                self.collect(x, fn.params)
            return
        if head == "set":
            target = e[1]
            assert isinstance(target, str)
            if target not in params:
                self.var(target)
        for x in e[1:]:
            self.collect(x, params)

    # --- expressions: result always in R0
    def expr(self, e: Expr) -> None:  # noqa: C901, PLR0912, PLR0915 -- one case per language form
        s = self.simple(e) if not isinstance(e, list) else None
        if s is not None:
            self.emit(Op.MOV, s, reg(0))
            return
        assert isinstance(e, list) and e, f"bad expression {e!r}"
        head, args = e[0], e[1:]
        if head == "set":
            self.expr(args[1])
            target = self.simple(args[0])
            assert target is not None and target.mode != Mode.IMM
            self.emit(Op.MOV, reg(0), target)
        elif head == "if":
            assert len(args) == 3, "if needs a condition, then and else"
            else_l, end_l = self.label("else"), self.label("endif")
            self.branch_if_false(args[0], else_l)
            self.expr(args[1])
            self.emit(Op.JMP, imm(end_l))
            self.place(else_l)
            self.expr(args[2])
            self.place(end_l)
        elif head == "loop":
            self.loop(args[0], args[1:])
        elif head == "begin":
            for x in args:
                self.expr(x)
        elif head in ARITH:
            if head == "+" and self.try_poly(e):
                return
            self.binary(ARITH[head], args[0], args[1])
        elif head in CMP_TRUE_JUMP:
            true_l, end_l = self.label("true"), self.label("endcmp")
            self.compare(head, args[0], args[1])
            self.emit(CMP_TRUE_JUMP[head], imm(true_l))
            self.emit(Op.MOV, imm(0), reg(0))
            self.emit(Op.JMP, imm(end_l))
            self.place(true_l)
            self.emit(Op.MOV, imm(1), reg(0))
            self.place(end_l)
        elif head == "carry":
            true_l, end_l = self.label("carry"), self.label("endcarry")
            self.binary(Op.ADD, args[0], args[1])
            self.emit(Op.BCS, imm(true_l))
            self.emit(Op.MOV, imm(0), reg(0))
            self.emit(Op.JMP, imm(end_l))
            self.place(true_l)
            self.emit(Op.MOV, imm(1), reg(0))
            self.place(end_l)
        elif head == "aref":
            self.element_address(args[0], args[1])
        elif head == "aset":
            self.aset(args[0], args[1], args[2])
        elif head == "read-char":
            self.emit(Op.MOV, mem(PORT_IN), reg(0))
        elif head == "write-char":
            self.expr(args[0])
            self.emit(Op.MOV, reg(0), mem(PORT_OUT))
        elif isinstance(head, str) and head in self.functions:
            self.call(head, args)
        else:
            raise SyntaxError(f"unknown form: {head}")

    def binary(self, op: Op, a: Expr, b: Expr) -> None:
        """R0 = a op b. If b is simple, use it directly as a memory/immediate operand."""
        sb = self.simple(b) if not isinstance(b, list) else None
        if sb is not None:
            self.expr(a)
            sb = self.simple(b)  # re-evaluate: stack offsets may differ
            assert sb is not None
            self.emit(op, sb, reg(0))
            return
        self.expr(b)
        self.emit(Op.PUSH, reg(0))
        self.expr(a)
        self.emit(Op.POP, reg(1))
        self.emit(op, reg(1), reg(0))

    def compare(self, cmp: str, a: Expr, b: Expr) -> None:
        """Set flags for a ? b. For '>' the operands are swapped, so blt/bge work."""
        if cmp == ">":
            a, b = b, a
        self.binary(Op.CMP, a, b)

    def branch_if_false(self, cond: Expr, target: str) -> None:
        if isinstance(cond, list) and cond and cond[0] in CMP_FALSE_JUMP:
            head = cond[0]
            assert isinstance(head, str)
            self.compare(head, cond[1], cond[2])
            self.emit(CMP_FALSE_JUMP[head], imm(target))
        else:
            self.expr(cond)
            self.emit(Op.CMP, imm(0), reg(0))
            self.emit(Op.BEQ, imm(target))

    def loop(self, cond: Expr, body: list[Expr]) -> None:
        top, end = self.label("loop"), self.label("endloop")
        self.emit(Op.MOV, imm(0), reg(0))
        self.emit(Op.PUSH, reg(0), comment="loop result slot")
        self.place(top)
        self.branch_if_false(cond, end)
        for x in body:
            self.expr(x)
        self.emit(Op.MOV, reg(0), off(SP, 0))
        self.emit(Op.JMP, imm(top))
        self.place(end)
        self.emit(Op.POP, reg(0))

    def call(self, name: str, args: list[Expr]) -> None:
        fn = self.functions[name]
        assert len(args) == len(fn.params), f"{name}: wrong number of arguments"
        for a in reversed(args):
            self.expr(a)
            self.emit(Op.PUSH, reg(0))
        self.emit(Op.CALL, imm(name))
        if args:
            self.emit(Op.ADD, imm(4 * len(args)), reg(SP))
            self.depth -= len(args)

    def element_address(self, arr: Expr, index: Expr, write: bool = False) -> Operand | None:
        """aref: R0 = arr[index]. With write=True returns an operand for arr[index] instead."""
        if isinstance(arr, str) and arr in self.arrays:
            self.expr(index)
            self.emit(Op.MOV, reg(0), reg(1))
            target = idx(self.arrays[arr], 1)
        else:  # arr is a pointer value (e.g. a string passed as an argument)
            self.expr(index)
            self.emit(Op.PUSH, reg(0))
            self.expr(arr)
            self.emit(Op.POP, reg(1))
            self.emit(Op.MUL, imm(4), reg(1))
            self.emit(Op.ADD, reg(0), reg(1))
            target = off(1, 0)
        if write:
            return target
        self.emit(Op.MOV, target, reg(0))
        return None

    def aset(self, arr: Expr, index: Expr, value: Expr) -> None:
        self.expr(value)
        self.emit(Op.PUSH, reg(0))
        target = self.element_address(arr, index, write=True)
        assert target is not None
        self.emit(Op.POP, reg(0))
        self.emit(Op.MOV, reg(0), target)

    # --- poly: sum of (constant * value) terms in one instruction
    @staticmethod
    def poly_terms(e: Expr) -> list[tuple[int, Expr]]:
        """(+ (+ (* 3 a) (* 2 b)) c) -> [(3, a), (2, b), (1, c)]"""
        if isinstance(e, list) and e and e[0] == "+" and len(e) == 3:
            return Translator.poly_terms(e[1]) + Translator.poly_terms(e[2])
        if isinstance(e, list) and e and e[0] == "*" and len(e) == 3:
            if isinstance(e[1], int):
                return [(e[1], e[2])]
            if isinstance(e[2], int):
                return [(e[2], e[1])]
        return [(1, e)]

    def try_poly(self, e: list[Expr]) -> bool:
        pairs = self.poly_terms(e)
        has_mul = any(c != 1 for c, _ in pairs)
        arefs = [x for _, x in pairs if isinstance(x, list)]
        ok = has_mul and 2 <= len(pairs) <= POLY_MAX and len(arefs) <= 3 and all(self.poly_value(x) for _, x in pairs)
        if not ok:
            return False
        # compute array indices into R1..R3
        regs = iter((1, 2, 3))
        idx_regs: list[int] = []
        for x in arefs:
            assert isinstance(x, list)
            self.expr(x[2])
            self.emit(Op.PUSH, reg(0))
            idx_regs.append(next(regs))
        for r in reversed(idx_regs):
            self.emit(Op.POP, reg(r))
        operands: list[Operand] = []
        k = 0
        for c, value in pairs:
            operands.append(imm(c))
            if isinstance(value, list):
                name = value[1]
                assert isinstance(name, str)
                operands.append(idx(self.arrays[name], idx_regs[k]))
                k += 1
            else:
                op = self.simple(value)
                assert op is not None
                operands.append(op)
        self.code.append(Instr(Op.POLY, [*operands, reg(0)]))
        return True

    def poly_value(self, x: Expr) -> bool:
        if isinstance(x, str):
            return x in self.params or x in self.globals_
        return isinstance(x, list) and len(x) == 3 and x[0] == "aref" and isinstance(x[1], str) and x[1] in self.arrays

    # --- output
    def assemble(self) -> tuple[bytes, list[str]]:
        addrs: dict[str, int] = {}
        pc = 0
        for item in self.code:
            if isinstance(item, str):
                addrs[item] = pc
            else:
                pc += item.size()
        code = bytearray()
        listing: list[str] = []
        for item in self.code:
            if isinstance(item, str):
                listing.append(f"{item}:")
                continue
            raw = item.encode(addrs)
            text = item.text(addrs)
            note = f"  ; {item.comment}" if item.comment else ""
            listing.append(f"{len(code):4} - {raw.hex().upper():<22} - {text}{note}")
            code += raw
        return bytes(code), listing

    def data_image(self) -> tuple[bytes, list[str]]:
        image = bytearray(DATA_START)
        for w in self.data:
            image += (w & 0xFFFFFFFF).to_bytes(4, "little")
        listing = [f"{a:4} - {note}" for a, note in self.data_notes]
        return bytes(image), listing


def translate(src: str) -> tuple[bytes, bytes, str]:
    t = Translator()
    t.program(parse(src))
    code, lst = t.assemble()
    data, dlst = t.data_image()
    if len(data) >= DATA_MEM_SIZE:
        raise ValueError(f"static data ({len(data)} bytes) does not fit in data memory ({DATA_MEM_SIZE} bytes)")
    listing = "\n".join(["; instruction memory", *lst, "", "; data memory", *dlst]) + "\n"
    return code, data, listing


def main(source: str, target: str) -> None:
    code, data, listing = translate(Path(source).read_text(encoding="utf-8"))
    Path(target).write_bytes(code)
    Path(target + ".data").write_bytes(data)
    Path(target + ".lst").write_text(listing, encoding="utf-8")
    print(f"instructions: {len(code)} bytes, data: {len(data)} bytes")


if __name__ == "__main__":
    assert len(sys.argv) == 3, "usage: translator.py <source.lisp> <target>"
    main(sys.argv[1], sys.argv[2])
