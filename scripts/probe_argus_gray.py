import time, cv2
PIPE = ("nvarguscamerasrc sensor-id=0 sensor-mode=2 exposuretimerange='\"13000 16000000\"' ! "
        "video/x-raw(memory:NVMM),width=1920,height=1080,framerate=60/1 ! "
        "nvvidconv ! video/x-raw,format=GRAY8 ! appsink drop=true max-buffers=1 sync=false")
cap = cv2.VideoCapture(PIPE, cv2.CAP_GSTREAMER)
print("opened:", cap.isOpened())
n = 0; t0 = time.monotonic(); shapes = set()
while n < 300:
    ok, f = cap.read()
    if not ok: print("read failed at", n); break
    shapes.add(f.shape); n += 1
dt = time.monotonic() - t0
print(f"frames={n} time={dt:.2f}s fps={n/dt:.2f} shapes={shapes}")
cap.release()
