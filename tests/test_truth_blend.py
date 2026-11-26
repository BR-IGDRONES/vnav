"""S-3: truth position with arrival jitter (health board S-3). Fails before the fix (module did not exist)."""
import os, random, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vnav_truth import TruthBlend


def run(alpha, seed=1, n=400, v=14.0, jitter=0.1):
    """Vehicle moves at v m/s east. Samples are taken at tick k*0.1 s and time-stamped at arrival, which
    jitters symmetrically by +/- `jitter` s. (A constant latency bias is NOT removed by this blend; see docs.)"""
    rnd = random.Random(seed)
    tb = TruthBlend(alpha=alpha)
    sq = []
    for k in range(n):
        t_sample = k * 0.1
        t_arrive = t_sample + rnd.uniform(-jitter, jitter)
        tb.sample((v * t_sample, 0.0, 0.0), (v, 0.0, 0.0), t_arrive)
        t_tick = t_arrive + 0.02
        est = tb.at(t_tick)
        sq.append((est[0] - v * t_tick) ** 2)
    return (sum(sq) / len(sq)) ** 0.5     # RMS error over all samples


class TestTruthBlend(unittest.TestCase):
    def test_blend_reduces_the_jitter_error(self):
        raw = run(alpha=1.0)        # old behaviour: reset to every sample at its arrival time
        blended = run(alpha=0.3)
        self.assertGreater(raw, 0.5)              # the old reset carries the jitter error (about v x jitter)
        self.assertLess(blended, 0.5 * raw)       # RMS error falls to about 0.4 of the raw value at alpha 0.3

    def test_steady_flight_is_exact_without_jitter(self):
        tb = TruthBlend(alpha=0.3)
        for k in range(50):
            tb.sample((10 * k * 0.1, 0.0, 0.0), (10.0, 0.0, 0.0), k * 0.1)
        self.assertAlmostEqual(tb.at(5.0)[0], 50.0, places=6)


if __name__ == "__main__":
    unittest.main()
