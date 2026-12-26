#!/usr/bin/env python3
"""One agent at a time per website, with a pause between visits. State goes to ./research-log/turns/. macOS and Linux."""
import argparse, fcntl, json, re, subprocess, sys, time
from contextlib import contextmanager
from pathlib import Path

DIR = Path("research-log/turns")

def path(site, ext): return DIR / (re.sub(r"[^a-z0-9.-]+", "_", site.lower()) + ext)
def load(site):
    f = path(site, ".json")
    return json.loads(f.read_text()) if f.exists() else {"last": 0, "until": 0, "refusals": 0, "why": ""}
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
    if s["refusals"] > 1: sys.exit(f'{site} refused twice ({s["why"]}). Leave it to the person.')
    if s["until"] > time.time(): sys.exit(f'{site} is closed until {time.strftime("%H:%M", time.localtime(s["until"]))} ({s["why"]}). Work on something else.')
    return s

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__); c = p.add_subparsers(dest="cmd", required=True)
    a = c.add_parser("run", help="wait for your turn, then run a command", epilog="Put the command after --"); a.add_argument("site")
    a.add_argument("--gap", type=float, default=5, help="seconds between visits"); a.add_argument("--wait", type=float, default=300, help="longest wait for a turn")
    a = c.add_parser("refused", help="the site said no: close it for everybody"); a.add_argument("site"); a.add_argument("--why", required=True)
    a = c.add_parser("clear", help="for the person, after looking at it"); a.add_argument("site")
    a = c.add_parser("status"); a.add_argument("site")
    argv = sys.argv[1:] if argv is None else list(argv)
    cut = argv.index("--") if "--" in argv else len(argv)  # everything after -- is the command
    o, cmd = p.parse_args(argv[:cut]), argv[cut + 1:]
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
        if o.cmd == "clear": save(o.site, {**s, "until": 0, "refusals": 0, "why": ""}); print("open again")
        else:
            save(o.site, {**s, "until": time.time() + 1200, "refusals": s["refusals"] + 1, "why": o.why})
            print("closed for 20 minutes" if not s["refusals"] else "closed until the person clears it")
    return 0

if __name__ == "__main__": sys.exit(main())
