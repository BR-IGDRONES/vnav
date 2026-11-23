"""Does SITL EKF3 follow GPS_INPUT? Send a fixed position 30 m east of home and read the EKF position output. SITL only."""
import sys, time, math, datetime as dt
sys.path.insert(0,'/home/jetson/vnav/src')
import vnav_sitl as s, vnav_mavlink as vm, vnav_geo
m=s.connect(); mav=vm.make_mav()
E_OFF, N_OFF = float(sys.argv[1]) if len(sys.argv)>1 else 30.0, float(sys.argv[2]) if len(sys.argv)>2 else 0.0
enu=vnav_geo.LocalENU(12.9716,77.5946,920.0)
lat,lon,_=enu.to_geodetic(E_OFF,N_OFF,0.0)
def gw():
    now=dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=18); ep=dt.datetime(1980,1,6,tzinfo=dt.timezone.utc)
    secs=(now-ep).total_seconds(); w=int(secs//604800); return w,int((secs-w*604800)*1000)
t0=time.time(); last=0; out=[]
while time.time()-t0<30:
    if time.time()-last>=0.2:
        last=time.time(); wk,wms=gw()
        m.mav.send(vm.build_gps_input(mav,int((time.time()-t0)*1e6),lat,lon,920.0,1.0,1.5,0,0,0,"GOOD",10,gps_week=wk,gps_ms=wms))
    msg=m.recv_match(type='GLOBAL_POSITION_INT',blocking=False)
    if msg is not None: out.append((round(time.time()-t0,1), msg.lat/1e7, msg.lon/1e7))
    time.sleep(0.01)
print('target lat/lon', round(lat,7), round(lon,7))
for row in out[::max(1,len(out)//8)]: print('EKF', row)
print('last EKF', out[-1] if out else None)
