#!/usr/bin/env python3
"""Convert sprite art into TVC full-copy byte sprite data (sjasmplus include).

Sources (in assets/sprites/):
  * <name>.txt  - ASCII art, one sprite per file. '.' or ' ' = colour 0,
                  '1'..'3' = palette index, any other nonblank char = colour 1.
  * <name>.png  - image, one sprite per file. A pixel is "set" if it is not
                  transparent and not (near-)black; PNGs are converted to colour 1.
  * sprites.txt - multiple sprites in one file, as blocks:
                      sprite <name>
                      ..111..
                      .2..2.
                      end

Each flier sprite becomes pre-shifted Gfx4 byte arrays for both directions
and all four X phases.

Output: src/sprite_data.a80
Usage:  python tools/mksprites.py
"""
import os, sys, glob

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "assets", "sprites")
OUT = os.path.join(ROOT, "src", "sprite_data.a80")
SPRITE_ALIASES = {
    "ufo": "satellite",
}

def mirror_rows(rows):
    return [r[::-1] for r in rows]

def gfx4_blit_width(rows):
    width = max((len(r) for r in rows), default=0)
    row_bytes = ((3 + width + 3) // 4) + 2
    return row_bytes

def rows_to_gfx4_blit(rows, phase, row_bytes=None):
    """Return pre-shifted full-copy Gfx4 rows with black left/right byte border.

    One TVC Gfx4 byte stores four pixels.  The rows are expanded to pixel colour
    indices, shifted by phase pixels inside the first sprite byte, and padded
    with a black byte on both sides for cheap trail clearing.
    """
    width = max((len(r) for r in rows), default=0)
    if row_bytes is None:
        row_bytes = gfx4_blit_width(rows)

    out = []
    for r in rows:
        pixels = [0] * 4
        pixels += [0] * phase
        pixels += [int(ch) & 3 for ch in r.ljust(width, '0')]
        pixels += [0] * (row_bytes * 4 - len(pixels))

        rb = []
        for i in range(row_bytes):
            v = 0
            for p in range(4):
                c = pixels[i * 4 + p] & 3
                if c & 1:
                    v |= [0x08, 0x04, 0x02, 0x01][p]
                if c & 2:
                    v |= [0x80, 0x40, 0x20, 0x10][p]
            rb.append(v)
        out.append(rb)
    return row_bytes, len(rows), out

def rows_to_gfx4_fixed(rows):
    """Return unshifted Gfx4 rows without edge padding for fixed screen sprites."""
    width = max((len(r) for r in rows), default=0)
    row_bytes = (width + 3) // 4

    out = []
    for r in rows:
        pixels = [int(ch) & 3 for ch in r.ljust(width, '0')]
        pixels += [0] * (row_bytes * 4 - len(pixels))

        rb = []
        for i in range(row_bytes):
            v = 0
            for p in range(4):
                c = pixels[i * 4 + p] & 3
                if c & 1:
                    v |= [0x08, 0x04, 0x02, 0x01][p]
                if c & 2:
                    v |= [0x80, 0x40, 0x20, 0x10][p]
            rb.append(v)
        out.append(rb)
    return row_bytes, len(rows), out

def write_blit_data(f, label, rowbytes):
    f.write(f"{label}:\n")
    for row in rowbytes:
        f.write("        db      " + ",".join(f"${b:02X}" for b in row) + "\n")
    f.write("\n")

def norm_art_line(line):
    # '.' and space are background; digits 0..3 are literal palette indices.
    # Legacy '#' / letters remain useful as colour 1.
    out = []
    for c in line.rstrip('\n'):
        if c in '. ':
            out.append('0')
        elif c in '0123':
            out.append(c)
        else:
            out.append('1')
    return ''.join(out)

def load_txt_single(path, name):
    rows = [norm_art_line(l) for l in open(path, encoding="utf-8").read().splitlines()
            if l.strip('\r\n') != '']
    return [(name, rows)]

def load_txt_multi(path):
    sprites, name, rows = [], None, []
    for raw in open(path, encoding="utf-8").read().splitlines():
        s = raw.strip()
        if s.lower().startswith("sprite "):
            name = s.split(None, 1)[1].strip()
            rows = []
        elif s.lower() == "end":
            if name:
                sprites.append((name, rows))
            name, rows = None, []
        elif name is not None:
            rows.append(norm_art_line(raw))
    if name and rows:
        sprites.append((name, rows))
    return sprites

def load_png(path, name):
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    px = im.load()
    rows = []
    for y in range(h):
        row = ''
        for x in range(w):
            r, g, b, a = px[x, y]
            on = (a >= 128) and (r + g + b >= 128)   # not transparent, not near-black
            row += '1' if on else '0'
        rows.append(row)
    return [(name, rows)]

def main():
    if not os.path.isdir(SRC_DIR):
        sys.exit(f"no sprite source dir: {SRC_DIR}")
    sprites = []
    seen = set()

    multi_path = os.path.join(SRC_DIR, "sprites.txt")
    if os.path.exists(multi_path):
        for name, rows in load_txt_multi(multi_path):
            sprites.append((name, rows))
            seen.add(name)

    for path in sorted(glob.glob(os.path.join(SRC_DIR, "*"))):
        base = os.path.basename(path)
        stem, ext = os.path.splitext(base)
        ext = ext.lower()
        if base == "sprites.txt":
            continue
        name = SPRITE_ALIASES.get(stem, stem)
        if name in seen:
            continue
        elif ext == ".txt":
            loaded = load_txt_single(path, name)
            sprites += loaded
            seen.update(name for name, _ in loaded)
        elif ext == ".png":
            loaded = load_png(path, name)
            sprites += loaded
            seen.update(name for name, _ in loaded)

    with open(OUT, "w", encoding="utf-8") as f:
        f.write(";=============================================================================\n")
        f.write("; sprite_data.a80 - GENERATED by tools/mksprites.py from assets/sprites/\n")
        f.write("; Do not edit by hand; edit the art sources and re-run the converter.\n")
        f.write(";=============================================================================\n\n")
        f.write(";=============================================================================\n")
        f.write("; Full-copy byte sprite variants for attraction fliers.\n")
        f.write("; Rows are pre-shifted Gfx4 bytes with a black byte on both edges.\n")
        f.write(";=============================================================================\n\n")
        fixed_sprites = [(n, r) for n, r in sprites if n not in ("satellite", "plane")]
        if fixed_sprites:
            f.write(";=============================================================================\n")
            f.write("; Fixed byte sprites for attract overlays.\n")
            f.write(";=============================================================================\n\n")
            for name, rows in fixed_sprites:
                width = max((len(r) for r in rows), default=0)
                row_width, height, rb = rows_to_gfx4_fixed(rows)
                f.write(f"spr_{name}_width  equ {width}\n")
                f.write(f"spr_{name}_height equ {height}\n")
                f.write(f"spr_{name}_bytes  equ {row_width}\n")
                write_blit_data(f, f"sprdata_{name}", rb)

        for name, rows in sprites:
            if name not in ("satellite", "plane"):
                continue
            blit_bytes = gfx4_blit_width(rows)
            f.write(f"spr_{name}_width  equ {max(len(r) for r in rows)}\n")
            f.write(f"spr_{name}_height equ {len(rows)}\n")
            f.write(f"spr_{name}_hw     equ {max(len(r) for r in rows) // 2}\n")
            f.write(f"spr_{name}_hh     equ {len(rows) // 2}\n")
            f.write(f"spr_{name}_blit_bytes equ {blit_bytes}\n")
        f.write("\n")

        data_entries = []
        width_entries = []
        height_by_type = []
        hw_by_type = []
        hh_by_type = []
        blit_width_by_type = []
        for name in ("satellite", "plane"):
            match = next(((n, r) for n, r in sprites if n == name), None)
            if not match:
                continue
            _, rows = match
            blit_bytes = gfx4_blit_width(rows)
            height_by_type.append(len(rows))
            hw_by_type.append(max(len(r) for r in rows) // 2)
            hh_by_type.append(len(rows) // 2)
            blit_width_by_type.append(blit_bytes)
            for direction, drows in (("right", rows), ("left", mirror_rows(rows))):
                for phase in range(4):
                    row_width, height, rb = rows_to_gfx4_blit(drows, phase, blit_bytes)
                    data_label = f"sprdata_{name}_{direction}_p{phase}"
                    data_entries.append(data_label)
                    width_entries.append(row_width)
                    write_blit_data(f, data_label, rb)

        f.write("flier_sprite_data_table:\n")
        for label in data_entries:
            f.write(f"        dw      {label}\n")
        f.write("\n")
        f.write("flier_sprite_width_table:\n")
        f.write("        db      " + ",".join(str(w) for w in width_entries) + "\n\n")
        f.write("flier_sprite_height_table:\n")
        f.write("        db      " + ",".join(str(h) for h in height_by_type) + "\n")
        f.write("flier_sprite_hw_table:\n")
        f.write("        db      " + ",".join(str(hw) for hw in hw_by_type) + "\n")
        f.write("flier_sprite_hh_table:\n")
        f.write("        db      " + ",".join(str(hh) for hh in hh_by_type) + "\n")
        f.write("flier_sprite_type_width_table:\n")
        f.write("        db      " + ",".join(str(w) for w in blit_width_by_type) + "\n")
    print(f"{len(sprites)} sprite(s) -> {OUT}: "
          + ", ".join(f"spr_{n}" for n, _ in sprites))

if __name__ == "__main__":
    main()
