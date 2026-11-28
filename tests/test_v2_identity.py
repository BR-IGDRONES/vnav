"""Per-client MAVLink identities (D-027): distinct (sysid, compid, link_id) per client, range-checked overrides."""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "libs"))
from services.common.identity import FC_BRIDGE, GROUND, SIM, resolve  # noqa: E402


class TestIdentities(unittest.TestCase):
    def test_clients_have_distinct_stream_keys(self):
        keys = {(i.sysid, i.compid, i.link_id) for i in (FC_BRIDGE, GROUND, SIM)}
        self.assertEqual(len(keys), 3)

    def test_companion_uses_onboard_computer_component(self):
        self.assertEqual(FC_BRIDGE.compid, 191)
        self.assertEqual(GROUND.sysid, 255)

    def test_environment_override(self):
        r = resolve(SIM, {"VNAV_ID_SIM": "250,201,9"})
        self.assertEqual((r.sysid, r.compid, r.link_id), (250, 201, 9))

    def test_out_of_range_override_is_refused(self):
        with self.assertRaises(ValueError):
            resolve(SIM, {"VNAV_ID_SIM": "0,190,3"})


if __name__ == "__main__":
    unittest.main()
