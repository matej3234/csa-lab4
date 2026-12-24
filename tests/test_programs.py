"""Extra checks: each algorithm on several inputs (only the output is compared)."""

from __future__ import annotations

from pathlib import Path

import pytest

from isa import PORT_OUT, Instr, Op, imm, mem, off, reg
from machine import simulate
from translator import translate

EXAMPLES = Path(__file__).parent.parent / "examples"

CASES = [
    ("is_prime", f"{n}\n", f"{r}\n")
    for n, r in [(2, 1), (5, 1), (4, 0), (7, 1), (8, 0), (283, 1), (284, 0), (293, 1), (1, 0), (0, -1)]
] + [
    ("format_string", "Foo %d bar %d\n232\n43\n", "Foo 232 bar 43"),
    ("format_string", "[%5d]\n42\n", "[   42]"),
    ("format_string", "[%-5d]\n42\n", "[42   ]"),
    ("format_string", "Just text\n", "Just text"),
    ("format_string", "neg %d!\n-17\n", "neg -17!"),
    ("linear_filter", "0\n", "\n"),
    ("linear_filter", "1\n5\n", "15 \n"),
    ("linear_filter", "2\n5\n10\n", "15 40 \n"),
    ("linear_filter", "3\n1\n2\n3\n", "3 8 14 \n"),
    ("linear_filter", "5\n1\n2\n3\n4\n5\n", "3 8 14 20 26 \n"),
    ("add64", "00000000ffffffff\n0000000000000001\n", "0000000100000000\n"),
    ("add64", "123456789abcdef0\n0fedcba987654321\n", "2222222222222211\n"),
    ("sort", "5\n3\n-9\n42\n1\n0\n", "-9 1 3 5 42 \n"),
    ("cat", "abc\nline two\n", "abc\nline two\n"),
    # buffers are bounded: extra input is read but not stored past the end of the array
    (
        "hello_user_name",
        "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA\n",
        "What is your name?\nHello, AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA!\n",
    ),
    ("sort", "".join(f"{k}\n" for k in range(70, 0, -1)) + "0\n", " ".join(str(k) for k in range(7, 71)) + " \n"),
]


@pytest.mark.parametrize(("name", "stdin", "expected"), CASES)
def test_program(name: str, stdin: str, expected: str) -> None:
    code, data, _ = translate((EXAMPLES / f"{name}.lisp").read_text(encoding="utf-8"))
    output, _, _ = simulate(code, data, stdin)
    assert output == expected


def run_machine_code(program: list[Instr]) -> str:
    """Run hand-written instructions (no translator) and return the output."""
    code = b"".join(instr.encode({}) for instr in program)
    output, _, _ = simulate(code, b"", "")
    return output


def test_memory_destinations() -> None:
    """ABS and OFF operands as destinations: the translator never emits these, so test them directly."""
    out = mem(PORT_OUT)
    program = [
        Instr(Op.MOV, [imm(64), mem(256)]),  # addr_abs
        Instr(Op.ADD, [imm(1), mem(256)]),  # dst_abs: [256] = 65 'A'
        Instr(Op.MOV, [imm(256), reg(1)]),
        Instr(Op.MOV, [imm(1), off(1, 4)]),  # addr_off: [260] = 1
        Instr(Op.ADD, [mem(256), off(1, 4)]),  # dst_off: [260] = 66 'B'
        Instr(Op.MOV, [mem(256), out]),
        Instr(Op.MOV, [off(1, 4), out]),
        Instr(Op.HALT, []),
    ]
    assert run_machine_code(program) == "AB"


def test_immediate_destination_halts() -> None:
    """A destination cannot be an immediate value: the mode map sends it to bad_operand (HALT)."""
    program = [
        Instr(Op.MOV, [imm(ord("X")), mem(PORT_OUT)]),
        Instr(Op.ADD, [reg(0), imm(5)]),
        Instr(Op.MOV, [imm(ord("Y")), mem(PORT_OUT)]),
    ]
    assert run_machine_code(program) == "X"


def test_data_must_fit_in_memory() -> None:
    with pytest.raises(ValueError, match="does not fit"):
        translate("(defarray big 2000) (aset big 0 1)")


def test_unterminated_string() -> None:
    with pytest.raises(SyntaxError, match="unterminated string"):
        translate('(write-char "abc)')


@pytest.mark.parametrize(
    ("code", "stop"),
    [
        (bytes([0x77]), "stop: halt"),  # unknown opcode -> opcode map sends it to bad_operand (halt)
        (bytes([0x01, 0xE0, 0x00]), "stop: halt"),  # undefined mode 7
        (bytes([0x01, 0x04, 0x00]), "stop: halt"),  # no halt at the end: empty instruction memory reads as 0 (halt)
        (bytes([0x01, 0x40, 0x01, 0x01, 0, 0, 0x00, 0x00]), "stop: bad address 257"),  # unaligned data address
        (bytes([0x01, 0x40, 0x00, 0x10, 0, 0, 0x00, 0x00]), "stop: bad address 4096"),  # outside data memory
    ],
)
def test_bad_machine_code_stops_cleanly(code: bytes, stop: str) -> None:
    _, log, _ = simulate(code, bytes(256), "")
    assert log[-1].startswith(stop)
