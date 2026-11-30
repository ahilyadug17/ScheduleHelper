#!/usr/bin/env python3
"""Convert Cornell Class Roster API dumps into a compact courses.json for CourseCraft.

Usage: python3 -I build_courses.py OUT.json IN1.json IN2.json ...
Reads only the fields the scheduler needs. Undergrad courses with real meeting
times only; independent study and anything without a day/time pattern is dropped.
"""
import json, sys, re

DAYCHARS = set("MTWRFSU")


def to_min(t):
    """'09:05AM' -> minutes since midnight. Returns None if unparseable."""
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
    """'MWF' -> ['M','W','F'];  returns [] for TBA/blank."""
    if not pattern:
        return []
    out = [c for c in pattern.strip().upper() if c in DAYCHARS]
    return out


def distr_of(course):
    """Flatten distribution-requirement codes, e.g. ['SBA-AG','SSC-AS']."""
    codes = []
    for a in course.get("crseAttrs") or []:
        if a.get("attrDescrShort") == "DistReq":
            v = a.get("crseAttrValue")
            if v and v not in codes:
                codes.append(v)
    return codes


def sections_of(course):
    """One entry per schedulable primary section (lecture/seminar) across enroll groups."""
    secs = []
    seen = set()
    for grp in course.get("enrollGroups") or []:
        required = grp.get("componentsRequired") or []
        primary = required[0] if required else None
        for cs in grp.get("classSections") or []:
            comp = cs.get("ssrComponent")
            # keep only the primary component; discussions/labs are a later feature
            if primary and comp != primary:
                continue
            if comp in ("IND", "RSC"):          # independent study: no meeting time
                continue
            for mt in cs.get("meetings") or []:
                d = days_of(mt.get("pattern"))
                s = to_min(mt.get("timeStart"))
                e = to_min(mt.get("timeEnd"))
                if not d or s is None or e is None or e <= s:
                    continue
                instr = ""
                ins = mt.get("instructors") or []
                if ins:
                    first = ins[0]
                    instr = (first.get("lastName") or "").strip()
                key = ("".join(d), s, e)
                if key in seen:
                    continue
                seen.add(key)
                secs.append({
                    "days": d, "s": s, "e": e,
                    "sec": cs.get("section") or "",
                    "comp": comp or "",
                    "instr": instr,
                    "status": cs.get("openStatus") or "",
                })
    return secs


def credits_of(course):
    for grp in course.get("enrollGroups") or []:
        lo, hi = grp.get("unitsMinimum"), grp.get("unitsMaximum")
        if lo is not None:
            return int(hi if hi == lo else lo)
    return 0


def main():
    out_path, in_paths = sys.argv[1], sys.argv[2:]
    courses, skipped, rosters = [], 0, set()

    for p in in_paths:
        with open(p, "r", encoding="utf-8") as f:
            blob = json.load(f)
        data = blob.get("data") or {}
        if "rosters" in data:                       # the rosters config file
            continue
        for c in data.get("classes") or []:
            if c.get("acadCareer") != "UG":         # undergrad only
                continue
            secs = sections_of(c)
            if not secs:
                skipped += 1
                continue
            rosters.add(c.get("strm"))
            courses.append({
                "code": f"{c.get('subject')} {c.get('catalogNbr')}",
                "name": c.get("titleLong") or c.get("titleShort") or "",
                "credits": credits_of(c),
                "distr": distr_of(c),
                "secs": secs,
            })

    courses.sort(key=lambda x: x["code"])
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"term": "SP27", "courses": courses}, f, separators=(",", ":"))

    subj = {}
    for c in courses:
        subj[c["code"].split()[0]] = subj.get(c["code"].split()[0], 0) + 1
    print(f"wrote {len(courses)} courses -> {out_path}")
    print("by subject:", ", ".join(f"{k} {v}" for k, v in sorted(subj.items())))
    print(f"dropped {skipped} (no schedulable meeting time)")
    print("sections total:", sum(len(c['secs']) for c in courses))


if __name__ == "__main__":
    main()
