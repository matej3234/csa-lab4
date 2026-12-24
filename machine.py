"""Processor model: DataPath + microcoded ControlUnit, simulated tick by tick.

Usage: python machine.py <code_file> <input_file>
(<code_file>.data must exist next to it: the data memory image from the translator.)
"""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path

from isa import DATA_MEM_SIZE, PORT_IN, PORT_OUT, SP, WORD_MASK, Mode, decode, to_signed
from microcode import (
    IM_BYTE,
    IM_NONE,
    IM_WORD,
    LABEL_AT,
    MICROCODE,
    MODE_MAP,
    OPCODE_MAP,
    Alu,
    Next,
    Wr,
)
from microcode import (
    field as uf,
)

logger = logging.getLogger(__name__)


class EndOfInputError(Exception):
    """The input stream is empty: the simulation stops (stream IO)."""


class HaltedError(Exception):
    pass


class MemoryFaultError(Exception):
    """A data memory access to an unaligned or nonexistent address: the simulation stops."""


# ---------------------------------------------------------------- memory and IO


@dataclass
class DataMemory:
    """Single-port data memory, byte-addressed, little-endian words. One access = 1 tick."""

    cells: bytearray

    def access(self, addr: int, write: bool, data: int) -> tuple[int, str]:
        """Read or write one word. Returns (value on the bus, note for the log)."""
        if addr % 4 != 0 or not 0 <= addr <= len(self.cells) - 4:
            raise MemoryFaultError(f"bad address {addr}")
        if write:
            self.cells[addr : addr + 4] = (data & WORD_MASK).to_bytes(4, "little")
            return data, f"MEM[{addr}] <- {data}"
        value = to_signed(int.from_bytes(self.cells[addr : addr + 4], "little"))
        return value, f"MEM[{addr}] -> {value}"


@dataclass
class IO:
    """Memory-mapped stream IO. The decoder only produces signals (is_io, rd_in, wr_out)."""

    inp: list[int]
    out: list[int] = field(default_factory=list)

    def read(self) -> int:
        if not self.inp:
            raise EndOfInputError
        return self.inp.pop(0)

    def write(self, v: int) -> None:
        self.out.append(v & 0xFF)


# ---------------------------------------------------------------- ALU


def alu(op: int, left: int, right: int) -> tuple[int, int, int, int]:
    """Returns (result, Z, N, C). The ALU works with exact integers, then wraps to 32 bits."""
    c = 0
    if op == Alu.ADD:
        exact = left + right
        c = int((left & WORD_MASK) + (right & WORD_MASK) > WORD_MASK)
    elif op == Alu.SUB:
        exact = left - right
    elif op == Alu.MUL:
        exact = left * right
    elif op == Alu.DIV:
        exact = int(left / right) if right != 0 else 0
    elif op == Alu.MOD:
        exact = left - right * int(left / right) if right != 0 else 0
    elif op == Alu.PASS_L:
        exact = left
    elif op == Alu.PASS_R:
        exact = right
    elif op == Alu.IDX:
        exact = right + left * 4
    else:  # ZERO
        exact = 0
    result = to_signed(exact)
    return result, int(result == 0), int(exact < 0), c


# ---------------------------------------------------------------- processor


@dataclass
class DataPath:
    memory: bytearray
    io: IO
    regs: list[int] = field(default_factory=lambda: [0] * 5)
    a: int = 0
    b: int = 0
    acc: int = 0
    ar: int = 0
    z: int = 0
    n: int = 0
    c: int = 0
    mem: DataMemory = field(init=False)

    def __post_init__(self) -> None:
        self.mem = DataMemory(self.memory)


@dataclass
class ControlUnit:
    code: bytes
    dp: DataPath
    pc: int = 0
    spec: int = 0
    imm: int = 0
    cnt: int = 0
    upc: int = 0
    uret: int = 0
    tick_no: int = 0
    instr_no: int = 0
    note: str = ""

    def im_bus(self, size: int) -> int:
        """Instruction memory read at PC. Cells after the program are empty (0 = halt)."""
        raw = self.code[self.pc : self.pc + size].ljust(size, b"\0")
        if size == 1:
            return raw[0]
        return to_signed(int.from_bytes(raw, "little"))

    def tick(self) -> None:  # noqa: C901, PLR0912, PLR0915 -- one tick of the whole schema
        """One clock tick: combinational part (buses, muxes, ALU), then all latches at once."""
        dp = self.dp
        w = MICROCODE[self.upc]

        def f(name: str) -> int:
            return uf(w, name)

        if f("halt"):
            raise HaltedError
        self.note = ""
        # --- instruction memory bus
        im_size = {IM_NONE: 0, IM_BYTE: 1, IM_WORD: 4}[f("im")]
        im = self.im_bus(im_size) if im_size else 0
        # --- data side, combinational
        reg_index = SP if f("rs_sel") else (self.spec >> 2) & 7
        reg_out = dp.regs[reg_index]
        left = [dp.a, dp.b, dp.acc, self.pc][f("l_sel")]
        right = [self.imm, dp.a, 4][f("r_sel")]
        res, z, n, c = alu(f("alu"), left, right)
        # --- write-back decoder: wr = none / reg / mem / dst (dst: register or memory, by SPEC.mode)
        dst_is_reg = (self.spec >> 5) == Mode.REG
        wr = f("wr")
        wr_reg = wr == Wr.REG or (wr == Wr.DST and dst_is_reg)
        wr_mem = wr == Wr.MEM or (wr == Wr.DST and not dst_is_reg)
        # --- memory access (data memory or IO, chosen by the IO decoder)
        mem_bus = 0
        if f("mem_rd") or wr_mem:
            if dp.ar == PORT_IN and f("mem_rd"):
                mem_bus = dp.io.read()
                self.note = f"IN  {mem_bus} {chr(mem_bus)!r}"
            elif dp.ar == PORT_OUT and wr_mem:
                dp.io.write(res)
                self.note = f"OUT {res & 0xFF} {chr(res & 0xFF)!r}"
            else:
                mem_bus, self.note = dp.mem.access(dp.ar, bool(wr_mem), res)
        # --- next micro-address
        nxt = f("next")
        cond = [dp.z, dp.n, dp.c, int(self.cnt == 0)][f("cond")] ^ f("inv")
        if nxt == Next.JUMP or (nxt == Next.IF and cond):
            upc_next = f("addr")
        elif nxt == Next.DISP_OP:
            upc_next = OPCODE_MAP[im]
        elif nxt == Next.DISP_MODE:
            upc_next = MODE_MAP[((im >> 5) & 7, f("role"))]
        elif nxt == Next.RET:
            upc_next = self.uret
        else:  # Next.NEXT, or Next.IF with a false condition
            upc_next = self.upc + 1
        # --- latch everything (end of tick)
        if f("latch_a"):
            dp.a = [reg_out, mem_bus, res, im][f("a_sel")]
        if f("latch_b"):
            dp.b = [reg_out, mem_bus][f("b_sel")]
        if f("latch_acc"):
            dp.acc = res
        if f("latch_ar"):
            dp.ar = im if f("ar_sel") == 0 else res
        if f("latch_flags"):
            dp.z, dp.n, dp.c = z, n, c
        if wr_reg:
            dp.regs[reg_index] = res
        if f("latch_spec"):
            self.spec = im
        if f("latch_imm"):
            self.imm = im
        if f("latch_cnt"):
            self.cnt = (im & 7) if f("cnt_sel") == 0 else self.cnt - 1
        if f("latch_pc"):
            self.pc = [self.pc + 1, self.pc + 4, dp.a][f("pc_sel")]
        if nxt == Next.DISP_MODE:
            self.uret = self.upc + 1
        if nxt == Next.DISP_OP:
            self.instr_no += 1
        self.upc = upc_next
        self.tick_no += 1

    def state(self, upc: int) -> str:
        dp = self.dp
        regs = " ".join(f"R{i}={v}" for i, v in enumerate(dp.regs))
        label = LABEL_AT[upc]
        mark = f"{upc}" + (f"({label})" if label else "")
        return (
            f"t={self.tick_no:<6} uPC={mark:<16} PC={self.pc:<5} {regs} "
            f"A={dp.a} B={dp.b} ACC={dp.acc} AR={dp.ar} ZNC={dp.z}{dp.n}{dp.c}"
        )


def simulate(
    code: bytes,
    data: bytes,
    inp: str,
    *,
    limit: int = 3_000_000,
    log_limit: int = 0,
) -> tuple[str, list[str], dict[str, int]]:
    """Run until halt / end of input / tick limit. Returns (output, log lines, stats)."""
    assert len(data) < DATA_MEM_SIZE, "data image does not fit in data memory"
    memory = bytearray(DATA_MEM_SIZE)
    memory[: len(data)] = data
    io = IO([ord(ch) for ch in inp])
    cu = ControlUnit(code, DataPath(memory, io))
    log: list[str] = []
    stop = "tick limit"
    try:
        while cu.tick_no < limit:
            upc = cu.upc
            if upc == 0 and (log_limit == 0 or len(log) < log_limit):
                text, _ = decode(code, cu.pc)
                log.append(f"--- [{cu.pc}] {text}")
            cu.tick()
            if log_limit == 0 or len(log) < log_limit:
                line = cu.state(upc)
                log.append(line + (f"  | {cu.note}" if cu.note else ""))
    except HaltedError:
        stop = "halt"
    except EndOfInputError:
        stop = "end of input"
    except MemoryFaultError as fault:
        stop = str(fault)
    output = "".join(chr(ch) for ch in io.out)
    stats = {
        "ticks": cu.tick_no,
        "instructions": cu.instr_no,
    }
    log.append(f"stop: {stop}; " + ", ".join(f"{k}={v}" for k, v in stats.items()))
    return output, log, stats


def main(code_file: str, input_file: str) -> None:
    code = Path(code_file).read_bytes()
    data = Path(code_file + ".data").read_bytes()
    inp = Path(input_file).read_text(encoding="utf-8")
    output, log, _ = simulate(code, data, inp, log_limit=5000)
    for line in log:
        logger.debug(line)
    print(output, end="")
    print(log[-1])


if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG, format="%(message)s")
    assert len(sys.argv) == 3, "usage: machine.py <code_file> <input_file>"
    main(sys.argv[1], sys.argv[2])
