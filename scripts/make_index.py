#!/usr/bin/env python3
"""Writes index.json, the list of all public maps, from maps/*/map.json. Run only on maps that were already checked and merged.

  make_index.py [FOLDER] [COMMIT]     COMMIT is where the files of this list can be downloaded, so a list and its files always match
"""
import hashlib, json, sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
maps = []
for f in sorted(root.glob("maps/*/map.json")):
    data = f.read_bytes()
    m = json.loads(data.decode("utf-8"))
    grid, places = (json.loads((f.parent / n).read_text("utf-8")) for n in ("grid.json", "places.json"))
    entry = {k: m[k] for k in ("id", "name", "revision", "date", "license", "contentsLicense", "credit")}
    entry |= {"folder": f"maps/{m['id']}", "bytes": sum(x["bytes"] for x in m["files"].values()), "mapBytes": len(data), "mapSha256": hashlib.sha256(data).hexdigest()}
    entry |= {"widthMetres": round(grid["width"] * grid["cellSize"], 1), "depthMetres": round(grid["height"] * grid["cellSize"], 1), "places": [p["name"] for p in places]}
    if "location" in m:
        entry["location"] = m["location"]
    maps.append(entry)
top = {"format": "kannu-map-index", "version": 1, "license": "ODbL-1.0", "contentsLicense": "DbCL-1.0"}
if len(sys.argv) > 2:
    top["commit"] = sys.argv[2]
text = json.dumps({**top, "maps": maps}, ensure_ascii=False, indent=1) + "\n"
(root / "index.json").write_text(text, "utf-8", newline="\n")
print(len(maps), "maps listed")
