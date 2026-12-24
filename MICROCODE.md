# Микропрограмма (microcode)

The microcode memory has 92 micro-instructions (addresses 00–5B), 47 bits each. Read it like the БЭВМ
microprogram table: **address, code, label, action**. Every action happens in one tick, and the registers get
their new values at the end of that tick.

How to read the actions:
- `IM[PC] (byte)` / `IM[PC..PC+3] (word)`: read 1 byte / 4 bytes of the current command from instruction memory
- `MEM[AR]`: data memory at address AR (a read or a write takes 1 tick)
- `R[SPEC.reg]`: the register named in the current operand byte; `SP` is R4
- `DST`: the destination operand: a register if its mode is "register", otherwise `MEM[AR]`
- `GOTO opcode map[opcode]`: jump to the recipe of the command that was just read (table 1)
- `μRET ← n; GOTO mode map[mode, role]`: remember where to come back, then jump to the routine that reads
  this operand (table 2)
- `GOTO μRET (back)`: return from the operand routine

## Table 1: opcode map (command → start of its recipe)

| Opcode | Command | Recipe starts at |
|---|---|---|
| 00 | `halt` | halt @ 54 |
| 01 | `mov` | mov @ 1B |
| 02 | `push` | push @ 30 |
| 03 | `pop` | pop @ 34 |
| 10 | `add` | add @ 1E |
| 11 | `sub` | sub @ 21 |
| 12 | `mul` | mul @ 24 |
| 13 | `div` | div @ 27 |
| 14 | `mod` | mod @ 2A |
| 15 | `cmp` | cmp @ 2D |
| 20 | `jmp` | jmp @ 3A |
| 21 | `beq` | beq @ 3C |
| 22 | `bne` | bne @ 3F |
| 23 | `blt` | blt @ 42 |
| 24 | `bge` | bge @ 45 |
| 25 | `bcs` | bcs @ 48 |
| 30 | `call` | call @ 4B |
| 31 | `ret` | ret @ 50 |
| 40 | `poly` | poly @ 55 |

Any other opcode is illegal: the opcode map sends it to `bad_operand` @ 1A (halt).

## Table 2: mode map (operand mode + role → routine)

| Mode | SRC (value → A) | DST (value → B, address → AR) | ADDR (address → AR) |
|---|---|---|---|
| REG | src_reg @ 01 | dst_reg @ 0B | addr_reg @ 14 |
| IMM | src_imm @ 02 | bad_operand @ 1A | bad_operand @ 1A |
| ABS | src_abs @ 03 | dst_abs @ 0C | addr_abs @ 15 |
| OFF | src_off @ 05 | dst_off @ 0E | addr_off @ 16 |
| IDX | src_idx @ 08 | dst_idx @ 11 | addr_idx @ 18 |

Modes 5–7 are undefined: the mode map sends them to `bad_operand` @ 1A (halt).

## Table 3: the microprogram

| Адрес | Микрокоманда | Метка | Действие |
|---|---|---|---|
| 00 | `0000180000005` | fetch | IM[PC] (byte) → opcode map; PC + 1 → PC; GOTO opcode map[opcode] |
| 01 | `0000280001000` | src_reg | R[SPEC.reg] → A; GOTO μRET (back) |
| 02 | `0000280001C0E` | src_imm | IM[PC..PC+3] (word) → A; PC + 4 → PC; GOTO μRET (back) |
| 03 | `000000400000E` | src_abs | IM[PC..PC+3] (word) → AR; PC + 4 → PC |
| 04 | `0000288001400` |  | MEM[AR] → A; GOTO μRET (back) |
| 05 | `000000000104E` | src_off | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → A |
| 06 | `0000006000000` |  | A + IMM → AR |
| 07 | `0000288001400` |  | MEM[AR] → A; GOTO μRET (back) |
| 08 | `000000000104E` | src_idx | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → A |
| 09 | `0000006700000` |  | IMM + A×4 → AR |
| 0A | `0000288001400` |  | MEM[AR] → A; GOTO μRET (back) |
| 0B | `0000280004000` | dst_reg | R[SPEC.reg] → B; GOTO μRET (back) |
| 0C | `000000400000E` | dst_abs | IM[PC..PC+3] (word) → AR; PC + 4 → PC |
| 0D | `0000288006000` |  | MEM[AR] → B; GOTO μRET (back) |
| 0E | `000000000404E` | dst_off | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → B |
| 0F | `0000006010000` |  | B + IMM → AR |
| 10 | `0000288006000` |  | MEM[AR] → B; GOTO μRET (back) |
| 11 | `000000000404E` | dst_idx | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → B |
| 12 | `0000006710000` |  | IMM + B×4 → AR |
| 13 | `0000288006000` |  | MEM[AR] → B; GOTO μRET (back) |
| 14 | `0000280000000` | addr_reg | GOTO μRET (back) |
| 15 | `000028400000E` | addr_abs | IM[PC..PC+3] (word) → AR; PC + 4 → PC; GOTO μRET (back) |
| 16 | `000000000404E` | addr_off | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → B |
| 17 | `0000286010000` |  | B + IMM → AR; GOTO μRET (back) |
| 18 | `000000000404E` | addr_idx | IM[PC..PC+3] (word) → IMM; PC + 4 → PC; R[SPEC.reg] → B |
| 19 | `0000286710000` |  | IMM + B×4 → AR; GOTO μRET (back) |
| 1A | `0000040000000` | bad_operand | HALT |
| 1B | `0000200000025` | mov | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 1C; GOTO mode map[mode, SRC] |
| 1C | `0004200000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 1D; GOTO mode map[mode, ADDR] |
| 1D | `00000B0640000` |  | A → DST (register or MEM[AR]); GOTO fetch @ 00 |
| 1E | `0000200000025` | add | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 1F; GOTO mode map[mode, SRC] |
| 1F | `0002200000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 20; GOTO mode map[mode, DST] |
| 20 | `00000B1050000` |  | B + A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 21 | `0000200000025` | sub | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 22; GOTO mode map[mode, SRC] |
| 22 | `0002200000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 23; GOTO mode map[mode, DST] |
| 23 | `00000B1150000` |  | B − A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 24 | `0000200000025` | mul | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 25; GOTO mode map[mode, SRC] |
| 25 | `0002200000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 26; GOTO mode map[mode, DST] |
| 26 | `00000B1250000` |  | B × A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 27 | `0000200000025` | div | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 28; GOTO mode map[mode, SRC] |
| 28 | `0002200000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 29; GOTO mode map[mode, DST] |
| 29 | `00000B1350000` |  | B / A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 2A | `0000200000025` | mod | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 2B; GOTO mode map[mode, SRC] |
| 2B | `0002200000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 2C; GOTO mode map[mode, DST] |
| 2C | `00000B1450000` |  | B mod A → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |
| 2D | `0000200000025` | cmp | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 2E; GOTO mode map[mode, SRC] |
| 2E | `0002200000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 2F; GOTO mode map[mode, DST] |
| 2F | `0000081150000` |  | B − A → flags Z, N, C; GOTO fetch @ 00 |
| 30 | `0000200000025` | push | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 31; GOTO mode map[mode, SRC] |
| 31 | `0000000004200` |  | SP → B |
| 32 | `0000016190200` |  | B − 4 → SP, AR |
| 33 | `00000A0640000` |  | A → MEM[AR]; GOTO fetch @ 00 |
| 34 | `0000000004200` | pop | SP → B |
| 35 | `0000006510000` |  | B → AR |
| 36 | `0000008001400` |  | MEM[AR] → A |
| 37 | `0000010090200` |  | B + 4 → SP |
| 38 | `0004200000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 39; GOTO mode map[mode, ADDR] |
| 39 | `00000B0640000` |  | A → DST (register or MEM[AR]); GOTO fetch @ 00 |
| 3A | `0000200000025` | jmp | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 3B; GOTO mode map[mode, SRC] |
| 3B | `0000080000014` |  | A → PC; GOTO fetch @ 00 |
| 3C | `0000200000025` | beq | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 3D; GOTO mode map[mode, SRC] |
| 3D | `0001100000000` |  | if Z = 0 then GOTO fetch @ 00 |
| 3E | `0000080000014` |  | A → PC; GOTO fetch @ 00 |
| 3F | `0000200000025` | bne | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 40; GOTO mode map[mode, SRC] |
| 40 | `0000100000000` |  | if Z = 1 then GOTO fetch @ 00 |
| 41 | `0000080000014` |  | A → PC; GOTO fetch @ 00 |
| 42 | `0000200000025` | blt | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 43; GOTO mode map[mode, SRC] |
| 43 | `0001500000000` |  | if N = 0 then GOTO fetch @ 00 |
| 44 | `0000080000014` |  | A → PC; GOTO fetch @ 00 |
| 45 | `0000200000025` | bge | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 46; GOTO mode map[mode, SRC] |
| 46 | `0000500000000` |  | if N = 1 then GOTO fetch @ 00 |
| 47 | `0000080000014` |  | A → PC; GOTO fetch @ 00 |
| 48 | `0000200000025` | bcs | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 49; GOTO mode map[mode, SRC] |
| 49 | `0001900000000` |  | if C = 0 then GOTO fetch @ 00 |
| 4A | `0000080000014` |  | A → PC; GOTO fetch @ 00 |
| 4B | `0000200000025` | call | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 4C; GOTO mode map[mode, SRC] |
| 4C | `0000000004200` |  | SP → B |
| 4D | `0000016190200` |  | B − 4 → SP, AR |
| 4E | `0000020530000` |  | PC → MEM[AR] |
| 4F | `0000080000014` |  | A → PC; GOTO fetch @ 00 |
| 50 | `0000000004200` | ret | SP → B |
| 51 | `0000006510000` |  | B → AR |
| 52 | `0000008001400` |  | MEM[AR] → A |
| 53 | `0000090090214` |  | A → PC; B + 4 → SP; GOTO fetch @ 00 |
| 54 | `0000040000000` | halt | HALT |
| 55 | `0000000808085` | poly | IM[PC] (byte) → CNT; PC + 1 → PC; 0 → ACC |
| 56 | `0000200000025` | poly_loop | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 57; GOTO mode map[mode, SRC] |
| 57 | `0002200000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 58; GOTO mode map[mode, DST] |
| 58 | `0000000251980` |  | B × A → A; CNT − 1 → CNT |
| 59 | `02B1D00068000` |  | ACC + A → ACC; if CNT ≠ 0 then GOTO poly_loop @ 56 |
| 5A | `0004200000025` |  | IM[PC] (byte) → SPEC; PC + 1 → PC; μRET ← 5B; GOTO mode map[mode, ADDR] |
| 5B | `00000B1520000` |  | ACC → DST (register or MEM[AR]); flags Z, N, C; GOTO fetch @ 00 |


## Traces

**`add [x], R0`**, 7 ticks:
```
00 fetch      read opcode 10 → opcode map → 1E
1E add        read mode byte (absolute) → mode map[ABS, SRC] → 03, μRET = 1F
03 src_abs    read the address → AR
04            MEM[AR] → A → back to 1F
1F add        read mode byte (R0) → mode map[REG, DST] → 0B, μRET = 20
0B dst_reg    R0 → B → back to 20
20 add        B + A → R0, flags → 00
```

**`cmp #0, R0`**, 6 ticks:
```
00 fetch      opcode 15 → 2D
2D cmp        mode byte (immediate) → mode map[IMM, SRC] → 02, μRET = 2E
02 src_imm    read the number → A → back to 2E
2E cmp        mode byte (R0) → mode map[REG, DST] → 0B, μRET = 2F
0B dst_reg    R0 → B → back to 2F
2F            B − A → flags only (nothing written) → 00
```

**`push R0`**, 6 ticks:
```
00 fetch      opcode 02 → 30
30 push       mode byte (R0) → mode map[REG, SRC] → 01, μRET = 31
01 src_reg    R0 → A → back to 31
31            SP → B
32            B − 4 → SP, AR
33            A → MEM[AR] (write) → 00
```

**`pop R1`**, 8 ticks:
```
00 fetch      opcode 03 → 34
34 pop        SP → B
35            B → AR
36            MEM[AR] → A
37            B + 4 → SP
38            mode byte (R1) → mode map[REG, ADDR] → 14, μRET = 39
14 addr_reg   nothing to do → back to 39
39            A → R1 → 00
```

**`beq L`** (L as `#addr`), 5 ticks if it jumps, 4 if not:
```
00 fetch      opcode 21 → 3C
3C beq        mode byte (immediate) → mode map[IMM, SRC] → 02, μRET = 3D
02 src_imm    read L → A → back to 3D
3D            if Z = 0 then GOTO 00   (not equal: no jump)
3E            A → PC → 00             (equal: jump to L)
```

**`call L`**, 7 ticks:
```
00 fetch → 4B → 02 (L → A) → 4C SP → B → 4D B − 4 → SP, AR → 4E PC → MEM[AR] → 4F A → PC → 00
```

**`ret`**, 5 ticks:
```
00 fetch → 50 SP → B → 51 B → AR → 52 MEM[AR] → A → 53 A → PC, B + 4 → SP → 00
```
