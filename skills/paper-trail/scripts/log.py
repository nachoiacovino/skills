#!/usr/bin/env python3
"""Shared research log, so agents don't repeat searches. Files go to ./research-log/ in the current folder."""
import argparse, json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path

LOG = Path("research-log")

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
    a = s.add_parser("seen", help="what was already searched or read")
    a.add_argument("place"); a.add_argument("year", nargs="?", type=int)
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

if __name__ == "__main__": main()
