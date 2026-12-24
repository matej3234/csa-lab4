"""Instruction set: opcodes, addressing modes, encoding and disassembly."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

WORD_MASK = 0xFFFFFFFF

# memory-mapped IO ports (data memory addresses)
PORT_IN = 0x80
PORT_OUT = 0x84
DATA_START = 0x100  # first address for static data
DATA_MEM_SIZE = 0x1000  # bytes; the stack starts at the top
SP = 4  # R4 is the stack pointer


class Op(IntEnum):
    HALT = 0x00
    MOV = 0x01
    PUSH = 0x02
    POP = 0x03
    ADD = 0x10
    SUB = 0x11
    MUL = 0x12
    DIV = 0x13
    MOD = 0x14
    CMP = 0x15
    JMP = 0x20
    BEQ = 0x21
    BNE = 0x22
    BLT = 0x23
    BGE = 0x24
    BCS = 0x25
    CALL = 0x30
    RET = 0x31
    POLY = 0x40


class Mode(IntEnum):
    REG = 0  # R1
    IMM = 1  # #5
    ABS = 2  # [100]
    OFF = 3  # [R4 + 8]
    IDX = 4  # [100 + R1*4]


# number of operands of each instruction (poly is special: n pairs + dst)
OPERANDS = {
    Op.HALT: 0,
    Op.RET: 0,
    Op.PUSH: 1,
    Op.POP: 1,
    Op.JMP: 1,
    Op.BEQ: 1,
    Op.BNE: 1,
    Op.BLT: 1,
    Op.BGE: 1,
    Op.BCS: 1,
    Op.CALL: 1,
}
POLY_MAX = 7  # n is a 3-bit field


def to_signed(x: int) -> int:
    x &= WORD_MASK
    return x - (1 << 32) if x & 0x80000000 else x


@dataclass(frozen=True)
class Operand:
    mode: Mode
    reg: int = 0
    value: int | str = 0  # number, or a label resolved by the translator

    def spec_byte(self) -> int:
        return (int(self.mode) << 5) | (self.reg << 2)

    def size(self) -> int:
        return 1 if self.mode == Mode.REG else 5

    def text(self, resolve: dict[str, int] | None = None) -> str:
        v: int | str = self.value
        if isinstance(v, str) and resolve is not None:
            v = f"{resolve[v]} ({v})"
        if self.mode == Mode.REG:
            return f"R{self.reg}"
        if self.mode == Mode.IMM:
            return f"#{v}"
        if self.mode == Mode.ABS:
            return f"[{v}]"
        if self.mode == Mode.OFF:
            return f"[R{self.reg} + {v}]"
        return f"[{v} + R{self.reg}*4]"


def reg(n: int) -> Operand:
    return Operand(Mode.REG, n)


def imm(v: int | str) -> Operand:
    return Operand(Mode.IMM, 0, v)


def mem(addr: int | str) -> Operand:
    return Operand(Mode.ABS, 0, addr)


def off(r: int, v: int) -> Operand:
    return Operand(Mode.OFF, r, v)


def idx(base: int | str, r: int) -> Operand:
    return Operand(Mode.IDX, r, base)


@dataclass
class Instr:
    op: Op
    args: list[Operand]
    comment: str = ""

    def size(self) -> int:
        n = 1 + sum(a.size() for a in self.args)
        return n + 1 if self.op == Op.POLY else n

    def text(self, resolve: dict[str, int] | None = None) -> str:
        name = self.op.name.lower()
        ops = ", ".join(a.text(resolve) for a in self.args)
        if self.op == Op.POLY:
            return f"{name} {(len(self.args) - 1) // 2}, {ops}"
        return f"{name} {ops}" if self.args else name

    def encode(self, resolve: dict[str, int]) -> bytes:
        out = bytearray([int(self.op)])
        if self.op == Op.POLY:
            out.append((len(self.args) - 1) // 2)
        for a in self.args:
            out.append(a.spec_byte())
            if a.mode != Mode.REG:
                v = a.value if isinstance(a.value, int) else resolve[a.value]
                out += (v & WORD_MASK).to_bytes(4, "little")
        return bytes(out)


OPCODES = {int(o) for o in Op}
MODES = {int(m) for m in Mode}


def decode(code: bytes, pc: int) -> tuple[str, int]:
    """Disassemble one instruction at pc. Returns (text, size). Used by logs."""
    code = code + bytes(16)  # cells after the program read as 0 (halt)
    if code[pc] not in OPCODES:
        return f"??? (unknown opcode {code[pc]:02X})", 1
    op = Op(code[pc])
    p = pc + 1
    parts: list[str] = []
    count = OPERANDS.get(op, 2)
    prefix = ""
    if op == Op.POLY:
        n = code[p] & 7
        p += 1
        count = 2 * n + 1
        prefix = f"{n}, "
    for _ in range(count):
        spec = code[p]
        p += 1
        if spec >> 5 not in MODES:
            parts.append(f"??? (mode {spec >> 5})")
            break
        m, r = Mode(spec >> 5), (spec >> 2) & 7
        v = 0
        if m != Mode.REG:
            v = to_signed(int.from_bytes(code[p : p + 4], "little"))
            p += 4
        parts.append(Operand(m, r, v).text())
    name = op.name.lower()
    return (f"{name} {prefix}" + ", ".join(parts)).strip(), p - pc
