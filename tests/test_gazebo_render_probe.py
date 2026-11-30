from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


class TestStandaloneRenderProbe(unittest.TestCase):
    def test_probe_is_static_camera_scene_without_vehicle_or_flight_plugin(self):
        path = ROOT / "sim/v2/gazebo/tests/render_probe.sdf"
        root = ET.parse(path).getroot()
        world = root.find("world")
        self.assertIsNotNone(world)
        self.assertEqual(world.get("name"), "vnav_render_probe")
        models = {m.get("name") for m in world.findall("model")}
        self.assertEqual(models, {"ground", "probe_camera"})
        self.assertFalse(world.findall("include"))
        self.assertFalse(world.findall("plugin[@filename='libArduPilotPlugin.so']"))

    def test_camera_geometry_and_caps_are_explicit(self):
        root = ET.parse(ROOT / "sim/v2/gazebo/tests/render_probe.sdf").getroot()
        camera = root.find(".//sensor/camera")
        self.assertIsNotNone(camera)
        image = camera.find("image")
        self.assertEqual((image.findtext("width"), image.findtext("height")), ("640", "480"))
        self.assertEqual(image.findtext("format"), "R8G8B8")
        self.assertAlmostEqual(float(camera.findtext("horizontal_fov")), 1.0471975512, places=8)
        near, far = camera.find("clip/near"), camera.find("clip/far")
        self.assertGreater(float(far.text), float(near.text))
    def test_checker_texture_asset_is_local_and_reproducible(self):
        fixture = ROOT / "sim/v2/gazebo/tests"
        sdf = (fixture / "render_probe.sdf").read_text()
        self.assertIn("<albedo_map>checker.png</albedo_map>", sdf)
        self.assertTrue((fixture / "checker.png").is_file())


if __name__ == "__main__":
    unittest.main()
