#!/usr/bin/env python3
"""Copy pages to neutral names, shuffled and without metadata, so another model can read them without hints.
The key that says which page is which goes to --key, which must be outside the folder the reader sees."""
import argparse, json, random, struct, sys
from pathlib import Path

def clean_jpeg(b):
    out, i = bytearray(b[:2]), 2
    while i + 4 <= len(b):
        if b[i] != 0xFF: raise ValueError("damaged JPEG")
        m = b[i + 1]
        if m == 0xFF: i += 1; continue
        if m == 0xDA: return bytes(out + b[i:])
        n = struct.unpack(">H", b[i + 2:i + 4])[0]
        # keep JFIF, colour profile and Adobe colour data, drop comments, EXIF, XMP and IPTC
        if not (m == 0xFE or (0xE0 <= m <= 0xEF and m not in (0xE0, 0xE2, 0xEE))): out += b[i:i + 2 + n]
        i += 2 + n
    raise ValueError("damaged JPEG")

def clean_png(b):
    out, i = bytearray(b[:8]), 8
    while i + 12 <= len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        if b[i + 4:i + 8] not in (b"tEXt", b"iTXt", b"zTXt", b"eXIf", b"tIME"): out += b[i:i + 12 + n]
        i += 12 + n
    return bytes(out)

def clean(b):
    if b[:2] == b"\xff\xd8": return clean_jpeg(b), ".jpg"
    if b[:8] == b"\x89PNG\r\n\x1a\n": return clean_png(b), ".png"
    raise ValueError("only JPEG and PNG")

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path); p.add_argument("pages", nargs="+", type=Path)
    p.add_argument("--key", required=True, type=Path)
    o = p.parse_args(argv)
    if o.key.resolve().is_relative_to(o.out.resolve()): sys.exit("The key must be outside the reader's folder.")
    if o.key.exists(): sys.exit(f"{o.key} already exists.")
    if o.out.exists() and any(o.out.iterdir()): sys.exit(f"{o.out} is not empty.")
    pages = list(o.pages); random.shuffle(pages)
    try: done = [(src, *clean(src.read_bytes())) for src in pages]
    except (OSError, ValueError) as e: sys.exit(f"Nothing copied: {e}")
    o.out.mkdir(parents=True, exist_ok=True); key = {}
    for i, (src, data, ext) in enumerate(done, 1):
        name = f"{i:02}{ext}"; (o.out / name).write_bytes(data); key[name] = str(src)
    o.key.parent.mkdir(parents=True, exist_ok=True)
    o.key.write_text(json.dumps(key, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(key)} pages in {o.out}. Names written on the page itself are still visible, so don't add any of your own.")

if __name__ == "__main__": main()
