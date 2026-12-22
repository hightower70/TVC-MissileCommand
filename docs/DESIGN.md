# Missile Command for TVC — Design & Architecture

Goal: a faithful-as-possible port of Atari's *Missile Command* to the Videoton
TV-Computer in Graphics-4 (256×240, 4 colours + raster palette splits), with the
arcade's sound effects on the one TVC sound channel. Hardware facts in
[HARDWARE.md](HARDWARE.md).

## 1. Reference behaviour (from the arcade disassembly)
- **Playfield**: 6 cities + 3 missile bases (silos) along the bottom. Each base
  starts a wave with 10 ABMs (counter-missiles).
- **Update model**: arcade runs game logic ~60 Hz (IRQ 4×/frame). We target 50 Hz
  frames, game tick at 50 or 25 Hz.
- **Object slots**: 16 missile slots (8 ABM + 8 ICBM/bomb), 1 flier slot, up to 20
  explosions (5 groups round-robined across frames).
- **Enemies**: ICBMs (straight-line descent, leave a trail), MIRVs (split into
  several), bombers & satellites (fliers, cross screen dropping ICBMs),
  smart bombs (from wave 6; dodge nearby explosions, wave 9+ dodging weakened).
- **Player**: move crosshair, fire an ABM from a base; ABM flies to the crosshair
  and detonates into an expanding/contracting circular blast. Blast destroys any
  enemy/missile it touches (chain reactions).
- **Scoring**: ICBM/MIRV 25, bomber/satellite 100, smart bomb 125; end-of-wave
  bonus 5×unused ABM + 100×surviving city; all ×multiplier (1×→6× by wave 11,
  +1 every other wave). Bonus city every N points (arcade DIP default 10000).
- **Wave scaling**: 12→22 ICBMs; ICBM step-delay 4.8→0 frames by ~wave15; smart
  bombs 1(w6)→7(w19); flier entry height lowers with wave; colour scheme rotates
  every 2 waves (10 schemes). Waves 20+ clone wave 19. New attacks pause while the
  highest ICBM is above `202 - 2*wave`.
- **Game over**: when all 6 cities are destroyed (bonus cities can restore count).

## 2. TVC adaptation decisions
- **Resolution**: 256×240 maps almost 1:1 to arcade's 256×231 — keep coordinates.
- **Colour via raster splits**: only 4 colours per band, but reprogram palette per
  horizontal band using the CRTC raster IRQ. Proposed bands (top→bottom):
  1. Score/status strip (top few CRTC lines).
  2. Sky: black background; palette holds {sky, trail/ICBM colour, ABM colour,
     explosion colour}. Palette-cycle an entry for explosion/reticle shimmer.
  3. Ground/cities strip: {ground, city, base, highlight}.
  Wave colour scheme = pick the per-band palettes from the 16-colour table.
- **Input**: joystick #1 crosshair + fire (silo selection: see Controls in
  section 9, Differences from the arcade).
- **No hardware sprites / no full-screen double buffer** on 32k/64k (single video
  bank). Draw directly; redraw only moving objects each frame. (64k+ page-flip is
  an optional later optimisation.)

## 3. Rendering strategy (the performance core)
Static vs dynamic split, mirroring the arcade:
- **Static playfield** (ground, cities, bases, ABM counts): drawn once per wave.
  Keep a **clean background copy** of the bottom band in main RAM so damaged/erased
  regions can be restored by a small bounding-box blit.
- **Trails** (ICBM & ABM lines): drawn incrementally (plot the new tip each step);
  persistent until wave clear or overwritten by a blast. Bresenham line + fast
  pixel-plot using the precomputed phase/or/clr tables.
- **Moving objects** (crosshair, fliers, missile heads, explosion discs): erase →
  move → redraw each frame. Erase = restore from background copy (bounding box) or
  redraw background procedurally for that box.
- **Explosions**: expanding then contracting filled disc, drawn as horizontal spans
  per row (whole-byte writes where possible => fast). Radius grows every few frames.
- **Pixel primitives to build first**: `plot(x,y,c)`, `hspan(x0,x1,y,c)`,
  `line(x0,y0,x1,y1,c)`, `blit_rect(src,dst,w,h)`, `clear_screen(c)`.

## 4. Memory layout (32k target; revisit if 64k+)
- Page 0 `$0000–$19EE`: OS-reserved. Reclaim OS scratch areas we don't need.
- Page 0/1 (`$1AAC–$7FFF`, ~26 KB): our code + tables + object arrays + the
  background-copy buffer (bottom band only, not full screen, to save RAM).
- Page 2 `$8000–$BFFF`: **video RAM** (mapped, `port $02 = $50`).
- Page 3 `$C000–$FFFF`: SYS-ROM (kept for OS calls) or paged out to RAM later.

## 5. Module breakdown (source files, assembler TBD)
- `main`   — init, mode set, palette, install ISR, main loop, state machine.
- `irq`    — raster-split ISR, palette-band reload, frame counter, input latch.
- `video`  — pixel/line/span/blit primitives, phase tables, clear, background copy.
- `input`  — joystick/keyboard read, crosshair movement, fire debouncing.
- `objects`— missile/flier/explosion arrays + spawn/update/free-list.
- `waves`  — per-wave parameter tables, spawn scheduler, difficulty formulas.
- `player` — bases, ABM inventory, crosshair, firing, targeting.
- `collide`— blast vs object tests, chain reactions, city/base destruction.
- `score`  — scoring, multiplier, bonus cities, HUD draw.
- `hud`    — score strip, city/ABM indicators, wave transitions, messages.
- `sound`  — stubbed API (`sfx_launch`, `sfx_explode`, ...), no-ops for now.
- `data`   — city/base bitmaps, digit font, palette schemes, wave tables.

## 6. Game state machine
`ATTRACT → WAVE_INTRO → PLAY → WAVE_BONUS → (next wave | GAME_OVER) → ATTRACT`.
PLAY sub-updates per frame: input, spawn scheduler, missile move, flier move,
explosion grow/shrink, collisions, HUD.

## 7. Milestones (incremental, each independently testable in an emulator)
1a. **[DONE - builds, untested on HW]** Boot & video bring-up: BASIC autostart stub
   (`USR`) at `$19EF`, Gfx4 + palette, interleaved-2bpp `Plot` primitive, 3 colour
   bands + moving pixel timed off the OS 50 Hz interrupt (`halt`). See
   `src/main.asm`, `src/definitions.a80`.
1b. **Raster palette splits**: hook `IT_VECTOR_ADDR` ($003E), re-arm CRTC R14/R15
   per band to reprogram palette regs $60-$63 for 2-3 horizontal colour bands.
   Proves the split timing (needs emulator/HW iteration).
2. **Video primitives**: plot/line/span/blit + phase tables; draw static playfield
   (ground, 6 cities, 3 bases) + background-copy buffer; benchmark cycles.
3. **Crosshair + firing**: joystick crosshair, fire ABM as a line from base to
   target, detonate into an animated explosion disc. Erase/redraw loop solid.
4. **Enemies**: ICBM spawn/descend/trail; blast↔ICBM collision + chain reactions;
   city/base hits. One full defendable wave.
5. **Waves & scoring**: wave tables, difficulty scaling, multiplier, end-of-wave
   bonus, bonus cities, HUD/score strip, MIRVs.
6. **Fliers & smart bombs**: bombers/satellites dropping ICBMs; smart-bomb dodging.
7. **Attract mode, game-over, wave colour schemes, polish.**
8. **Sound pass** (replace stubs) — later.

## 8. Decisions (locked 2026-07-06)
- **Toolchain**: `sjasmplus`, output packaged as a **.CAS** cassette image for a TVC
  emulator. Need a small CAS-wrapper step around the raw binary.
- **Target model**: **64k** — full 64K RAM via paging + 16K video (single video
  bank, so no page-flip; use erase/redraw + background-copy buffer).
- **Controls**: **joystick #1** moves the crosshair, single fire button; the game
  **auto-selects the nearest base** that still has ABMs.

## 9. Implementation (as built, 2026-12)
Sections 2-7 above were the original plan; this section describes the code that
now runs. The game logic is a routine-by-routine translation of the arcade
6502 code, with the same names (`F_PlayGame`, `LaunchAttacks`, `UpdateIcbms`,
`MoveSmartBomb`, `CheckCollision`, `F_EndOfWave`, ...), the same tables and the
same arcade coordinates (y counts up from the bottom; TVC row = 238 - y).

### Source files (build order: `build/master.asm`)
| File | Contents |
|---|---|
| `definitions.a80` | ports, memory map, constants |
| `main.asm` | BASIC autostart stub, start-up, main loop, attract start keys, 1UP flash |
| `gfx.a80` | look-up tables, pixel plot/read for the sky and ground bands, bit-3 shadow plane, glyphs, explosion octagons |
| `irq.a80` | own interrupt handler: raster split (sky / ground palettes), colour cycling, 50 Hz frame flag, joystick and keys |
| `game.a80` | state machine and everything that happens during play: attacks, ICBMs, MIRVs, smart bombs, fliers, ABMs, explosions, collisions, crosshair, attract-mode demo player |
| `screens.a80` | BCD scores, text and messages, cities/silos/ammo, wave set-up, bonus tally, game over, high scores and initials, scrolling attract text |
| `sound.a80` | the arcade sound engine, priority mixer, tone / noise output |
| `mouse.a80` | mouse: TVC256k++ USB mouse or a Microsoft mouse on the serial card, the timer interrupt that goes with the serial mouse |
| `font.a80` | character set |

The older modules from before the arcade translation (`video`, `text`,
`blast`, `score`, `cities`, `playfield`, `sprites`, `crosshair`, `scroller`,
`intro`, `hiscore`, `icbm`, `abm`) have been removed.

### Memory
Paging `$90` during the game: U0, U1, video at `$8000`, U3 at `$C000`. U3 holds
the look-up tables (`$C000-$C7FF`), the object slot arrays (`GSPAGE` `$C800`,
laid out like the arcade's), the bit-3 plane (`$C900`) and the stack.

### Text
`DrawGlyph` (arcade `DrawGlyphPtr`: 8x8 glyph, scale 1-4 across and 1-10 down,
background painted or kept) has a byte-wise fast path for glyphs that are not
clipped and lie wholly in the sky band (y >= 32) or wholly in the ground band
(y <= 25: the scrolling attract text, LOW / OUT). Each glyph row is built
once for the screen bytes it touches. Scale 1 shifts the glyph byte into
(value, mask) pairs that are written to each line as
`old ^ ((old ^ value) & mask)`. Scales 2-4 widen each nibble through a table
(`scale2_tbl`, `scale3a/b_tbl`, `scale4_tbl`), shift the row by x & 3 and
compile it into a short routine in `fg_code` (`ld (hl),n` for whole bytes,
`ld a,(hl) / and / or / ld (hl),a` for edge bytes, `inc l` between), which is
then called once per line of vertical scaling. In the ground band the colours
come from `low_map`, and the 3rd colour bit is written to the bit-3 plane the
same way: (value, mask) pairs for the plane's bytes (`b3_buf`, one bit per
pixel, x & 7 shift), written to each line after the video bytes. Glyphs across
a band edge (y 26..31) and scales above 4 go through the per-pixel
`DrawGlyphSlow`. In the emulator both paths gave identical video memory in 180
random sky cases (mostly scaled glyphs) and identical video memory and bit-3
plane in 180 random ground-band cases.

### Scrolling attract text
As in the arcade, every other frame the next letter is drawn at the right edge
of the bottom 8 lines (arcade y 0..7, TVC lines 231..238) and the 3rd-bit
plane of those lines is shifted one pixel left; the video bytes are then
re-derived from the plane, keeping any 2bpp drawing:
`new = old ^ ((old ^ bit3) & TB_B3FREE[old])`, where `TB_B3FREE` gives the
pixels showing colour 0/1. That loop is unrolled, 32 plane bytes per line.

To keep the beam from showing half-shifted lines (which made the letters lean
like italics), the work is synchronised to the raster:
- `MainLoop` calls `ScrollText` first, before the game's work, so it starts
  ~6000 T after the bottom interrupt (line 236), when the beam has just left
  the text. The beam is back on line 231 about 61500 T later.
- The letter (up to ~19000 T) and the shift with the re-derive (~35000 T) run
  in separate frames, strictly alternating, so each ends by ~53000 T after the
  bottom interrupt, with any mouse card.
- A frame that starts late (`frame_fresh` clear: the previous frame ran over
  and `MainLoop` did not have to wait) does neither; the step waits for the
  next frame. In the attract demo game about a fifth of the frames are late.

Before, one step (letter, shift and a per-pixel re-derive) took ~112000 T,
almost two frames, ran whenever the main loop got to it, and the beam crossed
every step. In the emulator: 0 of ~800 steps overlap the beam now, in each of
the setups none, serial mouse and TVC256k++ mouse.

### Colours
The arcade has 8 colours; Gfx4 has 4 per line. The screen is split by a raster
interrupt at TVC row 212/213:
- **Sky** (arcade y >= 26): arcade colour c is shown in slot c>>1, so the pairs
  0/1, 2/3, 4/5, 6/7 share a slot. Each slot shows the colour the arcade palette
  holds for the even entry, so explosions (colour 4) still cycle.
- **Ground** (y < 26): ground, cities, silos and text map to 4 slots; the arcade's
  third colour bit is kept in a 1-bit shadow plane for the bottom 32 lines so
  that "read pixel" checks (city damage, scroll text) work as in the arcade.
- An explosion that reaches the ground flashes the ground palette
  (`ground_flash`) instead of colouring individual ground pixels.

### Speed under load
Game logic runs once per frame, so a heavy wave slows the game down instead of
skipping. Measured with a deterministic benchmark: wave 13 for 400 game frames,
firing all the time, the R register read as 0 and the controls written by the
test harness per game frame, so every build plays the same game; the end state
is compared between builds. 2026-12-22: 0.480 -> 0.613 game frames per video
frame (+28 %), then 0.685 after a second pass on the octagons (+43 % in all),
0.683 with the short-sound fix, 0.711 after a second pass on the noise rows
(+48 % in all), same game state at the end. Octagons took ~26 % of the CPU in the benchmark
before the second pass, ~19 % after it. What changed:
- **Explosion octagons** (`DrawOctagon`): an octagon whose rows are all on the
  screen and above the split goes through `OctSky`, one inline loop with no
  calls: per half step, the row y + Q in IY and 128 * Q (the distance to row
  y - Q) in DE, then for each of the two columns x +- P the byte, KEEP and OR
  bits looked up once and both mirrored pixels written (the second one by
  `add hl, de`). Centre, slot page and radius are patched in once per ring.
  The first step (dy = 0) is drawn on its own, since the loop would draw its
  four pixels twice. Every other octagon goes through `OctGen` / `OctQuad` /
  `OctRow`, which pick the band row by row the way `PlotK` does: sky slot from
  row 26 up (rows that wrap past 0 or 255 land where the row table puts them,
  as with `PlotK`), `low_map[colour]` below for colours 2-7, and for colour 0
  below the split slot 1 where the pixel's 3rd colour bit is set, else slot 0
  (`OctRowZ`). No octagon pixel goes through `PlotK` any more.
- **Crosshair** (`DoDrawCrosshair`): each arm in one loop (`DcRow*`, `DcCol*`)
  instead of a `ReadSlot` / `PlotSlot` call per pixel; same order at the shared
  centre pixel, same saved background.
- **Sound tick** (`UpdateAudio`): the channel scan walks two pointers and calls
  the arcade's per-channel step (`UaChunk`, unchanged) only when a value ends.
- **Noise rows** (`NzISR`, `GapISR`): the LFSR lives in HL' (the shadow set is
  free without the serial mouse, the only mode that uses these handlers), the
  row is armed inline. Second pass (~290 -> ~180 cycles a sample): DE' holds
  the CRTC cursor address of the next noise row and B' the noise rows left
  before the palette row, so the next row is one 16-bit add and a count; R15
  stays selected after every CRTC write, so only R15 is written when the high
  byte does not change (every other row at k = 2); the sample is chosen by
  the carry out of the LFSR shift (the new bit 0, as the tap value $2D is
  odd) and the on / off levels are patched in (`NzLevels`). Everything that
  depends on k only (the first row, the counts before the split and the
  bottom, the first row after the split, the timer period, the row step
  patched into `NzISR`) is worked out by `SoundOutput` when k changes; the
  split handler arms its row first and only then loads B' / DE' (`NzSetup`),
  as a noise row may follow the split by one row.
- `SetIX` is a macro (`SETIX`); `PlotSlot` patches its OR page instead of
  saving BC.
Each change was checked against the old code: random cases compared byte for
byte (crosshair 80, octagons 120 including the ground band and the bit-3 plane,
sound tick 150; second octagon pass 300, of every kind: sky, ground band,
colour 0, wrapping rows and columns, radius up to 40, IX / IY kept), and the
benchmark's game state equal to the old build's. Noise rows, second pass: a
steady noise channel at every k from 2 to 16 (and channel 3) gives the same
samples on the same rows per frame as the old code, a vertical-blank timer
sample at most ~400 cycles off (the old code's own jitter there); the samples
follow the LFSR in the benchmark.

### Differences from the arcade
- **Speed**: one game tick per 50 Hz frame instead of 60 Hz, so everything moves
  about 17 % slower in real time. Under heavy load (many explosions) the frame
  rate drops further (see BACKLOG).
- **Controls**: joystick moves the crosshair with trackball-like acceleration;
  a mouse, if there is one, moves it like the arcade's trackball (see "Mouse").
  Joystick fire or Space fires from the nearest silo with ammunition; A / S / D
  fire from the left / centre / right silo. 1 / 2 start a one or two player
  game (free play: no coins).
- **Initials entry** uses the joystick (left/right changes the letter, fire
  selects); the message reads "MOVE JOYSTICK TO CHANGE LETTERS".
- **Sound**: one channel instead of four POKEY channels, so only one effect is
  heard at a time (see "Sound" below).

### Sound
- **Engine**: the arcade's `UpdateAudio` ($7A37) is translated unchanged, with
  its tables (`sfx_indices`, `sfx_audio_data`) and the flier / smart-bomb
  engine sweep. The arcade runs it at ~240 Hz; here the frame interrupt runs
  it 24 times per 5 frames (4 or 5 ticks a frame), so effects keep their
  arcade length. As in the arcade, nothing is heard in attract mode.
- **Mixer**: every frame one of the four emulated POKEY channels is played,
  chosen by priority: game over > "can't fire" > explosion / ABM launch /
  "silo low" (the newest of these) > bonus points / bonus city / wave start >
  engine sound. Volumes are doubled (the arcade plays most effects on two
  channels).
- **Short sounds**: the generator is set once a frame, after its 4 or 5
  ticks, but the bonus-points blip lasts 4 ticks and could start and end
  inside a 5-tick frame unheard (4 of 5 blips were lost). `UaChunk` now keeps
  the last audible AUDF / AUDC of a channel about to change (`hold_values`),
  and a channel silent at the end of the frame is played with that value if
  it was audible after the frame's first tick (the state before it was
  already played). A channel still audible at the end plays its own value as
  before. Every blip is now played for a frame (218 of 218 in a 7-wave run,
  44 before); the cost is ~200 cycles a frame in heavy waves.
- **Tones** (POKEY pure tone): the TVC tone generator at the same pitch,
  `tone_tbl` maps AUDF to the TVC pitch register (f = 195312.5 / (4096 - reg)).
- **Noise** (every other POKEY distortion): the tone gate is off and the
  volume bits of port `$06` act as a 4-bit DAC that gets random 0 / volume
  samples (16-bit LFSR) at the POKEY noise rate, rounded to every k-th CRTC
  character row (k = 2..40, 256 us per row; the ABM launch, whose rate is far
  higher on the arcade, uses k = 2 = 1953 Hz).
  - In the visible rows the samples come from the CRTC cursor interrupt, re-armed
    every time for the next noise row or palette row; the jump at `$0038` is
    patched to the handler of that row (`NzISR`, `EvISR`), so a noise sample
    costs ~180 cycles (see "Speed under load").
  - In the vertical blank (rows 60-77) the CRTC gives no interrupt, so the
    bottom handler starts the sound generator's own timer (k rows per
    interrupt, divider restarted by reading `$5B`) for the samples that end at
    least a row before the next frame (`GapISR`), then switches it off. Only
    one source can interrupt at a time, so the shared request latch is never
    ambiguous. A watchdog in `MainLoop` restarts the chain if it were lost.
- **Cost**: under heavy load (13 explosions, ABMs flying) the game ran at
  ~51 % of 50 frames/s with sound, ~58 % without, before the speed-ups in
  "Speed under load"; the k = 2 launch noise is still one of the larger items
  (~7 % of the CPU in the benchmark, ~11 % before its second pass). k = 3 would save a third of that but
  sounds duller, so k = 2 was kept (decided 2026-12-21).

### Mouse
The arcade has a trackball; a mouse is the closest thing on the TVC.
`InitMouse` (at start-up) looks for, in this order:
1. **TVC256k++ card with a USB mouse**: card id 3 in port `$5A`, the firmware
   version register is not `$FF`, and `REG_USB_DETECTED` (`$D0`) is 1. Read once
   a frame in `ReadControls`: buttons / dx / dy from `$D1..$D3` through the
   card's second register context (ports base+4 / base+5).
2. **Serial card with a Microsoft mouse**: card id 0. The probe starts the baud
   clock, resets the 8251 (1200 baud x16, 7 bits, 1 stop bit), drops and raises
   DTR / RTS and waits ~0.3 s for the mouse's greeting byte.
3. Otherwise no mouse. The joystick and the keys work in every case.

Motion: 2 half-pixel units per mouse count (the trackball units of `trk_h` /
`trk_v`), saved up in `mouse_h` / `mouse_v` by the frame interrupt and used by
`JoyToDeltas` while no joystick direction is held. Buttons: left = left silo,
right = right silo, middle or left + right together = centre silo (a Microsoft
mouse has two buttons).

**Serial mouse and sound.** The serial card's 8251 takes its baud clock from
the TVC sound generator (bit 0 of the post-scaler, 3125000 / (4096 - pitch) /
2), so 1200 baud x16 needs pitch `$FAF` (1205.6 baud) all the time, and tones
can no longer use the generator. With a serial mouse (`snd_timer` = 1):
- The generator's interrupt (every 1296 cycles, 2411 Hz) is on between the
  two raster interrupts. `TimerOn` restarts its divider at each raster
  interrupt and lets 3 ticks in after the split and 42 after the bottom, so the
  last one comes at least ~2600 cycles before the next raster interrupt (they
  share the request latch). Each tick polls the UART (a byte comes every 7.5
  ms; at most ~3 ms pass between polls), collects the 3-byte packets
  (`MsByte`), and plays one sample of the sound through the volume DAC.
- There is one handler per sound mode (`TkSil`, `TkTone`, `TkNoise`;
  `tk_handler` is the current one, set by `SoundOutput`), and they keep their
  state in the shadow registers, which no other code uses in this mode (without
  the serial mouse only `NzISR` / `GapISR` use HL'): C' = ticks left,
  HL' / DE' = tone phase and step, or HL' = noise LFSR, B' / D' = noise
  countdown and period. The two output levels are patched into the handlers.
  Cost (measured in YATE): 159 cycles a tick with a tone (11.4 % of the CPU),
  191 with noise (13.7 %); the first version, with everything in memory, took
  306 / 343 (22 / 25 %).
- While there is no sound the timer stays off: when `TimerOn` sees `TkSil`
  and no effect stream or engine sound queued (`audio_indices`,
  `engine_sfx_flags`), it polls the UART itself (`PollUart`) at the split and
  the bottom, and at the
  bottom arms two more raster rows of the next frame, 6 and 29 (`PlISR`), before
  the frame's work starts. Polls come at rows 59, 6, 29, 52: at most 25 rows
  (6.4 ms) apart. Cost: ~720 cycles a frame (1.2 %), instead of 45 silent
  ticks (7.8 %). If something is queued the timer runs (silent at first), so
  the sound code, which runs later in the same bottom interrupt, starts the
  sound at once: from the next tick, 0.4 ms at most, as quickly as without a
  mouse (checked in YATE: 11 of 11 sounds from silence started that way).
- Tones are square waves from a phase accumulator (`tk_step_tbl`), at most half
  the tick rate (1.2 kHz); noise is a random sample every (5k + 4) / 8 ticks.
  The sound is rougher than with the tone generator (no pitches above 1.2 kHz,
  the alias image and some phase noise), but the sirens, sweeps and
  explosions are all there. The CRTC noise rows and `GapISR` are not used.
