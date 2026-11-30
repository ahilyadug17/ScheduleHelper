#!/usr/bin/env python3
"""Convert Cornell Class Roster API dumps into a compact courses.json for CourseCraft.

Usage: python3 -I build_courses.py OUT.json IN1.json IN2.json ...

A Cornell course is not one section. It is an enrollment group that requires one
section of each required component -- typically a lecture plus a discussion, and
sometimes a lab on top. Taking the course means attending all of them, so all of
them have to fit the schedule.

So this script does not emit sections. It emits OPTIONS: every combination of one
section per required component, within a single enrollment group, that doesn't
collide with itself. The scheduler then treats one option as the atomic unit --
pick it and you've committed to every meeting in it.

Undergraduate courses only. A required component whose sections have no published
meeting time (TBA, independent study) can't be scheduled, so it's recorded in
"partial" and the course is still offered with the components that do have times.
"""
import json, sys, re
from itertools import product

DAYCHARS = set("MTWRFSU")
MAX_OPTS = 60          # per course, to keep the solver's branching sane
SKIP_COMPONENTS = {"IND", "RSC"}


def to_min(t):
    """'09:05AM' -> minutes since midnight, or None."""
    if not t:
        return None
    m = re.match(r"^(\d{1,2}):(\d{2})\s*([AP])M$", t.strip(), re.I)
    if not m:
        return None
    h, mi, ap = int(m.group(1)), int(m.group(2)), m.group(3).upper()
    if h == 12:
        h = 0
    if ap == "P":
        h += 12
    return h * 60 + mi


def days_of(pattern):
    if not pattern:
        return []
    return [c for c in pattern.strip().upper() if c in DAYCHARS]


def clash(a, b):
    if not set(a["days"]) & set(b["days"]):
        return False
    return a["s"] < b["e"] and b["s"] < a["e"]


def distr_of(course):
    codes = []
    for a in course.get("crseAttrs") or []:
        if a.get("attrDescrShort") == "DistReq":
            v = a.get("crseAttrValue")
            if v and v not in codes:
                codes.append(v)
    return codes


def meetings_of(cs):
    """Timed meetings of one class section, as schedulable blocks."""
    blocks = []
    for mt in cs.get("meetings") or []:
        d, s, e = days_of(mt.get("pattern")), to_min(mt.get("timeStart")), to_min(mt.get("timeEnd"))
        if not d or s is None or e is None or e <= s:
            continue
        ins = mt.get("instructors") or []
        blocks.append({
            "comp": cs.get("ssrComponent") or "",
            "sec": cs.get("section") or "",
            "days": d, "s": s, "e": e,
            "instr": (ins[0].get("lastName") or "").strip() if ins else "",
            "status": cs.get("openStatus") or "",
        })
    return blocks


def options_of(course):
    """All self-consistent (one section per required component) combinations."""
    opts, partial = [], []
    seen = set()

    for grp in course.get("enrollGroups") or []:
        required = [c for c in (grp.get("componentsRequired") or []) if c not in SKIP_COMPONENTS]
        if not required:
            continue

        # bucket this group's sections by component, keeping only timed ones
        buckets = {c: [] for c in required}
        for cs in grp.get("classSections") or []:
            comp = cs.get("ssrComponent")
            if comp not in buckets:
                continue
            for blk in meetings_of(cs):
                buckets[comp].append(blk)

        usable = [c for c in required if buckets[c]]
        for c in required:
            if not buckets[c] and c not in partial:
                partial.append(c)
        if not usable:
            continue

        lo, hi = grp.get("unitsMinimum"), grp.get("unitsMaximum")
        credits = int(lo if lo is not None else 0) if lo == hi or hi is None else int(lo)

        for combo in product(*(buckets[c] for c in usable)):
            # a lecture and its own discussion must not overlap each other
            if any(clash(combo[i], combo[j])
                   for i in range(len(combo)) for j in range(i + 1, len(combo))):
                continue
            key = tuple(sorted((b["comp"], b["sec"], "".join(b["days"]), b["s"], b["e"])
                               for b in combo))
            if key in seen:
                continue
            seen.add(key)
            opts.append({"credits": credits, "parts": list(combo)})
            if len(opts) >= MAX_OPTS:
                return opts, partial, required[0] if required else ""

    primary = ""
    for grp in course.get("enrollGroups") or []:
        req = [c for c in (grp.get("componentsRequired") or []) if c not in SKIP_COMPONENTS]
        if req:
            primary = req[0]
            break
    return opts, partial, primary


def main():
    out_path, in_paths = sys.argv[1], sys.argv[2:]
    courses, skipped, multi, partials = [], 0, 0, 0

    for p in in_paths:
        with open(p, "r", encoding="utf-8") as f:
            blob = json.load(f)
        data = blob.get("data") or {}
        if "rosters" in data:
            continue
        for c in data.get("classes") or []:
            if c.get("acadCareer") != "UG":
                continue
            opts, partial, primary = options_of(c)
            if not opts:
                skipped += 1
                continue
            if any(len(o["parts"]) > 1 for o in opts):
                multi += 1
            if partial:
                partials += 1
            courses.append({
                "code": f"{c.get('subject')} {c.get('catalogNbr')}",
                "name": c.get("titleLong") or c.get("titleShort") or "",
                "credits": min(o["credits"] for o in opts),
                "distr": distr_of(c),
                "primary": primary,
                "partial": partial,
                "opts": opts,
            })

    # the same subject may be supplied twice (re-downloaded); keep the richer copy
    best = {}
    for c in courses:
        prev = best.get(c["code"])
        if prev is None or len(c["opts"]) > len(prev["opts"]):
            best[c["code"]] = c
    dupes = len(courses) - len(best)
    courses = list(best.values())
    courses.sort(key=lambda x: x["code"])
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"term": "SP27", "courses": courses}, f, separators=(",", ":"))

    subj = {}
    for c in courses:
        s = c["code"].split()[0]
        subj[s] = subj.get(s, 0) + 1
    tot_opts = sum(len(c["opts"]) for c in courses)
    print(f"wrote {len(courses)} courses -> {out_path}")
    print("by subject:", ", ".join(f"{k} {v}" for k, v in sorted(subj.items())))
    print(f"{multi} courses need more than one meeting per option (lecture + discussion/lab)")
    print(f"{partials} courses have a required component with no published time")
    print(f"dropped {skipped} with nothing schedulable, {dupes} duplicate listings merged")
    print(f"{tot_opts} options total, max {max(len(c['opts']) for c in courses)} for one course")


if __name__ == "__main__":
    main()
