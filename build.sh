#!/bin/sh
# Build: assemble build/master.asm and make the cassette image
cd "$(dirname "$0")"
bin/sjasmplus.exe --raw=build/main.bin --nologo --sym=build/main.sym --lst=build/main.lst build/master.asm || exit 1
python tools/mkcas.py build/main.bin build/missile.cas < /dev/null
