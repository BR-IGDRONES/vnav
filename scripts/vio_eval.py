"""Module C evaluation (SYNTHETIC route, SYNTHETIC renders, interim tracker-based VIO). Drift vs truth."""
import sys, os, json, math, time
sys.path.insert(0, os.path.expanduser("~/vnav/src"))
import numpy as np
import vnav_world as vw, vnav_vio as vio
from vnav_profile import synthetic_6mm_profile
R=0.5; E0=-750.0; N_TOP=600.0
base=synthetic_6mm_profile(); fpx=6.0/base['config']['pixel_pitch_mm_effective']
K=np.array([[fpx,0,959.5],[0,fpx,539.5],[0,0,1]])
world,_=vw.make_world(size_px=(3000,2400),r_m_per_px=R,seed=4)              # SYNTHETIC
route=[(-300.0,-200.0),(300.0,-200.0),(300.0,200.0)]
AGL=250.0; SPEED=8.0; RATE=10.0
traj=vw.route_trajectory(route, SPEED, AGL, dt=1.0/RATE)
v=vio.InterimVio(fpx, track_scale=0.5, E0=traj[0]["E"], N0=traj[0]["N"])
t0=time.time(); errs=[]; flags={}
for k,p in enumerate(traj):
    img=vw.render_view(world,E0,N_TOP,R,K,(1920,1080),(p["E"],p["N"],AGL),noise_sd=2.0,seed=k)
    s,dE,dN=v.process(img, int(p["t"]*1e9), AGL)
    flags[s.flag]=flags.get(s.flag,0)+1
    errs.append(math.hypot(s.E-p["E"], s.N-p["N"]))
path=sum(math.hypot(b["E"]-a["E"],b["N"]-a["N"]) for a,b in zip(traj[:-1],traj[1:]))
out={"label":"SYNTHETIC route and renders; interim tracker-based VIO (not OpenVINS)",
     "frames":len(traj),"path_m":round(path,1),"duration_s":round(traj[-1]["t"],1),
     "drift_end_m":round(errs[-1],2),"drift_pct_of_path":round(100*errs[-1]/path,3),
     "drift_median_m":round(float(np.median(errs)),2),"drift_max_m":round(float(max(errs)),2),
     "flags":flags,"seconds_compute":round(time.time()-t0,1)}
print(json.dumps(out,indent=1))
with open(os.path.expanduser("~/vnav/logs/vio_eval.json"),"w") as fh: json.dump(out,fh,indent=1)
