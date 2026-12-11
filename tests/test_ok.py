import json
import math
import unittest

from coursecalc import get_model
from ok_calc import calc_ok, default_inputs, options


class OutputStageTests(unittest.TestCase):
    def test_blf177_reference_workbook_and_accepted_phase_formulas(self):
        data = calc_ok(default_inputs())
        self.assertIsNone(data["sgr_ref"])
        self.assertEqual(data["sgr"], 1 / data["ron_ohm"])
        expected = {
            "pd_allow_w": 125, "im_heat_a": 26.44115, "im_pre_a": 16,
            "r_heat_ohm": 3.38198, "r_pre_ohm": 5.85,
            "u0_pre_v": 3.2, "uc_pre_v": 46.8, "i1_pre_a": 8,
            "im_a": 14.925373, "uc_v": 47.014925, "p1_w": 175.428826,
            "pair_w": 350.857652, "eta_pct": 73.850872, "ri1_ohm": 11.05991,
            "cin_pf": 668.194473, "ws_mrad_s": 181.862257,
            "rbal_calc_ohm": 20.102946, "rbal_ohm": 19, "f_phase_mhz": 21.160995,
            "c0_pf": 108.462847, "l_nh": 120.609102, "m_nh": 31.149463,
            "pin_w": 0.37572945, "kp": 466.901988,
        }
        for key, value in expected.items():
            with self.subTest(key=key):
                self.assertAlmostEqual(data[key], value, delta=0.00002)
        self.assertEqual(data["w2_ohm"], data["rbal_ohm"])
        self.assertTrue(data["line_recalculated"])
        self.assertEqual(data["output_connection"], "tdl2")
        self.assertEqual(data["stage_figure"], "ok_stage")
        self.assertFalse(data["warnings"])
        self.assertEqual((data["c0_nom_pf"], data["l_nom_nh"]), (110, 120))
        self.assertEqual([data[k] for k in ("lr2_uh","cr2_nf","cr1_nf","cbl_nf")],
                         [6.8, 110, 56, 6.8])
        self.assertAlmostEqual(data["i0_a"], data["im_a"] / math.pi)
        json.dumps(data, allow_nan=False)

    def test_sd3931_sample_uses_formula_without_printed_addition_error(self):
        data = calc_ok({"transistor": "SD3931"})
        self.assertEqual(data["inputs"]["case_c"], 70)
        self.assertEqual((data["sgr_ref"], data["sgr"], data["im_pre_a"]), (3.5, 3.5, 7.5))
        self.assertAlmostEqual(data["r_pre_ohm"], 26.095, places=3)
        self.assertAlmostEqual(data["pair_w"], 258.722, places=3)
        # На с. 16 в исходнике 500 + 6*(1+30,305) ошибочно даёт 600,833 пФ.
        self.assertAlmostEqual(data["cin_pf"], 687.833, places=3)
        self.assertAlmostEqual(data["rbal_calc_ohm"], 16.428, places=3)
        self.assertFalse(data["line_matches"])
        self.assertEqual(data["output_connection"], "direct")
        self.assertEqual(data["stage_figure"], "ok_stage")
        self.assertEqual(data["w2_ohm"], 12.5)
        self.assertGreater(data["f_phase_mhz"], data["inputs"]["upper_mhz"])
        self.assertFalse(data["warnings"])

    def test_user_choices_recalculate_all_dependents(self):
        half_frequency = calc_ok({"lower_mhz": 1.25})
        ref = calc_ok({})
        self.assertAlmostEqual(half_frequency["lr2_min_uh"], 2*ref["lr2_min_uh"])
        self.assertGreater(half_frequency["lr2_uh"], ref["lr2_uh"])
        self.assertAlmostEqual(half_frequency["cbl_min_nf"],
                               1000 / (half_frequency["wn_mrad_s"]**2 * half_frequency["lr2_uh"]))
        other_fdr = calc_ok({"load_ohm": 75})
        self.assertAlmostEqual(other_fdr["n_out"]**2 * other_fdr["drain_pair_ohm"], 75)
        self.assertEqual(other_fdr["p1_w"], ref["p1_w"])
        self.assertEqual(other_fdr["output_connection"], "cell")
        self.assertEqual(other_fdr["stage_figure"], "ok_stage")
        self.assertTrue(other_fdr["warnings"])
        changed = calc_ok({"ripple_db": "0,1"})
        self.assertFalse(changed["line_matches"])
        self.assertAlmostEqual(changed["l_nh"], 52.202693, places=4)
        self.assertAlmostEqual(changed["pin_w"], changed["uin_v"]**2 / (2*changed["w2_ohm"]))
        self.assertAlmostEqual(changed["w_phase_mrad_s"] * changed["cin_pf"] * changed["w2_ohm"],
                               2e6 * changed["b2"])

    def test_explicit_previous_line_matches_to_catalogue_precision(self):
        model = get_model(dict(default_inputs(), w1_ohm=9.4), "ok")
        data = model["result"]
        self.assertEqual(data["w2_ohm"], 18.8)
        self.assertTrue(data["line_matches"])
        self.assertTrue(data["line_recalculated"])
        excel_c53 = 2e6 * data["b2"] / (data["w2_ohm"] * data["cin_pf"])
        self.assertAlmostEqual(data["w_phase_mrad_s"], excel_c53)
        self.assertAlmostEqual(data["pair_w"], 244.68971, places=5)
        self.assertEqual(data["nearest_w1_ohm"], 6.3)
        blocks = model["blocks"]
        line = next(i for i, block in enumerate(blocks) if block["text"].startswith("R_{с} = W_{1}"))
        self.assertNotIn("ближайш", blocks[line - 1]["text"].lower())

    def test_report_uses_selected_line_for_phase_calculation_and_drawing(self):
        for name in ("BLF177", "SD3931"):
            with self.subTest(transistor=name):
                model = get_model(default_inputs(name), "ok")
                blocks = model["blocks"]
                self.assertEqual(blocks[-1]["key"], "ok_stage")
                self.assertNotIn("фидер", " ".join(b["text"] for b in blocks).lower())
                formulae = [block["text"] for block in blocks if block["type"] == "formula"]
                symbols = [formula.partition(" = ")[0] for formula in formulae]
                start = symbols.index("u_{0}")
                self.assertEqual(symbols[start:start+4], ["u_{0}", "U_{с}", "I_{с1}", "R_{с}"])
                self.assertEqual(symbols[-1], "C_{бл}")
                self.assertIn("ω_{в.уточн}", next(eq for eq in formulae if eq.startswith("L = (")))
                self.assertIn("ω_{в.уточн}", symbols)
                self.assertNotIn("f_{в.уточн}", symbols)
                self.assertNotIn("n_{вых}", symbols)

    def test_phase_table_precedes_ballast_and_matches_selected_row(self):
        expected = [(0.1, 0.416, 0.710), (0.25, 0.548, 0.844),
                    (0.5, 0.680, 0.930), (1.0, 0.852, 0.988)]
        for ripple, b1, b2 in expected:
            with self.subTest(ripple=ripple):
                model = get_model(dict(default_inputs(), ripple_db=ripple), "ok")
                self.assertEqual((model["result"]["b1"], model["result"]["b2"]), (b1, b2))
                blocks = model["blocks"]
                table_idx = next(i for i, block in enumerate(blocks)
                                 if block["type"] == "table" and len(block["columns"]) == 3)
                rows = [tuple(float(cell.replace(",", ".")) for cell in row)
                        for row in blocks[table_idx]["rows"]]
                self.assertEqual(rows, expected)
                ballast_idx = next(i for i, block in enumerate(blocks)
                                   if block["text"].startswith("R_{бал.расч} = "))
                self.assertLess(table_idx, ballast_idx)

    def test_specified_bipolar_output_power_uses_low_current_root_then_cable(self):
        v = {"transistor": "2Т930Б", "power_w": 60, "lower_mhz": 2.5, "upper_mhz": 30}
        model = get_model(v, "ok")
        r = model["result"]
        self.assertEqual(options()["target_transistors"], ["2Т930Б"])
        self.assertEqual(r["design_p1_w"], 36)
        self.assertEqual(r["max_pair_w"], 78)
        self.assertAlmostEqual(r["im_pre_a"], 6.64244025)
        self.assertAlmostEqual(r["r_pre_ohm"], 6.52735412)
        self.assertEqual(r["nearest_w1_ohm"], 6.3)
        self.assertAlmostEqual(r["pair_w"], 73.88815913)
        self.assertAlmostEqual(r["eta_pct"], 67.78093739)
        self.assertEqual(r["output_connection"], "tdl2")
        self.assertEqual((r["rbal_ohm"], r["w2_ohm"]), (25, 25))
        self.assertEqual((r["ckor_nom_pf"], r["rkor_nom_ohm"]), (430, 82))
        self.assertAlmostEqual(r["kp"], 17.66783262)
        self.assertNotIn("im_heat_a", r)
        self.assertTrue(any(b.get("key") == "ok_bjt_input_r" for b in model["blocks"]))

    def test_target_power_reserve_and_physical_limits(self):
        for watts, expected_error in ((50, "с учётом запаса"), (65, "с учётом запаса"),
                                      (180, "Одна ячейка")):
            with self.subTest(watts=watts), self.assertRaisesRegex(ValueError, expected_error):
                calc_ok({"transistor": "2Т930Б", "power_w": watts})
        result = calc_ok({"transistor": "2Т930Б", "power_w": 72, "w1_ohm": 4.7})
        self.assertAlmostEqual(result["design_p1_w"], 43.2)
        self.assertAlmostEqual(result["pair_w"], 90.4124346)
        self.assertGreaterEqual(result["pair_w"], 1.2 * 72)

    def test_unsupported_or_unsafe_inputs_do_not_produce_report(self):
        for params, msg in [
            ({"transistor": "VRF152"}, "транзистора"), ({"power_w": 161}, "Проверь поля"),
            ({"ripple_db": 0.27}, "таблицы"), ({"w1_ohm": 4.7}, "превышает"),
            ({"li0_nh": 2}, "коррекци"), ({"upper_mhz": 27}, "разные входные цепи"),
            ({"lower_mhz": 30}, "Верхняя частота"), ({"li0_nh": 2.1}, "1 до 2"),
            ({"case_c": 81}, "60"), ({"load_ohm": True}, "числа"),
            ({"lower_mhz": "nan"}, "числа"), ({"upper_mhz": float("inf")}, "числа"),
            ({"lower_mhz": 1e-320}, "частот"), ({"load_ohm": None}, "числа"),
        ]:
            with self.subTest(params=params), self.assertRaisesRegex(ValueError, msg):
                calc_ok(params)

    def test_bipolar_output_and_input_for_given_transistor(self):
        model = get_model(default_inputs("2Т950Б"), "ok")
        data = model["result"]
        expected = {
            "ec_v": 32.5, "sgr": 1, "pd_allow_w": 57.14285714, "im_pre_a": 11.33809256,
            "r_pre_ohm": 3.7328867, "im_a": 5.70175439, "i1_a": 2.85087719,
            "p1_w": 38.19925362, "pair_w": 76.39850723, "eta_pct": 64.76090119,
            "ri_ohm": 8.03812844, "rin_ohm": 4.7, "lm_nh": 14.30070581,
            "q_in": 1, "ckor_pf": 851.30542496, "uin_v": 14.15584474,
            "pin_w": 10.658933, "kp": 3.58377838,
        }
        for key, value in expected.items():
            with self.subTest(key=key):
                self.assertAlmostEqual(data[key], value, places=6)
        self.assertEqual(data["w2_ohm"], 2 * data["rin_ohm"])
        self.assertEqual(data["arm_from_feeder_ohm"], 75 / 8)
        self.assertAlmostEqual(data["pair_w"] / data["pin_pair_w"], data["kp"])
        self.assertEqual([data[key] for key in ("ckor_nom_pf", "lbal_nom_nh", "cbal_nom_pf",
                                               "lrk_uh", "lrb_uh", "cr_nf", "cbk_nf", "cbb_nf")],
                         [820, 36, 430, 47, 47, 470, 2.2, 2.2])
        self.assertEqual([b["key"] for b in model["blocks"] if b["type"] == "figure"],
                         ["ok_bjt", "ok_bjt_input", "ok_bjt_stage"])
        self.assertNotIn("затвор", " ".join(b["text"] for b in model["blocks"]).lower())
        self.assertFalse(data["warnings"])
        json.dumps(model, allow_nan=False)

    def test_2t971a_corrected_bipolar_cell_and_accepted_ballast_condition(self):
        model = get_model(default_inputs("2Т971А"), "ok")
        data = model["result"]
        self.assertEqual(data["sgr"], 5)
        self.assertAlmostEqual(data["pd_allow_w"], (0.8 * 160 - 60) / 0.60)
        self.assertAlmostEqual(data["im_heat_a"], 33.56346, places=4)
        self.assertAlmostEqual(data["pair_w"], 154.320988, places=5)
        self.assertAlmostEqual(data["eta_pct"], 69.813170, places=5)
        self.assertEqual(data["rbal_ohm"], model["inputs"]["w2_ohm"])
        self.assertEqual(data["rbal_ohm"], 6.3)
        self.assertAlmostEqual(data["q_in"], 1)
        self.assertEqual(data["fbeta_mhz"], 7.8)
        self.assertEqual(data["rkor_nom_ohm"], 10)
        self.assertAlmostEqual(data["crb_min_nf"], 1000 / (math.tau * 2.5 * 6.3))
        self.assertGreaterEqual(data["crb_nf"], 10 * data["crb_min_nf"])
        self.assertAlmostEqual(data["kp"], data["pair_w"] / data["pin_pair_w"])
        self.assertIn("ok_bjt_input_r", [b.get("key") for b in model["blocks"]])
        table = next(b for b in model["blocks"] if b["type"] == "table")
        self.assertEqual([row[1] for row in table["rows"] if "β" in row[0]], ["—"])
        self.assertEqual(data["output_connection"], "cell")
        self.assertTrue(data["warnings"])

        # При иной нижней частоте схема должна следовать той же физической
        # границе, что и формулы. Параллельная цепь исчезает при fн = fβ.
        high = get_model(dict(default_inputs("2Т971А"), lower_mhz=7.8), "ok")
        self.assertIsNone(high["result"]["crb_nf"])
        self.assertIn("ok_bjt_input", [b.get("key") for b in high["blocks"]])
        self.assertNotIn("ok_bjt_input_r", [b.get("key") for b in high["blocks"]])

    def test_bipolar_lower_band_and_admissible_lines(self):
        threshold = options()["uncorrected_min_mhz"]["2Т950Б"]
        self.assertEqual(threshold, 120 / 55)
        for lower, needs_r in ((2, True), (threshold, False), (2.5, False)):
            with self.subTest(lower=lower):
                model = get_model(dict(default_inputs("2Т950Б"), lower_mhz=lower), "ok")
                r = model["result"]
                self.assertEqual(r["rkor_nom_ohm"] is not None, needs_r)
                self.assertEqual(r["crb_nf"] is not None, needs_r)
                if needs_r:
                    self.assertAlmostEqual(r["rkor_ohm"], 135.789709, places=5)
                keys = [b["key"] for b in model["blocks"] if b["type"] == "figure"]
                self.assertEqual("ok_bjt_input_r" in keys, needs_r)
        for invalid, cause in (({"w1_ohm": 6.3}, "60 %"), ({"w2_ohm": 18.8}, "2,5"),
                               ({"w2_ohm": 10}, "волновое сопротивление")):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, cause):
                calc_ok(dict(transistor="2Т950Б", **invalid))

    def test_options_are_independent_and_complete(self):
        config = options()
        defaults = config["defaults_by_transistor"]
        for name in config["transistors"]:
            self.assertEqual(defaults[name], default_inputs(name))
            self.assertEqual(calc_ok(defaults[name])["inputs"], default_inputs(name))
            self.assertIn(defaults[name]["w1_ohm"], config["lines_ohm"])
            if "w2_ohm" in defaults[name]:
                self.assertIn(defaults[name]["w2_ohm"], config["lines_ohm"])
            else:
                self.assertIn(defaults[name]["ripple_db"], config["ripples_db"])
        defaults["BLF177"]["case_c"] = 75
        self.assertEqual(default_inputs("BLF177")["case_c"], 60)


if __name__ == "__main__":
    unittest.main()
