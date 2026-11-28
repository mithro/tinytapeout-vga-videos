# SPDX-License-Identifier: Apache-2.0
"""scripts/check_tbv1_against.py: the Task 23 Step 4 check of the re-run's tb-v1 files against a base commit."""

from __future__ import annotations

import importlib.util
import json
import subprocess

import pytest

from ttvga import ROOT, devtools
from ttvga.harness import vgacap_path

SCRIPT = ROOT / "scripts" / "check_tbv1_against.py"
NAME = "frame_hashes.fnv1a64-tb2026-rgb888.txt"
H = ["fed6fc9311f187de", "0123456789abcdef", "aaaaaaaaaaaaaaaa"]
GOOD = {"tb_v1_check": "match", "tb_v1": {"state": "current", "trace_sha": "x", "dropped": False}}


@pytest.fixture(scope="module")
def framesfile():
    dev = devtools.paths()
    if not (dev.vgacap_src / "python").is_dir():
        pytest.fail(f"no vgacap clone at {dev.vgacap_src}; run `uv run tt-vga dev-tools` first")
    vgacap_path.add_src(dev.vgacap_src)
    from vgacap import framesfile

    return framesfile


@pytest.fixture(scope="module")
def chk(framesfile):
    spec = importlib.util.spec_from_file_location("check_tbv1_against", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def put(repo, pid, hashes=H, result=None, **header):
    """Write a project's hash file and result.json into repo/data/results/<pid>/."""
    from vgacap.framesfile import HashFile, write_hash_file

    d = repo / "data" / "results" / pid
    (d / "frames" / "tb-v1").mkdir(parents=True, exist_ok=True)
    kw = dict(method="fnv1a64-tb2026-rgb888", id=pid, status="ok", sampler="tb-v1", sampler_status="ok",
              mode="640x480@60", width=640, height=480, clock_hz=25175000, clocks_per_pixel=1.0,
              capture_after_clock=1703936, hashes=list(hashes))
    kw.update(header)
    write_hash_file(d / "frames" / "tb-v1" / NAME, HashFile(**kw))
    (d / "result.json").write_text(json.dumps(GOOD if result is None else result))


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(framesfile, tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q")
    git(r, "config", "user.email", "t@example.com")
    git(r, "config", "user.name", "t")
    for pid in ("tt05/a", "tt05/b", "tt09/c"):
        put(r, pid)
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "base")
    return r


def run(chk, repo, capsys, *extra):
    base = git(repo, "rev-parse", "HEAD")
    rc = chk.main(["--base", base, "--repo", str(repo), *extra])
    return rc, capsys.readouterr().out


def test_all_identical(chk, repo, capsys):
    rc, out = run(chk, repo, capsys)
    assert rc == 0
    assert "base projects: 3" in out
    for pid in ("tt05/a", "tt05/b", "tt09/c"):
        assert pid in out
    assert "hash lines differ (0)" in out


def test_changed_hash_line(chk, repo, capsys):
    put(repo, "tt05/b", hashes=[H[0], "bbbbbbbbbbbbbbbb", H[2]])
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    assert "hash lines differ (1)" in out
    assert "tt05/b" in out and "first differing frame 1" in out
    assert H[1] in out and "bbbbbbbbbbbbbbbb" in out


def test_changed_length_reports_first_extra_frame(chk, repo, capsys):
    put(repo, "tt05/a", hashes=H[:2])
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    assert "first differing frame 2" in out and H[2] in out


def test_new_file_missing(chk, repo, capsys):
    (repo / "data/results/tt05/a/frames/tb-v1" / NAME).unlink()
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    assert "new file missing (1)" in out and "tt05/a" in out


def test_wrong_check(chk, repo, capsys):
    put(repo, "tt05/a", result={**GOOD, "tb_v1_check": "mismatch"})
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    assert "check or state wrong (1)" in out
    assert "tb_v1_check='mismatch'" in out and "tb_v1.state='current'" in out


def test_wrong_state(chk, repo, capsys):
    put(repo, "tt05/b", result={**GOOD, "tb_v1": {"state": "stale"}})
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    assert "tb_v1.state='stale'" in out


def test_missing_keys_and_result_json(chk, repo, capsys):
    put(repo, "tt05/a", result={})
    (repo / "data/results/tt05/b/result.json").unlink()
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    assert "check or state wrong (2)" in out
    assert "tb_v1_check='<absent>'" in out and "result.json missing" in out


def test_header_only_difference_fails_and_is_listed(chk, repo, capsys):
    put(repo, "tt05/a", clocks_per_pixel=2.0, status="timeout", sampler_status="no-sync")
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    status_sec, other_sec = out.split("header differences, status keys")[1].split("header differences, other keys")
    assert "  status (1)" in status_sec and "  sampler_status (1)" in status_sec
    assert "clocks_per_pixel" not in status_sec
    assert "  clocks_per_pixel (1)" in other_sec and "status" not in other_sec.split("RESULT")[0]
    assert "hash lines differ (0)" in out
    result = out.split("RESULT:")[1]
    assert "header differences: status 1, sampler_status 1, other 1" in result


def test_no_header_differences_result_line(chk, repo, capsys):
    rc, out = run(chk, repo, capsys)
    assert rc == 0
    assert "header differences:" not in out.split("RESULT:")[1]


def test_new_project_listed_exit_0(chk, repo, capsys):
    put(repo, "tt06/new")
    rc, out = run(chk, repo, capsys)
    assert rc == 0
    assert "new in the working tree (1)" in out and "tt06/new" in out


def test_unreadable_new_file_fails(chk, repo, capsys):
    (repo / "data/results/tt05/a/frames/tb-v1" / NAME).write_text("garbage\n")
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    assert "unreadable (1)" in out and "tt05/a" in out


def test_no_base_projects_fails(chk, tmp_path, capsys):
    r = tmp_path / "empty"
    r.mkdir()
    git(r, "init", "-q")
    git(r, "-c", "user.email=t@e", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "x")
    rc, out = run(chk, r, capsys)
    assert rc == 1 and "base projects: 0" in out


def test_json_output(chk, repo, capsys, tmp_path):
    put(repo, "tt05/b", hashes=[H[0], "bbbbbbbbbbbbbbbb", H[2]])
    put(repo, "tt06/new")
    out = tmp_path / "o.json"
    rc, _ = run(chk, repo, capsys, "--json", str(out))
    data = json.loads(out.read_text())
    assert rc == 1
    assert data["identical"] == ["tt05/a", "tt09/c"]
    assert data["hash_differs"][0]["id"] == "tt05/b"
    assert data["hash_differs"][0]["frame"] == 1
    assert data["new_projects"][0]["id"] == "tt06/new"


def test_wrong_check_still_lists_identical_hashes(chk, repo, capsys):
    put(repo, "tt05/a", result={**GOOD, "tb_v1_check": "mismatch"})
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    assert "hash lines identical (3)" in out


def test_new_project_with_wrong_check_fails(chk, repo, capsys):
    put(repo, "tt06/new", result={**GOOD, "tb_v1_check": "not-run"})
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    assert "tt06/new" in out and "not-run" in out
    assert "new projects with check or state wrong 1" in out.split("RESULT:")[1]


def test_new_project_with_wrong_state_fails(chk, repo, capsys):
    put(repo, "tt06/new", result={**GOOD, "tb_v1": {"state": "stale"}})
    rc, _ = run(chk, repo, capsys)
    assert rc == 1


def test_unreadable_names_the_new_side(chk, repo, capsys):
    (repo / "data/results/tt05/a/frames/tb-v1" / NAME).write_text("garbage\n")
    _, out = run(chk, repo, capsys)
    assert "tt05/a: new: FormatError" in out


def test_unreadable_names_the_base_side(chk, tmp_path, framesfile, capsys):
    r = tmp_path / "badbase"
    r.mkdir()
    git(r, "init", "-q")
    git(r, "config", "user.email", "t@example.com")
    git(r, "config", "user.name", "t")
    put(r, "tt05/a")
    (r / "data/results/tt05/a/frames/tb-v1" / NAME).write_text("garbage\n")
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "bad base")
    put(r, "tt05/a")
    rc, out = run(chk, r, capsys)
    assert rc == 1
    assert "tt05/a: base: FormatError" in out


def test_longer_new_file(chk, repo, capsys):
    put(repo, "tt05/a", hashes=H + ["cccccccccccccccc"])
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    assert "first differing frame 3" in out and "base <absent>" in out and "new cccccccccccccccc" in out


def test_gap_against_hash(chk, repo, capsys):
    put(repo, "tt05/a", hashes=[H[0], None, H[2]])
    rc, out = run(chk, repo, capsys)
    assert rc == 1
    assert "first differing frame 1" in out and f"base {H[1]} new -" in out


def test_base_read_from_git_not_working_tree(chk, repo, capsys):
    """Committing the changed file after the base leaves the base side as it was."""
    base = git(repo, "rev-parse", "HEAD")
    put(repo, "tt05/a", hashes=[H[0], "bbbbbbbbbbbbbbbb", H[2]])
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "rerun")
    rc = chk.main(["--base", base, "--repo", str(repo)])
    out = capsys.readouterr().out
    assert rc == 1 and "first differing frame 1" in out and f"base {H[1]} new bbbbbbbbbbbbbbbb" in out
