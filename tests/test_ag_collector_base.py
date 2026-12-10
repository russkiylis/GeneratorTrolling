import unittest

from ag import calculate, collector_base_choices


class CollectorBaseOscillatorTests(unittest.TestCase):
    def setUp(self):
        self.inputs = dict(oscillator_type=1, transistor="КТ326", quartz_khz=1000,
                           **collector_base_choices("КТ326", 1000))

    def test_reference_design_clock_crystal_bias_and_parts(self):
        model = calculate(self.inputs)
        r = model["result"]
        self.assertEqual(model["inputs"]["quartz_khz"], 1000)
        self.assertEqual((r["resonance_khz"], r["rq_ohm"], r["quartz_q"], r["c0_pf"]),
                         (999.985, 170, 50000, 6))
        self.assertEqual((r["polarity"],r["ic_limit_ma"],r["pc_limit_mw"]), ("p–n–p", 50, 200))
        for key, value in {"s0": .0803571, "s1": .0313391, "fs_mhz": 70, "detuning": 1.50002,
                           "uk_v": .294814, "ukgr_v": 4.3, "supply_v": 6.2446,
                           "p0_mw": 7.722, "pc_mw": 7.522}.items():
            with self.subTest(key=key):
                self.assertAlmostEqual(r[key], value, places=5)
        self.assertAlmostEqual(r["x3_ohm"], 106.432, places=3)
        self.assertAlmostEqual(r["zeq_ohm"], 104.101, places=2)
        self.assertAlmostEqual(r["calculated"]["c3_nf"], 1.49536, places=5)
        self.assertAlmostEqual(r["calculated"]["r1_ohm"], 8686.976, places=3)
        self.assertAlmostEqual(r["calculated"]["r2_ohm"], 5066.238, places=2)
        self.assertEqual(r["nominals"], dict(re_ohm=1000, r1_ohm=8200, r2_ohm=5600, r3_ohm=100,
                                            ldr_uh=390, c1_nf=1.8, c2_nf=3.3, c3_nf=1.3,
                                            ce_nf=150, cb_nf=330, cc_nf=33))
        self.assertEqual([b["key"] for b in model["blocks"] if b["type"] == "figure"], ["ag_collector_base"])
        self.assertEqual(len([b for b in model["blocks"] if b.get("level") == 2]), 4)

    def test_changes_follow_user_choices(self):
        old = calculate(self.inputs)["result"]
        changed = calculate(dict(self.inputs, rd_ohm=3500, c2_nf=3.9, load_ohm=1000))["result"]
        self.assertAlmostEqual(changed["calculated"]["r1_ohm"]/old["calculated"]["r1_ohm"], 3500/3200)
        self.assertEqual(changed["nominals"]["cb_nf"], 390)
        self.assertAlmostEqual(changed["calculated"]["cc_nf"], old["calculated"]["cc_nf"] / 2)
        with self.assertRaisesRegex(ValueError, "Выбери Rд"):
            calculate(dict(self.inputs, rd_ohm=4000))
        with self.assertRaisesRegex(ValueError, "требуемой расстройкой"):
            calculate(dict(self.inputs, quartz_khz=999.985))
        with self.assertRaisesRegex(ValueError, "X₃"):
            calculate(dict(self.inputs, peak_ma=1))

    def test_accepted_one_mhz_other_transistor(self):
        # Струлёв: 1 МГц, 8 мА, делитель 2 кОм, Rэ = 680 Ом.
        data = calculate(dict(oscillator_type=1, transistor="КТ324", quartz_khz=1000,
                              peak_ma=8, re_factor=70, re_ohm=680, rd_ohm=2000))["result"]
        self.assertAlmostEqual(data["fs_mhz"], 86.6667, places=3)
        self.assertAlmostEqual(data["supply_v"], 4.5947, places=3)
        self.assertAlmostEqual(data["p0_mw"], 6.864)
        self.assertAlmostEqual(data["calculated"]["r1_ohm"], 4299, delta=2)
        self.assertEqual(data["polarity"], "n–p–n")
