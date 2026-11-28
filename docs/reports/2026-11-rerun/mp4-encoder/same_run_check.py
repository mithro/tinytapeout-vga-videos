"""Compare the simulation's own numbers between a base revision and the working tree.

Run from the repository root:
  uv run --no-project docs/reports/2026-11-rerun/mp4-encoder/same_run_check.py [REPO_DIR] [BASE_REV]

For every data/results/*/*/result.json with videos, the keys status, frames, clocks_simulated and
ffmpeg_status of `timing` must be equal in the base and in the working tree. REPO_DIR defaults to
the repository holding this script; BASE_REV defaults to 148ccf5, the commit that produced the
2026-09-17 index (the same pin as ../index_diff.py). The output matches same_run_check.out when
the working tree holds the 2026-11-28 results: the main checkout before the Step 6 commit, any
checkout after it. Exit status 1 if any project differs.
"""
import json
import subprocess
import sys
from pathlib import Path

repo = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4]
base = sys.argv[2] if len(sys.argv) > 2 else "148ccf5"
KEYS = ("status", "frames", "clocks_simulated", "ffmpeg_status")

same = diff = skipped = 0
for path in sorted((repo / "data" / "results").glob("*/*/result.json")):
    new = json.loads(path.read_text())
    rel = path.relative_to(repo).as_posix()
    shown = subprocess.run(["git", "-C", str(repo), "show", f"{base}:{rel}"], capture_output=True, text=True)
    if shown.returncode or not new.get("videos"):
        skipped += 1
        continue
    old = json.loads(shown.stdout)
    a = {k: (old.get("timing") or {}).get(k) for k in KEYS}
    b = {k: (new.get("timing") or {}).get(k) for k in KEYS}
    if a == b and a["frames"] is not None:
        same += 1
    else:
        diff += 1
        print("DIFF", new["id"], a, b)
print(f"base {base}: same {same} diff {diff} skipped {skipped} (skipped: not in base or no videos)")
sys.exit(1 if diff else 0)
