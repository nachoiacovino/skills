#!/usr/bin/env python3
"""Audit the ancestors of one person in a GEDCOM file: impossible dates, and parent links with no shared citation."""
import argparse, re, sys
from pathlib import Path

LINE = re.compile(r"^\s*(\d+)\s+(?:(@[^@]+@)\s+)?(\w+)(?: (.*))?$")

def load(path):
    people, fams, cur, event, cite = {}, {}, None, None, None
    raw = Path(path).read_bytes()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig", "replace")
    for line in text.splitlines():
        m = LINE.match(line)
        if not m: continue
        lv, ref, tag, val = int(m[1]), m[2], m[3], (m[4] or "").strip()
        if lv == 0:
            cur = event = cite = None
            if tag == "INDI": cur = people[ref] = {"name": ref, "sex": "", "famc": [], "src": []}
            elif tag == "FAM": cur = fams[ref] = {"par": [], "sex": {}, "src": []}
            continue
        if cur is None: continue
        if lv == 1: event = tag
        if cite and lv <= cite[0]: cite = None
        if tag == "SOUR": cite = (lv, [val, ""]); cur["src"].append(cite[1])
        elif cite and tag == "PAGE": cite[1][1] = val
        elif cite: pass
        elif lv == 1 and tag == "NAME" and cur.get("name", "").startswith("@"): cur["name"] = val.replace("/", "").strip() or cur["name"]
        elif lv == 1 and tag == "SEX": cur["sex"] = val
        elif lv == 1 and tag == "FAMC": cur["famc"].append(val)
        elif lv == 1 and tag in ("HUSB", "WIFE"): cur["par"].append(val); cur["sex"][val] = "F" if tag == "WIFE" else "M"
        elif lv == 2 and tag == "DATE" and event in ("BIRT", "DEAT"):
            y = re.findall(r"\b(\d{4})\b", val)
            if y: cur.setdefault(event, (int(y[0]), bool(re.search(r"ABT|BEF|AFT|EST|CAL|BET|FROM|TO", val.upper()))))
    return people, fams

def audit(people, fams, root):
    links, gen, todo = [], {root: 0}, [root]
    while todo:
        c = todo.pop(0)
        for f in people[c]["famc"]:
            for q in fams.get(f, {}).get("par", []):
                if q not in people or any(l[1:3] == (c, q) for l in links): continue
                links.append((gen[c], c, q, f))
                if q not in gen: gen[q] = gen[c] + 1; todo.append(q)
    up = {}
    for _, c, q, _ in links: up.setdefault(c, set()).add(q)
    def behind(p):
        seen, st = set(), [p]
        while st:
            x = st.pop()
            if x not in seen: seen.add(x); st += up.get(x, ())
        return seen
    bad = [f"{people[p]['name']} is their own ancestor" for p in gen if any(p in behind(q) for q in up.get(p, ()))]
    for p in gen:
        b, d = people[p].get("BIRT"), people[p].get("DEAT")
        if b and d:
            if d[0] < b[0] - (3 if b[1] or d[1] else 0): bad.append(f"{people[p]['name']} died {d[0]}, born {b[0]}")
            elif d[0] - b[0] > 110: bad.append(f"{people[p]['name']} lived {d[0] - b[0]} years")
    cites = lambda src: {(s, pg) for s, pg in src if s}
    weak = []
    for g, c, q, f in links:
        b, qb, qd = people[c].get("BIRT"), people[q].get("BIRT"), people[q].get("DEAT")
        mother = (people[q]["sex"] or fams[f]["sex"].get(q)) == "F"
        if b and qb:
            age, slack = b[0] - qb[0], 5 if b[1] or qb[1] else 0
            if age < 12 - slack or age > (55 if mother else 90) + slack: bad.append(f"{people[q]['name']} was {age} when {people[c]['name']} was born")
        if b and qd and b[0] > qd[0] + (0 if mother else 1) + (3 if b[1] or qd[1] else 0):
            bad.append(f"{people[c]['name']} born {b[0]}, after {people[q]['name']} died {qd[0]}")
        if not (cites(people[c]["src"]) & cites(people[q]["src"]) or cites(fams[f]["src"])): weak.append((g, c, q, len(behind(q))))
    return gen, links, sorted(weak, key=lambda w: (w[0], -w[3])), bad

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("gedcom"); p.add_argument("--root", required=True, help='person id, such as "@I1@"')
    p.add_argument("--limit", type=int, default=30)
    o = p.parse_args(argv); people, fams = load(o.gedcom)
    if o.root not in people: sys.exit(f"{o.root} is not in this file ({len(people)} people).")
    gen, links, weak, bad = audit(people, fams, o.root); n = lambda x: people[x]["name"]
    print(f"{len(gen) - 1} ancestors, {len(links)} parent links, {len(weak)} without a shared citation, {len(bad)} impossible or very unlikely dates")
    for b in bad: print("  check:", b)
    for g, c, q, k in weak[:o.limit]: print(f"  generation {g} to {g + 1}: {n(c)} <- {n(q)}. {k} {'person' if k == 1 else 'people'} on that side")
    if len(weak) > o.limit: print(f"  and {len(weak) - o.limit} more, see --limit")
    return 1 if bad else 0

if __name__ == "__main__": sys.exit(main())
