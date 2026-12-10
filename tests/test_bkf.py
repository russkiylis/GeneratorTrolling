import unittest
from xml.etree import ElementTree

from bkf import DEFAULTS, attenuation_db, calculate
from figures import figure_svg


class FilterBankTests(unittest.TestCase):
    def test_fifth_order_reference(self):
        data = calculate(dict(lower_mhz=5, upper_mhz=30, overlap=1.5, branch=2,
                              filter_order=5, load_ohm=75, power_w=90.412))
        r = data["result"]
        central = r["center_capacitor"]
        self.assertEqual(r["count"], 5)
        self.assertAlmostEqual(r["cutoff_mhz"], 10.23836256)
        self.assertAlmostEqual(r["capacitance_pf"], 442.49249, places=5)
        self.assertAlmostEqual(central["capacitance_pf"], 621.98497, places=5)
        self.assertAlmostEqual(r["inductance_uh"], 1.27208299)
        self.assertAlmostEqual(r["attenuation_db"], 32.756424, places=5)
        self.assertEqual(r["attenuation_method"], "leading_term")
        self.assertAlmostEqual(attenuation_db(r["omega_stop"], r["epsilon2"], 5), 25.674265, places=5)
        self.assertAlmostEqual(r["design_reactive_var"], 326.204778, places=5)
        self.assertAlmostEqual(central["design_reactive_var"], 458.526357, places=5)
        self.assertEqual((r["capacitor_pf"], central["capacitor_pf"]), (430, 620))
        for cap in (r, central):
            self.assertIsNone(cap["ratings_ok"])
            self.assertIsNone(cap["capacitor_row"])
        response = ElementTree.fromstring(figure_svg("bkf_response", data))
        self.assertIn("−25,67 дБ", [node.text for node in response.findall(".//{*}text")])
        svg = ElementTree.fromstring(figure_svg("bkf_nominals", data))
        labels = [node.text for node in svg.findall(".//{*}text")]
        for label in ("C₁ = 442,49 пФ", "C₅ = 442,49 пФ", "C₃ = 621,98 пФ",
                      "L₂ = 1,27208 мкГн", "L₄ = 1,27208 мкГн"):
            self.assertIn(label, labels)

    def test_filter_order_validation_and_legacy_inputs(self):
        self.assertEqual(calculate({})["inputs"]["filter_order"], 3)
        self.assertEqual(calculate({"filter_order": "5"})["inputs"]["filter_order"], 5)
        for invalid in (0, 2, 3.5, 4, 7, None):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                calculate({"filter_order": invalid})

    def test_fifth_order_stop_on_passband_edge(self):
        params = dict(lower_mhz=5, upper_mhz=10, branch=1, overlap=2, filter_order=5)
        result = calculate(params)["result"]
        self.assertEqual(result["omega_stop"], 1)
        self.assertAlmostEqual(result["attenuation_db"], 1)
        self.assertAlmostEqual(attenuation_db(1, result["epsilon2"], 5), 1)
        self.assertIsNone(result["center_capacitor"]["design_reactive_var"])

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
                    self.assertIn("0,00342 · (P_{н})/(Вт)", equations[1])
                    self.assertIn("кВ·А", equations[1])
                else:
                    self.assertAlmostEqual(data["result"]["design_reactive_var"], 341.9884)
                    self.assertIn("0,342", equations[1])
                    self.assertIn("кВ·А", equations[1])

    def test_fifth_order_symbolic_power_uses_kva_for_each_capacitor(self):
        data = calculate(dict(DEFAULTS, filter_order=5, power_w=None))
        formulae = [b["text"] for b in data["blocks"] if b["type"] == "formula"]
        for label, coefficient in (("P_{Q1} = P_{Q5}", "0,003608"), ("P_{Q3}", "0,005072")):
            with self.subTest(label=label):
                result = next(line for line in formulae if line.startswith(label + " ≈"))
                self.assertTrue(result.endswith(coefficient + " · (P_{н})/(Вт) кВ·А"))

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
