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
            "VT1": "КТ337", "ZQ1": "750 кГц", "X1": "3 контакта",
        })

    def test_ok_recalculated_lines_ballast_and_phase_components(self):
        result = calc_ok(dict(transistor="BLF177", w1_ohm=9.4))
        parts = build_parts("ok", dict(inputs=result["inputs"], result=result))
        self.assertEqual(len({p["ref"] for p in parts}), 24)
        by_ref = {p["ref"]: p for p in parts}
        self.assertEqual(by_ref["TW1"]["value"], result["cable2"] + ", 18,8 Ом")
        self.assertEqual(by_ref["TW2"]["value"], result["cable1"] + ", 9,4 Ом")
        self.assertEqual(by_ref["R2"]["value"], "18,8 Ом")
        self.assertEqual(by_ref["L1"]["value"], f"{result['l_nom_nh']:g} нГн")
        self.assertIn(("L1-L4", "Обмотка фазового контура " + by_ref["L1"]["value"], "4", ""), _parts_rows(parts))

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
                for expected in ("330 нФ", "ЛЭТИ.1234.312.01 ПЭ3", "Иванов А. Б.", "750 кГц", "X1"):
                    self.assertIn(expected, text)
            with ZipFile(word) as z:
                self.assertEqual(sum(n.endswith(".odttf") for n in z.namelist()), 2)
