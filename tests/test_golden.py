"""Golden tests: each YAML file holds the program, its input and the expected
machine code listing, output and processor log.

Run with UPDATE_GOLDEN=1 to regenerate the expected parts.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
import yaml

from machine import simulate
from translator import translate

GOLDEN = Path(__file__).parent / "golden"
UPDATE = os.environ.get("UPDATE_GOLDEN") == "1"


def _block(dumper: yaml.Dumper, data: str) -> yaml.ScalarNode:
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


yaml.add_representer(str, _block)


def run(case: dict[str, Any]) -> dict[str, str]:
    code, data, listing = translate(case["in_source"])
    output, log, _ = simulate(code, data, case["in_stdin"], log_limit=case.get("log_limit", 0))
    if case.get("log_limit"):
        log = [*log[: case["log_limit"]], "...", log[-1]]
    return {"out_code": listing, "out_stdout": output, "out_log": "\n".join(log) + "\n"}


@pytest.mark.parametrize("path", sorted(GOLDEN.glob("*.yml")), ids=lambda p: p.stem)
def test_golden(path: Path) -> None:
    case = yaml.safe_load(path.read_text(encoding="utf-8"))
    actual = run(case)
    if UPDATE:
        case.update(actual)
        path.write_text(yaml.dump(case, allow_unicode=True, sort_keys=False, width=200), encoding="utf-8")
        return
    for key, value in actual.items():
        assert value == case[key], f"{path.stem}: {key} differs"


@pytest.mark.parametrize("path", sorted(GOLDEN.glob("*.yml")), ids=lambda p: p.stem)
def test_golden_source_matches_example(path: Path) -> None:
    """The program in each golden file is the same as examples/<name>.lisp."""
    case = yaml.safe_load(path.read_text(encoding="utf-8"))
    example = path.parent.parent.parent / "examples" / f"{path.stem}.lisp"
    assert case["in_source"] == example.read_text(encoding="utf-8")
