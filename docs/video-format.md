# What the published videos are, and why

Every project publishes three lengths in two codecs, plus three previews.
Each decision below cost something to get right, so the reasoning and the
measurements behind it are recorded here rather than left in the code.

The encoder settings all live in one place, `ttvga/harness/encode.py`.

## What is published

For a project `<macro>` on shuttle `<shuttle>`, in
`~ttvga/<shuttle>/<macro>/`:

```
<shuttle>_<macro>_60s.mp4    H.264, the full clip
<shuttle>_<macro>_60s.webm   VP9, the full clip
<shuttle>_<macro>_30s.mp4    cut from the 60 s clip, not encoded again
<shuttle>_<macro>_30s.webm
<shuttle>_<macro>_10s.mp4
<shuttle>_<macro>_10s.webm
<shuttle>_<macro>_poster.png    one frame, about 5 s in, at native resolution
<shuttle>_<macro>_contact.png   16 frames across the clip, with grid lines
<shuttle>_<macro>_preview.gif   8 s of the clip at its own speed, 96 frames
```

Every name carries the shuttle and the project. A clip that has been
downloaded, attached to a message or uploaded still says what it is, instead
of being one more `60s.mp4` in a downloads folder.

## Why not motion JPEG, which is what the simulation writes

The simulation writes `capture.avi`, motion JPEG at near-lossless quality,
because that is cheap to produce one frame at a time while Verilator runs.
It is a capture format, not a delivery one: no browser ships an AVI demuxer,
so every link to one was a download rather than a video. The capture stays in
the work directory and is transcoded into what a browser can play.

The transcode is also a large saving, because motion JPEG codes every frame
independently and cannot exploit the fact that these designs mostly redraw
the same picture. One measured example, Nyan Cat on tt09: 857 MB of motion
JPEG became a 35 MB MP4.

## Why the clips are twice the design's resolution

A 640x480 design is published at 1280x960. The upscale is nearest-neighbour,
so each design pixel becomes a 2x2 block of identical pixels: no detail is
invented and nothing is blurred. Designs at other modes are doubled the same
way, 800x600 to 1600x1200.

The reason is chroma subsampling. Every H.264 or VP9 profile that browsers
reliably decode stores colour as `yuv420p`, which keeps **one colour sample
per 2x2 block of pixels**. Encoded at the native 640x480, two horizontally
adjacent design pixels of different colours are forced to share a single
colour sample. These designs draw flat, saturated, single-pixel detail —
text, sprites, dithered patterns — which is the worst case for that.

Doubling first puts the chroma grid back exactly on the design's own pixel
grid: the four pixels of each 2x2 block have identical colour, so whatever
the subsampling averages over them is that colour exactly, and every design
pixel keeps its own.

The alternative, encoding 4:4:4 at the native size, keeps colour per pixel
but is not reliably playable in a browser, which defeats the purpose.

Doubling also makes the frame dimensions even, which `yuv420p` requires and
several designs are not: one comes out 703 pixels wide.

The cost is small. The median published 60 s MP4 is 0.6 MB.

*Note: the chroma argument above is reasoning from how 4:2:0 works, not a
measurement. The measurements in the rest of this document are measurements.*

## Why both H.264 and VP9

H.264 in MP4 plays everywhere, including the older Safari and iOS versions
whose VP9 support cannot be relied on. VP9 in WebM is published beside it
because it is what YouTube prefers and what a caller may ask for. The index
page offers both and lets the browser choose.

VP9 is **not** the smaller or cheaper codec on this material, which is worth
knowing before assuming otherwise. Measured on ten seconds at 1280x960:

| codec        | size    | encode time |
| ------------ | ------- | ----------- |
| x264 crf 18  | 6.0 MB  | 5.0 s       |
| VP9 crf 32   | 6.8 MB  | 23.8 s      |
| VP9 crf 36   | 5.8 MB  | 22.1 s      |
| VP9 crf 40   | 4.7 MB  | 21.2 s      |

The two crf scales are not comparable: VP9 at 32 was both larger and four
times slower than H.264 at 18. VP9 is set to crf 36 so the WebM is not the
larger file. Dropping WebM entirely would roughly halve the pipeline's
running time.

## Why the WebM is limited range

VP9 must be written limited range (`tv`). A full range VP9 stream does not
play in Chrome at all on a machine that decodes VP9 in hardware: the video
element loads, reports its size and duration, and then never produces a
picture.

This is worth stating plainly because every check that does not involve a GPU
passes it. ffmpeg decodes the full range file, VLC decodes it, and a Chromium
running without GPU decode plays it start to finish with frames counted.
Only real Chrome on real hardware refuses.

Four variants of one clip, each tested in a browser that had failed on the
published file:

| range        | matrix     | plays |
| ------------ | ---------- | ----- |
| `pc` (full)  | `bt470bg`  | no    |
| `pc` (full)  | `bt709`    | no    |
| `tv` (limited) | `bt470bg` | yes   |
| `tv` (limited) | `bt709`  | yes   |

So the range decides it and the matrix does not. The encoder writes `tv` with
a `bt709` matrix, which is the conventional pairing and self-consistent.

The conversion costs almost nothing on this material. These designs drive two
bits per channel, so every pixel is one of 0, 85, 170 or 255, and limited
range has 219 levels to place four values in.

The MP4 is deliberately left full range: H.264 hardware decoding does not have
the same trouble, and re-encoding it would cost a generation for no gain.

Where the bad tags came from: the capture is MJPEG, which is `yuvj420p`, full
range, and ffmpeg labels it `bt470bg` with transfer and primaries
unspecified. Those tags were carried into the VP9 encode unexamined. Anything
derived from a JPEG-family source needs its colour metadata stated
deliberately rather than inherited.

## How good the transcode is

Measured on one frame of Nyan Cat, against the capture, at the published
resolution:

| codec                | PSNR    |
| -------------------- | ------- |
| H.264 crf 18         | 42.5 dB |
| VP9 crf 32           | 43.7 dB |

Above about 40 dB the difference is not visible. 

**Test on hardware, not only in software.** The colour range fault above was
invisible to ffmpeg, VLC and a software Chromium, and obvious in one click in
a normal browser.

**Measure at the geometry the codec saw.** Comparing the same frame against
the capture at the *design* resolution instead gave 22 dB, which looks like
a disaster and is not one: halving the published clip with the default
bicubic filter rings on hard pixel edges, and the comparison measures the
ringing. Either compare at the published size, or downscale with a filter
that point-samples.

## Why there is a bit rate ceiling

Most of these designs draw flat colour and encode to around 0.5 Mbit/s,
nowhere near any limit. A few draw per-pixel noise, which is incompressible,
and produced 850 MB for a single minute of video: too big to stream, and
slower to encode than every other project put together.

Raising the quality number does not fix that. Measured on the worst of them,
ten seconds at 1280x960:

| setting                    | size   | PSNR    |
| -------------------------- | ------ | ------- |
| crf 18, no ceiling         | 142 MB | 35.7 dB |
| crf 20, no ceiling         | 121 MB | 34.0 dB |
| crf 22, no ceiling         | 101 MB | 32.2 dB |
| crf 24, no ceiling         | 82 MB  | 30.2 dB |
| crf 18, 12 Mbit/s ceiling  | 16 MB  | 23.2 dB |

So the encoder keeps quality-based encoding, with a VBV ceiling of
12 Mbit/s. It is a ceiling and not a target: it never binds on the nine in
ten projects that sit two orders of magnitude below it, and nothing about
them changes. Where it does bind, the noise is visibly coarser, which is a
fair trade for a clip that will actually play.

After the ceiling, across the published set: median 60 s MP4 0.6 MB, largest
91 MB, none above 100 MB. Before it, 18 of the first 110 were above 100 MB
and the largest was 857 MB.

libvpx spells the ceiling differently from x264: once `-crf` is given, `-b:v`
stops being a target and becomes the ceiling, so it carries it there where
x264 takes `-maxrate`.

## Why the same capture always gives the same bytes

The published files are compared by sha256, so an encode has to give the same
bytes for the same capture. Two things stopped it, found in Task 23 when a
re-run that had changed nothing changed 74 of 408 60 s MP4s and every WebM
([the report](reports/2026-11-rerun/mp4-encoder.md)).

- libx264 with the bit rate ceiling (VBV) and more than one thread. Each
  frame's bit budget is set partly from estimates for frames other threads are
  still encoding, so the stream depends on thread timing and differs on every
  run, on a quiet host too. The encode runs `-threads 1`, which gives the same
  bytes every time. Without the ceiling, or with it and one thread, two encodes
  were identical; with it and two threads, or sliced threads, they were not.
- Random values in the container. Matroska writes random TrackUIDs and the tag
  TrackUIDs that refer to them: 16 bytes differ between two WebMs of the same
  VP9 stream, 32 with an audio track. Every command that writes an MP4 or WebM,
  encode or stream copy, carries `-fflags +bitexact -flags +bitexact`, which
  also drops the libavformat version tags from the MP4 (the WebM keeps its
  `SOFTWARE=Lavf...` tag, copied from the capture). It also makes the AAC encoder use
  its C float code instead of SIMD: the AAC bytes change once, the decoded audio
  differs by 161 dB PSNR (nothing audible), and the output no longer depends on
  the CPU. The x264 version and options SEI stays, as it is the same on every
  run of one toolchain.

VP9 needed only the second: encoded four times with `-threads 4 -row-mt 1`, the
streams were identical and the files differed only in those bytes. The
poster, contact sheet and animation are cut from the MP4, so they follow it.
Determinism holds for one ffmpeg build; a different build can give different
bytes.

### What `-threads 1` costs

Measured on a 60 s noisy clip at the bit rate ceiling, 640x480 scaled to
1280x960, with the production arguments:

| CPU limit             | Clip  | Auto threads | `-threads 1` |
| --------------------- | ----- | -----------: | -----------: |
| `CPUQuota=200%` scope | noisy | 353 s        | 314 s        |
| Two cores             | noisy | 161 s        | 287 s, 304 s |
| Two cores             | busy  | 86 s         | 143 s        |
| Two cores             | light | 29 s         | 46 s         |

The job scope limits ffmpeg to `CPUQuota=200%`, and there x264 still starts 30
threads, which the quota throttles to two cores; one thread was no slower. Pinned
to two cores, the best case for threads, one thread adds 17 to 143 s per project.

### What it does to the harness key

`HARNESS_VERSION` is a hash of the git tree of [`ttvga/harness`](../ttvga/harness)
and the blob of [`ttvga/tools.toml`](../ttvga/tools.toml), computed by
[`harness_version()`](../ttvga/remote.py) in `ttvga/remote.py`, and `encode.py` is
in that tree, so this change gives the harness a new key. Read the current one
from the `harness` field of a project's `result.json`, from `harness/HARNESS_VERSION`
on the host (written by `tt-vga sync`, and by `tt-vga queue start` unless it is given `--no-sync`), or by calling `harness_version()`. The
Task 23 results carry the old key, `59f0c3ec757cf23f`, so
`--redo-unless-harness <the new key>` runs all 408 projects again. That is a full
re-simulation, not a re-encode: about 129 job-hours, 5.4 h at 24 jobs. Every
published sha256 changes once, AAC included. Any further edit under
`ttvga/harness` or `ttvga/tools.toml` changes the key again. Push the new harness
to the host only after the publish steps of the current campaign are finished, or
one campaign would mix two harnesses.

### The test

[`tests/test_encode_determinism.py`](../tests/test_encode_determinism.py) pins
this against the real ffmpeg: it encodes a small noisy capture twice and compares
the sha256 of all six clips and three previews. It is marked `slow` (about 70 s),
so the default run leaves it out: `uv run pytest -m slow tests/test_encode_determinism.py`.
It skips when ffmpeg or one of the four encoders is missing. Without the fix it
fails on every output.

## How the shorter clips are cut

The 30 s and 10 s clips are copied out of the 60 s one rather than encoded
again, which matters most for VP9. Keyframes are forced at 10 s and 30 s so
a copy ends on a group boundary; without them the copy would end mid-group
and its last second would decode as garbage.

## How the animated preview is made

Eight seconds of the clip at the speed the design actually runs at, sampled
to 12 fps, beginning five seconds in. The poster frame is taken from that
same instant, which is the only arrangement where swapping the animation in
for the poster does not make the picture jump.

It has been the other way round. An earlier version sampled evenly across all
sixty seconds and replayed that at 12 fps, so the whole clip was covered in
eight seconds. That reads as a broken frame rate rather than a fast one:
consecutive frames are 625 ms apart, so anything moving teleports between
them. Coverage is worth less than legible motion here, because the contact
sheet already shows the whole clip and the animation is the only place the
motion can be judged at all.

One trap worth keeping, because it is silent and the result still looks like
a valid GIF: `fps` does not only pick frames, it also fixes the stream's
frame rate at the sampling rate, and the encoder will then drop frames to get
back to it. The output `-r` has to state the rate the frames actually have.
Measured while the preview was still a time-lapse:

| filter chain                                | frames | size    |
| ------------------------------------------- | ------ | ------- |
| `fps=1.6,setpts=PTS/7.5`, no output rate    | 14     | 0.6 MB  |
| `fps=1.6,setpts=PTS/7.5`, `-r 12`           | 99     | 1.3 MB  |
| `select` every 37th frame, `setpts=N/12/TB` | 98     | 3.9 MB  |

## Sound

Designs that drive the Audio Pmod get a soundtrack. The Pmod carries one bit
on `uio[7]`, and the playground reads it as `(uio_out & uio_oe) >> 7`: the
`uio_oe` term matters, because a design that leaves the pin an input should be
silent rather than stuck at whatever the bus floats to.

The sampling is the playground's `AudioEngine`. The bit is averaged over each
sample period, which is the decimation, and then a moving average of
`ceil(rate / 20 kHz)` samples stands in for the low-pass filter on the Pmod
itself. 192 kHz is the playground's rate: high enough to leave room above that
filter, and ffmpeg resamples it when muxing.

Three deliberate differences from the playground, which feeds a live audio
context rather than a file:

- The sample clock is a fractional accumulator, not an integer comparison.
  At 25.175 MHz and 192 kHz the period is 131.1 clocks; counting 132 each time
  drifts about 50 ms over a minute, which is audible against the picture.
- A 20 Hz high-pass is applied before encoding. The captured signal is a PWM
  bit averaged into 0..1, so it carries a large DC offset that would waste most
  of the headroom and click at each end. 20 Hz is below the Pmod's passband.
- The track is written only when the pin carried something audible, and it
  starts with the first captured frame so sound and picture begin together.

"Audible" is a measurement, not a declaration, and the first rule tried was
wrong. Writing a track whenever `uio_oe[7]` was high says the pin is an
output, which a great many designs make it without ever putting a signal
there. Two of the first eighteen projects of a full re-run showed both ways
that fails:

| project | pin held at | published track |
| --- | --- | --- |
| `tt05/tt_um_flappy_vga_cutout1` | 0 | silence, -91 dB mean and peak |
| `tt05/tt_um_wokwi_380409393770716161` | 1 | one click, -0.1 dB peak, -36 dB mean |

The second is the instructive one. A constant 1 is as silent as a constant 0,
but the DC-removing high-pass turns the step at the start into a click, and on
a volume meter that reads like a real signal -- which is how it was first
read here. Loudness is the wrong observable: both pins measured **zero
transitions**.

So the test counts transitions of the driven bit and requires at least twenty
a second, which is the Pmod filter's corner and the high-pass corner already
chosen, and below which nothing is audible whatever a meter says. Real audio
is nowhere near the boundary: `tt08/tt_um_nyan` switches its PWM at 387 kHz,
four orders of magnitude above it, so the threshold never needs tuning. The
count is recorded in `result.json` as `audio_transitions`, so the decision can
be checked rather than taken on trust.

Two checks in `tt-vga verify` guard the other end, both added after the faults
they describe. A clip whose record claims captured audio must actually carry a
track, because the encode that made the sound once wrote to a scratch
directory while the published file stayed the older silent one. And that track
must be at 48 kHz, because left alone ffmpeg followed the 192 kHz capture into
96 kHz AAC -- a rate some decoders refuse, and one that played perfectly in
every player tried here. Both are checked on all six published files.

AAC in the MP4, Opus in the WebM. Re-encoding a WebM from a published MP4
copies the existing track across instead of looking for the raw capture, which
by then has been deleted with the rest of the working files.

## Driving the inputs

A design that waits for a button renders sixty seconds of its title screen.
`tt-vga stimulus` reads each project's own pin names and writes an override
that presses things, and two kinds of input are handled.

Plain buttons are driven directly on `ui_in`, one at a time, on a schedule
across the clip.

The Gamepad Pmod is a serial protocol and is emulated as the playground does
it: a 400 step cycle per scan line, 24 clock pulses shifting a 24 bit report
whose upper 12 bits are the first controller's buttons, and a latch pulse at
step 49. Its wiring is fixed, which matters because projects name those pins
inconsistently -- some spell out `gamepad_latch`, some label all three simply
`gamepad`, and some declare the Pmod and leave the names blank. From the
playground's own example:

```verilog
.pmod_data(ui_in[6]), .pmod_clk(ui_in[5]), .pmod_latch(ui_in[4]),
```

so declaring the Pmod at all is enough to drive it, and the pin names are only
a fallback. Requiring the names cost three projects that were rendering as a
still picture.

## Serving them

See [publishing.md](publishing.md). One thing belongs here too, because it
stops a correct clip from playing: an nginx `types` block inside a location
*replaces* nginx's own table rather than extending it, so anything it forgets
is served as `application/octet-stream`, and no browser will play a video or
animate a GIF handed to it under that type.
