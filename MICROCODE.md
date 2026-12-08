# Микропрограмма (microcode)

The microcode memory has 96 micro-instructions (addresses 00–5F), 49 bits each. Read it like the БЭВМ
microprogram table: **address, code, label, action**. Every action happens in one tick, and the registers get
their new values at the end of that tick.

How to read the actions:
- `IM[PC] (byte)` / `IM[PC..PC+3] (word)`: read 1 byte / 4 bytes of the current command from instruction memory
- `MEM[AR]`: data memory (through the cache) at address AR. On a cache miss the same micro-instruction repeats
  until the data arrives (about 10 ticks)
- `R[SPEC.reg]`: the register named in the current operand byte; `SP` is R4
- `DST`: the destination operand: a register if its mode is "register", otherwise `MEM[AR]`
- `GOTO opcode map[opcode]`: jump to the recipe of the command that was just read (table 1)
- `μRET ← n; GOTO mode map[mode, role]`: remember where to come back, then jump to the routine that reads
  this operand (table 2)
- `GOTO μRET (back)`: return from the operand routine

## Table 1: opcode map (command → start of its recipe)

| Opcode | Command | Recipe starts at |
|---|---|---|
| 00 | `halt` | halt @ 58 |
| 01 | `mov` | mov @ 1C |
| 02 | `push` | push @ 34 |
| 03 | `pop` | pop @ 38 |
| 10 | `add` | add @ 1F |
| 11 | `sub` | sub @ 22 |
| 12 | `mul` | mul @ 25 |
| 13 | `div` | div @ 28 |
| 14 | `mod` | mod @ 2B |
| 15 | `adc` | adc @ 2E |
| 16 | `cmp` | cmp @ 31 |
| 20 | `jmp` | jmp @ 3E |
| 21 | `beq` | beq @ 40 |
| 22 | `bne` | bne @ 43 |
| 23 | `blt` | blt @ 46 |
| 24 | `bge` | bge @ 49 |
| 25 | `bcs` | bcs @ 4C |
| 30 | `call` | call @ 4F |
| 31 | `ret` | ret @ 54 |
| 40 | `poly` | poly @ 59 |

## Table 2: mode map (operand mode + role → routine)

| Mode | SRC (value → A) | DST (value → B, address → AR) | ADDR (address → AR) |
|---|---|---|---|
| REG | src_reg @ 01 | dst_reg @ 0C | addr_reg @ 15 |
| IMM | src_imm @ 02 | bad_operand @ 1B | bad_operand @ 1B |
| ABS | src_abs @ 04 | dst_abs @ 0D | addr_abs @ 16 |
| OFF | src_off @ 06 | dst_off @ 0F | addr_off @ 17 |
| IDX | src_idx @ 09 | dst_idx @ 12 | addr_idx @ 19 |

## Table 3: the microprogram

| Адрес | Микрокоманда | Метка | Действие |
|---|---|---|---|
| 00 | `0000300000005` | fetch | IM[PC] (byte) → opcode map; PC + 1 → PC; GOTO opcode map[opcode] |
| 01 | `0000500002000` | src_reg | R[SPEC.reg] → A; GOTO μRET (back) |
| 02 | `000000000004E` | src_imm | IM[PC..PC+3] (word) → IMM; PC + 4 → PC |
| 03 | `0000500E03000` |  | IMM → A; GOTO μRET (back) |
| 04 | `000000800004E` | src_abs | IM[PC..PC+3] (word) → IMM, AR; PC + 4 → PC |
| 05 | `0000510002800` |  | MEM[AR] → A; GOTO μRET (back) |
| 06 | `000000000204E` | src_off | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → A |
| 07 | `000000C000000` |  | A + IMM → AR |
| 08 | `0000510002800` |  | MEM[AR] → A; GOTO μRET (back) |
| 09 | `000000000204E` | src_idx | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → A |
| 0A | `000000D000000` |  | IMM + A×4 → AR |
| 0B | `0000510002800` |  | MEM[AR] → A; GOTO μRET (back) |
| 0C | `0000500008000` | dst_reg | R[SPEC.reg] → B; GOTO μRET (back) |
| 0D | `000000800004E` | dst_abs | IM[PC..PC+3] (word) → IMM, AR; PC + 4 → PC |
| 0E | `000051000C000` |  | MEM[AR] → B; GOTO μRET (back) |
| 0F | `000000000804E` | dst_off | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → B |
| 10 | `000000C020000` |  | B + IMM → AR |
| 11 | `000051000C000` |  | MEM[AR] → B; GOTO μRET (back) |
| 12 | `000000000804E` | dst_idx | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → B |
| 13 | `000000D020000` |  | IMM + B×4 → AR |
| 14 | `000051000C000` |  | MEM[AR] → B; GOTO μRET (back) |
| 15 | `0000500000000` | addr_reg | GOTO μRET (back) |
| 16 | `000050800004E` | addr_abs | IM[PC..PC+3] (word) → IMM, AR; PC + 4 → PC; GOTO μRET (back) |
| 17 | `000000000804E` | addr_off | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → B |
| 18 | `000050C020000` |  | B + IMM → AR; GOTO μRET (back) |
| 19 | `000000000804E` | addr_idx | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → B |
| 1A | `000050D020000` |  | IMM + B×4 → AR; GOTO μRET (back) |
| 1B | `0000080000000` | bad_operand | HALT |
| 1C | `0000400000025` | mov | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 1D; GOTO mode map[mode, SRC] |
| 1D | `0010400000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 1E; GOTO mode map[mode, ADDR] |
| 1E | `0000142E80000` |  | A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 1F | `0000400000025` | add | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 20; GOTO mode map[mode, SRC] |
| 20 | `0008400000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 21; GOTO mode map[mode, DST] |
| 21 | `00001420A0000` |  | B + A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 22 | `0000400000025` | sub | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 23; GOTO mode map[mode, SRC] |
| 23 | `0008400000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 24; GOTO mode map[mode, DST] |
| 24 | `00001422A0000` |  | B − A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 25 | `0000400000025` | mul | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 26; GOTO mode map[mode, SRC] |
| 26 | `0008400000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 27; GOTO mode map[mode, DST] |
| 27 | `00001424A0000` |  | B × A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 28 | `0000400000025` | div | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 29; GOTO mode map[mode, SRC] |
| 29 | `0008400000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 2A; GOTO mode map[mode, DST] |
| 2A | `00001426A0000` |  | B / A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 2B | `0000400000025` | mod | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 2C; GOTO mode map[mode, SRC] |
| 2C | `0008400000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 2D; GOTO mode map[mode, DST] |
| 2D | `00001428A0000` |  | B mod A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 2E | `0000400000025` | adc | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 2F; GOTO mode map[mode, SRC] |
| 2F | `0008400000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 30; GOTO mode map[mode, DST] |
| 30 | `0000142AA0000` |  | B + A + C → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 31 | `0000400000025` | cmp | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 32; GOTO mode map[mode, SRC] |
| 32 | `0008400000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 33; GOTO mode map[mode, DST] |
| 33 | `00001022A0000` |  | B − A → flags Z, N, C; GOTO fetch @ 00 |
| 34 | `0000400000025` | push | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 35; GOTO mode map[mode, SRC] |
| 35 | `0000000008200` |  | SP → B |
| 36 | `000000C320600` |  | B − 4 → SP, AR |
| 37 | `0000120E80000` |  | A → MEM[AR]; GOTO fetch @ 00 |
| 38 | `0000000008200` | pop | SP → B |
| 39 | `000000CC20000` |  | B → AR |
| 3A | `0000010002800` |  | MEM[AR] → A |
| 3B | `0000000120600` |  | B + 4 → SP |
| 3C | `0010400000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 3D; GOTO mode map[mode, ADDR] |
| 3D | `0000142E80000` |  | A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 3E | `0000400000025` | jmp | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 3F; GOTO mode map[mode, SRC] |
| 3F | `000010000001C` |  | A → PC; GOTO fetch @ 00 |
| 40 | `0000400000025` | beq | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 41; GOTO mode map[mode, SRC] |
| 41 | `0004200000000` |  | if Z = 0 then GOTO fetch @ 00 |
| 42 | `000010000001C` |  | A → PC; GOTO fetch @ 00 |
| 43 | `0000400000025` | bne | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 44; GOTO mode map[mode, SRC] |
| 44 | `0000200000000` |  | if Z = 1 then GOTO fetch @ 00 |
| 45 | `000010000001C` |  | A → PC; GOTO fetch @ 00 |
| 46 | `0000400000025` | blt | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 47; GOTO mode map[mode, SRC] |
| 47 | `0004A00000000` |  | if N = 0 then GOTO fetch @ 00 |
| 48 | `000010000001C` |  | A → PC; GOTO fetch @ 00 |
| 49 | `0000400000025` | bge | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 4A; GOTO mode map[mode, SRC] |
| 4A | `0000A00000000` |  | if N = 1 then GOTO fetch @ 00 |
| 4B | `000010000001C` |  | A → PC; GOTO fetch @ 00 |
| 4C | `0000400000025` | bcs | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 4D; GOTO mode map[mode, SRC] |
| 4D | `0005200000000` |  | if C = 0 then GOTO fetch @ 00 |
| 4E | `000010000001C` |  | A → PC; GOTO fetch @ 00 |
| 4F | `0000400000025` | call | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 50; GOTO mode map[mode, SRC] |
| 50 | `0000000008200` |  | SP → B |
| 51 | `000000C320600` |  | B − 4 → SP, AR |
| 52 | `0000020C60000` |  | PC → MEM[AR] |
| 53 | `000010000001C` |  | A → PC; GOTO fetch @ 00 |
| 54 | `0000000008200` | ret | SP → B |
| 55 | `000000CC20000` |  | B → AR |
| 56 | `0000010002800` |  | MEM[AR] → A |
| 57 | `000010012061C` |  | A → PC; B + 4 → SP; GOTO fetch @ 00 |
| 58 | `0000080000000` | halt | HALT |
| 59 | `0000001210085` | poly | IM[PC] (byte) → CNT; PC + 1 → PC; 0 → ACC |
| 5A | `0000400000025` | poly_loop | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 5B; GOTO mode map[mode, SRC] |
| 5B | `0008400000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 5C; GOTO mode map[mode, DST] |
| 5C | `00000004A3180` |  | B × A → A; CNT − 1 → CNT |
| 5D | `0B45A000D0000` |  | ACC + A → ACC; if CNT ≠ 0 then GOTO poly_loop @ 5A |
| 5E | `0010400000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 5F; GOTO mode map[mode, ADDR] |
| 5F | `0000142C40000` |  | ACC → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |


## Traces

**`add [x], R0`**, 7 ticks:
```
00 fetch      read opcode 10 → opcode map → 1F
1F add        read mode byte (absolute) → mode map[ABS, SRC] → 04, μRET = 20
04 src_abs    read the address → IMM, AR
05            MEM[AR] → A → back to 20
20 add        read mode byte (R0) → mode map[REG, DST] → 0C, μRET = 21
0C dst_reg    R0 → B → back to 21
21 add        B + A → R0, flags → 00
```

**`push R0`**, 6 ticks + 9 for the memory write:
```
00 fetch      opcode 02 → 34
34 push       mode byte (R0) → mode map[REG, SRC] → 01, μRET = 35
01 src_reg    R0 → A → back to 35
35            SP → B
36            B − 4 → SP, AR
37            A → MEM[AR] (write) → 00
```

**`beq L`** (L as `#addr`), 6 ticks if it jumps, 5 if not:
```
00 fetch      opcode 21 → 40
40 beq        mode byte (immediate) → mode map[IMM, SRC] → 02, μRET = 41
02 src_imm    read L → IMM
03            IMM → A → back to 41
41            if Z = 0 then GOTO 00   (not equal: no jump)
42            A → PC → 00             (equal: jump to L)
```

**`call L`**, 8 ticks + 9 for the write:
```
00 fetch → 4F → 02, 03 (L → A) → 50 SP → B → 51 B − 4 → SP, AR → 52 PC → MEM[AR] → 53 A → PC → 00
```

**`ret`**, 5 ticks (+9 on a cache miss):
```
00 fetch → 54 SP → B → 55 B → AR → 56 MEM[AR] → A → 57 A → PC, B + 4 → SP → 00
```
