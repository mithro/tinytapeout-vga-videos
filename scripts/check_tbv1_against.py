# SPDX-License-Identifier: Apache-2.0
"""Check the re-run's tb-v1 frame hashes against a base commit (plan Task 23 Step 4).

    uv run scripts/check_tbv1_against.py --base PRE [--results data/results] [--json out.json] >> tmp/t23-check.log 2>&1

The project set is every `data/results/<s>/<m>/` that has a tb-v1 frame-hash file
at `--base` (read with `git ls-tree`; the work tree is not touched). For each,
the hash lines of `git show BASE:<file>` are compared with the work tree's file,
and the work tree's `result.json` must say `tb_v1_check == "match"` and
`tb_v1.state == "current"`. Both files are read with vgacap's `read_hash_file`.

The report lists, in full and by id: identical; hash lines differ (first differing
frame, both hashes); new file missing; unreadable; check or state wrong (the actual
values); projects new in the work tree. Header differences are listed apart, by key,
with `status` and `sampler_status` shown first and apart from the others. Nothing is
filtered out of the report.

Exit 0 only if every base project has identical hash lines and a correct check and state; else 1.
"Identical" is about the hash lines alone; a wrong check or state is listed apart and still fails.
A header difference also makes the exit code 1: none is expected after Task 17. A new project is listed
and fails the run only if its check or state is wrong.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ttvga import devtools  # noqa: E402
from ttvga.harness import vgacap_path  # noqa: E402

vgacap_path.add_src(devtools.paths().vgacap_src)
from vgacap.framesfile import FormatError, read_hash_file  # noqa: E402

NAME = "frame_hashes.fnv1a64-tb2026-rgb888.txt"
REL = Path("frames") / "tb-v1" / NAME
STATUS_KEYS = ("status", "sampler_status")
ABSENT = "<absent>"


def git_bytes(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def project_ids(listing: list[str], prefix: str) -> list[str]:
    """`<s>/<m>` of every tb-v1 file in a list of repo-relative paths under prefix."""
    ids = []
    for path in listing:
        parts = Path(path).relative_to(prefix).parts
        if len(parts) == 5 and Path(*parts[2:]) == REL:
            ids.append(f"{parts[0]}/{parts[1]}")
    return sorted(ids)


def base_projects(repo: Path, base: str, prefix: str) -> list[str]:
    out = git_bytes(repo, "ls-tree", "-r", "--name-only", "-z", base, "--", prefix + "/")
    return project_ids([p.decode() for p in out.split(b"\0") if p], prefix)


def work_projects(results: Path) -> list[str]:
    return sorted(f"{p.parts[-5]}/{p.parts[-4]}" for p in results.glob("*/*/" + REL.as_posix()))


def read_base(repo: Path, base: str, prefix: str, pid: str, scratch: Path):
    """The base commit's HashFile for pid (via a scratch file: the parser reads paths)."""
    data = git_bytes(repo, "show", f"{base}:{prefix}/{pid}/{REL.as_posix()}")
    tmp = scratch / "base.txt"
    tmp.write_bytes(data)
    return read_hash_file(tmp)


def first_difference(a: list, b: list) -> tuple[int, str, str]:
    """(frame index, base hash, new hash) of the first difference; ABSENT past a file's end."""
    for k in range(max(len(a), len(b))):
        x = a[k] if k < len(a) else ABSENT
        y = b[k] if k < len(b) else ABSENT
        if x != y:
            return k, "-" if x is None else x, "-" if y is None else y
    raise ValueError("no difference")


def header_diffs(a, b) -> dict[str, tuple]:
    """key -> (base value, new value) for every header field that differs (the hashes excluded)."""
    out = {}
    for f in dataclasses.fields(a):
        if f.name == "hashes":
            continue
        x, y = getattr(a, f.name), getattr(b, f.name)
        if x != y:
            out[f.name] = (x, y)
    return out


def check_result(path: Path) -> dict | None:
    """None if result.json says match/current, else the actual values."""
    try:
        res = json.loads(path.read_text())
    except OSError:
        return {"problem": "result.json missing"}
    except ValueError as e:
        return {"problem": f"result.json unreadable: {e}"}
    check = res.get("tb_v1_check", ABSENT)
    tb = res.get("tb_v1")
    state = tb.get("state", ABSENT) if isinstance(tb, dict) else ABSENT
    if check == "match" and state == "current":
        return None
    return {"tb_v1_check": check, "tb_v1.state": state}


def compare(repo: Path, base: str, results: Path) -> dict:
    prefix = results.relative_to(repo).as_posix()
    base_ids = base_projects(repo, base, prefix)
    work_ids = work_projects(results)
    rep = {"base": base, "base_projects": len(base_ids), "identical": [], "hash_differs": [], "missing": [],
           "unreadable": [], "check_wrong": [], "new_projects": [], "header_diffs": {}}
    with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as scratch:
        for pid in base_ids:
            wdir = results / pid
            new = wdir / REL
            wrong = check_result(wdir / "result.json")
            if wrong:
                rep["check_wrong"].append({"id": pid, **wrong})
            if not new.is_file():
                rep["missing"].append(pid)
                continue
            errors, old_hf, new_hf = [], None, None
            try:
                old_hf = read_base(repo, base, prefix, pid, Path(scratch))
            except (FormatError, OSError, ValueError, subprocess.CalledProcessError) as e:
                errors.append(f"base: {type(e).__name__}: {e}")
            try:
                new_hf = read_hash_file(new)
            except (FormatError, OSError, ValueError) as e:
                errors.append(f"new: {type(e).__name__}: {e}")
            if errors:
                rep["unreadable"].append({"id": pid, "error": "; ".join(errors)})
                continue
            for key, (x, y) in header_diffs(old_hf, new_hf).items():
                rep["header_diffs"].setdefault(key, []).append({"id": pid, "base": x, "new": y})
            if old_hf.hashes != new_hf.hashes:
                k, x, y = first_difference(old_hf.hashes, new_hf.hashes)
                rep["hash_differs"].append({"id": pid, "frame": k, "base": x, "new": y,
                                            "base_frames": len(old_hf.hashes), "new_frames": len(new_hf.hashes)})
            else:
                rep["identical"].append(pid)
        for pid in sorted(set(work_ids) - set(base_ids)):
            rep["new_projects"].append({"id": pid, "check": check_result(results / pid / "result.json") or "ok"})
    bad = rep["hash_differs"] or rep["missing"] or rep["unreadable"] or rep["check_wrong"] or rep["header_diffs"] \
        or any(d["check"] != "ok" for d in rep["new_projects"])
    rep["ok"] = not bad and len(rep["identical"]) == len(base_ids) and len(base_ids) > 0  
    return rep


def render(rep: dict) -> str:
    L = [f"base {rep['base']}", f"base projects: {rep['base_projects']}"]
    shuttles: dict[str, int] = {}
    for pid in rep["identical"] + [d["id"] for d in rep["hash_differs"]] + rep["missing"] \
            + [d["id"] for d in rep["unreadable"]]:
        shuttles[pid.split("/")[0]] = shuttles.get(pid.split("/")[0], 0) + 1
    L.append("shuttles seen (identical, differing, missing, unreadable): "
             + ", ".join(f"{s} {n}" for s, n in sorted(shuttles.items())))

    def section(title, items, fmt):
        L.append("")
        L.append(f"{title} ({len(items)})")
        L.extend("  " + fmt(i) for i in items)

    section("hash lines identical", rep["identical"], str)
    section("hash lines differ", rep["hash_differs"],
            lambda d: f"{d['id']}: first differing frame {d['frame']}: base {d['base']} new {d['new']}"
                      f" (frames: base {d['base_frames']} new {d['new_frames']})")
    section("new file missing", rep["missing"], str)
    section("unreadable", rep["unreadable"], lambda d: f"{d['id']}: {d['error']}")

    def wrong(d):
        if "problem" in d:
            return f"{d['id']}: {d['problem']}"
        return f"{d['id']}: tb_v1_check={d['tb_v1_check']!r} tb_v1.state={d['tb_v1.state']!r}"

    section("check or state wrong", rep["check_wrong"], wrong)
    section("new in the working tree", rep["new_projects"],
            lambda d: f"{d['id']}: " + ("check and state ok" if d["check"] == "ok" else f"check/state {d['check']}"))
    hd = rep["header_diffs"]
    keys = [k for k in STATUS_KEYS if k in hd]
    L += ["", f"header differences, status keys ({sum(len(hd[k]) for k in keys)})"]
    for k in keys:
        L.append(f"  {k} ({len(hd[k])})")
        L.extend(f"    {d['id']}: base {d['base']!r} new {d['new']!r}" for d in hd[k])
    others = sorted(k for k in hd if k not in STATUS_KEYS)
    L += ["", f"header differences, other keys ({sum(len(hd[k]) for k in others)})"]
    for k in others:
        L.append(f"  {k} ({len(hd[k])})")
        L.extend(f"    {d['id']}: base {d['base']!r} new {d['new']!r}" for d in hd[k])
    reasons = [f"{label} {len(rep[key])}" for key, label in (
        ("hash_differs", "hash lines differ"), ("missing", "new file missing"), ("unreadable", "unreadable"),
        ("check_wrong", "check or state wrong")) if rep[key]]
    new_bad = [d for d in rep["new_projects"] if d["check"] != "ok"]
    if new_bad:
        reasons.append(f"new projects with check or state wrong {len(new_bad)}")
    if hd:
        nother = sum(len(hd[k]) for k in others)
        reasons.append(f"header differences: status {len(hd.get('status', []))}, "
                       f"sampler_status {len(hd.get('sampler_status', []))}, other {nother}")
    if rep["base_projects"] == 0:
        reasons.append("no base projects")
    L += ["", "RESULT: " + ("all base projects identical, check and state correct, no header differences"
                            if rep["ok"] else "FAIL: " + "; ".join(reasons))]
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", required=True, help="the commit before the re-run")
    ap.add_argument("--repo", type=Path, default=ROOT, help="the git repository (default: this one)")
    ap.add_argument("--results", type=Path, default=Path("data/results"),
                    help="results directory, relative to --repo (default data/results)")
    ap.add_argument("--json", type=Path, help="also write the report as JSON here")
    args = ap.parse_args(argv)
    repo = args.repo.resolve()
    results = args.results if args.results.is_absolute() else repo / args.results
    (ROOT / "tmp").mkdir(exist_ok=True)
    rep = compare(repo, args.base, results.resolve())
    sys.stdout.write(render(rep))
    if args.json:
        args.json.write_text(json.dumps(rep, indent=2, default=str) + "\n")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
