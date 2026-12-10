"""Editable KiCad sheets and offline vector PDF export for the supported AG and OK topology."""

import json
import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from shutil import copyfile

from pypdf import PdfReader, PdfWriter
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


ASSETS = Path(__file__).with_name("assets") / "schematics"
CAD = ASSETS / "cad"
UNITS = {"ag": "АГ", "ok": "ОК"}
SLOT = re.compile(r"@@([A-Z0-9_]+)@@")
REF = re.compile(r"(?:C|L|R|TW|VT|X|ZQ)[0-9]+")
PDF_FONT = "LETI-Draft-A-Italic"


@lru_cache(maxsize=1)
def _drawing_font():
    pdfmetrics.registerFont(TTFont(PDF_FONT, str(ASSETS / "fonts" / "LETIDraftA-Italic.ttf")))
    return PDF_FONT


def _native_project(unit, directory, parts, stamp, template):
    name = UNITS[unit]
    schematic = (CAD / f"{template}.kicad_sch.in").read_text(encoding="utf-8")
    references = {key for key in SLOT.findall(schematic) if REF.fullmatch(key)}
    if references != parts.keys():
        raise ValueError("Позиции перечня не совпадают с шаблоном Э3: " +
                         ", ".join(sorted(references.symmetric_difference(parts))))

    values = dict(parts)
    values.update(CODE=stamp["code"], STUDENT=stamp["student"], TEACHER=stamp["teacher"])
    if unit == "ag":
        values["SUPPLY"] = stamp["supply_label"]
    else:
        values["DRAIN"] = stamp["drain_label"]

    # JSON escaping is also valid for the single-line KiCad S-expression string fields.
    escaped = {key: json.dumps(str(value), ensure_ascii=False)[1:-1] for key, value in values.items()}
    escaped["FONT_BLOCK"] = (CAD / "drawing-fonts.kicad_inc").read_text(encoding="utf-8")
    library = "ok_bjt" if template == "ok_bjt" else unit
    symbols = (CAD / f"{library}.kicad_sym.in").read_text(encoding="utf-8")
    for source, filename in [(schematic, f"{name}.kicad_sch"), (symbols, f"УГО-{name}.kicad_sym")]:
        (directory / filename).write_text(SLOT.sub(lambda token: escaped[token[1]], source), encoding="utf-8")
    copyfile(CAD / f"{unit}.kicad_pro", directory / f"{name}.kicad_pro")
    copyfile(CAD / f"{unit}.sym-lib-table", directory / "sym-lib-table")
    copyfile(CAD / "portrait.kicad_wks", directory / f"Рамка-{name}.kicad_wks")
    copyfile(CAD / "NOTICE.txt", directory / "Лицензия рамки.txt")
    copyfile(ASSETS / "fonts" / "LICENSE", directory / "Лицензия шрифтов.txt")
    copyfile(ASSETS / "fonts" / "README.md", directory / "Происхождение шрифтов.md")


def _print_field(canvas, text, x, y, size, width, *, align="center", angle=0):
    """Print in sheet coordinates (PDF points). Limit long identifiers to their own cell."""
    if not text:
        return
    font = _drawing_font()
    length = pdfmetrics.stringWidth(text, font, size)
    if length > width:
        size *= width / length
    canvas.saveState()
    canvas.translate(x, y)
    if angle:
        canvas.rotate(angle)
    canvas.setFont(font, size)
    if align == "left":
        canvas.drawString(0, 0, text)
    else:
        canvas.drawCentredString(0, 0, text)
    canvas.restoreState()


def _print_sheet(unit, directory, stamp, template):
    # The unfilled vector background is the black-and-white KiCad plot of the checked-in
    # project. Only title-block fields and the connector supply row vary with the calculation.
    background = PdfReader(CAD / f"{template}-frame.pdf")
    writer = PdfWriter()
    page = writer.add_page(background.pages[0])
    stream = BytesIO()
    canvas = Canvas(stream, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))
    _print_field(canvas, stamp["code"], 145 * mm, 142.33, 24.87, 119 * mm)
    _print_field(canvas, stamp["code"], 55 * mm, 812.31, 16.98, 69 * mm, angle=180)
    _print_field(canvas, stamp["student"], 37.5 * mm, 88.83, 12.63, 21.5 * mm, align="left")
    _print_field(canvas, stamp["teacher"], 37.5 * mm, 74.66, 12.63, 21.5 * mm, align="left")
    if unit == "ag":
        _print_field(canvas, stamp["supply_label"], 529.51, 662.25, 12.44, 19 * mm)
    else:
        _print_field(canvas, stamp["drain_label"], 368.00, 729.75, 11.05, 20 * mm)
    canvas.showPage()
    canvas.save()
    stream.seek(0)
    page.merge_page(PdfReader(stream).pages[0])
    writer.add_metadata({"/Title": f"{UNITS[unit]} — схема электрическая принципиальная"})
    with (directory / f"{UNITS[unit]}.pdf").open("wb") as target:
        writer.write(target)


def write_cad(unit, directory, parts, stamp, template=None):
    """Create one Э3. parts maps actual reference designators to formatted values."""
    if unit not in UNITS:
        raise ValueError("Нет шаблона Э3 для выбранного узла.")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    _native_project(unit, directory, parts, stamp, template or unit)
    _print_sheet(unit, directory, stamp, template or unit)
