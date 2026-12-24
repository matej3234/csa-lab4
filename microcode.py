"""Microcode: the micro-instruction format and the microprogram.

A micro-instruction is a bit field (one integer). The microprogram below is written
symbolically and assembled into MICROCODE, a list of integers: the contents of the
microcode memory. The control unit reads a word from it every tick and decodes the fields.
"""

from __future__ import annotations

from enum import IntEnum

from isa import Mode, Op


class Wr(IntEnum):
    """Where the result (RES) is written. Write-back decode turns it into wr_reg / wr_mem."""

    NONE = 0
    REG = 1  # the register chosen by MUX_RS (used for SP)
    MEM = 2  # data memory at AR (used for the stack)
    DST = 3  # the destination operand: register or memory, chosen by SPEC.mode


class Alu(IntEnum):
    ADD = 0
    SUB = 1
    MUL = 2
    DIV = 3
    MOD = 4
    PASS_L = 5
    PASS_R = 6
    IDX = 7  # R + L*4 (array element address)
    ZERO = 8


class Next(IntEnum):
    NEXT = 0  # uPC + 1
    JUMP = 1  # addr
    IF = 2  # addr if (cond xor inv) else uPC + 1
    DISP_OP = 3  # opcode map (IM bus)
    DISP_MODE = 4  # mode map (IM bus mode bits, role); uRET <- uPC + 1
    RET = 5  # uRET


class Cond(IntEnum):
    Z = 0
    N = 1
    C = 2
    CNT_ZERO = 3


class Role(IntEnum):
    SRC = 0  # operand value -> A
    DST = 1  # operand value -> B, its address -> AR
    ADDR = 2  # only the address -> AR (for writing)


# mux input numbers (must match the schema)
A_REG, A_MEM, A_RES, A_IM = 0, 1, 2, 3
B_REG, B_MEM = 0, 1
L_A, L_B, L_ACC, L_PC = 0, 1, 2, 3
R_IMM, R_A, R_FOUR = 0, 1, 2
PC_INC1, PC_INC4, PC_A = 0, 1, 2
AR_IM, AR_RES = 0, 1
CNT_IM, CNT_DEC = 0, 1
RS_SPEC, RS_SP = 0, 1
IM_NONE, IM_BYTE, IM_WORD = 0, 1, 2

# (name, width) -- the micro-instruction layout, lowest bits first
FIELDS: list[tuple[str, int]] = [
    ("im", 2),
    ("latch_pc", 1),
    ("pc_sel", 2),
    ("latch_spec", 1),
    ("latch_imm", 1),
    ("latch_cnt", 1),
    ("cnt_sel", 1),
    ("rs_sel", 1),
    ("a_sel", 2),
    ("latch_a", 1),
    ("b_sel", 1),
    ("latch_b", 1),
    ("latch_acc", 1),
    ("l_sel", 2),
    ("r_sel", 2),
    ("alu", 4),
    ("latch_flags", 1),
    ("ar_sel", 1),
    ("latch_ar", 1),
    ("mem_rd", 1),
    ("wr", 2),
    ("halt", 1),
    ("next", 3),
    ("cond", 2),
    ("inv", 1),
    ("role", 2),
    ("addr", 8),
]

SHIFT: dict[str, int] = {}
_pos = 0
for _name, _width in FIELDS:
    SHIFT[_name] = _pos
    _pos += _width
WIDTH = dict(FIELDS)


def field(word: int, name: str) -> int:
    return (word >> SHIFT[name]) & ((1 << WIDTH[name]) - 1)


# ---------------------------------------------------------------- microprogram

Micro = dict[str, int | str]

FETCH_BYTE: Micro = {"im": IM_BYTE, "latch_pc": 1, "pc_sel": PC_INC1}
FETCH_WORD: Micro = {"im": IM_WORD, "latch_pc": 1, "pc_sel": PC_INC4}


def u(*parts: Micro, **kw: int | str) -> Micro:
    m: Micro = {}
    for p in parts:
        m.update(p)
    m.update(kw)
    return m


def operand(role: Role) -> Micro:
    """Read a mode byte into SPEC and jump to the matching operand routine."""
    return u(FETCH_BYTE, latch_spec=1, next=Next.DISP_MODE, role=role)


TO_FETCH: Micro = {"next": Next.JUMP, "addr": "fetch"}
BACK: Micro = {"next": Next.RET}

PROGRAM: list[str | Micro] = [
    "fetch",
    u(FETCH_BYTE, next=Next.DISP_OP),
    # ---- operand routines: SRC (value -> A)
    "src_reg",
    u(rs_sel=RS_SPEC, a_sel=A_REG, latch_a=1, **BACK),
    "src_imm",
    u(FETCH_WORD, a_sel=A_IM, latch_a=1, **BACK),
    "src_abs",
    u(FETCH_WORD, ar_sel=AR_IM, latch_ar=1),
    u(mem_rd=1, a_sel=A_MEM, latch_a=1, **BACK),
    "src_off",
    u(FETCH_WORD, latch_imm=1, rs_sel=RS_SPEC, a_sel=A_REG, latch_a=1),
    u(l_sel=L_A, r_sel=R_IMM, alu=Alu.ADD, ar_sel=AR_RES, latch_ar=1),
    u(mem_rd=1, a_sel=A_MEM, latch_a=1, **BACK),
    "src_idx",
    u(FETCH_WORD, latch_imm=1, rs_sel=RS_SPEC, a_sel=A_REG, latch_a=1),
    u(l_sel=L_A, r_sel=R_IMM, alu=Alu.IDX, ar_sel=AR_RES, latch_ar=1),
    u(mem_rd=1, a_sel=A_MEM, latch_a=1, **BACK),
    # ---- DST (value -> B, address -> AR)
    "dst_reg",
    u(rs_sel=RS_SPEC, b_sel=B_REG, latch_b=1, **BACK),
    "dst_abs",
    u(FETCH_WORD, ar_sel=AR_IM, latch_ar=1),
    u(mem_rd=1, b_sel=B_MEM, latch_b=1, **BACK),
    "dst_off",
    u(FETCH_WORD, latch_imm=1, rs_sel=RS_SPEC, b_sel=B_REG, latch_b=1),
    u(l_sel=L_B, r_sel=R_IMM, alu=Alu.ADD, ar_sel=AR_RES, latch_ar=1),
    u(mem_rd=1, b_sel=B_MEM, latch_b=1, **BACK),
    "dst_idx",
    u(FETCH_WORD, latch_imm=1, rs_sel=RS_SPEC, b_sel=B_REG, latch_b=1),
    u(l_sel=L_B, r_sel=R_IMM, alu=Alu.IDX, ar_sel=AR_RES, latch_ar=1),
    u(mem_rd=1, b_sel=B_MEM, latch_b=1, **BACK),
    # ---- ADDR (address -> AR only)
    "addr_reg",
    u(**BACK),
    "addr_abs",
    u(FETCH_WORD, ar_sel=AR_IM, latch_ar=1, **BACK),
    "addr_off",
    u(FETCH_WORD, latch_imm=1, rs_sel=RS_SPEC, b_sel=B_REG, latch_b=1),
    u(l_sel=L_B, r_sel=R_IMM, alu=Alu.ADD, ar_sel=AR_RES, latch_ar=1, **BACK),
    "addr_idx",
    u(FETCH_WORD, latch_imm=1, rs_sel=RS_SPEC, b_sel=B_REG, latch_b=1),
    u(l_sel=L_B, r_sel=R_IMM, alu=Alu.IDX, ar_sel=AR_RES, latch_ar=1, **BACK),
    "bad_operand",
    u(halt=1),
    # ---- instructions
    "mov",
    operand(Role.SRC),
    operand(Role.ADDR),
    u(r_sel=R_A, alu=Alu.PASS_R, wr=Wr.DST, **TO_FETCH),
]
for _op, _alu in [
    (Op.ADD, Alu.ADD),
    (Op.SUB, Alu.SUB),
    (Op.MUL, Alu.MUL),
    (Op.DIV, Alu.DIV),
    (Op.MOD, Alu.MOD),
]:
    PROGRAM += [
        _op.name.lower(),
        operand(Role.SRC),
        operand(Role.DST),
        u(l_sel=L_B, r_sel=R_A, alu=_alu, latch_flags=1, wr=Wr.DST, **TO_FETCH),
    ]
PROGRAM += [
    "cmp",
    operand(Role.SRC),
    operand(Role.DST),
    u(l_sel=L_B, r_sel=R_A, alu=Alu.SUB, latch_flags=1, **TO_FETCH),
    "push",
    operand(Role.SRC),
    u(rs_sel=RS_SP, b_sel=B_REG, latch_b=1),
    u(l_sel=L_B, r_sel=R_FOUR, alu=Alu.SUB, rs_sel=RS_SP, wr=Wr.REG, ar_sel=AR_RES, latch_ar=1),
    u(r_sel=R_A, alu=Alu.PASS_R, wr=Wr.MEM, **TO_FETCH),
    "pop",
    u(rs_sel=RS_SP, b_sel=B_REG, latch_b=1),
    u(l_sel=L_B, alu=Alu.PASS_L, ar_sel=AR_RES, latch_ar=1),
    u(mem_rd=1, a_sel=A_MEM, latch_a=1),
    u(l_sel=L_B, r_sel=R_FOUR, alu=Alu.ADD, rs_sel=RS_SP, wr=Wr.REG),
    operand(Role.ADDR),
    u(r_sel=R_A, alu=Alu.PASS_R, wr=Wr.DST, **TO_FETCH),
    "jmp",
    operand(Role.SRC),
    u(pc_sel=PC_A, latch_pc=1, **TO_FETCH),
]
# conditional jumps: skip (go to fetch) when the condition is NOT met
for _op, _cond, _inv in [
    (Op.BEQ, Cond.Z, 1),
    (Op.BNE, Cond.Z, 0),
    (Op.BLT, Cond.N, 1),
    (Op.BGE, Cond.N, 0),
    (Op.BCS, Cond.C, 1),
]:
    PROGRAM += [
        _op.name.lower(),
        operand(Role.SRC),
        u(next=Next.IF, cond=_cond, inv=_inv, addr="fetch"),
        u(pc_sel=PC_A, latch_pc=1, **TO_FETCH),
    ]
PROGRAM += [
    "call",
    operand(Role.SRC),
    u(rs_sel=RS_SP, b_sel=B_REG, latch_b=1),
    u(l_sel=L_B, r_sel=R_FOUR, alu=Alu.SUB, rs_sel=RS_SP, wr=Wr.REG, ar_sel=AR_RES, latch_ar=1),
    u(l_sel=L_PC, alu=Alu.PASS_L, wr=Wr.MEM),
    u(pc_sel=PC_A, latch_pc=1, **TO_FETCH),
    "ret",
    u(rs_sel=RS_SP, b_sel=B_REG, latch_b=1),
    u(l_sel=L_B, alu=Alu.PASS_L, ar_sel=AR_RES, latch_ar=1),
    u(mem_rd=1, a_sel=A_MEM, latch_a=1),
    u(l_sel=L_B, r_sel=R_FOUR, alu=Alu.ADD, rs_sel=RS_SP, wr=Wr.REG, pc_sel=PC_A, latch_pc=1, **TO_FETCH),
    "halt",
    u(halt=1),
    "poly",
    u(FETCH_BYTE, latch_cnt=1, cnt_sel=CNT_IM, alu=Alu.ZERO, latch_acc=1),
    "poly_loop",
    operand(Role.SRC),  # coefficient -> A
    operand(Role.DST),  # value -> B
    u(l_sel=L_B, r_sel=R_A, alu=Alu.MUL, a_sel=A_RES, latch_a=1, latch_cnt=1, cnt_sel=CNT_DEC),
    u(l_sel=L_ACC, r_sel=R_A, alu=Alu.ADD, latch_acc=1, next=Next.IF, cond=Cond.CNT_ZERO, inv=1, addr="poly_loop"),
    operand(Role.ADDR),
    u(l_sel=L_ACC, alu=Alu.PASS_L, latch_flags=1, wr=Wr.DST, **TO_FETCH),
]


def assemble() -> tuple[list[int], dict[str, int], list[str]]:
    labels: dict[str, int] = {}
    words: list[Micro] = []
    for item in PROGRAM:
        if isinstance(item, str):
            labels[item] = len(words)
        else:
            words.append(item)
    names = [""] * len(words)
    for name, a in labels.items():
        names[a] = name
    rom: list[int] = []
    for m in words:
        w = 0
        for k, v in m.items():
            val = labels[v] if isinstance(v, str) else int(v)
            assert 0 <= val < (1 << WIDTH[k]), f"{k}={val} does not fit"
            w |= val << SHIFT[k]
        rom.append(w)
    return rom, labels, names


MICROCODE, LABELS, LABEL_AT = assemble()

# ROMs used by the sequencer for dispatch
# Every possible input has an entry, like a real ROM: unused opcodes and modes 5..7 go to bad_operand (halt).
OPCODE_MAP: dict[int, int] = dict.fromkeys(range(256), LABELS["bad_operand"])
for _op in Op:
    OPCODE_MAP[int(_op)] = LABELS[_op.name.lower()]
MODE_MAP: dict[tuple[int, int], int] = {(m, r): LABELS["bad_operand"] for m in range(8) for r in range(4)}
for _m in Mode:
    for _r, _prefix in [(Role.SRC, "src"), (Role.DST, "dst"), (Role.ADDR, "addr")]:
        _label = f"{_prefix}_{_m.name.lower()}"
        MODE_MAP[(int(_m), int(_r))] = LABELS.get(_label, LABELS["bad_operand"])
