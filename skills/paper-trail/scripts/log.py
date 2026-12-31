#!/usr/bin/env python3
"""Shared research log, so agents don't repeat searches or re-check ruled-out namesakes.
Files go to ./research-log/ in the current folder."""
import argparse, json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path

LOG = Path("research-log")
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".tif", ".tiff"}
LEAKS = [
    ("local macOS path", re.compile(r"/Users/[A-Za-z0-9._-]+/")),
    ("local Linux path", re.compile(r"/home/[A-Za-z0-9._-]+/")),
    ("local Windows path", re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._-]+\\")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("API key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

def add(name, row):
    LOG.mkdir(exist_ok=True)
    row = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "who": os.environ.get("WHO", "?"), **row}
    with open(LOG / f"{name}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

def rows(name):
    f = LOG / f"{name}.jsonl"
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []

def covers(years, year):
    n = [int(x) for x in re.findall(r"\d{4}", years)]
    return bool(n) and min(n) <= year <= max(n)

def valid_image(head):
    return (
        head.startswith(b"\xff\xd8\xff")
        or head.startswith(b"\x89PNG\r\n\x1a\n")
        or head.startswith((b"GIF87a", b"GIF89a"))
        or (head.startswith(b"RIFF") and head[8:12] == b"WEBP")
        or head.startswith((b"II*\x00", b"MM\x00*"))
    )

def check_dir(root):
    errors = []
    skip = {".git", "node_modules", "__pycache__", ".venv", "venv"}
    for fp in sorted(Path(root).rglob("*")):
        if any(part in skip for part in fp.parts) or not fp.is_file() or fp.is_symlink():
            continue
        rel = str(fp.relative_to(root))
        if fp.suffix.lower() in IMAGE_EXTS:
            try: head = fp.read_bytes()[:16]
            except OSError: continue
            if not valid_image(head):
                errors.append(f"bad image bytes: {rel} (starts with {head[:12]!r})")
            continue
        if fp.suffix.lower() == ".pdf":
            try: head = fp.read_bytes()[:8]
            except OSError: continue
            if not head.startswith(b"%PDF"):
                errors.append(f"bad PDF bytes: {rel} (starts with {head[:8]!r})")
            continue
        if fp.stat().st_size > 2_000_000:
            continue
        try: raw = fp.read_bytes()
        except OSError: continue
        if b"\x00" in raw[:4096]:
            continue
        for i, line in enumerate(raw.decode("utf-8", errors="replace").splitlines(), 1):
            if line.startswith(("<<<<<<< ", ">>>>>>> ")) or line == "=======":
                errors.append(f"conflict marker: {rel}:{i}")
            for label, pat in LEAKS:
                if pat.search(line):
                    errors.append(f"{label}: {rel}:{i}")
    return errors

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("search", help="write down a finished search")
    a.add_argument("place"); a.add_argument("record"); a.add_argument("years")
    a.add_argument("--read", required=True, help="what exactly was read, and what was skipped")
    a.add_argument("--for", dest="target", required=True)
    a.add_argument("--result", required=True, help='"none", or what was found')
    a.add_argument("--control", help="a name known to be in this source, found with the same search")
    a = s.add_parser("read", help="write down what one page says")
    a.add_argument("register"); a.add_argument("page"); a.add_argument("text")
    a = s.add_parser("dead-end", help="record a permanently ruled-out namesake (needs --control)")
    a.add_argument("surname"); a.add_argument("candidate")
    a.add_argument("--archive", required=True)
    a.add_argument("--control", required=True, help="a known match that proves the archive/filter works")
    a.add_argument("--summary", required=True, help="why this candidate is not our person")
    a = s.add_parser("tactic", help="share a discovered archive quirk or tip")
    a.add_argument("topic"); a.add_argument("tip")
    a = s.add_parser("seen", help="what was already searched, read, or ruled out")
    a.add_argument("place"); a.add_argument("year", nargs="?", type=int)
    a = s.add_parser("check", help="check saved scans for bad magic bytes and text files for leaked secrets/paths")
    a.add_argument("root", nargs="?", default=".")
    o = p.parse_args(argv)
    if o.cmd == "search":
        if o.result.strip().lower() in ("none", "not found", "nothing", "no", "0") and not (o.control or "").strip():
            sys.exit('A "none" needs --control: a name you know is in this source and found the same way. '
                     'If the control fails too, log --result "not searchable".')
        add("searches", {"place": o.place, "record": o.record, "years": o.years, "read": o.read,
                         "for": o.target, "result": o.result, "control": o.control})
        print("logged")
    elif o.cmd == "read":
        if not o.text.strip(): sys.exit("Say what the page holds, even if it is nothing for us.")
        add("pages", {"register": o.register, "page": o.page, "text": o.text})
        print("logged")
    elif o.cmd == "dead-end":
        if not o.control.strip() or not o.summary.strip():
            sys.exit("A dead-end needs --control and --summary.")
        add("dead-ends", {"surname": o.surname, "candidate": o.candidate, "archive": o.archive,
                          "control": o.control, "summary": o.summary})
        print("logged")
    elif o.cmd == "tactic":
        if not o.topic.strip() or not o.tip.strip():
            sys.exit("Give both topic and tip.")
        add("tactics", {"topic": o.topic, "tip": o.tip})
        print("logged")
    elif o.cmd == "check":
        errs = check_dir(o.root)
        if errs:
            for e in errs: print(f"ERROR: {e}", file=sys.stderr)
            sys.exit(f"{len(errs)} issue(s) found.")
        print("ok")
    else:
        q = o.place.lower()
        hits = [r for r in rows("searches") if q in r["place"].lower() and (not o.year or covers(r["years"], o.year))]
        print(f"{len(hits)} searches")
        for r in hits:
            print(f'- {r["place"]}, {r["record"]} {r["years"]}, for {r["for"]}: {r["result"]} '
                  f'(read: {r["read"]}; control: {r["control"] or "none"}; {r["who"]}, {r["at"][:10]})')
        pages = [r for r in rows("pages") if q in (r["register"] + " " + r["text"]).lower()]
        print(f"{len(pages)} pages that mention it")
        for r in pages: print(f'- {r["register"]} p. {r["page"]}: {r["text"]} ({r["who"]})')
        deads = [r for r in rows("dead-ends") if q in json.dumps(r).lower()]
        if deads:
            print(f"{len(deads)} ruled-out candidates")
            for r in deads:
                print(f'- {r["surname"]} ({r["candidate"]}, {r["archive"]}): {r["summary"]} [control: {r["control"]}]')
        tips = [r for r in rows("tactics") if q in json.dumps(r).lower()]
        if tips:
            print(f"{len(tips)} archive tactics")
            for r in tips: print(f'- {r["topic"]}: {r["tip"]}')

if __name__ == "__main__": main()
