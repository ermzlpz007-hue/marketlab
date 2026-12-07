#!/usr/bin/env python3
"""Combine fetch_real.py's output folder into one file the website reads.

Usage: python3 tools/build_prices.py OUT_DIR data/prices.json
"""
import json
import os
import sys

src, dest = sys.argv[1], sys.argv[2]
docs = {}
real_dir = os.path.join(src, "real")
for name in sorted(os.listdir(real_dir)):
    if name.endswith(".json"):
        with open(os.path.join(real_dir, name)) as f:
            doc = json.load(f)
        docs[doc["id"]] = doc
with open(os.path.join(src, "realmeta", "latest.json")) as f:
    meta = json.load(f)
if len(docs) < 30:
    sys.exit(f"Only {len(docs)} symbols downloaded; keeping the old prices file.")
os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
with open(dest, "w") as f:
    json.dump({"meta": meta, "docs": docs}, f, separators=(",", ":"))
print(f"Wrote {len(docs)} symbols, market date {meta.get('marketDate')}, to {dest}")
