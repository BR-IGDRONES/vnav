import sys, struct
sys.path.insert(0, "/srv/victim/sitl_work/cap")
from decode import read_pcap, reassemble, mav2_frames
from pymavlink.dialects.v20 import ardupilotmega as am
cls = am.MAVLink_gps_input_message
linktype, recs = read_pcap(sys.argv[1])
streams = reassemble(recs, linktype)
key = next(k for k in streams if k[1] == 5760)
rows = []
for f in mav2_frames(streams[key]):
    if f["msgid"] == 232:
        p = f["payload"] + bytes(max(0, 65 - len(f["payload"])))
        vals = cls.unpacker.unpack(p[:cls.unpacker.size] if hasattr(cls.unpacker, "size") else p)
        rows.append((f["sysid"], f["compid"], vals))
print("GPS_INPUT frames from port-1 clients:", len(rows), "senders:", sorted({(s, c) for s, c, _ in rows}))
names = ["time_usec","time_week_ms","lat","lon","alt","hdop","vdop","vn","ve","vd","speed_accuracy","horiz_accuracy","vert_accuracy","ignore_flags","time_week","gps_id","fix_type","satellites_visible","yaw"]
print("unpacker fields:", cls.unpacker.format if hasattr(cls.unpacker, "format") else "?")
for i in (0, len(rows)//2, len(rows)-1):
    s, c, v = rows[i]
    print(i, dict(zip(names, v)) if len(v) == len(names) else v)
