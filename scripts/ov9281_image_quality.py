#!/usr/bin/env python3
"""Bounded daylight OV9281 image-quality sample; no flight-controller interaction."""
import argparse, hashlib, json, os, sys, time
from pathlib import Path
import cv2
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from vnav_profile import load_profile
from vnav_capture import open_capture

ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('--profile',default=None,
                help='camera profile id (default: calib/ACTIVE_PROFILE)')
ap.add_argument('--frames',type=int,default=240)
ap.add_argument('--out',required=True)
a=ap.parse_args()
if a.frames<2: ap.error('--frames must be at least 2')
out=Path(a.out)
if out.exists() and any(out.iterdir()): ap.error(f'refusing to overwrite nonempty evidence directory: {out}')
out.mkdir(parents=True,exist_ok=True)
prof=load_profile(a.profile)
cap=open_capture(prof); cap.start(); rows=[]; hashes=[]; errors=[]; saved=[]
start=time.monotonic_ns()
try:
 for i in range(a.frames):
  item=cap.read()
  if item is None: errors.append({'frame':i,'error':'empty_read'}); continue
  im,pts,recv=item
  if im.dtype!=np.uint8 or im.shape!=(800,1280): errors.append({'frame':i,'error':'unexpected shape/dtype','shape':list(im.shape),'dtype':str(im.dtype)}); continue
  gray=im
  digest=hashlib.sha256(gray.tobytes()).hexdigest(); hashes.append(digest)
  h,w=gray.shape; crop=gray[h//4:3*h//4,w//4:3*w//4]
  row={'n':i,'pts_ns':int(pts),'recv_ns':int(recv),'sensor_seq':getattr(cap,'last_seq',None),'mean':float(gray.mean()),'std':float(gray.std()),
       'saturated_fraction':float(np.mean(gray>=250)),'dark_fraction':float(np.mean(gray<=5)),
       'laplacian_variance_center':float(cv2.Laplacian(crop,cv2.CV_64F).var()),'sha256':digest}
  rows.append(row)
  if i in {0,a.frames//4,a.frames//2,3*a.frames//4,a.frames-1}:
   fn=f'sample_{i:04d}.png'; ok=cv2.imwrite(str(out/fn),gray)
   if not ok: errors.append({'frame':i,'error':'png_write_failed'})
   else: saved.append(fn)
finally: cap.stop()
end=time.monotonic_ns(); pts=[r['pts_ns'] for r in rows]; recv=[r['recv_ns'] for r in rows]
intervals=[(b-a)/1e6 for a,b in zip(pts,pts[1:])]; recv_span=(recv[-1]-recv[0])/1e9 if len(recv)>1 else 0; pts_span=(pts[-1]-pts[0])/1e9 if len(pts)>1 else 0
seq=[r['sensor_seq'] for r in rows if r.get('sensor_seq') is not None]
seq_gaps=[((b-a)&0xffffffff)-1 for a,b in zip(seq,seq[1:]) if ((b-a)&0xffffffff)>1]
summary={'label':'HARDWARE camera-only image quality sample; no FC','profile':prof['profile_id'],'requested_frames':a.frames,'valid_frames':len(rows),
 'actual_capture_s':(end-start)/1e9,'sensor_fps_from_v4l2_pts':(len(rows)-1)/pts_span if pts_span>0 else None,
 'receive_processing_rate_fps':(len(rows)-1)/recv_span if recv_span>0 else None,
 'dimensions':[1280,800],'pixel_format':'GREY uint8','decode_or_capture_errors':errors,
 'distinct_hashes':len(set(hashes)),'repeated_frame_count':len(hashes)-len(set(hashes)),
 'timestamp_nonpositive_intervals':sum(x<=0 for x in intervals),'timestamp_intervals_over_25ms':sum(x>25 for x in intervals),
 'timestamp_interval_ms_median':float(np.median(intervals)) if intervals else None,
 'sensor_sequence_records':len(seq),'sensor_sequence_gap_events':len(seq_gaps),'sensor_sequence_frames_missing':sum(seq_gaps),
 'image_metrics':{k:{'min':float(min(r[k] for r in rows)),'median':float(np.median([r[k] for r in rows])),'max':float(max(r[k] for r in rows))} for k in ('mean','std','saturated_fraction','dark_fraction','laplacian_variance_center')} if rows else {},
 'sample_images':saved,'exposure_gain_readback':getattr(cap,'ctrl_readback',None),'camera_released':True,
 'note':'Laplacian variance is scene/focus dependent; no universal pass threshold. Bright/dark fractions describe this scene only.'}
(out/'metrics.json').write_text(json.dumps(summary,indent=2))
with (out/'frames.jsonl').open('w') as f:
 for row in rows: f.write(json.dumps(row)+'\n')
print(json.dumps(summary,indent=2))
