"""Regenerate the `outside` table in docs/reports/2026-11-rerun.md.

Run: uv run --no-project docs/reports/2026-11-rerun/gen.py [outside.json]

The input defaults to outside.json next to this file (a list of records with
id, outside, suggested_offset, frame_clocks, mode_frame_clocks). The table
replaces the text between the two marker comments in the report.
"""
import json
import sys
from pathlib import Path

REPORT = Path(__file__).resolve().parent.parent / "2026-11-rerun.md"
DEFAULT_IN = Path(__file__).resolve().parent / "outside.json"
ARCHIVE = "https://data.wafer.space/big-storage/tinytapeout-vga-videos"
START = "<!-- outside-table:start -->"
END = "<!-- outside-table:end -->"


def table(records):
    lines = [
        "| id | outside | suggested offset dx | suggested offset dy | frame_clocks | mode_frame_clocks | offset 0 0 | clocks differ | first frames |",
        "| --- | ---: | ---: | ---: | ---: | ---: | :---: | :---: | --- |",
    ]
    for r in sorted(records, key=lambda r: r["id"]):
        dx, dy = r["suggested_offset"]
        rid = r["id"]
        lines.append(
            f"| [`{rid}`](../../data/results/{rid}/) | {r['outside']} | {dx} | {dy} "
            f"| {r['frame_clocks']} | {r['mode_frame_clocks']} "
            f"| {'x' if (dx, dy) == (0, 0) else ''} "
            f"| {'x' if r['frame_clocks'] != r['mode_frame_clocks'] else ''} "
            f"| [centre-v1]({ARCHIVE}/frames/{rid}/centre-v1/index.html) |"
        )
    return "\n".join(lines)


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_IN
    records = json.loads(src.read_text())
    assert all(r["outside"] > 0 for r in records)
    ids = [r["id"] for r in records]
    assert len(ids) == len(set(ids))
    print(
        "offset 0 0:", sum(tuple(r["suggested_offset"]) == (0, 0) for r in records),
        "clocks differ:", sum(r["frame_clocks"] != r["mode_frame_clocks"] for r in records),
    )
    text = REPORT.read_text()
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    REPORT.write_text(f"{head}{START}\n{table(records)}\n{END}{tail}")
    print(f"{len(records)} rows written to {REPORT}")


main()
