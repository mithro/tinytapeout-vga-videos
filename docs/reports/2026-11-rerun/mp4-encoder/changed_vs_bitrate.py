"""Per project: did the 60 s mp4 / webm sha change between d3b7d11 and now; versus the mp4's mean bitrate."""
import json
import subprocess
import sys
from pathlib import Path

R = Path(sys.argv[1])
rows = []
for rj in sorted(R.glob("data/results/*/*/result.json")):
    rel = rj.relative_to(R).as_posix()
    new = json.loads(rj.read_text())
    try:
        old = json.loads(subprocess.run(["git", "-C", str(R), "show", f"d3b7d11:{rel}"],
                                        capture_output=True, check=True, text=True).stdout)
    except subprocess.CalledProcessError:
        continue
    stem = f"{new['shuttle']}_{new['macro']}"
    ov, nv = old.get("videos") or {}, new.get("videos") or {}
    k = f"{stem}_60s.mp4"
    if k not in ov or k not in nv:
        continue
    mbps = ov[k]["bytes"] * 8 / 60 / 1e6
    rows.append((new["id"], mbps, ov[k]["sha256"] != nv[k]["sha256"],
                 ov[k]["bytes"], nv[k]["bytes"],
                 ov.get(f"{stem}_60s.webm", {}).get("bytes") == nv.get(f"{stem}_60s.webm", {}).get("bytes")))

changed = [r for r in rows if r[2]]
print(f"projects with a 60s mp4 in both: {len(rows)}; 60s mp4 sha changed: {len(changed)}")
print(f"60s webm byte size identical (old vs new): {sum(r[5] for r in rows)} of {len(rows)}")
for lo, hi in [(0, 2), (2, 5), (5, 8), (8, 10), (10, 11), (11, 11.5), (11.5, 12.5), (12.5, 99)]:
    b = [r for r in rows if lo <= r[1] < hi]
    print(f"old mean bitrate {lo:>5}-{hi:<5} Mb/s: {len(b):4d} projects, {sum(r[2] for r in b):4d} changed")
print("lowest-bitrate changed:", sorted(changed, key=lambda r: r[1])[:5])
print("highest-bitrate unchanged:", sorted([r for r in rows if not r[2]], key=lambda r: -r[1])[:5])
