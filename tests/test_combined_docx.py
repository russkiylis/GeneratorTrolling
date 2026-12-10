import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from pypdf import PdfWriter

from coursecalc import get_coursework_models, get_model, run_cli
from note_contents import cache_contents_pages
from word_section import export_coursework_docx


ROOT = Path(__file__).resolve().parents[1]


class CombinedDocumentTests(unittest.TestCase):
    def test_contents_uses_next_renderer_when_first_produces_no_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tools = [root / executable for executable in ("first", "second")]
            for tool in tools:
                tool.touch()
            target = root / "note.docx"
            document = Document()
            field = document.add_paragraph().add_run("…")
            document.save(target)
            tried = []

            def convert(command, **kwargs):
                tried.append(Path(command[0]))
                if tried[-1] == tools[1].resolve():
                    writer = PdfWriter()
                    for _ in range(2):
                        writer.add_blank_page(595, 842)
                    writer.add_named_destination("GTSection001", page_number=1)
                    writer.write(Path(command[command.index("--outdir") + 1]) / "note.pdf")
                    writer.close()

            def find(executable, path=None):
                return str(root / path) if executable == "soffice" and path else None

            with patch("note_contents.os.get_exec_path", return_value=["first", "second"]), \
                 patch("note_contents.shutil", SimpleNamespace(which=find)), \
                 patch("note_contents.subprocess.run", side_effect=convert):
                self.assertTrue(cache_contents_pages(document, target, {"GTSection001": field}))
            self.assertEqual(tried, [p.resolve() for p in tools])
            self.assertEqual(Document(target).paragraphs[0].text, "2")

    def test_bank_follows_both_arms_unless_power_is_set(self):
        variant = json.loads((ROOT / "Варианты.example.json").read_text(encoding="utf-8"))[2]
        for line in (6.3, 9.4):
            params = {"bkf": variant["bkf"], "ok": dict(variant["ok"], w1_ohm=line)}
            chapters = get_coursework_models(params)
            power = chapters["ok"]["result"]["pair_w"]
            self.assertAlmostEqual(power, 2 * chapters["ok"]["result"]["p1_w"])
            self.assertEqual(chapters["bkf"]["inputs"]["power_w"], power)
            self.assertEqual(chapters["bkf"]["power_source"], "ok")
            params["bkf"] = dict(variant["bkf"], power_w=100)
            bank = get_coursework_models(params)["bkf"]
            self.assertEqual(bank["inputs"]["power_w"], 100)
            self.assertNotIn("power_source", bank)
        standalone = get_coursework_models({"bkf": variant["bkf"], "ssc": variant["params"]})
        self.assertIsNone(standalone["bkf"]["inputs"]["power_w"])

    def test_saved_variant_bank_uses_new_output_stage_in_combined_word(self):
        variant = json.loads((ROOT / "Варианты.example.json").read_text(encoding="utf-8"))[2]
        updated_ok = get_model(dict(variant["ok"], w1_ohm=9.4), "ok")
        self.assertAlmostEqual(updated_ok["result"]["pair_w"], 244.68971, places=5)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "bank.json"
            args = SimpleNamespace(section="bkf", input=None, variant=int(variant["variant"]),
                                   group=variant["group"], power_w=None, load_ohm=None, out=target)
            with patch("coursecalc.variants", return_value=[variant]), patch("builtins.print"):
                run_cli(args)
            bank = json.loads(target.read_text(encoding="utf-8"))
            self.assertAlmostEqual(bank["inputs"]["power_w"], 350.85765, places=5)
            self.assertEqual(bank["power_source"], "ok")
            bank["blocks"].insert(1, {"type": "paragraph", "text": "Сохранённое введение к БКФ."})
            target = Path(directory) / "course.docx"
            export_coursework_docx({"bkf": bank, "ok": updated_ok}, target)
            doc = Document(target)
            self.assertTrue(any(p.text == "Сохранённое введение к БКФ." for p in doc.paragraphs))
            self.assertTrue(any("244,69 Вт" in p.text for p in doc.paragraphs))
            equations = ["".join(eq.itertext()) for eq in doc.element.xpath(".//m:oMath")]
            self.assertTrue(any("244,69" in eq and "кВ·А" in eq for eq in equations))
            self.assertFalse(any("350,858" in eq for eq in equations))

    def test_output_stage_stays_between_oscillator_and_synth_in_full_document(self):
        variant = json.loads((ROOT / "Варианты.example.json").read_text(encoding="utf-8"))[2]
        chapters = {key: get_model(variant[key if key != "ssc" else "params"], key)
                    for key in ("bkf", "ssc", "ok", "ag")}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "four-chapters.docx"
            export_coursework_docx(chapters, path, student={"name": "Пример И. И.", "group": "0000",
                                                           "variant": "3", "year": "2026"})
            doc = Document(path)
            headings = [p.text for p in doc.paragraphs if p.style.name == "Lab Heading1"]
            calculations = [f"{i}. " + chapters[key]["blocks"][0]["text"]
                            for i, key in enumerate(("ag", "ok", "ssc", "bkf"), 1)]
            self.assertEqual(headings, ["Аннотация", "Введение", "Структурная схема радиопередающего устройства",
                                        *calculations, "Заключение", "Список литературы"])
            self.assertTrue(doc.sections[0].different_first_page_header_footer)
            body = "\n".join(p.text for p in doc.paragraphs)
            for value in ("Пример И. И.", "0000", "Summary", "Содержание", "Шахгильдян", "КТ337"):
                self.assertIn(value, body)
            self.assertEqual(len(doc.element.xpath(".//w:hyperlink[starts-with(@w:anchor,'GTSection')]")),
                             len(doc.element.xpath(".//w:bookmarkStart[starts-with(@w:name,'GTSection')]")))
            self.assertTrue(doc.element.xpath(".//w:instrText[contains(text(),'PAGEREF')]"))
            expected_figures = [b for model in chapters.values() for b in model["blocks"]
                                if b["type"] == "figure"]
            self.assertEqual(len(doc.inline_shapes), len(expected_figures) + 1)
            captions = [p.text.split()[1] for p in doc.paragraphs if p.text.startswith("Рисунок ")]
            self.assertEqual(captions, [str(i + 1) for i in range(len(doc.inline_shapes))])
            self.assertTrue(doc.element.xpath(".//m:f"))
            phase_tables = [table for table in doc.tables
                            if any(cell.text == "0,548" for row in table.rows for cell in row.cells)]
            self.assertEqual(len(phase_tables), 1)
            self.assertEqual(len(phase_tables[0].rows), 5)
            with ZipFile(path) as archive:
                pictures = [archive.read(item) for item in archive.namelist() if item.startswith("word/media/")]
            self.assertTrue((ROOT / "assets" / "ok_stage.png").read_bytes() in pictures)

    def test_ag_as_first_chapter_with_shared_numbering(self):
        variant = json.loads((ROOT / "Варианты.example.json").read_text(encoding="utf-8"))[2]
        oscillator = get_model(variant["ag"], "ag")
        synth = get_model(variant["params"], "ssc")
        bank = get_model(variant["bkf"], "bkf")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "course.docx"
            export_coursework_docx({"bkf": bank, "ag": oscillator, "ssc": synth}, path)
            document = Document(path)
            paragraphs = [p.text for p in document.paragraphs]
            chapters = [p for p in paragraphs if p.startswith(("1. ", "3. ", "4. "))]
            expected = [f"{n}. " + m["blocks"][0]["text"]
                        for n, m in ((1, oscillator), (3, synth), (4, bank))]
            self.assertEqual(chapters, expected)
            captions = [p.split()[1] for p in paragraphs if p.startswith("Рисунок ")]
            self.assertEqual(captions, [str(i) for i in range(1, len(document.inline_shapes) + 1)])
            formula_count = sum(block["type"] == "formula" for model in (oscillator, synth, bank)
                                for block in model["blocks"])
            self.assertEqual(len(document.element.xpath(".//m:oMathPara/m:oMath")), formula_count)
            inline = document.element.xpath(".//w:p/m:oMath")
            self.assertEqual(len(inline), 1)
            self.assertEqual(document.element.xpath(".//w:p/m:oMath/m:sSub/m:e//m:t/text()"), ["C"])
            self.assertEqual(document.element.xpath(".//w:p/m:oMath/m:sSub/m:sub//m:t/text()"), ["бл1"])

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
