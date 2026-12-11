"""Номиналы для Э3 и перечни ПЭ3 опорного генератора и оконечного каскада."""

import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
import re

from parts_passive import passive_designation
from parts_wound import wound_designation
from ssc import _format


_UNIT_NAMES = {"ag": ("АГ", "Опорный кварцевый генератор"), "ok": ("ОК", "Оконечный каскад")}
_GROUPS = {
    "C": "Конденсаторы", "L": "Катушки индуктивности", "R": "Резисторы",
    "VT": "Транзисторы", "ZQ": "Кварцевый резонатор", "TW": "Трансформаторы на длинных линиях",
}


def _qty(value, unit):
    """Сохраняем выбранный номинал, меняя только единицу и запись десятичной дроби."""
    larger = {"пФ": "нФ", "кГц": "МГц", "нФ": "мкФ", "мкГн": "мГн", "Ом": "кОм"}
    if unit in larger and abs(value) >= 1000:
        value /= 1000
        unit = larger[unit]
    return f"{_format(value, 9)} {unit}"


def build_parts(unit, model):
    """Позиции деталей расчётного узла для перечня ПЭ3."""
    inputs, result = model["inputs"], model["result"]
    parts = []

    def add(refs, number_or_value, unit_symbol=None):
        value = _qty(number_or_value, unit_symbol) if unit_symbol else number_or_value
        for ref in refs.split():
            if ref.startswith(("C", "R")):
                name = passive_designation(unit, model, ref, number_or_value, unit_symbol)
            else:
                name = wound_designation(unit, ref, model, value)
            parts.append(dict(ref=ref, name=name, value=value))

    if unit == "ag":
        selected = result["nominals"]
        topology = inputs.get("oscillator_type", 2)
        resistors = ("r1_ohm", "r2_ohm", "re_ohm", "r4_ohm")
        if topology == 1:
            caps = ("cb_nf", "c3_nf", "c2_nf", "ce_nf", "c1_nf", "cc_nf")
            coils = ("ldr_uh",)
            resistors = ("r1_ohm", "r2_ohm", "r3_ohm", "re_ohm")
        elif topology == 3:
            caps = ("cb_nf", "c2_nf", "c1_nf", "cr_nf", "ce_nf", "cc_nf")
            coils = ("ldr_uh", "lk_uh")
            resistors = ("r1_ohm", "r2_ohm", "re_ohm", "r0_ohm")
        else:
            caps = ("cb1_nf", "c2_nf", "cb2_nf", "c1_nf", "ce_nf", "cc_nf")
            coils = ("lk_uh", "l0_uh")
        for i, key in enumerate(caps, 1):
            add(f"C{i}", selected[key], "нФ")
        for i, key in enumerate(coils, 1):
            add(f"L{i}", selected[key], "мкГн")
        for i, key in enumerate(resistors, 1):
            add(f"R{i}", selected[key], "Ом")
        add("VT1", inputs["transistor"])
        add("ZQ1", result.get("resonance_khz", inputs["quartz_khz"]), "кГц")
    elif unit == "ok":
        has_base_correction = result.get("rkor_nom_ohm") is not None
        if "beta0" in result:
            if has_base_correction:
                caps = (("C1 C2", "cbal_nom_pf", "пФ"), ("C3 C4", "ckor_nom_pf", "пФ"),
                        ("C5 C7", "crb_nf", "нФ"), ("C6", "cbb_nf", "нФ"),
                        ("C8", "cbk_nf", "нФ"), ("C9 C10", "cr_nf", "нФ"))
            else:
                caps = (("C1 C2", "ckor_nom_pf", "пФ"), ("C3 C4", "cbal_nom_pf", "пФ"),
                        ("C5", "cbb_nf", "нФ"), ("C6", "cbk_nf", "нФ"), ("C7 C8", "cr_nf", "нФ"))
            add("L1 L2", result["lbal_nom_nh"], "нГн")
            add("L3 L4", result["lrb_uh"], "мкГн")
            add("L5 L6", result["lrk_uh"], "мкГн")
        else:
            caps = (("C1 C2", "cr1_nf", "нФ"), ("C3 C4", "c0_nom_pf", "пФ"),
                    ("C5 C6 C7", "cbl_nf", "нФ"), ("C8 C9", "cr2_nf", "нФ"))
            add("L1 L2 L3 L4", result["l_nom_nh"], "нГн")
            add("L5 L6", result["lr2_uh"], "мкГн")
        for refs, key, measure in caps:
            add(refs, result[key], measure)
        add("R1 R2", result["rbal_ohm"], "Ом")
        if has_base_correction:
            add("R3 R4", result["rkor_nom_ohm"], "Ом")
        add("VT1 VT2", inputs["transistor"])
        add("TW1", f'{result["cable2"]}, {_qty(result["w2_ohm"], "Ом")}')
        add("TW2", f'{result["cable1"]}, {_qty(inputs["w1_ohm"], "Ом")}')
    else:
        raise ValueError("Перечень поддерживает АГ и ОК.")
    return parts


def _parts_rows(parts):
    by_group = defaultdict(dict)
    for part in parts:
        ref = part["ref"]
        prefix = re.fullmatch(r"([A-Z]+)\d+", ref).group(1)
        key = part["name"]
        by_group[prefix].setdefault(key, []).append(ref)
    rows = []
    for prefix, title in _GROUPS.items():
        if prefix not in by_group:
            continue
        rows.append(("", title, "", ""))
        for name, refs in by_group[prefix].items():
            numbers = [int(ref[len(prefix):]) for ref in refs]
            continuous = numbers == list(range(numbers[0], numbers[0] + len(numbers)))
            positions = f"{refs[0]}-{refs[-1]}" if continuous and len(refs) > 2 else ", ".join(refs)
            rows.append((positions, name, str(len(refs)), ""))
    return rows


@dataclass(frozen=True)
class _Box:
    x: float
    y: float
    w: float
    h: float
    text: str = ""
    size: float = 13
    center: bool = True
    italic: bool = True
    vertical: bool = False
    border: bool = True


def _list_layout(unit, parts, stamp):
    """Одна размерная сетка для печатного листа и редактируемой таблицы Word, в миллиметрах."""
    boxes = []
    def cell(x, y, width, height, text="", **style):
        boxes.append(_Box(x, y, width, height, str(text), **style))

    # Боковые графы основного и инвентарного обозначений.
    for y, h, title in ((7, 54, "Перв. примен."), (61, 54, "Справ. №"),
                        (135, 35, "Подп. и дата"), (170, 28, "Инв. № дубл."),
                        (198, 28, "Взам. инв. №"), (226, 35, "Подп. и дата"), (261, 30, "Инв. № подл.")):
        cell(8, y, 5, h, title, size=10, vertical=True)
        cell(13, y, 7, h)
    cell(8, 115, 12, 20, border=False)

    columns = (20, 43, 150, 161, 205)
    for col, title in enumerate(("Поз.\nобозна-\nчение", "Наименование", "Кол.", "Примечание")):
        cell(columns[col], 7, columns[col + 1] - columns[col], 14, title, size=12, italic=False)
    rows = _parts_rows(parts)
    if len(rows) > 28:
        raise ValueError("Число строк превышает вместимость перечня ПЭ3.")
    for index in range(28):
        row = rows[index] if index < len(rows) else ("", "", "", "")
        for col, value in enumerate(row):
            center = col in (0, 2) or (col == 1 and not row[0])
            cell(columns[col], 21 + 8 * index, columns[col + 1] - columns[col], 8,
                 value, size=12 if col == 3 else 15, center=center)
    # Основная надпись ПЭ3. Подписи и даты заполняют при сдаче.
    cols = (20, 29, 39, 60, 75, 85)
    for row in range(3):
        for col, val in enumerate(("Изм.", "Лист", "№ докум.", "Подп.", "Дата")):
            cell(cols[col], 245 + 5 * row, cols[col + 1] - cols[col], 5, val if row == 2 else "", size=9)
    for row, (label, person) in enumerate((("Разраб.", stamp["student"]), ("Провер.", stamp["teacher"]),
                                          ("", ""), ("Н. контр.", ""), ("Утв.", ""))):
        y = 260 + 6.2 * row
        cell(20, y, 19, 6.2, label, size=10, center=False)
        cell(39, y, 21, 6.2, person, size=10, center=False)
        cell(60, y, 15, 6.2)
        cell(75, y, 10, 6.2)
    code = re.sub(r"Э3$", "ПЭ3", stamp["code"])
    cell(85, 245, 120, 15, code, size=19)
    cell(85, 260, 70, 31, _UNIT_NAMES[unit][1] + "\nПеречень элементов", size=15)
    for x, w, label, value in ((155, 18, "Лит.", ""), (173, 15, "Лист", "1"), (188, 17, "Листов", "1")):
        cell(x, 260, w, 6.2, label, size=10)
        cell(x, 266.2, w, 6.2, value, size=12)
    cell(155, 272.4, 50, 18.6, "ЛЭТИ" + (f', гр. {stamp["group"]}' if stamp["group"] else ""), size=14)
    return boxes


_FONT_DIR = Path(__file__).resolve().parent / "assets" / "schematics" / "fonts"
_FAMILY = "LETI Draft A"


def _font_path(italic):
    return _FONT_DIR / ("LETIDraftA-Italic.ttf" if italic else "LETIDraftA-Regular.ttf")


def _font(italic):
    return "PartsListItalic" if italic else "PartsListRegular"


def _font_sizes(boxes):
    """Подобрать размер по реальным метрикам шрифта, в том числе для длинных фамилий."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.units import mm

    for italic in (False, True):
        name = _font(italic)
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(_font_path(italic))))
    sizes = {}
    for box in boxes:
        width = (box.h if box.vertical else box.w) - 2.2
        height = (box.w if box.vertical else box.h) - 0.8
        lines = box.text.split("\n")
        longest = max(pdfmetrics.stringWidth(line, _font(box.italic), box.size) for line in lines)
        fit_width = width * mm / longest if longest else 1
        fit_height = height * mm / (box.size * len(lines))
        sizes[box] = max(1, math.floor(box.size * min(1, fit_width, fit_height) * 2) / 2)
    return sizes


def _write_pdf(path, boxes, sizes, title, author):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.pdfbase import pdfmetrics

    c = Canvas(str(path), pagesize=A4, initialFontName=_font(False))
    c.setTitle(title)
    c.setAuthor(author)
    for box in boxes:
        left, bottom = box.x * mm, A4[1] - (box.y + box.h) * mm
        if box.border:
            c.setLineWidth(0.23 * mm)
            c.rect(left, bottom, box.w * mm, box.h * mm)
        if not box.text:
            continue
        c.saveState()
        c.translate(left, bottom)
        width, height = box.w * mm, box.h * mm
        if box.vertical:
            c.translate(width, 0)
            c.rotate(90)
            width, height = height, width
        size = sizes[box]
        font = _font(box.italic)
        c.setFont(font, size)
        ascent, descent = pdfmetrics.getAscentDescent(font, size)
        lines = box.text.split("\n")
        baseline = (height - ascent - descent + (len(lines) - 1) * size) / 2
        for index, line in enumerate(lines):
            y = baseline - index * size
            if box.center:
                c.drawCentredString(width / 2, y, line)
            else:
                c.drawString(1.1 * mm, y, line)
        c.restoreState()
    c.setLineWidth(0.45 * mm)
    c.rect(20 * mm, A4[1] - 291 * mm, 185 * mm, 284 * mm)
    c.showPage()
    c.save()


def _word_element(parent, local, **attributes):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    child = OxmlElement("w:" + local)
    for name, value in attributes.items():
        child.set(qn("w:" + name), str(value))
    parent.append(child)
    return child


def _twips(mm):
    return round(mm * 1440 / 25.4)


def _write_docx(path, boxes, sizes, title, author):
    """Рисуем ту же сетку настоящей таблицей Word с объединёнными графами."""
    from docx import Document
    from docx.shared import Mm
    from docx.oxml import OxmlElement

    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin, section.right_margin = Mm(8), Mm(5)
    section.top_margin, section.bottom_margin = Mm(7), Mm(4)
    document.core_properties.title = title
    document.core_properties.author = author
    xs = sorted({round(x, 4) for b in boxes for x in (b.x, b.x + b.w)})
    ys = sorted({round(y, 4) for b in boxes for y in (b.y, b.y + b.h)})
    table = OxmlElement("w:tbl")
    document._element.body.insert_element_before(table, "w:sectPr")
    table_pr = _word_element(table, "tblPr")
    _word_element(table_pr, "tblW", w=_twips(xs[-1] - xs[0]), type="dxa")
    _word_element(table_pr, "tblLayout", type="fixed")
    margins = _word_element(table_pr, "tblCellMar")
    for edge in ("top", "left", "bottom", "right"):
        _word_element(margins, edge, w=_twips(0.8) if edge in ("left", "right") else 0, type="dxa")
    grid = _word_element(table, "tblGrid")
    for start, end in zip(xs, xs[1:]):
        _word_element(grid, "gridCol", w=_twips(end) - _twips(start))
    for y, next_y in zip(ys, ys[1:]):
        row = _word_element(table, "tr")
        row_pr = _word_element(row, "trPr")
        _word_element(row_pr, "cantSplit")
        _word_element(row_pr, "trHeight", val=_twips(next_y) - _twips(y), hRule="exact")
        active = sorted((b for b in boxes if round(b.y, 4) <= y < round(b.y + b.h, 4)), key=lambda b: b.x)
        for box in active:
            cell = _word_element(row, "tc")
            pr = _word_element(cell, "tcPr")
            _word_element(pr, "tcW", w=_twips(box.x + box.w) - _twips(box.x), type="dxa")
            span = xs.index(round(box.x + box.w, 4)) - xs.index(box.x)
            if span > 1:
                _word_element(pr, "gridSpan", val=span)
            start = round(box.y, 4) == y
            if not start or round(box.y + box.h, 4) > next_y:
                _word_element(pr, "vMerge", val="restart" if start else "continue")
            border = _word_element(pr, "tcBorders")
            for edge in ("top", "left", "bottom", "right"):
                _word_element(border, edge, val="single" if box.border else "nil", sz="6", color="000000")
            if box.vertical:
                _word_element(pr, "textDirection", val="btLr")
            _word_element(pr, "vAlign", val="center")
            paragraph = _word_element(cell, "p")
            ps = _word_element(paragraph, "pPr")
            sz = sizes[box]
            _word_element(ps, "spacing", before=0, after=0, line=round(sz * 20), lineRule="exact")
            _word_element(ps, "jc", val="center" if box.center else "left")
            if start and box.text:
                run = _word_element(paragraph, "r")
                rs = _word_element(run, "rPr")
                _word_element(rs, "rFonts", ascii=_FAMILY, hAnsi=_FAMILY, eastAsia=_FAMILY, cs=_FAMILY)
                if box.italic:
                    _word_element(rs, "i")
                _word_element(rs, "sz", val=round(sz * 2))
                _word_element(rs, "szCs", val=round(sz * 2))
                for index, text in enumerate(box.text.split("\n")):
                    if index:
                        _word_element(run, "br")
                    _word_element(run, "t").text = text
    _save_embedded(document, path)


def _save_embedded(document, path):
    """Встроить обе свободно распространяемые гарнитуры в OOXML для открытия на другом ПК."""
    from io import BytesIO
    from uuid import uuid4
    from zipfile import ZipFile, ZIP_DEFLATED
    from lxml import etree as et
    from docx.oxml.ns import qn

    stream = BytesIO()
    document.save(stream)
    with ZipFile(stream) as z:
        files = {entry: z.read(entry) for entry in z.namelist()}
    font_table = et.fromstring(files["word/fontTable.xml"])
    font_entry = et.SubElement(font_table, qn("w:font"), {qn("w:name"): _FAMILY})
    relns = "http://schemas.openxmlformats.org/package/2006/relationships"
    rels = et.Element(f"{{{relns}}}Relationships", nsmap={None: relns})
    for italic, face in ((False, "Regular"), (True, "Italic")):
        key = uuid4()
        rid, target = "rId" + face, "fonts/draft-" + face.lower() + ".odttf"
        et.SubElement(font_entry, qn("w:embed" + face), {qn("r:id"): rid, qn("w:fontKey"): f"{{{str(key).upper()}}}"})
        et.SubElement(rels, f"{{{relns}}}Relationship", Id=rid, Target=target,
                      Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/font")
        body = bytearray(_font_path(italic).read_bytes())
        for i in range(32):
            body[i] ^= key.bytes[::-1][i % 16]
        files["word/" + target] = bytes(body)
    types = et.fromstring(files["[Content_Types].xml"])
    et.SubElement(types, "{http://schemas.openxmlformats.org/package/2006/content-types}Default",
                  Extension="odttf", ContentType="application/vnd.openxmlformats-officedocument.obfuscatedFont")
    files["word/_rels/fontTable.xml.rels"] = et.tostring(rels, encoding="utf-8", xml_declaration=True)
    files["word/fontTable.xml"] = et.tostring(font_table, encoding="utf-8", xml_declaration=True)
    files["[Content_Types].xml"] = et.tostring(types, encoding="utf-8", xml_declaration=True)
    with ZipFile(path, "w", ZIP_DEFLATED) as target:
        for name, contents in files.items():
            target.writestr(name, contents)


def write_parts(unit, directory, parts, stamp):
    """Сформировать один ПЭ3 как редактируемый DOCX и отдельный векторный PDF."""
    label, title = _UNIT_NAMES[unit]
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    base = directory / (label + " — перечень элементов")
    boxes = _list_layout(unit, parts, stamp)
    sizes = _font_sizes(boxes)
    title += " — перечень элементов"
    _write_docx(base.with_suffix(".docx"), boxes, sizes, title, stamp["student"])
    _write_pdf(base.with_suffix(".pdf"), boxes, sizes, title, stamp["student"])
