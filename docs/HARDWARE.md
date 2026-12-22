# Videoton TV-Computer (TVC) — Hardware Reference

Condensed from the *VIDEOTON TV-Computer Programming Guide* (Feb 9 2023) plus the
Missile Command arcade write-ups. This is our working spec for the port.

## CPU / timing
- Z80 @ **3.125 MHz**.
- Screen refresh **50 Hz** (PAL). => **62 500 CPU cycles / frame**.
- CRTC drives 64 CRTC-lines for a full 256-pixel-tall screen; one CRTC line = 4
  pixel rows. Default visible height = 240 lines = 60 CRTC lines.
- Rough budget: 62500 / 312 total scanlines ≈ 200 cycles per scanline. Full-screen
  work must stay well under 62500 cycles to hold 50 fps; expect to run game logic
  at 25 fps (every other frame) if needed.

## Models / RAM
- **32k**: U0(16K)+U1(16K) main RAM + separate 16K video RAM.
- **64k**: adds U2, U3 (16K each).
- **64k+**: 4 × 16K video banks (enables page-flip / double buffering).
- Page 0 low area `$0000–$19EE` (~6.6 KB) is reserved by the OS. Usable "free"
  system scratch areas listed at end of guide (e.g. ASCII-screen buffer `$0100`,
  editor/BASIC work areas) can be reclaimed if we don't call BASIC/OS.

## Memory mapping — port `$02` (also mirror the value at RAM address `$03` FIRST)
Value written = 4 two-bit page selectors in bits 2–7.
- `$50` => U0, U1, **VIDEO**, SYS-ROM   (Page2 = video RAM at `$8000`) — game map.
- `$B0` => U0, U1, U2, U3  (full 64K RAM, no ROM/video).
- Default boot => U0,U1,U2,SYS.
Sequence: `ld a,$50 / ld ($3),a / out ($2),a`.

## Video — Graphics 4 (our mode): 256 × 240, 4 colours, 2 bpp
- Screen base `$8000` when video paged to Page 2.
- **64 bytes per line** in every mode (line pitch = 64), 240 lines default.
  Screen is sequential: `addr = $8000 + y*64 + (x>>2)`.
- 4 pixels per byte. Bit layout for the 4 pixels P1(left)…P4(right):

  | bit7 | bit6 | bit5 | bit4 | bit3 | bit2 | bit1 | bit0 |
  |------|------|------|------|------|------|------|------|
  | P1hi | P2hi | P3hi | P4hi | P1lo | P2lo | P3lo | P4lo |

  Pixel colour index (0–3) for pixel `p` (p=0 leftmost..3): `(bit(7-p)<<1)|bit(3-p)`.
- **Solid-colour byte** (all 4 px = colour c): c0=`$00`, c1=`$0F`, c2=`$F0`, c3=`$FF`
  (hi-plane nibble = `$F0` if c>=2, lo-plane nibble = `$0F` if c odd).
- Plot one pixel of colour c at phase p = x&3:
  `clr = ~((1<<(7-p))|(1<<(3-p)))`; `or = (chi? 1<<(7-p):0)|(clo? 1<<(3-p):0)`;
  `mem = (mem & clr) | or`. Precompute 4-phase clr table + 4×4 or table (16 bytes).

## Colours — 16-colour fixed palette
Palette registers: ports **`$60,$61,$62,$63`** = palette colour 0..3 (the 4 active
colours in Graphics-4). Border colour = port **`$00`**.

Palette byte encoding (derived + verified against guide examples cyan=$51,
yellow=$54, dk-blue=$01, dk-red=$04): **Blue=bit0, Red=bit2, Green=bit4, Intensity=bit6**
(the odd bits are unused; the border port uses the same colours shifted left 1 bit).

**GOTCHA 1 (persistence)**: the OS 50 Hz interrupt refreshes the palette **and**
border from a RAM shadow every frame, so direct `out ($60..$63)` / `out ($00)` writes
are overwritten within ~20 ms. Set the palette via the ROM **PAL** call
(`ld de,tbl / rst 30h / db $0C`) and the border via `BORDER_VAR` ($0B4F) so the refresh
keeps them. (Once we install our own raster-split ISR we control the refresh ourselves.)

**GOTCHA 2 (PAL format)**: the ROM PAL call's 4 bytes are **master colour indices
0-15**, NOT the port-format spread bytes. Index bit order is **I,G,R,B (bit3..bit0)**:
black=0, blue=1, red=2, magenta=3, green=4, cyan=5, yellow=6, white=7, +8 = bright.
(The spread byte format above is only for direct `out ($60..$63)`.) Confirmed on HW:
passing spread-red `$04` to PAL rendered as index-4 = green.

| # | name       | val | # | name        | val |
|---|------------|-----|---|-------------|-----|
| 0 | black      | $00 | 8 | black(int)  | $40 |
| 1 | blue       | $01 | 9 | br.blue     | $41 |
| 2 | red        | $04 |10 | br.red      | $44 |
| 3 | magenta    | $05 |11 | br.magenta  | $45 |
| 4 | green      | $10 |12 | br.green    | $50 |
| 5 | cyan       | $11 |13 | br.cyan     | $51 |
| 6 | yellow     | $14 |14 | br.yellow   | $54 |
| 7 | white      | $15 |15 | br.white    | $55 |

Set graphic mode: port **`$06`** bits0–1 (0=Gfx2, 1=Gfx4, 2=Gfx16); also carries
sound volume (bits2–5) and printer strobe — keep a mirror at `$0B13`.

## Raster / scanline interrupt (the key trick) — CRTC 6845
- CRTC register select = port **`$70`**, data = port **`$71`**.
- Raster-IRQ position: **R14** = hi, **R15** = lo of `RasterPosAddr`.
  For target pixel row Ypos (0–239): `CharNo=Ypos/4`, `TVLine=Ypos-CharNo*4`,
  `RasterPosAddr = CharNo*64 + Xpos`. Also set **R10=R11=TVLine**.
  **Xpos must never be 0 — use 63** (last char of the CRTC line).
- Default raster IRQ = line 239 (this also drives the 50 Hz OS tick / key scan).
- **Clear** the raster/sound IRQ latch: write any value to port **`$07`**.
- R12/R13 = screen start address (hardware vertical scroll, +4 px per unit).

### Mid-frame palette split plan
Take over the interrupt vector, arm R14/R15 for the first split line. In the ISR:
reprogram palette regs `$60–$63` for the band that begins here, re-arm R14/R15 for
the next split, `out ($7)` to clear, `ei`/`reti`. On the last split (top of frame)
do the per-frame housekeeping (frame counter, input latch, set vblank flag).
Gives several 4-colour bands => ~8–12 colours on screen. 64 bytes/line pitch means
the ISR has generous time between splits.

## Interrupt system
- Single Z80 IRQ line; OS entry `IT_ENTRY` at `$0038` (RST 38 / IM1 style).
- Source status read at port **`$59`**: bit4 = raster/sound IRQ req, bits0–3 =
  slots, bit5 = tape data, bit6 = B/W(0)/Colour(1), bit7 = printer ACK.
- OS timer `INT_INC` (`$0B1D`) increments every 20 ms (50 Hz).
- We will install our own handler and only chain to OS if convenient.

## Input
- Keyboard matrix: select row via port **`$03`** bits0–3, read row via port **`$58`**.
  OS ISR fills `PICTURE` (10-byte matrix) at `$0B51`; previous at `$0B5B`.
- **Joystick #1** = matrix line 8, readable at `$0B59`: LEFT=bit6, RIGHT=bit5,
  FIRE=bit3 (guide example). (UP/DOWN on adjacent bits — confirm in emulator.)

## Sound
- 1 channel square wave. Port `$04`=freq low, `$05`=freq hi(0–3)+enable(bit4)+
  IRQ-enable(bit5)+tape, `$06`=volume(bits2–5). Reading port `$5B` restarts the
  divider.
- Pitch: f = 195312.5 / (4096 - reg) Hz. The divider is clocked by the CPU
  clock; it overflows every (4096 - reg) cycles and both the output and the
  interrupt come every 16 overflows, i.e. every (4096 - reg) * 16 cycles.
- With the tone gate (bit 4) off the output sits at the volume level, so the
  volume bits work as a 4-bit DAC; the divider keeps counting and still
  interrupts if bit 5 is set (as emulated by YATE).
- The sound interrupt and the CRTC cursor interrupt share one request latch
  (`$59` bit 4, cleared by writing `$07`): the handler cannot tell them apart.
- The serial card's 8251 is clocked by the sound generator: TXRXCLK = bit 0 of
  the post-scaler, i.e. 3125000 / (4096 - pitch) / 2 Hz. 1200 baud x16 needs
  pitch `$FAF` (19290 Hz, 1205.6 baud). YATE reports card id 0 for it in port
  `$5A` (2 bits per slot, slot n at bits 2n..2n+1, 3 = empty); its ports are
  base + 0 (data) and base + 1 (control / status, bit 1 = RxRDY), base = (slot
  + 1) * 16. It has no interrupt: the program must poll it at least every byte
  time (7.5 ms at 1200 baud, 7N1).
- TVC256k++ card: id 3 in `$5A` (like an empty slot); registers through
  base + 0 / + 1 (select, data) or the second context base + 4 / + 5, with
  auto-increment. USB mouse: `$D0` = 1 when a mouse is plugged in, `$D1`
  buttons (1 left, 2 middle, 4 right), `$D2` / `$D3` dx / dy since the last
  read (signed, saturated), `$D5` speed.
- The 6845's line counter cannot be read (only R14-R17; the TVC has no light
  pen), so the program cannot read the raster position.

## Sources
- VIDEOTON TV-Computer Programming Guide (tvc.hu, Feb 9 2023).
- Missile Command disassembly: https://6502disassembly.com/va-missile-command/
  (overview, `wave-guide.html`, `videomem.html`).
