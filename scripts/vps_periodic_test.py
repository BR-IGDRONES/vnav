"""Hard negative (SYNTHETIC): a periodic map (identical 200 m blocks). Frame from block A, prior one period away.
Reports how often a look-alike is accepted. This is a known failure mode that the route check and the
multi-frame confirmation must handle (Master Guide Module G, Section 7)."""
import sys, os, json, math
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import numpy as np, cv2
import vnav_world as vw, vnav_vps as vp
from vnav_profile import synthetic_6mm_profile
R=0.5; E0=-750.0; N_TOP=600.0; PERIOD_M=200.0
base=synthetic_6mm_profile(); fpx=6.0/base['config']['pixel_pitch_mm_effective']
K=np.array([[fpx,0,959.5],[0,fpx,539.5],[0,0,1]])
PROF=dict(base, lens=dict(base['lens'],focal_mm_nominal=6.0), intrinsics=dict(fx_px=fpx))
blk,_=vw.make_world(size_px=(int(PERIOD_M/R),int(PERIOD_M/R)),r_m_per_px=R,seed=9)
world=np.tile(blk,(12,12))                       # 2400 m x 2400 m periodic map
rng=np.random.default_rng(3); sm=vp.SiftMatcher()
res={"accepted":0,"reasons":{}}; n=30
for i in range(n):
    E=rng.uniform(-400,400); N=rng.uniform(-300,300); agl=float(rng.uniform(220,300))
    img=vw.render_view(world,E0,N_TOP,R,K,(1920,1080),(E,N,agl),noise_sd=3.0,seed=50+i)
    f=vp.localize(img,i,agl,PROF,R,world,E0,N_TOP,(E+PERIOD_M,N),15.0,matcher=sm)  # prior one period away
    res["reasons"][f.reason]=res["reasons"].get(f.reason,0)+1
    if f.accepted:
        res["accepted"]+=1
res.update({"label":"SYNTHETIC periodic map (200 m blocks), prior one period (200 m) away from the true place","n":n})
print(json.dumps(res,indent=1))
with open(os.path.expanduser("~/vnav/logs/vps_periodic_test.json"),"w") as fh: json.dump(res,fh,indent=1)
