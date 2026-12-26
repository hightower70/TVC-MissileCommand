#!/usr/bin/env python3
"""Wrap a raw Z80 binary into a Videoton TVC .CAS file.

CAS layout (from hightower70/tvc-tape, CASFile.h/.c by Laszlo Arvai):
  [0x00..0x7F] CASUPMHeaderType   (128 bytes)
      +0  FileType        0x11  (CASBLOCKHDR_FILE_UNBUFFERED)
      +1  CopyProtect     0x00
      +2  BlockNumber     u16 LE = (data_len + 144) // 128
      +4  LastBlockBytes  u8     = (data_len + 144) %  128
      +5  Zeros[123]
  [0x80..0x8F] CASProgramFileHeaderType (16 bytes)
      +0  Zero            0x00
      +1  FileType        0x01 for a program: BASIC SAVE, TVCStudio and other
                          loaders write it, and the TVC256k++ card's loader
                          refuses anything else with "Bad file"
      +2  FileLength      u16 LE = data_len
      +4  Autorun         0xff autostart / 0x00 none
      +5  Zeros[10]
      +15 Version         0x00
  [0x90..] raw program data
"""
import argparse, struct, sys

UPM_UNBUFFERED = 0x11

def build_cas(data: bytes, file_type: int = 0x01, autostart: bool = True) -> bytes:
    data_len = len(data)
    cas_len = data_len + 128 + 16

    upm = bytearray(128)
    upm[0] = UPM_UNBUFFERED
    upm[1] = 0x00                                    # copy protect off
    struct.pack_into('<H', upm, 2, cas_len // 128)   # block count
    upm[4] = cas_len % 128                            # bytes in last block

    prog = bytearray(16)
    prog[0] = 0x00
    prog[1] = file_type                              # 0x01: program
    struct.pack_into('<H', prog, 2, data_len)
    prog[4] = 0xff if autostart else 0x00
    prog[15] = 0x00                                   # version

    return bytes(upm) + bytes(prog) + data

def main():
    ap = argparse.ArgumentParser(description="Wrap a raw binary into a TVC .CAS file")
    ap.add_argument("input", help="raw binary produced by sjasm")
    ap.add_argument("output", help="output .cas file")
    ap.add_argument("--type", type=lambda s: int(s, 0), default=0x01,
                    help="program header file type (default 0x01, a program)")
    ap.add_argument("--no-autostart", action="store_true", help="disable autostart")
    a = ap.parse_args()

    with open(a.input, "rb") as f:
        data = f.read()
    if len(data) > 0xffff:
        sys.exit(f"error: program is {len(data)} bytes, exceeds 65535")
    cas = build_cas(data, file_type=a.type, autostart=not a.no_autostart)
    with open(a.output, "wb") as f:
        f.write(cas)
    print(f"{a.input} ({len(data)} bytes) -> {a.output} ({len(cas)} bytes)")

if __name__ == "__main__":
    main()
