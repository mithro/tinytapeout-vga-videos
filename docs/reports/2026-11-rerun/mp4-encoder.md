# Task 23: why the re-encoded mp4s differ when the tb-v1 hashes match

Investigation run on 2026-11-28. The small logs and scripts named here are copied to [`mp4-encoder/`](mp4-encoder/) with absolute paths, account names and host names redacted. Media, binaries and frame checksum files are not included.

## Root cause

The differences come from the libx264 encoder, not from its input. With VBV on
(`-maxrate 12M -bufsize 24M`) and more than one thread, libx264 does not give the same output twice.
With VBV on, x264 sets each frame's bit budget partly from estimates for frames other threads are
still encoding. Those estimates depend on thread timing, so the same input gives a different file
each time. Host load can change the thread timing; a quiet host was not tested.

The `-cpucount 2` option (commit [`f64607a`](https://github.com/mithro/tinytapeout-vga-videos/commit/f64607a)) did not change the thread count. Both mp4s record
`threads=30 lookahead_threads=5 … vbv_maxrate=12000 vbv_bufsize=24000` ([`c_sei.log`](mp4-encoder/c_sei.log)).

## Evidence: the input is identical

The work directory no longer holds `capture.avi` ([`d_host.log`](mp4-encoder/d_host.log)). The webm clips are encoded from that
same `capture.avi`, so they stand in for it:
- The old and new 10 s webms for rejunity are both 13658427 bytes long. They differ in only 16 bytes,
  which are the Matroska TrackUID (element `73 C5`, size 8). The muxer picks that value at random
  ([`h_curl.log`](mp4-encoder/h_curl.log), [`i_dateutc.log`](mp4-encoder/i_dateutc.log)). So rejunity's VP9 stream is byte-identical. Two other sampled projects (`tt08/tt_um_a1k0n_nyancat` and `ttgf0p2/tt_um_kbeckmann_flame`) differ in 32 bytes, which were not mapped.
- The 60 s webm is the same size as before for all 408 projects ([`t_bitrate.log`](mp4-encoder/t_bitrate.log); sizes only).
- The decoded webm frames are identical, frame by frame, in all 6 sampled projects ([`s_sample.log`](mp4-encoder/s_sample.log), from [`sample.sh`](mp4-encoder/sample.sh)). The limit: decoded frames were compared for 6 projects and sizes for 408.

## Evidence: the encoder is not deterministic

These tests are in [`enc/run_enc.sh`](mp4-encoder/enc/run_enc.sh), [`enc/run_enc.log`](mp4-encoder/enc/run_enc.log), [`enc/run_enc2.sh`](mp4-encoder/enc/run_enc2.sh) and [`enc/run_enc2.log`](mp4-encoder/enc/run_enc2.log).

The first test encodes one stand-in `capture.avi` three times with the exact recorded libx264 command.

| Run | sha256 (start) | Frames differing from run1 | First differing frame |
|---|---|---|---|
| run1 | 656d056d30533138 | 0 of 3600 | none |
| run2 | 471d37edc6aead21 | 3587 of 3600 | 14 |
| run3 | 58cb4b960f5b16cf | 3567 of 3600 | 34 |

The second test encodes the same input twice at once under each setting.

| VBV | threads | sliced-threads | Two encodes |
| --- | ---: | --- | --- |
| off | auto | off | identical |
| on | 1 | off | identical |
| on | 2 | off | differ |
| on | auto | on | differ |

## No drop, duplicate or shift

[`tb.cpp`](../../../ttvga/harness/tb.cpp) makes no wall-clock-driven decision about what it emits:
- Calibration is counted in simulated clocks ([`tb.cpp:591`](../../../ttvga/harness/tb.cpp)).
- The capture loop is bounded by frame and clock counts ([`tb.cpp:763`](../../../ttvga/harness/tb.cpp)).
- Frames are written with a blocking `fwrite` ([`tb.cpp:734`](../../../ttvga/harness/tb.cpp)). If a write fails, video is turned off for the rest of the run (tb.cpp:734 to 738) and `ffmpeg_status` records it. `ffmpeg_status` is 0 in both runs.
- Wall-clock time feeds only `wall_seconds` and the SIGTERM limit (10800 s in this run, `--timeout 10800`). Any SIGTERM gives
  `sim-timeout` ([`tb.cpp:829`](../../../ttvga/harness/tb.cpp)), which neither run reported.

Both runs report `ok`, 3600 frames and 1514073611 clocks. The rejunity 10 s clip has 602 frames in
both. Aligning the clips frame for frame gives a mean PSNR of 36.15 dB, while a shift of one frame
gives about 19.5 dB ([`n_shift.log`](mp4-encoder/n_shift.log), [`o_shiftcmp.log`](mp4-encoder/o_shiftcmp.log), [`shift_cmp.sh`](mp4-encoder/shift_cmp.sh)). One frame, the last (602), aligns better shifted by one; it is an edge effect.

## How widespread

74 of the 408 projects have a changed 60 s mp4. All 54 projects with a mean bitrate near the
12 Mb/s cap are among them ([`t_bitrate.log`](mp4-encoder/t_bitrate.log), [`changed_vs_bitrate.py`](mp4-encoder/changed_vs_bitrate.py)). 20 of the 74 are well below the cap, down to 0.26 Mb/s (`ttsky26c/tt_um_1DC_vga_dyoa`); the VBV explanation for these, through local bitrate peaks, is plausible but not shown. Every webm sha256 changed; the one byte comparison (rejunity) shows only the TrackUID.

The PNG and GIF changes follow the mp4: the poster, contact sheet and GIF are rendered from the published mp4 ([`encode.py:288`](../../../ttvga/harness/encode.py)). The 74 projects with a changed PNG are exactly the 74 with a changed mp4, and the 68 with a changed GIF are among them.

## Recommendation

- Publish the re-run's videos as they are. Shown: the same input and settings, identical status, frames, clocks and `ffmpeg_status` across all 408 projects ([`same_run_check.py`](mp4-encoder/same_run_check.py), [output](mp4-encoder/same_run_check.out)), and old against new at about 36 dB on rejunity and 38.8 dB on `ttgf0p2/tt_um_kbeckmann_flame` ([`s_sample.log`](mp4-encoder/s_sample.log), line 57). Nothing compares either encode with its source.
- Publishing replaces all 1224 webm files although their content has not changed, so a consumer that caches by sha256 fetches them again.
- In a separate change:
  - Add `-threads 1` to libx264 in [`ttvga/harness/encode.py`](../../../ttvga/harness/encode.py). In the test that took about 4 min per
    60 s encode.
  - Add `-fflags +bitexact` to the muxing.
  - Add a check that encodes the same input twice and compares the two.
