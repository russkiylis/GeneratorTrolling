import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from docx import Document

from coursecalc import get_model
from word_section import export_coursework_docx


ROOT = Path(__file__).resolve().parents[1]


class CombinedDocumentTests(unittest.TestCase):
    def test_combined_word_contains_both_fifth_order_capacitor_calculations(self):
        variant = json.loads((ROOT / "Варианты.example.json").read_text(encoding="utf-8"))[1]
        bank = get_model(dict(variant["bkf"], lower_mhz=5, upper_mhz=30, branch=2,
                              load_ohm=75, power_w=90.412), "bkf")
        self.assertEqual(bank["inputs"]["filter_order"], 5)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "combined.docx"
            export_coursework_docx({"ssc": get_model(variant["params"]), "bkf": bank}, target)
            document = Document(target)
            equations = ["".join(math.itertext()) for math in document.element.xpath(".//m:oMath")]
            for value in ("32,756", "442,49", "621,98", "1,27208", "0,326", "0,459"):
                self.assertTrue(any(value in eq for eq in equations), f"В формулах Word отсутствует {value}")
            for nominal in ("430 пФ", "620 пФ"):
                self.assertTrue(any(nominal in p.text for p in document.paragraphs), nominal)
            self.assertEqual(len(document.inline_shapes), 4)

    def test_combines_saved_chapters_in_order_and_keeps_native_content(self):
        variant = json.loads((ROOT / "Варианты.example.json").read_text(encoding="utf-8"))[0]
        synth = get_model(variant["params"], "ssc")
        synth.pop("section", None)  # Older saved synth chapters have no section key.
        synth["blocks"].insert(1, {"type": "paragraph", "text": "Сохранённое пояснение к ССЧ."})
        bank = get_model(variant["bkf"], "bkf")
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for key, model in [("ssc", synth), ("bkf", bank)]:
                (folder / f"{key}.json").write_text(json.dumps(model), encoding="utf-8")
            target = folder / "Курсовая.docx"
            command = [sys.executable, str(ROOT / "coursecalc.py"), "combine",
                       "--ssc", str(folder / "ssc.json"), "--bkf", str(folder / "bkf.json"),
                       "--out", str(target)]
            subprocess.run(command, check=True, capture_output=True)
            document = Document(target)
            paragraphs = [p.text for p in document.paragraphs]
            self.assertEqual(paragraphs[0], "3. " + synth["blocks"][0]["text"])
            self.assertEqual(paragraphs[1], "Сохранённое пояснение к ССЧ.")
            start = paragraphs.index("4. " + bank["blocks"][0]["text"])
            self.assertTrue(document.paragraphs[start].paragraph_format.page_break_before)
            self.assertEqual([p.split()[1] for p in paragraphs if p.startswith("Рисунок ")],
                             ["1", "2", "3", "4"])
            self.assertEqual(len(document.inline_shapes), 4)
            self.assertEqual(len(document.tables), 2)
            expected = sum(b["type"] == "formula" for b in synth["blocks"] + bank["blocks"])
            self.assertEqual(len(document.element.xpath(".//m:oMath")), expected)
            with ZipFile(target) as archive:
                self.assertIsNone(archive.testzip())
