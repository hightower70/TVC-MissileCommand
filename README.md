# Missile Command for the Videoton TV Computer

A port of the 1980 arcade game *Missile Command* to the Videoton TV Computer
(TVC), a Hungarian Z80 home computer. The game logic is a routine-by-routine
translation of the arcade's 6502 code to Z80, with the same tables and the
same arcade coordinates, so waves, scoring and attack patterns play as on the
arcade machine.

![Gameplay: incoming missiles, anti-ballistic missiles and an explosion over the cities](docs/images/gameplay.png)

![Title screen](docs/images/title.png)

## Download
Download [`missile.cas`](https://github.com/hightower70/TVC-MissileCommand/releases/latest/download/missile.cas)
from the [latest release](https://github.com/hightower70/TVC-MissileCommand/releases/latest).
It is an autostarting cassette image: load it on the TVC or in an emulator
with `LOAD` and it starts by itself.

## Features
- The arcade's game logic: waves, MIRVs, smart bombs, fliers, bonus cities,
  1 or 2 players, high-score table with initials, attract mode.
- 4-colour graphics with two palette bands (sky and ground), like the arcade's
  colour schemes per wave.
- Sound: the arcade's sound engine, played through the TVC's single tone
  channel; noise effects use the volume register as a 4-bit DAC.
- Controls: joystick, keyboard, and a mouse in place of the trackball
  (TVC256k++ card with a USB mouse, or a serial card with a Microsoft mouse).

## Requirements
- A TVC with 64 KB of RAM (64k or 64k+), real or emulated.
- To build: [SjASMPlus](https://github.com/z00m128/sjasmplus) 1.23.1 and
  Python 3.

## Building
Put `sjasmplus.exe` (or the `sjasmplus` binary) in `bin/`, then run one of:

```
build.bat        (Windows)
./build.sh       (bash)
```

Both assemble `build/master.asm` to `build/main.bin` and wrap it into an
autostarting cassette image, `build/missile.cas`. Load it on the TVC or in an
emulator with `LOAD` (it starts by itself).

## Controls
| Action | Joystick / keyboard | Mouse |
|---|---|---|
| Move the crosshair | joystick or cursor keys (with acceleration) | move |
| Fire from the nearest silo with ABMs | joystick fire or Space | |
| Fire from the left / centre / right silo | A / S / D | left / middle or both / right button |
| Start a 1 / 2 player game | 1 / 2 | |

When entering initials, left / right changes the letter and fire selects it.

## Differences from the arcade
- The game runs one tick per 50 Hz frame instead of 60 Hz, so everything is
  about 17 % slower. Under heavy load (many explosions) it slows down further.
- One sound channel instead of four, so one effect is heard at a time.

## Documentation
- [docs/DESIGN.md](docs/DESIGN.md): how the port works (rendering, memory,
  sound, mouse, speed work).
- [docs/BUILD.md](docs/BUILD.md): the build pipeline and the cassette format.
- [docs/HARDWARE.md](docs/HARDWARE.md): TVC hardware notes.
- [docs/BACKLOG.md](docs/BACKLOG.md): what is left to do and what has been verified.

## Credits
- The annotated arcade disassembly by Andy McFadden at
  [6502disassembly.com](https://6502disassembly.com/va-missile-command/), on which
  the translation is based.
- *Missile Command* was created by Dave Theurer and Rich Adam at Atari.

## Legal
*Missile Command* is a trademark of Atari. This is an unofficial fan project,
not affiliated with or endorsed by Atari. The licence below covers this
project's own code and documentation; it does not grant any rights to the
original game.

## Licence
[MIT](LICENSE)
