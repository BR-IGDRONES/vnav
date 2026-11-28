import sys, struct
sys.path.insert(0, "/srv/victim/sitl_work/cap")
from decode import read_pcap, reassemble, mav2_frames
from pymavlink.dialects.v20 import ardupilotmega as am
linktype, recs = read_pcap(sys.argv[1])
streams = reassemble(recs, linktype)
# server -> client traffic on port 1: sport 5760
key = next(k for k in streams if k[0] == 5760)
gr = []; texts = []
for f in mav2_frames(streams[key]):
    if f["msgid"] == 24:                       # GPS_RAW_INT
        p = f["payload"] + bytes(max(0, 52 - len(f["payload"])))
        c = am.MAVLink_gps_raw_int_message
        vals = c.unpacker.unpack(p[:c.unpacker.size])
        gr.append(vals)
    if f["msgid"] == 253:                      # STATUSTEXT
        txt = f["payload"][1:].split(b"\x00")[0].decode("ascii", "replace")
        texts.append(txt)
print("GPS_RAW_INT count", len(gr))
if gr:
    c = am.MAVLink_gps_raw_int_message
    print("format:", c.unpacker.format)
    for i in sorted({0, len(gr)//4, len(gr)//2, len(gr)-1}):
        print(i, gr[i])
gpstexts = [t for t in texts if "GPS" in t or "EKF" in t or "arm" in t.lower() or "Arm" in t]
print("status texts with GPS/EKF/arm:", len(gpstexts))
for t in gpstexts[:12]: print("  ", t)
