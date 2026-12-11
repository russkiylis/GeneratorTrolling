import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from pypdf import PdfReader

from ag import calculate
from ok_calc import calc_ok
from schematic_parts import _parts_rows, build_parts, write_parts


class SchematicPartsTests(unittest.TestCase):
    def test_ag_manual_nominals_follow_drawing_positions(self):
        model = calculate(dict(transistor="КТ337", quartz_khz=750, cb1_nf=390, c2_nf=15,
                               cb2_nf=2200, c1_nf=2.7, ce_nf=56, cc_nf=330, lk_uh=33,
                               l0_uh=5100, r1_ohm=43000, r2_ohm=33000, re_ohm=3900, r4_ohm=470))
        values = {p["ref"]: p["value"] for p in build_parts("ag", model)}
        self.assertEqual(values, {
            "C1": "390 нФ", "C2": "15 нФ", "C3": "2,2 мкФ", "C4": "2,7 нФ",
            "C5": "56 нФ", "C6": "330 нФ", "L1": "33 мкГн", "L2": "5,1 мГн",
            "R1": "43 кОм", "R2": "33 кОм", "R3": "3,9 кОм", "R4": "470 Ом",
            "VT1": "КТ337", "ZQ1": "750 кГц",
        })

    def test_ok_recalculated_lines_ballast_and_phase_components(self):
        result = calc_ok(dict(transistor="BLF177", w1_ohm=9.4))
        parts = build_parts("ok", dict(inputs=result["inputs"], result=result))
        self.assertEqual(len({p["ref"] for p in parts}), 21)
        by_ref = {p["ref"]: p for p in parts}
        self.assertEqual(by_ref["TW1"]["value"], result["cable2"] + ", 18,8 Ом")
        self.assertEqual(by_ref["TW2"]["value"], result["cable1"] + ", 9,4 Ом")
        self.assertEqual(by_ref["R2"]["value"], "18,8 Ом")
        self.assertEqual(by_ref["L1"]["value"], f"{result['l_nom_nh']:g} нГн")
        self.assertIn(("L1-L4", by_ref["L1"]["name"], "4", ""), _parts_rows(parts))
        self.assertIn(by_ref["L1"]["value"], by_ref["L1"]["name"])

    def test_complete_catalog_profiles_list_only_circuit_parts(self):
        from coursecalc import get_schematic_models
        path = Path(__file__).resolve().parents[1] / "Варианты.example.json"
        for row in json.loads(path.read_text(encoding="utf-8")):
            if not all(row.get(key) for key in ("ag", "ok", "params", "bkf")):
                continue
            sections = {k: row["params" if k == "ssc" else k] for k in ("ag", "ok", "ssc", "bkf")}
            models = get_schematic_models(sections)
            for unit in ("ag", "ok"):
                parts = build_parts(unit, models[unit])
                rows = _parts_rows(parts)
                if unit == "ag":
                    expected_count = 13 if row["ag"].get("oscillator_type") == 1 else 14
                else:
                    expected_count = {"BLF177": 21, "2Т950Б": 20, "2Т971А": 24, "2Т930Б": 24}[row["ok"]["transistor"]]
                self.assertEqual(len(parts), expected_count)
                self.assertFalse(any(p["ref"].startswith("X") for p in parts))
                self.assertNotIn("Соединители", [r[1] for r in rows])
                for p in parts:
                    with self.subTest(profile=row["variant"], unit=unit, ref=p["ref"]):
                        self.assertTrue(p["name"].strip())
                        self.assertNotIn(p["name"], ("Конденсатор " + p["value"], "Резистор " + p["value"],
                                                     "Катушка индуктивности " + p["value"],
                                                     "Дроссель " + p["value"], "Соединитель " + p["value"]))
                        self.assertIn(p["name"], [name for refs, name, qty, remark in rows if refs])
                self.assertEqual(sum(int(qty) for _, _, qty, _ in rows if qty), len(parts))

    def test_catalog_numbers_follow_manual_values_and_circuit_roles(self):
        model = calculate(dict(transistor="КТ337", quartz_khz=750, lk_uh=27, cc_nf=123.456))
        parts = {p["ref"]: p for p in build_parts("ag", model)}
        self.assertIn("8250-270K-RC", parts["L1"]["name"])
        self.assertIn("123,456 нФ", parts["C6"]["name"])
        self.assertIn("подбора", parts["C6"]["name"])
        for device, expected_series, expected_resistor in (
            ("2Т950Б", "К10-79", "9,4 Ом"), ("BLF177", "К10-67б", "19 Ом"),
        ):
            with self.subTest(device=device):
                r = calc_ok(dict(transistor=device))
                parts = {p["ref"]: p for p in build_parts("ok", dict(inputs=r["inputs"], result=r))}
                self.assertIn(expected_series, parts["C8"]["name"])
                self.assertIn(expected_resistor, parts["R1"]["name"])
                self.assertIn("на заказ", parts["R1"]["name"])
                self.assertNotEqual(parts["TW1"]["name"], parts["TW2"]["name"])

    def test_remark_column_is_empty_for_both_parts_lists(self):
        oscillator = calculate(dict(transistor="КТ337", quartz_khz=750))
        stage = calc_ok(dict(transistor="BLF177"))
        for unit, model in (("ag", oscillator), ("ok", dict(inputs=stage["inputs"], result=stage))):
            with self.subTest(unit=unit):
                parts = build_parts(unit, model)
                rows = _parts_rows(parts)
                self.assertTrue(all(remark == "" for _, _, _, remark in rows))
                self.assertEqual(sum(int(qty) for _, _, qty, _ in rows if qty), len(parts))

    def test_printable_list_contains_selected_nominals_and_stamp(self):
        model = calculate(dict(transistor="КТ337", quartz_khz=750, cc_nf=330))
        parts = build_parts("ag", model)
        stamp = dict(code="ЛЭТИ.1234.312.01 Э3", student="Иванов А. Б.", teacher="Петров В. Д.", group="1234")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            write_parts("ag", folder, parts, stamp)
            pdf = PdfReader(folder / "АГ — перечень элементов.pdf")
            self.assertEqual(len(pdf.pages), 1)
            printed = pdf.pages[0].extract_text()
            word = folder / "АГ — перечень элементов.docx"
            editable = "".join(Document(word)._element.xpath("//w:t/text()"))
            for text in (printed, editable):
                self.assertNotIn("X1", text)
                self.assertNotIn("Клеммник", text)
                for expected in ("330 нФ", "ЛЭТИ.1234.312.01 ПЭ3", "Иванов А. Б.", "750 кГц", "ZQ1"):
                    self.assertIn(expected, text)
            with ZipFile(word) as z:
                self.assertEqual(sum(n.endswith(".odttf") for n in z.namelist()), 2)
