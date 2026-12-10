import math
import unittest

from ag import calculate, options


class TankOscillatorTests(unittest.TestCase):
    def test_checked_nine_mhz_example(self):
        # ГТ330: §1.1–1.4 принятой работы, стандартные детали выбраны автором.
        model = calculate(dict(oscillator_type=3, transistor="ГТ330", quartz_khz=9000,
                               c2_nf=1, ce_nf=0.68, ldr_uh=47, cr_nf=22, cb_nf=100, cc_nf=33))
        r = model["result"]
        expected = {
            "s0": (0.058594, 6), "fs_mhz": (853.333, 3), "phi_deg": (-0.6043, 4),
            "delta": (0.004241, 6), "rq_eff_ohm": (14.936, 3), "xk_ohm": (-0.158, 3),
            "x_product": (653.635, 3), "iq_ma": (5.164, 3), "x1_ohm": (40.856, 3),
            "x2_ohm": (15.999, 3), "req_ohm": (111.279, 3), "p1_mw": (0.198, 3),
            "supply_v": (5.639, 3), "rdiv_ohm": (11647, 0),
        }
        for key, (value, places) in expected.items():
            with self.subTest(key=key):
                self.assertAlmostEqual(r[key], value, places)

    def test_three_mhz_pnp_matches_contour_equations(self):
        result = calculate(dict(oscillator_type=3, transistor="КТ337", quartz_khz=3000))
        v,r = result["inputs"], result["result"]
        self.assertEqual((v["peak_ma"], v["ek_v"], v["ft_mhz"]), (6.0, 1.8, 600))
        self.assertAlmostEqual(r["supply_v"], 3.725352, places=5)
        self.assertAlmostEqual(r["req_ohm"], 49.1352, places=4)
        self.assertAlmostEqual(r["iq_ma"]**2 / 1000 * r["rq_ohm"] / 2, 0.2, places=10)
        self.assertAlmostEqual(r["x1_ohm"] * r["x2_ohm"] * r["s1"] *
                               math.cos(math.radians(r["phi_deg"])), r["rq_eff_ohm"])
        self.assertEqual(set(r["nominals"]), set(options()["nominal_labels_by_type"][3]))
        self.assertTrue(r["undertension"])
        self.assertTrue(r["r3_omissible"])
        self.assertTrue(any(b.get("key") == "ag_tank" for b in result["blocks"]))
        self.assertFalse(any("Rэм" in b["text"] for b in result["blocks"]))

    def test_low_divider_resistance_changes_report_conclusion(self):
        for resistance in (20, 1000):
            params = dict(oscillator_type=3, transistor="КТ337", quartz_khz=3000,
                          r1_ohm=resistance, r2_ohm=resistance)
            with self.subTest(resistance=resistance):
                model = calculate(params)
                self.assertFalse(model["result"]["r3_omissible"])
                self.assertTrue(any("нагружает контур" in b["text"] for b in model["blocks"]))

    def test_manual_selection_propagates_without_legacy_feedback_fields(self):
        params = dict(oscillator_type="3", transistor="КТ337", quartz_khz=3000, re_ohm=1500,
                      c1_nf=2.2, r1_ohm=10000, r2_ohm=10000)
        r = calculate(params)["result"]
        self.assertAlmostEqual(r["supply_v"], 1.8 + 1500 * (r["ic0_ma"] / 1000 + r["ib0_ua"] / 1e6))
        self.assertAlmostEqual(r["calculated"]["cb_nf"], 220)
        self.assertEqual(r["rdiv_ohm"], 5000)
        for changed in (dict(q=50), dict(r4_ohm=100), dict(peak_ma=16), dict(cb_nf=1)):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                calculate(dict(params, **changed))
