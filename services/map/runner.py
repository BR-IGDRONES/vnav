"""map as a service process. At setup it verifies the signed map package (format, signature, every file checksum,
coverage of the planned route with margin). A failing package is FAILED with the reason code, so the BIT and the
supervisor see a named no-go. The verified metadata is published once as MapState."""
from __future__ import annotations

from services.common.health import Health
from services.common.runner import ServiceBody
from services.map.core import PackageError, verify_package


class MapBody(ServiceBody):
    name = "map"

    def __init__(self, package_dir: str, key: bytes, route_en=None, margin_m: float = 500.0):
        self.package_dir = package_dir
        self.key = key
        self.route_en = route_en
        self.margin_m = margin_m
        self.meta = None
        self.error = None
        self.bus = None

    def setup(self, bus):
        self.bus = bus
        try:
            self.meta = verify_package(self.package_dir, self.key, self.route_en, self.margin_m)
        except PackageError as ex:
            self.error = str(ex)
            raise
        if self.bus is not None:
            self.bus.publish("MapState", {"ok": True})

    def step(self, now_ns: int) -> None:
        return None

    def status(self):
        if self.error:
            return Health.FAILED, self.error
        return Health.OK, "NONE"
