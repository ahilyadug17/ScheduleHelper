#!/usr/bin/env python3
"""Inline courses.json into index.template.html to produce index.html.

Usage: python3 -I build_app.py TEMPLATE DATA OUT

The course data is embedded rather than fetched so the page works when opened
straight from disk (a file:// page can't fetch a sibling file in most browsers).
"""
import json, sys

tpl_path, data_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]

with open(data_path, "r", encoding="utf-8") as f:
    data = json.load(f)

# Keep it compact, and make sure nothing can close the <script> tag early.
blob = json.dumps(data, separators=(",", ":"))
blob = blob.replace("</", "<\\/")

with open(tpl_path, "r", encoding="utf-8") as f:
    tpl = f.read()

if "__ROSTER_DATA__" not in tpl:
    sys.exit("template has no __ROSTER_DATA__ placeholder")

html = tpl.replace("__ROSTER_DATA__", blob)

with open(out_path, "w", encoding="utf-8") as f:
    f.write(html)

print(f"wrote {out_path}  ({len(html)/1024:.0f} KB, {len(data['courses'])} courses, term {data['term']})")
