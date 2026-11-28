"""map as a service process. At setup it verifies the signed map package (format, signature, every file checksum,
coverage of the planned route with margin). A failing package is FAILED with the reason code, so the BIT and the
supervisor see a named no-go. The verified metadata is published once as MapState."""
from __future__ import annotations

from services.common.health import Health
from services.common.service import Service
from services.map.core import PackageError
from services.map.tiles import TileSource


class MapBody(Service):
    name = "map"
    subscribes = []

    def __init__(self, package_dir: str, key: bytes, route_en=None, margin_m: float = 500.0):
        super().__init__()
        self.package_dir = package_dir
        self.key = key
        self.route_en = route_en
        self.margin_m = margin_m
        self.tiles = None
        self.error = None

    def setup(self):
        try:
            self.tiles = TileSource(self.package_dir, self.key, self.route_en, self.margin_m)
        except (PackageError, ValueError) as ex:
            self.error = str(ex)
            raise
        self._announce()

    def _announce(self):
        import time as _t
        self._last_announce = _t.monotonic()
        if self._transport is not None and self.tiles is not None:
            self.publish("MapState", {"ok": True, "package_id": self.tiles.package_id, "m_per_px": self.tiles.mpp})

    def step(self, now_ns: int) -> None:
        # republished every second: a service that subscribes later (any start order) must still receive the identity
        import time as _t
        if _t.monotonic() - getattr(self, "_last_announce", 0.0) >= 1.0:
            self._announce()

    def assess(self):
        if self.error:
            return Health.FAILED, self.error
        return Health.OK, "NONE"
