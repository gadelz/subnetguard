"""Detectors must catch injected gaming and stay quiet on honest subnets,
across many seeds — not just the demo seed."""
import unittest

from subnetguard.detect import run_all
from subnetguard.report import evaluate, report_dict
from subnetguard.simulate import SCENARIOS, build_scenario

SEEDS = range(20)


class TestHonest(unittest.TestCase):
    def test_no_false_positives(self):
        for seed in SEEDS:
            sc = build_scenario("honest", seed=seed)
            findings = run_all(sc)
            kinds = {f.kind for f in findings}
            self.assertNotIn("weight_copy", kinds, f"seed {seed}")
            self.assertNotIn("collusion", kinds, f"seed {seed}")
            self.assertNotIn("sybil", kinds, f"seed {seed}")


class TestGamingCaught(unittest.TestCase):
    def _check(self, scenario, kind):
        for seed in SEEDS:
            sc = build_scenario(scenario, seed=seed)
            ev = evaluate(sc, run_all(sc))
            self.assertTrue(ev["caught"][kind], f"{scenario} seed {seed} missed {kind}")
            self.assertEqual(ev["false_positives"], 0, f"{scenario} seed {seed}")

    def test_weight_copy(self):
        self._check("weight_copy", "weight_copy")

    def test_collusion(self):
        self._check("collusion", "collusion")

    def test_sybil(self):
        self._check("sybil", "sybil")

    def test_mixed_catches_all_three(self):
        for seed in SEEDS:
            sc = build_scenario("mixed", seed=seed)
            ev = evaluate(sc, run_all(sc))
            self.assertEqual(ev["missed"], 0, f"mixed seed {seed}: {ev}")


class TestSimulationInvariants(unittest.TestCase):
    def test_emissions_sum_to_one(self):
        for name in SCENARIOS:
            sc = build_scenario(name, seed=1)
            self.assertAlmostEqual(sum(sc.emissions), 1.0, places=9)

    def test_weights_normalized(self):
        sc = build_scenario("collusion", seed=3)
        for v in sc.validators:
            self.assertAlmostEqual(sum(v.weights), 1.0, places=9)

    def test_collusion_actually_pays(self):
        # The attack must be worth doing, or detection is moot:
        # boosted mediocre miners earn more than their quality share.
        sc = build_scenario("collusion", seed=42)
        for uid in sc.ground_truth["boosted_miners"]:
            fair = sc.miners[uid].quality / sum(m.quality for m in sc.miners)
            self.assertGreater(sc.emissions[uid], fair * 1.5)

    def test_report_shape(self):
        r = report_dict(build_scenario("mixed", seed=42))
        self.assertEqual(r["scenario"], "mixed")
        self.assertTrue(r["findings"])
        self.assertEqual(r["ground_truth_check"]["missed"], 0)


if __name__ == "__main__":
    unittest.main()
