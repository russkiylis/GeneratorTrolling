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
from schematic_parts import build_parts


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
                    key = 'ag' if unit == 'АГ' else 'ok'
                    actual_parts = build_parts(key, models[key])
                    self.assertGreaterEqual(drawing.count('(property "Наименование"'), len(actual_parts))
                    for part in actual_parts:
                        self.assertIn(part['name'], drawing)
                    self.assertIn(base + ' Э3', merged.pages[2 * index].extract_text())
                    printed_parts = merged.pages[2 * index + 1].extract_text()
                    docx_data = archive.read(f'{unit}/{unit} — перечень элементов.docx')
                    word_parts = ''.join(Document(BytesIO(docx_data))._element.xpath('//w:t/text()'))
                    for text in (word_parts, printed_parts):
                        self.assertIn(base + ' ПЭ3', text)
                        self.assertIn(value, text)
                    self.assertIn(f'{unit}/{unit}.kicad_pro', archive.namelist())

    def test_connector_supply_labels_match_the_transistor_and_printed_sheets(self):
        catalog = Path(__file__).resolve().parents[1] / 'Варианты.example.json'
        rows = json.loads(catalog.read_text(encoding='utf-8'))
        outputs = {'BLF177': '+Ес', '2Т950Б': '+Ек', '2Т971А': '+Ек', '2Т930Б': '+Ек'}
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'drawings.zip'
            for transistor, output_rail in outputs.items():
                row = next(r for r in rows if (r.get('ok') or {}).get('transistor') == transistor)
                sections = {k: row['params' if k == 'ssc' else k] for k in ('ag', 'ok', 'ssc', 'bkf')}
                write_schematics(get_schematic_models(sections), self.student, path)
                with self.subTest(transistor=transistor), ZipFile(path) as archive:
                    combined = PdfReader(BytesIO(archive.read('Схемы АГ и ОК с перечнями.pdf')))
                    for unit, sheet, labels in [('АГ', 0, ('−Еп',)), ('ОК', 2, ('+Есм', output_rail))]:
                        native = archive.read(f'{unit}/{unit}.kicad_sch').decode()
                        library = archive.read(f'{unit}/УГО-{unit}.kicad_sym').decode()
                        separate = PdfReader(BytesIO(archive.read(f'{unit}/{unit}.pdf')))
                        for label in labels:
                            for text in (native, library):
                                self.assertIn(f'(text "{label}"', text)
                                self.assertIn(f'(name "{label}"', text)
                            for page in (separate.pages[0], combined.pages[sheet]):
                                self.assertIn(label, page.extract_text())
                                self.assertNotRegex(page.extract_text(), r'[+−-]\d+(?:[.,]\d+)?\s*В\b')

    def test_unsupported_topology_preserves_existing_archive(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'output.zip'
            path.write_bytes(b'existing')
            altered = deepcopy(self.sections)
            altered['bkf']['filter_order'] = 5
            with self.assertRaisesRegex(ValueError, 'третьего порядка'):
                write_schematics(get_schematic_models(altered), self.student, path)
            self.assertEqual(path.read_bytes(), b'existing')

    def test_tank_and_bipolar_drawings_use_current_nominals(self):
        catalog = Path(__file__).resolve().parents[1] / 'Варианты.example.json'
        row = next(r for r in json.loads(catalog.read_text(encoding='utf-8'))
                   if (r.get('ag') or {}).get('oscillator_type') == 3 and (r.get('ok') or {}).get('transistor') == '2Т950Б')
        sections = {k: row['params' if k == 'ssc' else k] for k in ('ag', 'ok', 'ssc', 'bkf')}
        sections['ag'] = dict(sections['ag'], r0_ohm=3300)
        models = get_schematic_models(sections)
        self.assertAlmostEqual(models['bkf']['inputs']['power_w'], models['ok']['result']['pair_w'])
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'drawings.zip'
            write_schematics(models, self.student, path)
            with ZipFile(path) as archive:
                pdf = PdfReader(BytesIO(archive.read('Схемы АГ и ОК с перечнями.pdf')))
                self.assertEqual(len(pdf.pages), 4)
                for index, (unit, values) in enumerate((
                    ('АГ', ('КТ337', '3 МГц', '3,3 кОм')),
                    ('ОК', ('2Т950Б', '820 пФ', '36 нГн', '9,4 Ом')),
                )):
                    native = archive.read(f'{unit}/{unit}.kicad_sch').decode()
                    pdf_text = pdf.pages[2 * index + 1].extract_text()
                    doc = Document(BytesIO(archive.read(f'{unit}/{unit} — перечень элементов.docx')))
                    text = ''.join(doc._element.xpath('//w:t/text()'))
                    for expected in values:
                        with self.subTest(unit=unit, expected=expected):
                            self.assertIn(expected, native)
                            self.assertIn(expected, text)
                            self.assertIn(expected, pdf_text)
            models['ag'] = get_schematic_models(dict(sections, ag=dict(sections['ag'], r1_ohm=80)))['ag']
            with self.assertRaisesRegex(ValueError, 'нагрузку контура'):
                write_schematics(models, self.student, path)

    def test_type2_germanium_and_specified_power_bipolar(self):
        sections = {
            'ag': dict(oscillator_type=2, transistor='ГТ313', quartz_khz=2000,
                       peak_ma=2.5, ft_mhz=900, ek_v=6, re_factor=75, cc_nf=82),
            'ok': dict(transistor='2Т930Б', lower_mhz=2.5, upper_mhz=30, power_w=60),
            'ssc': dict(quartz_khz=2000, lower_mhz=2.5, upper_mhz=30, order=7, step_khz=2),
            'bkf': dict(lower_mhz=2.5, upper_mhz=30, filter_order=3, overlap=1.3, branch=8),
        }
        models = get_schematic_models(sections)
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / 'drawings.zip'
            write_schematics(models, self.student, target)
            with ZipFile(target) as archive:
                sheets = PdfReader(BytesIO(archive.read('Схемы АГ и ОК с перечнями.pdf'))).pages
                self.assertEqual(len(sheets), 4)
                for i, (unit, expected) in enumerate((
                    ('АГ', ('ГТ313Б', '2 МГц', '4,7 мкГн', '1,8 мГн', '430 Ом')),
                    ('ОК', ('2Т930Б', '430 пФ', '82 Ом', '100 нФ', '68 мкГн', '130 нГн', '25 Ом')),
                )):
                    native = archive.read(f'{unit}/{unit}.kicad_sch').decode()
                    listed = sheets[2 * i + 1].extract_text()
                    for item in expected:
                        with self.subTest(unit=unit, item=item):
                            self.assertIn(item, native)
                            self.assertIn(item, listed)

    def test_crystal_between_collector_and_base_and_corrected_bipolar_stage(self):
        catalog = Path(__file__).resolve().parents[1] / 'Варианты.example.json'
        row = next(r for r in json.loads(catalog.read_text(encoding='utf-8'))
                   if (r.get('ok') or {}).get('transistor') == '2Т971А')
        sections = {k: row['params' if k == 'ssc' else k] for k in ('ag', 'ok', 'ssc', 'bkf')}
        sections['ag'] = dict(sections['ag'], r3_ohm=120)
        models = get_schematic_models(sections)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'drawings.zip'
            write_schematics(models, self.student, path)
            with ZipFile(path) as archive:
                self.assertIsNone(archive.testzip())
                pdf = PdfReader(BytesIO(archive.read('Схемы АГ и ОК с перечнями.pdf')))
                self.assertEqual(len(pdf.pages), 4)
                for index, (name, unit) in enumerate((('АГ', 'ag'), ('ОК', 'ok'))):
                    native = archive.read(f'{name}/{name}.kicad_sch').decode()
                    parts = build_parts(unit, models[unit])
                    by_ref = {p['ref']: p for p in parts}
                    if unit == 'ag':
                        self.assertEqual(by_ref['R3']['value'], '120 Ом')
                        self.assertEqual(by_ref['ZQ1']['value'], '999,985 кГц')
                    else:
                        self.assertEqual(by_ref['R3']['value'], '10 Ом')
                        self.assertEqual(by_ref['C7']['value'], '110 нФ')
                        self.assertEqual(by_ref['C10']['value'], '470 нФ')
                    word = Document(BytesIO(archive.read(f'{name}/{name} — перечень элементов.docx')))
                    printed = pdf.pages[2 * index + 1].extract_text()
                    editable = ''.join(word._element.xpath('//w:t/text()'))
                    for part in parts:
                        with self.subTest(unit=name, ref=part['ref']):
                            self.assertIn(part['name'], native)
                            self.assertIn(part['name'], editable)
                            self.assertIn(part['name'], printed)
