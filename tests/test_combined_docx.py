import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from docx import Document

from coursecalc import get_model


ROOT = Path(__file__).resolve().parents[1]


class CombinedDocumentTests(unittest.TestCase):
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
