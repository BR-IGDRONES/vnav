"""Decode a loopback pcap of SITL MAVLink traffic (ports 5760/5762/5763). Reassembles TCP per direction, extracts
MAVLink 2 frames, reads the signature (link_id, timestamp), verifies it with the key, and reports per client stream:
sysid, compid, link_id, timestamp monotonicity, verification result, and GPS_INPUT contents. Read-only, stdlib only."""
import hashlib, struct, sys, collections, json

KEY = open("/srv/victim/keys/sitl_test.key", "rb").read()
KEY = bytes.fromhex(KEY.strip().decode()) if len(KEY.strip()) == 64 else KEY
PORTS = {5760: "port1-flight", 5762: "port2-sim", 5763: "port3-gcs"}


def read_pcap(path):
    data = open(path, "rb").read()
    magic, = struct.unpack("<I", data[:4])
    if magic not in (0xa1b2c3d4, 0xd4c3b2a1):
        raise SystemExit("not a classic pcap")
    linktype, = struct.unpack("<I", data[20:24])
    off = 24
    recs = []
    while off + 16 <= len(data):
        ts_s, ts_us, incl, orig = struct.unpack("<IIII", data[off:off + 16])
        off += 16
        recs.append(data[off:off + incl])
        off += incl
    return linktype, recs


def tcp_payload(pkt, linktype):
    if linktype == 113:              # LINUX_SLL (loopback)
        ip = pkt[16:]
    elif linktype == 1:              # Ethernet
        ip = pkt[14:]
    else:
        return None
    if len(ip) < 20 or (ip[0] >> 4) != 4:
        return None
    ihl = (ip[0] & 0x0f) * 4
    if ip[9] != 6:
        return None
    tcp = ip[ihl:]
    sport, dport, seq = struct.unpack("!HHI", tcp[:8])
    doff = (tcp[12] >> 4) * 4
    return sport, dport, seq, tcp[doff:]


def reassemble(recs, linktype):
    segs = collections.defaultdict(dict)        # (sport, dport) -> {seq: payload}
    for r in recs:
        t = tcp_payload(r, linktype)
        if t is None:
            continue
        sport, dport, seq, pl = t
        if pl and (sport in PORTS or dport in PORTS):
            segs[(sport, dport)].setdefault(seq, pl)
    out = {}
    for key, d in segs.items():
        buf = bytearray(); expect = None
        for seq in sorted(d):
            if expect is None:
                expect = seq
            if seq > expect:
                continue                       # gap (lost on loopback: should not happen); skip
            chunk = d[seq][expect - seq:] if seq < expect else d[seq]
            buf += chunk
            expect = seq + len(d[seq])
        out[key] = bytes(buf)
    return out


def mav2_frames(buf):
    i = 0
    while i < len(buf):
        if buf[i] != 0xFD:
            i += 1
            continue
        if i + 10 > len(buf):
            break
        ln, inc = buf[i + 1], buf[i + 2]
        signed = bool(inc & 0x01)
        total = 10 + ln + 2 + (13 if signed else 0)
        if i + total > len(buf):
            break
        frame = buf[i:i + total]
        hdr = frame[:10]
        payload = frame[10:10 + ln]
        crc = frame[10 + ln:12 + ln]
        sysid, compid = frame[5], frame[6]
        msgid = frame[7] | (frame[8] << 8) | (frame[9] << 16)
        info = {"sysid": sysid, "compid": compid, "msgid": msgid, "len": ln, "signed": signed, "payload": payload}
        if signed:
            sig = frame[12 + ln:12 + ln + 13]
            link_id = sig[0]
            ts = int.from_bytes(sig[1:7], "little")
            body = KEY + hdr + payload + crc + sig[:7]
            ok = hashlib.sha256(body).digest()[:6] == sig[7:13]
            info.update(link_id=link_id, ts=ts, sig_ok=ok)
        yield info
        i += total


def gps_input_summary(payload):
    # GPS_INPUT (232) v2 payload: time_usec(Q) lat(i) lon(i) alt(f) gps_id,ignore_flags(H,B...) -> decode the few fields
    try:
        time_usec, = struct.unpack("<Q", payload[0:8])
        lat, lon = struct.unpack("<ii", payload[8:16])
        return {"time_usec": time_usec, "lat": lat, "lon": lon}
    except struct.error:
        return {}


def main(path):
    linktype, recs = read_pcap(path)
    streams = reassemble(recs, linktype)
    report = {}
    for (sport, dport), buf in streams.items():
        if dport in PORTS:                  # client -> SITL: the commands and GPS we care about
            port = PORTS[dport]
            per = collections.defaultdict(lambda: {"n": 0, "signed": 0, "sig_ok": 0, "last_ts": None,
                                                   "ts_nonmono": 0, "link_ids": set(), "gps": 0, "msgids": collections.Counter()})
            for f in mav2_frames(buf):
                key = f"sys{f['sysid']}/comp{f['compid']}"
                s = per[key]
                s["n"] += 1
                s["msgids"][f["msgid"]] += 1
                if f["signed"]:
                    s["signed"] += 1
                    s["sig_ok"] += int(f["sig_ok"])
                    s["link_ids"].add(f["link_id"])
                    if s["last_ts"] is not None and f["ts"] <= s["last_ts"]:
                        s["ts_nonmono"] += 1
                    s["last_ts"] = max(s["last_ts"] or 0, f["ts"])
                if f["msgid"] == 232:
                    s["gps"] += 1
            report[port] = {k: {**{x: y for x, y in v.items() if x != "msgids"},
                                "link_ids": sorted(v["link_ids"]),
                                "top_msgids": v["msgids"].most_common(6)} for k, v in per.items()}
    print(json.dumps(report, indent=1, default=str))


if __name__ == "__main__":
    main(sys.argv[1])
