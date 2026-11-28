#!/bin/bash
# For each project: fetch old (public) and new (public_html) 10 s mp4 + webm, compare.
set -u
R=<REPO>
D=$R/tmp/t23-mp4cmp
FF=$D/bin/ffmpeg
KEY=<KEY>
for id in "$@"; do
  s=${id%/*}; m=${id#*/}; stem=${s}_${m}; o=$D/sample/$s/$m; mkdir -p $o
  echo "=================== $id"
  for ext in mp4 webm; do
    f=${stem}_10s.$ext
    curl -sS -f -o $o/old_10s.$ext https://data.wafer.space/big-storage/tinytapeout-vga-videos/$s/$m/$f; echo "curl $ext rc=$?"
    ssh -i $KEY <USER>@<HOST> "cat <HOME>/public_html/$s/$m/$f" > $o/new_10s.$ext; echo "ssh $ext rc=$?"
    echo "old sha $(sha256sum < $o/old_10s.$ext | cut -c1-16) recorded@d3b7d11 $(git -C $R show d3b7d11:data/results/$s/$m/result.json | jq -r ".videos[\"$f\"].sha256" | cut -c1-16)"
    echo "new sha $(sha256sum < $o/new_10s.$ext | cut -c1-16) recorded-now     $(jq -r ".videos[\"$f\"].sha256" $R/data/results/$s/$m/result.json | cut -c1-16)"
    echo "$ext bytes old $(stat -c %s $o/old_10s.$ext) new $(stat -c %s $o/new_10s.$ext); differing bytes: $(cmp -l $o/old_10s.$ext $o/new_10s.$ext | wc -l)"
    $FF -hide_banner -loglevel error -i $o/old_10s.$ext -f framemd5 $o/old_$ext.framemd5
    $FF -hide_banner -loglevel error -i $o/new_10s.$ext -f framemd5 $o/new_$ext.framemd5
    paste <(grep -v '^#' $o/old_$ext.framemd5 | awk -F, '{print $NF}') <(grep -v '^#' $o/new_$ext.framemd5 | awk -F, '{print $NF}') \
      | awk -v e=$ext '{n++; if ($1!=$2){d++; if(!f)f=n}} END{print e" decoded frames", n, "differing", d+0, "first differing frame (1-based)", (f?f:"none")}'
    echo "$ext frame lines old $(grep -vc '^#' $o/old_$ext.framemd5) new $(grep -vc '^#' $o/new_$ext.framemd5)"
  done
  $FF -hide_banner -i $o/old_10s.mp4 -i $o/new_10s.mp4 -lavfi "[0:v][1:v]psnr=stats_file=$o/psnr.stats" -f null - > $o/psnr.log 2>&1
  grep -o 'PSNR.*' $o/psnr.log
  $FF -hide_banner -i $o/old_10s.mp4 -i $o/new_10s.mp4 -lavfi "[0:v]trim=start_frame=1,setpts=PTS-STARTPTS[a];[1:v]setpts=PTS-STARTPTS[b];[a][b]psnr" -f null - > $o/psnr_shift.log 2>&1
  echo "shift(old k+1 vs new k): $(grep -o 'PSNR.*' $o/psnr_shift.log)"
  strings -n 20 $o/new_10s.mp4 | grep -m1 -o 'threads=[0-9]* lookahead_threads=[0-9]*' | sed 's/^/new x264 /'
  strings -n 20 $o/old_10s.mp4 | grep -m1 -o 'threads=[0-9]* lookahead_threads=[0-9]*' | sed 's/^/old x264 /'
  echo "old tb mtime/encode: $(git -C $R show d3b7d11:data/results/$s/$m/result.json | jq -c '[.finished,.timings.encode]') new: $(jq -c '[.finished,.timings.encode]' $R/data/results/$s/$m/result.json)"
done
