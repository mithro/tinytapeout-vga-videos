#!/bin/bash
# Per-frame PSNR of old vs new at offsets -1, 0, +1; count frames where a shifted alignment beats 0.
set -u
D=<REPO>/tmp/t23-mp4cmp
FF=$D/bin/ffmpeg
cd $D
$FF -hide_banner -loglevel error -i old.mp4 -i new.mp4 -lavfi "[0:v]trim=start_frame=1,setpts=PTS-STARTPTS[o];[1:v]setpts=PTS-STARTPTS[n];[o][n]psnr=stats_file=shift_m1.stats" -f null -
$FF -hide_banner -loglevel error -i old.mp4 -i new.mp4 -lavfi "[0:v]setpts=PTS-STARTPTS[o];[1:v]trim=start_frame=1,setpts=PTS-STARTPTS[n];[o][n]psnr=stats_file=shift_p1.stats" -f null -
# psnr.log is offset 0 (n: is 1-based frame index of the pair)
# offset -1: old[n+1] vs new[n]  -> candidate for new[n]  ; offset +1: old[n] vs new[n+1] -> candidate for new[n+1]
awk '
function v(s){ sub(/.*psnr_avg:/,"",s); sub(/ .*/,"",s); return (s=="inf")?999:s+0 }
FILENAME=="psnr.log"{ split($1,a,":"); p0[a[2]]=v($0); next }
FILENAME=="shift_m1.stats"{ split($1,a,":"); m1[a[2]]=v($0); next }
FILENAME=="shift_p1.stats"{ split($1,a,":"); p1[a[2]+1]=v($0); next }
END{
  worse=0; n=0; minmargin=1e9
  for (k in p0) { n++; best=p0[k];
    if ((k in m1) && m1[k]>p0[k]) { worse++; print "frame",k,"old[k+1] beats old[k]:",m1[k],">",p0[k] }
    if ((k in p1) && p1[k]>p0[k]) { worse++; print "frame",k,"old[k-1] beats old[k]:",p1[k],">",p0[k] }
    if (p0[k]<999) { mm=p0[k]-((k in m1)?m1[k]:0); if (mm<minmargin){minmargin=mm; mk=k} }
  }
  print "frames", n, "frames where a +-1 shift aligns better than 0:", worse
  print "smallest margin (offset0 - offset-1) over differing frames:", minmargin, "at frame", mk
}' psnr.log shift_m1.stats shift_p1.stats
