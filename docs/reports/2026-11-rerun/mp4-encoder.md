# Task 23: why the re-encoded mp4s differ when the tb-v1 hashes match

Investigation run on 2026-11-28. The logs named here are in the investigation's working directory and are not committed.

## Root cause

The differences come from the libx264 encoder, not from its input. With VBV on
(`-maxrate 12M -bufsize 24M`) and more than one thread, libx264 does not give the same output twice.
With VBV on, x264 sets each frame's bit budget partly from estimates for frames other threads are
still encoding. Those estimates depend on thread timing, so the same input gives a different file
each time. Host load changes the thread timing. A quiet host gives differing files too.

The `-cpucount 2` option (commit [`f64607a`](https://github.com/mithro/tinytapeout-vga-videos/commit/f64607a)) did not change the thread count. Both mp4s record
`threads=30 lookahead_threads=5 … vbv_maxrate=12000 vbv_bufsize=24000` (`c_sei.log`).

## Evidence: the input is identical

The work directory no longer holds `capture.avi` (`d_host.log`). The webm clips are encoded from that
same `capture.avi`, so they stand in for it:
- The old and new 10 s webms for rejunity are both 13658427 bytes long. They differ in only 16 bytes,
  which are the Matroska TrackUID (element `73 C5`, size 8). The muxer picks that value at random
  (`h_curl.log`, `i_dateutc.log`). So the VP9 stream is byte-identical.
- The 60 s webm is the same size as before for all 408 projects (`t_bitrate.log`).
- The decoded webm frames are identical, frame by frame, in all 6 sampled projects (`s_sample.log`).

## Evidence: the encoder is not deterministic

These tests are in `enc/run_enc.sh`, `enc/run_enc.log`, `enc/run_enc2.sh` and `enc/run_enc2.log`.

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
- Calibration is counted in simulated clocks (tb.cpp:589).
- The capture loop is bounded by frame and clock counts (tb.cpp:763).
- Frames are written with a blocking `fwrite` (tb.cpp:734). There is no drop path.
- Wall-clock time feeds only `wall_seconds` and the 1800 s SIGTERM limit, which would have given
  `sim-timeout`.

Both runs report `ok`, 3600 frames and 1514073611 clocks. The rejunity 10 s clip has 602 frames in
both. Aligning the clips frame for frame gives a mean PSNR of 36.15 dB, while a shift of one frame
gives about 19.5 dB (`n_shift.log`, `o_shiftcmp.log`).

## How widespread

74 of the 408 projects have a changed 60 s mp4. All 54 projects with a mean bitrate near the
12 Mb/s cap are among them (`t_bitrate.log`). Every webm sha256 changed, but only through the
TrackUID.

## Recommendation

- Publish the re-run's videos as they are. Old and new are equally faithful encodes.
- In a separate change:
  - Add `-threads 1` to libx264 in [`ttvga/harness/encode.py`](../../../ttvga/harness/encode.py). In the test that took about 4 min per
    60 s encode.
  - Add `-fflags +bitexact` to the muxing.
  - Add a check that encodes the same input twice and compares the two.
