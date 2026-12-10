"""Проверка готового комплекта на границе между расчётом, KiCad и PDF."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from docx import Document
from pypdf import PdfReader

from coursecalc import get_schematic_models
from schematics import write_schematics


class SchematicExportTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / 'Варианты.example.json'
        example = json.loads(path.read_text(encoding='utf-8'))[2]
        self.sections = {k: example['params' if k == 'ssc' else k] for k in ('ag', 'ok', 'ssc', 'bkf')}
        self.student = {'name': 'Иванов И. И.', 'group': '0000', 'variant': '3'}

    def test_recalculated_drawings_word_lists_and_four_sheet_pdf(self):
        # Сохранённая глава может содержать уже устаревшие результаты.
        self.sections['ag'] = dict(section='ag', inputs=dict(self.sections['ag'], cc_nf=330),
                                   result={'nominals': {'cc_nf': 123456}})
        self.sections['ok']['w1_ohm'] = 9.4
        models = get_schematic_models(self.sections)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'output.zip'
            write_schematics(models, self.student, path)
            with ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
                merged = PdfReader(BytesIO(archive.read('Схемы АГ и ОК с перечнями.pdf')))
                self.assertEqual(len(merged.pages), 4)
                expected = [('АГ', '01', '330 нФ'), ('ОК', '02', 'РП-9-7-11, 9,4 Ом')]
                for index, (unit, document_id, value) in enumerate(expected):
                    base = f'ЛЭТИ.0000.003.{document_id}'
                    drawing = archive.read(f'{unit}/{unit}.kicad_sch').decode('utf-8')
                    for token in (value, base + ' Э3', self.student['name']):
                        self.assertIn(token, drawing)
                    self.assertNotIn('@@', drawing)
                    self.assertIn(base + ' Э3', merged.pages[2 * index].extract_text())
                    printed_parts = merged.pages[2 * index + 1].extract_text()
                    docx_data = archive.read(f'{unit}/{unit} — перечень элементов.docx')
                    word_parts = ''.join(Document(BytesIO(docx_data))._element.xpath('//w:t/text()'))
                    for text in (word_parts, printed_parts):
                        self.assertIn(base + ' ПЭ3', text)
                        self.assertIn(value, text)
                    self.assertIn(f'{unit}/{unit}.kicad_pro', archive.namelist())

    def test_unsupported_topology_preserves_existing_archive(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'output.zip'
            path.write_bytes(b'existing')
            altered = deepcopy(self.sections)
            altered['bkf']['filter_order'] = 5
            with self.assertRaisesRegex(ValueError, 'третьего порядка'):
                write_schematics(get_schematic_models(altered), self.student, path)
            self.assertEqual(path.read_bytes(), b'existing')
