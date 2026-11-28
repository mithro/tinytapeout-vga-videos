# Tiny Tapeout VGA videos

Simulate every Tiny Tapeout project that matches the Tiny VGA Pmod pinout,
decode the VGA output, and produce 10, 30 and 60 second videos of what the
design shows. Videos that come out wrong are examined by an AI agent to work
out whether the project, the stimulus or the harness is at fault.

Project list and metadata come from
[tinytapeout-project-search](https://github.com/mithro/tinytapeout-project-search);
the simulator conventions come from the
[Tiny Tapeout VGA Playground](https://github.com/TinyTapeout/vga-playground).

Status: every project whose pinout matches the Tiny VGA Pmod (440) has been run, and 408 have clips ([docs/status.md](docs/status.md)). The clips, the frames and the traces are published at
<https://data.wafer.space/big-storage/tinytapeout-vga-videos/> ([docs/publishing.md](docs/publishing.md)). The latest
full re-run is [docs/reports/2026-11-rerun.md](docs/reports/2026-11-rerun.md). See [PROGRESS.md](PROGRESS.md) for the work log
and [the design](docs/superpowers/specs/2026-09-15-vga-videos-design.md) for the design.

Simulations run on a remote host under a dedicated unprivileged user; see
[docs/host-setup.md](docs/host-setup.md). The repository never names the host.

## What comes out

Per project, every file named `<shuttle>_<macro>_...` so a downloaded
clip still says where it came from: `_60s`, `_30s` and `_10s` as both
`.webm` (VP9) and `.mp4` (H.264), at twice the design's own resolution
and its measured frame rate; `_poster.png` (a frame from 5 s in),
`_contact.png` (16 frames across the clip) and `_preview.gif`.

The clips are published at twice the design's own resolution because the
`yuv420p` that browsers require keeps one colour sample per 2x2 pixels;
doubling first puts that grid back on the design's own pixels so each
keeps its colour. That and the rest of the encoding decisions, with the
measurements behind them, are in [docs/video-format.md](docs/video-format.md).

| Maze (ttsky26a), contact sheet | Achtung (ttsky26c), contact sheet |
| --- | --- |
| ![](docs/examples/ttsky26a_tt_um_maze_contact.png) | ![](docs/examples/ttsky26c_tt_um_ja_achtung_1x1_contact.png) |

| Metaballs (tt08) | Donut (tt08) | Not a dinosaur (ttihp26a) |
| --- | --- | --- |
| ![](docs/examples/tt08_tt_um_johshoff_metaballs_poster.png) | ![](docs/examples/tt08_tt_um_dendraws_donut_poster.png) | ![](docs/examples/ttihp26a_tt_um_not_a_dinosaur_poster.png) |

Achtung keeps its playfield in the QSPI Pmod's PSRAM, so it draws nothing
until the memory answers; the donut is a still image by design. Telling
those two cases apart is what the verdicts below are for.

The current counts per verdict and shuttle are in [docs/status.md](docs/status.md).

| Verdict | Meaning |
| --- | --- |
| ok | a stable raster with changing content |
| static | a picture that never changes: by design, or waiting for input |
| barely-moving | a picture that changes too little to be worth watching |
| partial | the wall-clock limit cut the clip short |
| blank | nearly every frame is one flat colour |
| no-sync, bad-timing, unstable-sync | no usable raster came out of the pins |
| build-failed, fetch-failed, sim-timeout | the project never got as far as a picture |
| skipped | analog or Wokwi projects, which this pipeline cannot simulate |

## Usage

```
uv run tt-vga targets                   # data/targets.json from the project-search data
uv run tt-vga host-check --host NAME    # NAME from ~/.config/tinytapeout-vga-videos/config.toml, or user@host
uv run tt-vga bootstrap  --host NAME    # install the pinned toolchain into the host user's home
uv run tt-vga sync       --host NAME    # copy harness, targets and overrides
uv run tt-vga queue start --host NAME --jobs 40 [--only tt08,ttsky26a/tt_um_x] [--redo | --redo-unless-harness KEY] [--tb-v1]
uv run tt-vga queue status|stop|kill --host NAME
uv run tt-vga collect    --host NAME    # pull new result.json and frames/ files into data/results/
uv run tt-vga analyze                   # verdict per project
uv run tt-vga report                    # docs/status.md and data/status.json
```

The queue runs in a `tmux` session on the host and can be stopped and
restarted at any time; finished projects are skipped unless `--redo` is
given. `--redo-unless-harness KEY` skips only the projects already done under
the harness key `KEY`; the key changes with every edit under
[`ttvga/harness`](ttvga/harness) or [`ttvga/tools.toml`](ttvga/tools.toml)
([docs/video-format.md](docs/video-format.md#what-it-does-to-the-harness-key)). Per-project tweaks (clock, inputs, gamepad buttons, extra Verilator
flags, source patches, skip) go in `overrides/<shuttle>/<macro>.yaml`; the
format is documented at the top of `ttvga/overrides.py`.

When the default all-low inputs give no raster, the job runner probes each
single `ui_in` bit with a short calibration run and uses the first one that
syncs (recorded as `auto_ui_in` in the result).

Beside each `result.json`, `frames/tb-v1/frame_hashes.fnv1a64-tb2026-rgb888.txt`
lists a hash of every captured frame, frame 0 first, in vgacap's hash-file
format ([`docs/frames-format.md`](https://github.com/mithro/vgacap/blob/da9ea98b287740aa11b99263948bb3ca62d961c4/docs/frames-format.md) in
[vgacap](https://github.com/mithro/vgacap) at the pin in [`ttvga/tools.toml`](ttvga/tools.toml)).
The clips are lossy, so this is what to compare against when checking another
implementation (an FPGA build, say) pixel for pixel. The hash is FNV-1a 64 over
the frame as native-resolution RGB888, but its offset basis is
`0x14650fb0739d0383` rather than the standard `0xcbf29ce484222325` (a digit was
lost from the constant in [`ttvga/harness/tb.cpp`](ttvga/harness/tb.cpp)), so a standard FNV library
will not match; the file states it as `hash_offset_basis`. The hash lines are
byte-identical to the original `frame_hashes.txt` files
([`scripts/convert_frame_hashes.py`](scripts/convert_frame_hashes.py) moved them), and the 2026-11-28
re-run reproduced all 408 ([report](docs/reports/2026-11-rerun.md)). `result.json`'s `tb_v1` says whether
they come from the current trace.

The re-run also kept each project's raw trace. From it, two samplers write
`frames/<sampler>/frames.txt` (`tb-v1` and `centre-v1`), and the archive's `frames/<s>/<m>/` holds the trace, the
distinct frames, PNGs and a page per sampler. What other tools should read, and the exact stimulus,
is in [docs/consumers.md](docs/consumers.md).

### Asking an agent why a video is wrong

```
uv run tt-vga collect --host NAME --images tmp/review   # posters and contact sheets for the bundle
uv run tt-vga diagnose tt06/tt_um_x --images tmp/review # local Claude Code CLI, structured answer
uv run tt-vga diagnose tt06/tt_um_x --images tmp/review --apply   # also write the proposed override
```

The agent gets the project's documentation, its sources at the taped-out
commit, the harness, the result and timing data and the images, and answers
with a cause (wrong inputs, wrong clock, needs stimulus, static by design,
not VGA, project broken, harness bug, tool limitation), evidence, and an
optional override. Every answer is appended to the project's `result.json`
and its cost to `data/diagnosis_usage.jsonl`. This is used by hand while
the pipeline is being developed; a pass over every failure is a later step.

## Decisions so far

- Phase 1 is RTL simulation with Verilator; gate-level simulation is phase 2.
- Videos, posters, contact sheets, traces and frames are published in the archive ([docs/publishing.md](docs/publishing.md));
  a few examples are committed for documentation. YouTube (with title card and outro) comes later.
- Static output counts as a success that may need more stimulus.
- Automated AI diagnosis of every failure is a late step and is only run
  after discussion; ad hoc diagnosis is used while developing.

## Licence

Apache 2.0. Project sources and documentation belong to their authors.
