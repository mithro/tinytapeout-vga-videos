#!/bin/bash
# Encoder determinism test: same input, exact recorded x264 command, N times.
set -u
D=<REPO>/tmp/t23-mp4cmp
FF=$D/bin/ffmpeg
cd $D/enc
echo "start $(date -u +%FT%TZ)"
if [ ! -s capture.avi ]; then
  # Stand-in capture: the new 60 s webm, halved back to 640x480, written with tb.cpp's exact MJPEG command.
  $FF -hide_banner -loglevel error -y -i $D/dl/new_60s.webm -vf scale=iw/2:ih/2:flags=neighbor -f rawvideo -pix_fmt rgb24 - \
    | $FF -hide_banner -loglevel error -y -cpucount 2 -f rawvideo -pix_fmt rgb24 -s 640x480 -framerate 60.0000 -i - \
      -c:v mjpeg -q:v 2 -pix_fmt yuvj444p -huffman optimal capture.avi
  echo "standin rc=$? $(date -u +%FT%TZ)"
fi
enc() {
  $FF -hide_banner -loglevel error -y -cpucount 2 -i capture.avi -vf scale=iw*2:ih*2:flags=neighbor -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p -maxrate 12M -bufsize 24M -an -force_key_frames 30,10 -movflags +faststart "$@"
}
# two concurrent runs, then one more alone
enc run1_60s.mp4 & p1=$!
enc run2_60s.mp4 & p2=$!
wait $p1; echo "run1 rc=$? $(date -u +%FT%TZ)"
wait $p2; echo "run2 rc=$? $(date -u +%FT%TZ)"
enc run3_60s.mp4; echo "run3 rc=$? $(date -u +%FT%TZ)"
sha256sum capture.avi run*_60s.mp4
for r in run1 run2 run3; do $FF -hide_banner -loglevel error -i ${r}_60s.mp4 -f framemd5 ${r}.framemd5; done
echo "done $(date -u +%FT%TZ)"
