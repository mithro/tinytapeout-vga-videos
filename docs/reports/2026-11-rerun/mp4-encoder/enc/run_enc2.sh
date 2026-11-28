#!/bin/bash
# Which setting makes x264 deterministic? Same stand-in input; each variant twice, concurrently.
set -u
D=<REPO>/tmp/t23-mp4cmp
FF=$D/bin/ffmpeg
cd $D/enc
base=(-hide_banner -loglevel error -y -cpucount 2 -i capture.avi -vf scale=iw*2:ih*2:flags=neighbor -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p)
tail_=(-an -force_key_frames 30,10 -movflags +faststart)
vbv=(-maxrate 12M -bufsize 24M)
v() { # name, extra args...
  local n=$1; shift
  for i in a b; do $FF "${base[@]}" "$@" "${tail_[@]}" ${n}_$i.mp4 & done; wait
  echo "$n: $(sha256sum ${n}_a.mp4 ${n}_b.mp4 | cut -c1-16 | tr '\n' ' ') $(date -u +%TZ)"
}
echo "start $(date -u +%FT%TZ)"
v novbv                                     # crf only, threads auto (30)
v vbv_t1 "${vbv[@]}" -threads 1             # VBV, one frame thread
v vbv_t2 "${vbv[@]}" -threads 2             # VBV, two frame threads
v vbv_sliced "${vbv[@]}" -x264-params sliced-threads=1   # VBV, sliced threads
for f in run1 run2 run3; do echo "$f first framemd5 diff vs run1: $(paste <(grep -v '^#' run1.framemd5 | awk -F, '{print $NF}') <(grep -v '^#' $f.framemd5 | awk -F, '{print $NF}') | awk '{n++; if($1!=$2){d++; if(!x)x=n}} END{print n" frames, "d+0" differ, first "(x?x:"none")}')"; done
echo "done $(date -u +%FT%TZ)"
