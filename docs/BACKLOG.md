# Backlog — missing / planned features

Deferred work for the TVC Missile Command port. Labels refer to the arcade
disassembly (https://6502disassembly.com/va-missile-command/); the TVC code uses the same
routine names. See [DESIGN.md](DESIGN.md) section 9 for how the port works and
where it differs from the arcade.

Status legend: ☐ not started · ◐ partial

## Audio
- ◐ **Sound on real hardware.** Tested in YATE only. To check on a real TVC:
  the output follows the volume bits with the tone gate off (the noise DAC),
  and the generator's interrupt runs with the gate off (vertical-blank noise).
- ◐ **Sound with a serial mouse** goes through the DAC at 2411 Hz (see DESIGN
  "Mouse"): tones above 1.2 kHz are capped and there is some noise.

## Input
- ◐ **Mouse on real hardware.** Tested in YATE only (TVC256k++ USB mouse, and the
  serial card in mouse mode with the Microsoft protocol). To check on a real
  TVC: the TVC256k++ detection by its registers, the serial mouse's greeting
  after DTR / RTS, the 1205.6 baud clock with the divider restarted twice a
  frame, and the mouse speed (2 half-pixels per count may need tuning).

## Performance
- ◐ **Text drawing.** `DrawGlyph` writes whole bytes when the glyph is not
  clipped and lies wholly in the sky band (y >= 32) or wholly in the ground
  band (y <= 25, with the 3rd colour bit); otherwise it falls back to the
  per-pixel `DrawGlyphSlow`. Title screen 81 -> 19 frames, high-score screen
  64 -> 30 frames, bottom-line text 1.5-3x faster. What is left: glyphs across
  the band edge (y 26..31, not used by the game), scales above 4 across, and
  the high-score screen's own clear (`ldir`).
- ◐ **Heavy waves slow down.** Game logic runs once per frame, so under load the
  game slows down instead of skipping. Wave 13 while firing constantly, with
  sound: 0.480 -> 0.711 game frames per video frame after the 2026-12-22
  speed-ups (deterministic benchmark, see DESIGN "Speed under load"); lighter
  scenes reach 75-85 %. Remaining hot spots (share of the CPU in the
  benchmark): octagons ~19 % (`OctSky` ~12 %, colour-0 ground rows `OctRowZ`
  ~3 %), k = 2 noise rows ~7 %, generic pixel plots (`PlotA` from bombs,
  trails, ABMs, fliers) ~9 %, `MoveMissile` ~5 %, `UpdateAudio` ~5 %.

## Verified in the emulator (2026-12-22)
Watched in YATE, unattended play, against the arcade code:
- 2-player alternation: turns go P1 w1, P2 w1, P1 w2, P2 w2; each player keeps
  their own cities (the surviving set comes back on their next turn) and
  score; the turn arrow sits by the current player's score; the game ends
  when both have no cities.
- MIRV splits: an ICBM splits as it crosses y 128-159, the new missile starts
  at its position and aims at a city or silo (6 splits checked, wave 2).
- ABM bonus tally with live silos: 30 ABMs -> 150 points (5 each, counted off
  silo by silo), then 100 per surviving city; ammunition of destroyed silos
  is lost, as in the arcade.
- Wave-number reset: after wave 39 the next wave is 20 (rev-3 `ClampWaveNum`),
  with wave 20's counts (22 ICBMs, 7 smart bombs) and multiplier 6.
