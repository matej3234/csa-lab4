"""Extra checks: each algorithm on several inputs (only the output is compared)."""

from __future__ import annotations

from pathlib import Path

import pytest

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
]


@pytest.mark.parametrize(("name", "stdin", "expected"), CASES)
def test_program(name: str, stdin: str, expected: str) -> None:
    code, data, _ = translate((EXAMPLES / f"{name}.lisp").read_text(encoding="utf-8"))
    output, _, _ = simulate(code, data, stdin)
    assert output == expected
