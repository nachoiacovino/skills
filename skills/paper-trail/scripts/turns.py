#!/usr/bin/env python3
"""One agent at a time per website, with a pause between visits. State goes to ./research-log/turns/. macOS and Linux."""
import argparse, fcntl, json, re, subprocess, sys, time
from contextlib import contextmanager
from pathlib import Path

DIR = Path("research-log/turns")

def path(site, ext): return DIR / (re.sub(r"[^a-z0-9.-]+", "_", site.lower()) + ext)
def load(site):
    f = path(site, ".json")
    return json.loads(f.read_text()) if f.exists() else {"last": 0, "until": 0, "refusals": 0, "why": "", "hard": False}
def save(site, s):
    t = path(site, ".tmp"); t.write_text(json.dumps(s)); t.replace(path(site, ".json"))

@contextmanager
def locked(site, kind, wait):
    DIR.mkdir(parents=True, exist_ok=True)
    with open(path(site, kind), "w") as f:
        end = time.time() + wait
        while True:
            try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); break
            except BlockingIOError:
                if time.time() >= end: sys.exit(f"{site} is busy. Work on something else and try later.")
                time.sleep(0.1)
        yield

def check(site):
    s = load(site)
    if s.get("hard"): sys.exit(f'{site} is human-only ({s["why"]}). Leave it to the person.')
    if s["refusals"] > 1: sys.exit(f'{site} refused twice ({s["why"]}). Leave it to the person.')
    if s["until"] > time.time(): sys.exit(f'{site} is closed until {time.strftime("%H:%M", time.localtime(s["until"]))} ({s["why"]}). Work on something else.')
    return s

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__); c = p.add_subparsers(dest="cmd", required=True)
    a = c.add_parser("run", help="wait for your turn, then run a command", epilog="Put the command after --"); a.add_argument("site")
    a.add_argument("--gap", type=float, default=5, help="seconds between visits"); a.add_argument("--wait", type=float, default=300, help="longest wait for a turn")
    a = c.add_parser("refused", help="the site said no: close it for everybody"); a.add_argument("site"); a.add_argument("--why", required=True)
    a.add_argument("--hard", action="store_true", help="lock until cleared with --force (e.g. human-only sites)")
    a = c.add_parser("clear", help="for the person, after looking at it"); a.add_argument("site"); a.add_argument("--force", action="store_true")
    a = c.add_parser("status"); a.add_argument("site")
    c.add_parser("list", help="show every site tracked here")
    argv = sys.argv[1:] if argv is None else list(argv)
    cut = argv.index("--") if "--" in argv else len(argv)  # everything after -- is the command
    o, cmd = p.parse_args(argv[:cut]), argv[cut + 1:]
    if o.cmd == "list":
        files = sorted(DIR.glob("*.json")) if DIR.exists() else []
        if not files: print("no sites logged yet"); return 0
        now = time.time()
        for f in files:
            s = json.loads(f.read_text())
            if s.get("hard"): st = f'human-only ({s.get("why", "")})'
            elif s.get("refusals", 0) > 1: st = f'locked ({s["refusals"]}x: {s.get("why", "")})'
            elif s.get("until", 0) > now: st = f'closed until {time.strftime("%H:%M", time.localtime(s["until"]))} ({s.get("why", "")})'
            else: st = "open"
            print(f"- {f.stem}: {st}")
        return 0
    if o.cmd == "run":
        if not cmd: sys.exit("Say what to run after --")
        with locked(o.site, ".turn", o.wait):  # held while the command runs
            time.sleep(max(0, min(o.gap, check(o.site)["last"] + o.gap - time.time())))
            check(o.site)
            try: return subprocess.run(cmd).returncode
            except OSError as e: sys.exit(f"Could not run it: {e}")
            finally:
                with locked(o.site, ".state", 10): save(o.site, {**load(o.site), "last": time.time()})
    if o.cmd == "status": check(o.site); print("open"); return 0
    with locked(o.site, ".state", 10):  # separate lock, so a refusal can be reported while a command runs
        s = load(o.site)
        if o.cmd == "clear":
            if s.get("hard") and not o.force: sys.exit(f'{o.site} is hard-locked ({s.get("why", "")}). Pass --force to clear it.')
            save(o.site, {**s, "until": 0, "refusals": 0, "why": "", "hard": False}); print("open again")
        else:
            hard = bool(o.hard or s.get("hard"))
            save(o.site, {**s, "until": time.time() + 1200, "refusals": s["refusals"] + 1, "why": o.why, "hard": hard})
            print("hard-locked until cleared with --force" if hard else ("closed for 20 minutes" if not s["refusals"] else "closed until the person clears it"))
    return 0

if __name__ == "__main__": sys.exit(main())
