# Build pipeline

## Toolchain
- **Assembler**: `bin/sjasmplus.exe` — SjASMPlus v1.23.1 (not in the repository:
  download it from https://github.com/z00m128/sjasmplus and put it in `bin/`).
  Modern syntax: `MODULE`, macros, structs, local labels (`.label`, `@`),
  `DUP/EDUP`, `IFDEF`, `INCLUDE`, `INCBIN`, etc.
- **Raw output**: use the CLI flag `--raw=build/main.bin` so the emitted image (from
  `ORG $19EF`) is dumped verbatim — no `SAVEBIN`/`DEVICE` needed. Keep `DEVICE NONE`
  at the top of `main.asm` (memory-model-agnostic; `--raw` captures all `db` bytes).
- **CAS packer**: `tools/mkcas.py` (Python 3) — wraps the raw binary into a `.CAS`.
- **Emulator**: user's own C#/Avalonia TVC emulator (loads CAS). Real TVC also
  available for hardware testing.

## Steps
```
bin/sjasmplus.exe --raw=build/main.bin --nologo build/master.asm   # assemble -> raw image
python tools/mkcas.py build/main.bin build/missile.cas              # wrap into CAS (autostart)
```
`build.bat`, `build.sh` and `build.ps1` run both.

## CAS file format (from hightower70/tvc-tape, © L. Árvai)
`[128B UPM header][16B program header][raw data]`
- UPM: +0=`0x11` unbuffered, +1=copyprotect `0x00`, +2 u16 blockcount=`(len+144)/128`,
  +4=`(len+144)%128`, +5..=0.
- Program: +0=`0x00`, +1=filetype `0x01` (a program: what BASIC `SAVE`, TVCStudio
  and other loaders write; the TVC256k++ card's loader says "Bad file" for `0x00`),
  +2 u16 datalen,
  +4=autorun (`0xff`/`0x00`), +5..14=0, +15=version 0.
- **No load address in the format**: a program file loads to the BASIC program
  area `$19EF` and is treated as a BASIC program.

## Autostart machine code (BASIC stub) — RESOLVED (from hightower70/MegaCartMenu)
Whole image ORGs at **`$19EF`** (= 6639 = `PROGRAM_START_ADDRESS`). It begins with a
tokenized BASIC line that calls machine code via **`USR(<addr>)`**, then reserves the
BASIC symbol table, then the code. The CAS autorun flag launches it (`RUN`).

Tokenized BASIC line format (from tvc-tape BASFile.c):
```
[LineLength:u8][LineNumber:u16 LE][ tokens/ASCII ... ][0xFF]   ; one line
[0x00]                                                          ; program terminator
```
- LineLength = total bytes of this line record incl. the length byte and the `0xFF`.
- Tokens seen: `$9a` = `=`, `$96` = `(`, `$95` = `)`. `USR` is stored as the literal
  ASCII letters; the call **address is the ASCII decimal digits** inside `USR(...)`.

MegaCartMenu's proven line: `2 X=USR(6722)` =
`db $0f,$02,$00,$58,$9a,"USR",$96,"6722",$95,$ff` — where 6722 = `$19EF + 83` is the
`jr START` entry (83 = 44 BASIC bytes + `$00` + `ds 38` symbol table).

**Our stub** (single line, entry lands at 6693 = `$1A25`):
```
        org $19EF
        db  $0f,$01,$00,$58,$9a,"USR",$96,"6693",$95,$ff   ; 1 X=USR(6693)
        db  $00                                            ; program terminator
        ds  38                                             ; BASIC symbol table
entry:  ; == 6693  (ASSERT this in source)
```
`15 (line) + 1 (term) + 38 (symtab) = 54`, so `entry = 6639+54 = 6693`. The `"6693"`
string is self-consistent (4 digits either way). Guard with `ASSERT entry == 6693`.

## CAS packing: mkcas.py vs TVCTape.exe
Either works. MegaCartMenu uses `tvctape megamenu.bin START.CAS -a 1` (`-a 1` =
autostart). Our `tools/mkcas.py` produces the identical CAS structure with autorun set.
