import unittest

from bkf import DEFAULTS, calculate


class FilterBankTests(unittest.TestCase):
    def test_third_order_at_twenty_mhz(self):
        result = calculate(DEFAULTS)["result"]
        self.assertEqual(result["count"], 6)
        self.assertAlmostEqual(result["overlap_actual"], 2 ** 0.5)
        self.assertAlmostEqual(result["branch_low_mhz"], 10 * 2 ** 0.5)
        self.assertEqual(result["cutoff_mhz"], 20)
        self.assertAlmostEqual(result["harmonic_mhz"], 20 * 2 ** 0.5)
        self.assertAlmostEqual(result["attenuation_db"], 11.44458, places=5)
        self.assertAlmostEqual(result["capacitance_pf"], 322.06594, places=5)
        self.assertAlmostEqual(result["inductance_uh"], 0.39554, places=5)
        self.assertEqual((result["capacitor_row"], result["capacitor_pf"]), (23, 330))

    def test_covering_an_exact_number_of_bands(self):
        params = dict(DEFAULTS, lower_mhz=4, upper_mhz=13.5, overlap=1.5, branch=3)
        exact = calculate(params)["result"]
        self.assertEqual(exact["count"], 3)
        self.assertEqual(exact["cutoff_mhz"], 13.5)
        self.assertEqual(calculate(dict(params, upper_mhz=13.50001))["result"]["count"], 4)

    def test_report_uses_prototype_table_and_both_circuit_diagrams(self):
        blocks = calculate(DEFAULTS)["blocks"]
        self.assertEqual([b["key"] for b in blocks if b["type"] == "figure"],
                         ["bkf_filter", "bkf_nominals"])
        tables = [i for i, b in enumerate(blocks) if b["type"] == "table"]
        self.assertEqual(len(tables), 2)
        i = tables[1]
        self.assertIn("по следующей таблице", blocks[i - 1]["text"])
        self.assertEqual(blocks[i]["rows"][-1], ["1", "0,2589", "2,0236", "0,9941", "2,0236"])

    def test_report_uses_design_capacitance_for_reactive_power(self):
        for power in (None, 100):
            with self.subTest(power=power):
                data = calculate(dict(DEFAULTS, power_w=power))
                blocks = data["blocks"]
                start = next(i for i, b in enumerate(blocks) if b.get("key") == "bkf_nominals")
                equations = [b["text"] for b in blocks[start + 1:] if b["type"] == "formula"]
                self.assertEqual(len(equations), 2)
                self.assertIn("f_{гр,6}", equations[0])
                self.assertIn("322,07", equations[1])
                self.assertIn("330 пФ", blocks[-1]["text"])
                if power is None:
                    self.assertIsNone(data["result"]["design_reactive_var"])
                    self.assertIn("3,42 · (P_{н})/(Вт)", equations[1])
                    self.assertIn("вар", equations[1])
                else:
                    self.assertAlmostEqual(data["result"]["design_reactive_var"], 341.9884)
                    self.assertIn("0,342", equations[1])

    def test_load_and_decimal_power_reach_numeric_substitution(self):
        for impedance, capacitance, nominal in [(50, "322,07", 330), (75, "214,71", 220)]:
            with self.subTest(impedance=impedance):
                data = calculate(dict(DEFAULTS, power_w="113,379", load_ohm=impedance))
                formula = data["blocks"][-2]["text"]
                self.assertIn(f"113,379 · {impedance}", formula)
                self.assertIn(capacitance, formula)
                self.assertIn("0,388", formula)
                self.assertEqual(data["result"]["capacitor_pf"], nominal)
                self.assertAlmostEqual(data["result"]["design_reactive_var"], 387.743028036)

    def test_third_order_published_example_power(self):
        data = calculate(dict(lower_mhz=1.5, upper_mhz=20, overlap=1.7, branch=2,
                              load_ohm=75, power_w=258.722))
        self.assertAlmostEqual(data["result"]["cutoff_mhz"], 4.227, places=3)
        self.assertAlmostEqual(data["result"]["capacitance_pf"], 1016, delta=1)
        self.assertAlmostEqual(data["result"]["design_reactive_var"] / 1000, 0.885, places=3)
        self.assertIn("0,885", data["blocks"][-2]["text"])

    def test_unknown_load_power_and_limits_of_standard_capacitor(self):
        self.assertIsNone(calculate(DEFAULTS)["result"]["ratings_ok"])
        nominal = calculate(dict(DEFAULTS, power_w=100))["result"]
        self.assertAlmostEqual(nominal["voltage_v"], 130)
        self.assertAlmostEqual(nominal["reactive_var"], 350.413, places=2)
        self.assertTrue(nominal["ratings_ok"])
        overloaded = calculate(dict(DEFAULTS, power_w=2400))["result"]
        self.assertLess(overloaded["voltage_v"], overloaded["voltage_limit_v"])
        self.assertGreater(overloaded["reactive_var"], overloaded["reactive_limit_var"])
        self.assertFalse(overloaded["ratings_ok"])


if __name__ == "__main__":
    unittest.main()
