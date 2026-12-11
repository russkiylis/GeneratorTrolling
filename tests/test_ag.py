import math
import unittest

from ag import calculate, feedback_choices, options


class OscillatorTests(unittest.TestCase):
    def test_accepted_type_two_example(self):
        data = calculate({"transistor": "КТ324", "quartz_khz": 6000})
        v, r = data["inputs"], data["result"]
        self.assertEqual(data["section"], "ag")
        self.assertEqual((v["peak_ma"], v["ft_mhz"], v["ek_v"]), (6, 800, 3))
        self.assertEqual((r["alpha0"], r["alpha1"], r["power_mw"]), (0.286, 0.472, 0.2))
        self.assertAlmostEqual(r["peak_limit_ma"], 8.561, delta=.0005)
        self.assertAlmostEqual(r["fs_mhz"], 108.9, delta=.05)
        self.assertAlmostEqual(r["phi_deg"], -3.154, delta=.0005)
        self.assertAlmostEqual(r["ic1_ma"], 2.832)
        self.assertAlmostEqual(r["calculated"]["r4_ohm"], 81.894, places=3)
        self.assertAlmostEqual(r["rem_ohm"], 24.479, places=3)
        self.assertAlmostEqual(r["req_ohm"], 1007, delta=.5)
        self.assertAlmostEqual(r["delta1_sq"], 7.997, delta=.0005)
        self.assertAlmostEqual(r["rcn_ohm"], 761.304, places=3)
        self.assertAlmostEqual(r["uk_v"], 2.156, places=3)
        self.assertAlmostEqual(r["ukgr_v"], 2.8)
        self.assertAlmostEqual(r["p0_mw"], 5.148)
        self.assertAlmostEqual(r["supply_v"], 4.857, delta=.0005)
        self.assertAlmostEqual(r["calculated"]["ce_nf"], 18.97, delta=.005)
        self.assertAlmostEqual(r["calculated"]["cc_nf"], 26.53, delta=.005)
        self.assertAlmostEqual(r["calculated"]["cb1_nf"], 84.42, delta=.005)
        self.assertEqual(r["nominals"], {
            "r4_ohm": 82, "lk_uh": .56, "c1_nf": 1.5, "c2_nf": 16, "l0_uh": 110,
            "re_ohm": 1000, "r1_ohm": 8200, "r2_ohm": 8200, "ce_nf": 22,
            "cb2_nf": 1000, "cc_nf": 22, "cb1_nf": 100,
        })
        self.assertEqual(len([b for b in data["blocks"] if b.get("level") == 2]), 4)

    def test_two_mhz_germanium_feedback_clock_and_editable_preset(self):
        params = dict(transistor="ГТ313", quartz_khz=2000, **feedback_choices("ГТ313", 2000))
        model = calculate(params)
        inputs, result = model["inputs"], model["result"]
        self.assertEqual((inputs["peak_ma"], inputs["ft_mhz"], inputs["ek_v"]), (2.5, 900, 6))
        self.assertEqual((result["rq_ohm"], result["quartz_q"], result["c0_pf"]), (210, 50000, 3.5))
        self.assertAlmostEqual(result["peak_limit_ma"], 2.924, places=3)
        self.assertAlmostEqual(result["uk_v"] / result["ukgr_v"], .3344, places=4)
        self.assertAlmostEqual(result["supply_v"], 7.73745, places=5)
        self.assertEqual(result["nominals"]["cc_nf"], 82)
        self.assertEqual(result["nominals"]["r4_ohm"], 430)
        changed = calculate(dict(params, ek_v=5.5, cc_nf=100))["result"]
        self.assertAlmostEqual(result["supply_v"] - changed["supply_v"], .5)
        self.assertEqual(changed["nominals"]["cc_nf"], 100)
        self.assertEqual(feedback_choices("КТ337", 2000), {})
        self.assertEqual(feedback_choices("ГТ313", 750), {})

    def test_high_resistance_quartz_and_emitter_resistor_choice(self):
        params = {"transistor": "КТ337", "quartz_khz": 750}
        data = calculate(params)
        v, r = data["inputs"], data["result"]
        self.assertEqual((r["rq_ohm"], r["c0_pf"], r["quartz_q"]), (450, 10, 30000))
        self.assertEqual((r["polarity"], v["peak_ma"], v["ek_v"]), ("p–n–p", 1.5, 3))
        self.assertAlmostEqual(r["peak_limit_ma"], 1.99748, places=5)
        self.assertTrue(r["undertension"])
        self.assertAlmostEqual(r["uk_v"], 2.927125, places=6)
        self.assertAlmostEqual(r["ukgr_v"], 2.97)
        self.assertAlmostEqual(r["calculated"]["l0_uh"], 4503.1637, places=4)
        with self.assertRaisesRegex(ValueError, "строго меньше"):
            calculate(dict(params, peak_ma=2))
        # Номинал R4 выбирается из расчёта. Он может превышать 1 кОм.
        changed = calculate(dict(params, r4_ohm=1500, re_ohm=3500, c1_nf=30, load_ohm=500))["result"]
        self.assertAlmostEqual(changed["rem_ohm"], 1500 / (1 + changed["s10"] * 1500))
        self.assertAlmostEqual(changed["supply_v"] - changed["ic0_ma"] / 1000 * 5000,
                               calculate(dict(params, r4_ohm=1500))["inputs"]["ek_v"])
        self.assertEqual(changed["calculated"]["cb1_nf"], 150)
        self.assertGreater(changed["nominals"]["cb1_nf"], 150)
        self.assertAlmostEqual(changed["calculated"]["cc_nf"], r["calculated"]["cc_nf"] / 5)
        self.assertNotEqual(changed["req_ohm"], r["req_ohm"])
        with self.assertRaisesRegex(ValueError, "Cбл1"):
            calculate(dict(params, c1_nf=30, cb1_nf=150))

    def test_manual_angle_voltage_and_strict_current_boundary(self):
        params = {"transistor": "КТ337", "quartz_khz": 750, "theta_deg": 90, "ek_v": "1,8"}
        data = calculate(params)
        r = data["result"]
        self.assertEqual((r["alpha0"], r["alpha1"]), (1 / math.pi, 0.5))
        self.assertEqual(data["inputs"]["ek_v"], 1.8)
        self.assertFalse(r["undertension"])
        with self.assertRaisesRegex(ValueError, "строго меньше"):
            calculate(dict(params, peak_ma=r["peak_limit_ma"]))

    def test_every_tabulated_quartz_and_transistor_available(self):
        opt = options()
        self.assertEqual(len(opt["quartz"]), 20)
        self.assertEqual(len(opt["transistors"]), 8)
        for frequency in opt["quartz"]:
            with self.subTest(frequency=frequency):
                data = calculate({"quartz_khz": frequency})
                self.assertEqual(data["result"]["rq_ohm"], opt["quartz"][frequency]["rq_ohm"])
        for name, row in opt["transistors"].items():
            with self.subTest(name=name):
                data = calculate({"transistor": name, "ft_mhz": row["ft_min_mhz"]})
                self.assertEqual(data["result"]["beta0"], row["beta0"])

    def test_blocking_capacitor_uses_manual_value_or_unrounded_calculation(self):
        # В принятой подстановке 5 × 16,884 ≈ 84,42 нФ. Явно принятые
        # пользователем 16 нФ должны дать именно 80 нФ.
        for params, lower in (({}, 84.417986), ({"c2_nf": 16}, 80), ({"c1_nf": 50}, 250)):
            with self.subTest(params=params):
                r = calculate(params)["result"]
                self.assertAlmostEqual(r["calculated"]["cb1_nf"], lower, places=4)
                large = max(r["nominals"]["c1_nf"], r["nominals"]["c2_nf"])
                self.assertGreater(r["nominals"]["cb1_nf"], 5 * large)
                self.assertGreater(r["nominals"]["cb1_nf"], lower)

    def test_domain_errors_before_export(self):
        for key, value in (("quartz_khz", 725), ("ft_mhz", 20000), ("transistor", "КТ999"),
                           ("q", False), ("peak_ma", "nan"), ("load_ohm", 0), ("tap_ratio", 0.19),
                           ("c1_nf", 1e308), ("ek_v", 99)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                calculate({key: value})
