"""gz_camera (simulator only, 28 Nov 2026): the Gazebo downward camera bridge. Subscribes to the camera image topic of the Gazebo
vehicle (1280 x 800, 20 Hz, rendered headless), converts it to the reduced 640 x 400 grey frame the pipeline uses (the same frame
size as the reference camera, labelled), writes it into the camera ring with the SENSOR timestamp and a frame number, and publishes
the CameraFrame doorbell on the flight bus, exactly as sim_camera does. Exposure: the simulator camera has no exposure model, so the
index records None (not a value). SIMULATOR ONLY."""
from __future__ import annotations

import os
import sys
import threading

import numpy as np
import cv2

from services.common.frame_ring import FrameRing, default_name
from services.common.health import Health
from services.common.service import Service

CAM = (400, 640)            # reduced size, as the reference camera (labelled)
TOPIC = os.environ.get("VNAV_GZ_CAMERA_TOPIC", "")


class GzCameraBody(Service):
    name = "camera"
    subscribes: list = []

    def __init__(self, topic: str, ring_name: str, slots: int = 8):
        super().__init__()
        self.topic = topic
        self.ring_name = ring_name
        self.slots = slots
        self.ring = None
        self.node = None
        self.lock = threading.Lock()
        self.latest = None          # (bytes, width, height, stamp_ns, frame_no)
        self.frame_no = 0
        self.last_sent = -1
        self.frames = 0

    def setup(self):
        from gz.transport13 import Node
        self.ring = FrameRing(self.ring_name, self.slots, CAM[0], CAM[1], 1)
        self.ring.open_writer()
        from gz.msgs10.image_pb2 import Image
        self.node = Node()
        self.node.subscribe(Image, self.topic, self._on_image)

    def _on_image(self, msg):
        stamp_ns = int(msg.header.stamp.sec) * 10**9 + int(msg.header.stamp.nsec)
        with self.lock:
            self.frame_no += 1
            self.latest = (msg.data, int(msg.width), int(msg.height), stamp_ns, self.frame_no)

    def step(self, now_ns: int) -> None:
        with self.lock:
            item, self.latest = self.latest, None
        if item is None:
            return
        data, w, h, stamp_ns, frame_no = item
        img = np.frombuffer(data, dtype=np.uint8).reshape(h, w, 3)
        grey = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
        small = cv2.resize(grey, (CAM[1], CAM[0]), interpolation=cv2.INTER_AREA).reshape(CAM[0], CAM[1], 1)
        seq, ep, _t = self.ring.write(small, t_ns=stamp_ns)
        self.frames += 1
        self.publish("CameraFrame", {"seq": seq, "epoch": ep, "t_s": stamp_ns / 1e9, "frame_no": frame_no,
                                     "exposure_us": None})

    def teardown(self):
        if self.ring is not None:
            self.ring.close(unlink=True)

    def assess(self):
        if self.frames == 0:
            return Health.DEGRADED, "NO_INPUT"
        return Health.OK, "NONE"


def main() -> int:
    from sim.v2.split.transport import SplitTransport
    topic = os.environ["VNAV_GZ_CAMERA_TOPIC"]
    body = GzCameraBody(topic, os.environ.get("VNAV_CAM_RING", default_name("cam")))
    body.attach(SplitTransport(os.environ["VNAV_BUS_DIR"], "camera", [(os.environ["VNAV_SIM_BUS_DIR"], ["sim"])]))
    return body.run()


if __name__ == "__main__":
    sys.exit(main())
