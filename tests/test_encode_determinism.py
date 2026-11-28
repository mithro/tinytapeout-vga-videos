# SPDX-License-Identifier: Apache-2.0
"""Encoding the same capture twice must give the same bytes, for every published kind.

The published files are compared by sha256 (a re-run's result against the last one's), so an
encode that differs from run to run reports changes that are not there. Task 23 found 74 of 408
60 s mp4s changed by a re-run that had changed nothing (libx264 with VBV on several threads),
and every webm differing in its random Matroska TrackUID.

This runs the real ffmpeg, so it is marked `slow` and left out of the default run:
`uv run pytest -m slow tests/test_encode_determinism.py`. There is no CI, and a machine without
an ffmpeg that has libx264, libvpx-vp9, aac and libopus skips it cleanly.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ttvga import HARNESS_DIR

sys.path.insert(0, str(HARNESS_DIR))

import encode  # noqa: E402

pytestmark = pytest.mark.slow

FFMPEG = shutil.which("ffmpeg")
ENCODERS = ("libx264", "libvpx-vp9", "aac", "libopus")
FRAMES, FPS = 120, 60.0


def _skip_unless_ffmpeg_can_encode():
    if not FFMPEG:
        pytest.skip("no ffmpeg on PATH")
    out = subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True,
                         check=True).stdout
    missing = [e for e in ENCODERS if f" {e} " not in out]
    if missing:
        pytest.skip(f"this ffmpeg lacks {', '.join(missing)}")


@pytest.fixture(scope="module")
def capture(tmp_path_factory):
    """A small capture that is hard to encode: per-pixel noise makes the 12 Mbit/s ceiling bind,
    which is the case where libx264 varies with its thread timing. Two seconds of 320x240 differed
    on every one of six unfixed runs. With audio, so the aac and opus encoders are covered too."""
    _skip_unless_ffmpeg_can_encode()
    work = tmp_path_factory.mktemp("capture")
    subprocess.run([FFMPEG, *encode.QUIET, "-f", "lavfi", "-i",
                    f"color=c=black:s=320x240:r={int(FPS)}:d={FRAMES / FPS},noise=alls=100:allf=t+u",
                    "-c:v", "mjpeg", "-q:v", "2", str(work / "capture.avi")], check=True)
    subprocess.run([FFMPEG, *encode.QUIET, "-f", "lavfi", "-i", "sine=f=440:r=192000:d=2",
                    "-f", "f32le", "-ac", "1", str(work / encode.AUDIO_RAW)], check=True)
    return work


def _publish(capture: Path, out: Path) -> dict[str, str]:
    """Run the harness's own transcode and preview steps; return sha256 by published name."""
    videos = out / "videos"
    videos.mkdir(parents=True)
    log = out / "ffmpeg.log"
    assert encode.transcode(capture / "capture.avi", videos, "s", log, FFMPEG) is None, log.read_text()
    assert encode.render_previews(videos, "s", log, FFMPEG, FRAMES, FPS) is None, log.read_text()
    return {p.name: encode.sha256(p) for p in sorted(videos.iterdir())}


def test_encoding_the_same_capture_twice_gives_the_same_bytes(capture, tmp_path):
    first = _publish(capture, tmp_path / "one")
    second = _publish(capture, tmp_path / "two")
    # Every kind is there to be compared: mp4, webm, png poster and contact sheet, gif.
    kinds = {name.rsplit(".", 1)[1] for name in first}
    assert kinds == {"mp4", "webm", "png", "gif"}
    assert first.keys() == second.keys() == set(encode.clip_names("s") + encode.preview_names("s"))
    differing = sorted(n for n in first if first[n] != second[n])
    assert not differing, f"not reproducible: {', '.join(differing)}"


def test_rewriting_the_webm_from_the_mp4_is_reproducible(capture, tmp_path):
    """rewrite_webm is the other way a webm is written, from a published mp4."""
    videos = tmp_path / "videos"
    videos.mkdir()
    log = tmp_path / "ffmpeg.log"
    assert encode.transcode(capture / "capture.avi", videos, "s", log, FFMPEG) is None, log.read_text()
    shas = []
    for _ in range(2):
        assert encode.rewrite_webm(videos, "s", log, FFMPEG) is None, log.read_text()
        shas.append({n: encode.sha256(videos / n) for n in encode.clip_names("s") if n.endswith(".webm")})
    assert shas[0] == shas[1]
