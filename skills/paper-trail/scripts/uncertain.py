#!/usr/bin/env python3
"""Word-level uncertain-handwriting queue and offline HTML verification sheet (stdlib Python 3.10+).

Adapted from Ethical Genealogy Agent Kit (MIT, https://github.com/starl3xx/ethical-genealogy-agent-kit).
State goes to ./research-log/uncertain.json (and crops to ./research-log/uncertain-crops/).
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:
    fcntl = None  # type: ignore[assignment]

UNCERTAIN_RE = re.compile(
    r"\[(?:\?[^\]\r\n]*|[^\]\r\n]+\|[^\]\r\n]+|illegible(?::[^\]\r\n]*)?)\]",
    re.IGNORECASE,
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log_dir() -> Path:
    d = Path(os.environ.get("PAPER_TRAIL_DIR", "research-log")).expanduser()
    d.mkdir(parents=True, exist_ok=True)
    return d


def crops_dir() -> Path:
    d = log_dir() / "uncertain-crops"
    d.mkdir(parents=True, exist_ok=True)
    return d


@contextlib.contextmanager
def queue_lock(write: bool = False):
    d = log_dir()
    qfile = d / "uncertain.json"
    lfile = d / "uncertain.lock"
    with open(lfile, "a+", encoding="utf-8") as lf:
        if fcntl is not None:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        try:
            items: list[dict[str, Any]] = []
            if qfile.is_file():
                try:
                    data = json.loads(qfile.read_text(encoding="utf-8"))
                    if isinstance(data, list):
                        items = data
                except (OSError, json.JSONDecodeError):
                    pass
            yield items
            if write:
                tmp = qfile.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                tmp.replace(qfile)
        finally:
            if fcntl is not None:
                fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def extract_tokens(line: str) -> list[str]:
    return UNCERTAIN_RE.findall(line or "")


def parse_box(box_str: str) -> tuple[float, float, float, float]:
    parts = [p.strip() for p in box_str.split(",") if p.strip()]
    if len(parts) != 4:
        raise ValueError("--box must be four numbers: x,y,w,h (0..1 or pixels)")
    x, y, w, h = (float(p) for p in parts)
    if x < 0 or y < 0 or w <= 0 or h <= 0:
        raise ValueError("--box requires x>=0, y>=0, w>0, h>0")
    return x, y, w, h


def _clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, v))


def crop_word_and_line(
    image_path: Path, box: tuple[float, float, float, float], word_out: Path, line_out: Path
) -> tuple[bool, str]:
    """Crop a tight zoomed word image and a full-line strip using Pillow or ImageMagick."""
    if not image_path.is_file():
        return False, f"Image not found: {image_path}"
    x, y, w, h = box
    norm = x <= 1.0 and y <= 1.0 and w <= 1.0 and h <= 1.0

    def bounds(iw: int, ih: int) -> tuple[tuple[int, int, int, int], tuple[int, int, int, int]]:
        px = int(round(x * iw)) if norm else int(round(x))
        py = int(round(y * ih)) if norm else int(round(y))
        pw = max(8, int(round(w * iw)) if norm else int(round(w)))
        ph = max(8, int(round(h * ih)) if norm else int(round(h)))
        wx0 = _clamp(px - int(pw * 0.25), 0, iw - 1)
        wy0 = _clamp(py - int(ph * 0.45), 0, ih - 1)
        wx1 = _clamp(px + pw + int(pw * 0.25), wx0 + 1, iw)
        wy1 = _clamp(py + ph + int(ph * 0.45), wy0 + 1, ih)
        ly0 = _clamp(py - int(ph * 0.85), 0, ih - 1)
        ly1 = _clamp(py + ph + int(ph * 0.85), ly0 + 1, ih)
        return (wx0, wy0, wx1, wy1), (0, ly0, iw, ly1)

    try:
        from PIL import Image  # type: ignore

        with Image.open(image_path) as im:
            wb, lb = bounds(*im.size)
            im.crop(wb).save(word_out, format="PNG")
            im.crop(lb).save(line_out, format="PNG")
            return True, "pillow"
    except ImportError:
        pass
    except Exception as err:
        return False, f"Pillow crop failed: {err}"

    magick = shutil.which("magick") or shutil.which("convert")
    identify = shutil.which("identify")
    if magick and identify:
        try:
            dims = subprocess.check_output(
                [identify, "-format", "%w %h", str(image_path)], stderr=subprocess.DEVNULL, text=True
            ).strip()
            iw, ih = (int(v) for v in dims.split()[:2])
            (wx0, wy0, wx1, wy1), (_, ly0, _, ly1) = bounds(iw, ih)
            subprocess.run(
                [magick, str(image_path), "-crop", f"{wx1 - wx0}x{wy1 - wy0}+{wx0}+{wy0}", "+repage", str(word_out)],
                check=True,
                stderr=subprocess.DEVNULL,
            )
            subprocess.run(
                [magick, str(image_path), "-crop", f"{iw}x{ly1 - ly0}+0+{ly0}", "+repage", str(line_out)],
                check=True,
                stderr=subprocess.DEVNULL,
            )
            return True, "imagemagick"
        except Exception as err:
            return False, f"ImageMagick crop failed: {err}"

    return False, "No image cropper installed (install Pillow or ImageMagick to auto-crop)"


def list_items(status: str = "open") -> list[dict[str, Any]]:
    with queue_lock(write=False) as items:
        return list(items) if status == "all" else [x for x in items if x.get("status", "open") == status]


def cmd_add(args: argparse.Namespace) -> int:
    tokens = extract_tokens(args.line)
    if not tokens:
        sys.exit("Refused: --line must mark unclear words inline with [?word], [a|b], [illegible], or [?].")

    readings = [r.strip() for r in (args.readings or "").split("|") if r.strip()]
    if not readings:
        for tok in tokens:
            inner = tok[1:-1].lstrip("?").strip()
            for part in inner.split("|"):
                p = part.strip()
                if p and p not in readings:
                    readings.append(p)

    box_tuple: tuple[float, float, float, float] | None = None
    if args.box:
        try:
            box_tuple = parse_box(args.box)
        except ValueError as err:
            sys.exit(f"Refused: {err}")

    raw_path = args.path.strip()
    img_path = Path(raw_path)
    resolved_img = img_path if img_path.is_absolute() else (Path.cwd() / img_path)
    rel_display = raw_path
    if img_path.is_absolute():
        try:
            rel_display = str(img_path.resolve().relative_to(Path.cwd().resolve()))
        except ValueError:
            rel_display = img_path.name

    with queue_lock(write=True) as items:
        uid = f"U{len(items) + 1:03d}"
        word_crop = ""
        line_crop = ""
        crop_note = ""
        if box_tuple is not None:
            cdir = crops_dir()
            w_out = cdir / f"{uid}-word.png"
            l_out = cdir / f"{uid}-line.png"
            ok, msg = crop_word_and_line(resolved_img, box_tuple, w_out, l_out)
            if ok:
                word_crop, line_crop = w_out.name, l_out.name
            else:
                crop_note = msg

        entry = {
            "id": uid,
            "source": args.source.strip(),
            "path": rel_display,
            "line": args.line.strip(),
            "tokens": tokens,
            "readings": readings,
            "box": list(box_tuple) if box_tuple else None,
            "word_crop": word_crop,
            "line_crop": line_crop,
            "note": (args.note or "").strip(),
            "who": args.who or os.environ.get("WHO", "?"),
            "status": "open",
            "at": now_iso(),
            "verified_reading": "",
            "verdict": "",
            "verified_by": "",
            "resolved_at": "",
            "resolution_note": "",
        }
        items.append(entry)

    extra = f" (cropped {word_crop} + {line_crop})" if word_crop else (f" ({crop_note})" if crop_note else "")
    print(f"Queued [{uid}] on {entry['source']} ({', '.join(tokens)}){extra}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    items = list_items(args.status)
    if args.json:
        print(json.dumps(items, indent=2, ensure_ascii=False))
        return 0
    if not items:
        print(f"No {args.status} items.")
        return 0
    for it in items:
        cands = " | ".join(it.get("readings") or [])
        if it.get("status") == "resolved":
            print(f"[{it['id']}] RESOLVED ({it.get('verdict')}) {it['source']} -> {it.get('verified_reading')!r} (by {it.get('verified_by')})")
        else:
            crops = " [cropped]" if it.get("word_crop") else ""
            print(f"[{it['id']}] OPEN {it['source']} ({it['path']}){crops}: {it['line']}  (candidates: {cands or 'none'})")
    return 0


def cmd_resolve(args: argparse.Namespace) -> int:
    target = args.item_id.strip().lower()
    with queue_lock(write=True) as items:
        for it in items:
            if it.get("id", "").lower() == target:
                it["status"] = "resolved"
                it["verified_reading"] = args.reading.strip()
                it["verdict"] = args.verdict
                it["verified_by"] = args.by.strip()
                it["resolution_note"] = (args.note or "").strip()
                it["resolved_at"] = now_iso()
                print(f"Resolved [{it['id']}] {it['source']} -> {it['verified_reading']!r} ({it['verdict']}, by {it['verified_by']})")
                return 0
    sys.exit(f"Item {args.item_id!r} not found.")


def _highlight(line: str) -> str:
    out: list[str] = []
    pos = 0
    for m in UNCERTAIN_RE.finditer(line):
        out.append(html.escape(line[pos : m.start()]))
        out.append(f'<mark class="tok">{html.escape(m.group(0))}</mark>')
        pos = m.end()
    out.append(html.escape(line[pos:]))
    return "".join(out)


def _inline_png(path: Path) -> str:
    if not path.is_file():
        return ""
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def resolve_commands(item: dict[str, Any]) -> list[str]:
    prefix = "python3 scripts/uncertain.py"

    def cmd(reading: str, verdict: str) -> str:
        q = re.sub(r'([\\"$`])', r"\\\1", reading)
        return f'{prefix} resolve {item["id"]} --reading "{q}" --verdict {verdict} --by person'

    readings = [r for r in (item.get("readings") or []) if r.lower() != "illegible"]
    return [cmd(r, "confirmed") for r in readings] + [
        cmd("SOMETHING ELSE", "alternate"),
        cmd("[illegible]", "still-illegible"),
    ]


def render_html(items: list[dict[str, Any]], cdir: Path) -> str:
    cards: list[str] = []
    for it in items:
        uid = html.escape(it["id"])
        src = html.escape(it["source"])
        rel = html.escape(it["path"])
        cands = "".join(f'<span class="cand">{html.escape(r)}</span>' for r in (it.get("readings") or []))
        cands_html = f'<div class="cands"><span class="lbl">Competing readings:</span>{cands}</div>' if cands else ""
        note_html = f'<p class="note">{html.escape(it["note"])}</p>' if it.get("note") else ""
        w_uri = _inline_png(cdir / it["word_crop"]) if it.get("word_crop") else ""
        l_uri = _inline_png(cdir / it["line_crop"]) if it.get("line_crop") else ""
        imgs = ""
        if w_uri or l_uri:
            imgs = '<div class="crops">'
            if w_uri:
                imgs += f'<figure class="word"><figcaption>Zoomed word</figcaption><img src="{w_uri}" alt="Zoomed word for {src}"></figure>'
            if l_uri:
                imgs += f'<figure><figcaption>Full line (compare the clerk\'s other letters)</figcaption><img src="{l_uri}" alt="Line strip for {src}"></figure>'
            imgs += "</div>"
        cmds = "".join(f"<code>{html.escape(c)}</code>" for c in resolve_commands(it))
        cards.append(
            f'<article class="card"><header><span class="uid">{uid}</span><strong>{src}</strong>'
            f'<span class="meta">{rel} · flagged by {html.escape(it.get("who", "?"))}</span></header>'
            f'<div class="line">{_highlight(it.get("line", ""))}</div>'
            f"{cands_html}"
            f"{note_html}{imgs}"
            f'<div class="cmd"><span class="lbl">Record what you read (click a line to select it):</span>{cmds}</div></article>'
        )
    body = "\n".join(cards) if cards else '<p class="empty">No open uncertain-handwriting items.</p>'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Handwriting review sheet</title>
<style>
  :root {{ color-scheme: light dark; --bg: #f6f5ef; --card: #fffefb; --ink: #14342d; --muted: #52625a; --line: #dbdacd; --tok-bg: #faebd2; --tok-ink: #7a3e0d; --code: #ecebe2; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --bg: #111816; --card: #18221f; --ink: #eee9dc; --muted: #9aa8a0; --line: #2a3a35; --tok-bg: #3b2a17; --tok-ink: #f3c485; --code: #202d29; }} }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 28px 18px 48px; background: var(--bg); color: var(--ink); font: 400 15px/1.5 system-ui, -apple-system, sans-serif; }}
  main {{ max-width: 920px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }}
  h1 {{ margin: 0; font: 500 28px/1.15 Georgia, serif; }}
  .sub {{ margin: 4px 0 8px; color: var(--muted); font-size: 14px; }}
  .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 16px 18px; display: flex; flex-direction: column; gap: 10px; }}
  .card header {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: baseline; }}
  .uid {{ font: 600 12px/1 ui-monospace, monospace; padding: 4px 7px; border-radius: 6px; background: var(--code); }}
  .meta {{ color: var(--muted); font-size: 13px; }}
  .line {{ font: 400 18px/1.45 Georgia, serif; padding: 8px 12px; border-radius: 9px; background: var(--bg); border: 1px solid var(--line); }}
  mark.tok {{ background: var(--tok-bg); color: var(--tok-ink); padding: 1px 6px; border-radius: 5px; font-weight: 600; }}
  .cands {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; font-size: 13px; }}
  .cands .lbl {{ color: var(--muted); }}
  .cand {{ padding: 3px 9px; border-radius: 99px; border: 1px solid var(--line); background: var(--bg); font-weight: 500; }}
  .note {{ margin: 0; font-size: 13.5px; color: var(--muted); }}
  .crops {{ display: flex; flex-direction: column; gap: 10px; }}
  figure {{ margin: 0; border: 1px solid var(--line); border-radius: 10px; padding: 10px; background: var(--bg); }}
  figcaption {{ font-size: 12px; color: var(--muted); margin-bottom: 6px; }}
  figure img {{ max-width: 100%; height: auto; display: block; border-radius: 4px; }}
  figure.word img {{ width: min(100%, 420px); }}
  .cmd {{ display: flex; flex-direction: column; gap: 5px; background: var(--code); padding: 9px 10px; border-radius: 8px; overflow-x: auto; }}
  .cmd .lbl {{ font-size: 12px; color: var(--muted); }}
  .cmd code {{ font: 12px/1.4 ui-monospace, monospace; white-space: nowrap; user-select: all; -webkit-user-select: all; cursor: pointer; }}
  .empty {{ padding: 28px; text-align: center; color: var(--muted); border: 1px dashed var(--line); border-radius: 12px; }}
</style>
</head>
<body>
<main>
  <div>
    <h1>Handwriting review sheet</h1>
    <p class="sub">Read the ink strokes first before favouring any suggested place or surname. Compare unclear letters against known words on the same handwritten line.</p>
  </div>
  {body}
</main>
</body>
</html>
"""


def cmd_sheet(args: argparse.Namespace) -> int:
    items = list_items(args.status)
    out = Path(args.out).expanduser() if args.out else (log_dir() / "uncertain-review.html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(items, crops_dir()), encoding="utf-8")
    print(f"Wrote review sheet ({len(items)} items) -> {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)

    a = sub.add_parser("add", help="flag an unclear handwritten word for a person to check")
    a.add_argument("source", help="source or scan id (e.g. VR10)")
    a.add_argument("path", help="path to the scan image")
    a.add_argument("--line", required=True, help="transcribed line containing [?word], [a|b], [illegible], or [?]")
    a.add_argument("--readings", help="pipe-separated competing readings, e.g. 'Kampen|Kemp'")
    a.add_argument("--box", help="optional crop box 'x,y,w,h' (0..1 normalized or pixels)")
    a.add_argument("--note", help="context on the ink ambiguity")
    a.add_argument("--who", help="agent name")

    a = sub.add_parser("list", help="list flagged items")
    a.add_argument("--status", choices=["open", "resolved", "all"], default="open")
    a.add_argument("--json", action="store_true")

    a = sub.add_parser("resolve", help="record what a person read")
    a.add_argument("item_id", help="queue id (e.g. U001)")
    a.add_argument("--reading", required=True, help="verified reading (or '[illegible]')")
    a.add_argument("--verdict", choices=["confirmed", "alternate", "still-illegible"], default="confirmed")
    a.add_argument("--by", default="person", help="who checked it")
    a.add_argument("--note", help="notes on the reading")

    a = sub.add_parser("sheet", help="write a single-file HTML review sheet")
    a.add_argument("--status", choices=["open", "resolved", "all"], default="open")
    a.add_argument("--out", help="output HTML path (default: research-log/uncertain-review.html)")

    args = p.parse_args(argv)
    return {"add": cmd_add, "list": cmd_list, "resolve": cmd_resolve, "sheet": cmd_sheet}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
