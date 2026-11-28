"""Count the files in data/index.json whose sha256 changed since a base revision.

Run from the repository root:
  uv run --no-project docs/reports/2026-11-rerun/index_diff.py [REPO_DIR] [BASE_REV]

REPO_DIR (default: the repository holding this script) supplies the working-tree
data/index.json; BASE_REV (default: 148ccf5, the commit that produced the 2026-09-17 index) supplies the
old one via git show. The output matches index_diff.out when the working tree holds the
2026-11-28 index: the main checkout before the Step 6 commit, any checkout after it.
For each file kind (suffix) it prints the changed, unchanged, added and removed
file counts and the number of projects with a changed file of that kind.
"""
import collections
import json
import subprocess
import sys
from pathlib import Path

repo = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[3]
base = sys.argv[2] if len(sys.argv) > 2 else "148ccf5"


def shas(doc):
    out = {}
    for pr in doc["projects"]:
        for name, v in ((pr.get("video") or {}).get("files") or {}).items():
            out[(pr["id"], name)] = v.get("sha256")
    return out


old_text = subprocess.run(["git", "-C", str(repo), "show", f"{base}:data/index.json"],
                          capture_output=True, text=True, check=True).stdout
old_doc = json.loads(old_text)
new_doc = json.loads((repo / "data" / "index.json").read_text())
old, new = shas(old_doc), shas(new_doc)
print(f"base {base} generated {old_doc.get('generated')}; working tree generated {new_doc.get('generated')}")
kinds = collections.defaultdict(lambda: collections.Counter())
projects = collections.defaultdict(set)
for key in old.keys() | new.keys():
    kind = key[1].rsplit(".", 1)[-1]
    if key not in new:
        kinds[kind]["removed"] += 1
    elif key not in old:
        kinds[kind]["added"] += 1
    elif old[key] != new[key]:
        kinds[kind]["changed"] += 1
        projects[kind].add(key[0])
    else:
        kinds[kind]["unchanged"] += 1
print("kind\tchanged\tunchanged\tadded\tremoved\tprojects_with_change")
for kind in sorted(kinds):
    c = kinds[kind]
    print(f"{kind}\t{c['changed']}\t{c['unchanged']}\t{c['added']}\t{c['removed']}\t{len(projects[kind])}")
