import sys, os, math, numpy as np, cv2
sys.path.insert(0, "/srv/victim/vnav2-algo-b"); sys.path.insert(0, "/srv/victim/vnav2-algo-b/libs")
from sim.v2.world_raster import RasterWorld
from services.vps.backends import SiftBackend
D="/srv/victim/data/sentinel2"
w=RasterWorld(f"{D}/S2C_43RGM_20251224_0_L2A_gray.npy", f"{D}/S2C_43RGM_20251224_0_L2A_grid.json",
              f"{D}/S2A_43RGM_20260515_1_L2A_gray.npy", f"{D}/S2A_43RGM_20260515_1_L2A_grid.json")
F=933.3; agl=3300.0; half=1100.0
backend=SiftBackend()
def render(e,n,ctr_shift):
    # the reference render with the origin variant: ctr_shift=0 is the reference (truth at index w/2)
    h,wd=400,640
    cx=(e-w.E0)/w.fine_r; cy=(w.N_top-n)/w.fine_r; sc=(agl/F)/w.fine_r
    cx=cx+ctr_shift*sc                       # variant: move the truth point by ctr_shift camera px
    M=np.array([[sc,0,cx-sc*(wd/2)],[0,sc,cy-sc*(h/2)]],np.float32)
    v=cv2.warpAffine(w.fine,M,(wd,h),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REFLECT)
    return v
def run(render_ctr=0.0, query_ctr=0.0, conv_e=0.0, conv_n=0.0):
    errs=[]
    for (e,n) in [(0,0),(200,-150),(-300,250),(400,100),(-100,-400),(250,380)]:
        v=render(e,n,render_ctr)
        s=(agl/F)/w.r
        q=cv2.resize(v,None,fx=s,fy=s,interpolation=cv2.INTER_AREA)
        win,c_map=w.map_window(e,n,half)
        hom=backend.match(q,win)
        if hom is None: continue
        pm=hom.H@np.array([q.shape[1]/2.0+query_ctr,q.shape[0]/2.0+query_ctr,1.0]); pm=pm[:2]/pm[2]
        cx,cy=w.px_of(e,n); origin=(cx-c_map[0],cy-c_map[1])
        fe=w.E0+(origin[0]+pm[0])*w.r+conv_e*w.r; fn=w.N_top-(origin[1]+pm[1])*w.r-conv_n*w.r
        errs.append((fe-e,fn-n))
    a=np.array(errs)
    return (round(a[:,0].mean(),2), round(a[:,1].mean(),2), len(errs)) if len(errs) else None
print("probe baseline (east, north, n):", run())
print("render truth at (w-1)/2 (+0.5 cam px):", run(render_ctr=0.5))
print("render truth at (w-1)/2 (-0.5 cam px):", run(render_ctr=-0.5))
print("query centre at (w-1)/2 (-0.5 q px):", run(query_ctr=-0.5))
print("map index +0.5 (pixel centre) conversion:", run(conv_e=0.5, conv_n=0.5))
print("render +0.5 and query -0.5 (Session 1 cancel check):", run(render_ctr=0.5, query_ctr=-0.5))
