"""Editable Word chapters built from the same formula and figure blocks as the calculator."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from lxml import etree

from chapters import CHAPTERS, coursework_title


def _builder_class():
    # The section uses the public API: a full report can append to the same builder.
    try:
        from labdocx import ReportBuilder
    except ModuleNotFoundError as exc:
        if exc.name != "labdocx":
            raise
        root = os.environ.get("LETI_GENERATOR_ROOT")
        if not root:
            runner = Path.home() / ".codex/skills/lab-docx-report/run"
            if not runner.is_file():
                raise RuntimeError("Укажи каталог LETI-Generator в LETI_GENERATOR_ROOT.") from exc
            root = subprocess.check_output([str(runner), "--generator-root"], text=True).strip()
        sys.path.insert(0, root)
        from labdocx import ReportBuilder
    return ReportBuilder


def _word_math_stylesheet():
    override = os.environ.get("COURSECALC_MATHML_XSL")
    if override:
        stylesheet = Path(override)
        if not stylesheet.is_file():
            raise RuntimeError(f"Проверь путь в COURSECALC_MATHML_XSL. Файл не найден: {stylesheet}")
        return stylesheet
    if sys.platform == "win32":
        office_folders = (
            "Microsoft Office/root/Office16", "Microsoft Office/Office16",
            "Microsoft Office/root/Office15", "Microsoft Office/Office15",
            "Microsoft Office 15/root/Office15",
        )
        for variable in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
            program_files = os.environ.get(variable)
            if program_files:
                for folder in office_folders:
                    stylesheet = Path(program_files) / folder / "MML2OMML.XSL"
                    if os.path.isfile(stylesheet) and os.access(stylesheet, os.R_OK):
                        return stylesheet
    else:
        stylesheet = Path("/Applications/Microsoft Word.app/Contents/Resources/mathml2omml.xsl")
        if os.path.isfile(stylesheet) and os.access(stylesheet, os.R_OK):
            return stylesheet
    return Path(__file__).with_name("ssc_mathml_to_omml.xsl")


def _math_converter():
    stylesheet = _word_math_stylesheet()
    return etree.XSLT(etree.parse(str(stylesheet)), access_control=etree.XSLTAccessControl.DENY_ALL)


def _native_math(mathml, converter):
    safe_parser = etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    source = etree.fromstring(mathml.encode("utf-8"), parser=safe_parser)
    if source.tag != "{http://www.w3.org/1998/Math/MathML}math":
        raise ValueError("Для формулы требуется корневой элемент MathML math.")
    # Plain blanks in MathML separators collapse in the Office stylesheet.
    for token in source.iter("{http://www.w3.org/1998/Math/MathML}mtext"):
        if token.text and token.text.isspace() and len(token.text) > 1:
            token.text = " "
    native = converter(source).getroot()
    if native.tag == qn("m:oMathPara"):
        native = native.find(qn("m:oMath"))
    if native is None or native.tag != qn("m:oMath") or not len(native):
        raise ValueError("Не удалось преобразовать формулу MathML в формат Word.")
    return native


def _equation(builder, mathml, converter, directory, index):
    native = _native_math(mathml, converter)
    target = directory / f"formula-{index}.xml"
    target.write_bytes(etree.tostring(native, encoding="utf-8"))
    builder.equation(omml_file=target.relative_to(builder.asset_root), numbered=False)

    # The project uses tab stops for numbered equations. This chapter has unnumbered
    # display math, so give it a real centered display with scalable fractions.
    paragraph = builder.document.paragraphs[-1]
    for run in paragraph.runs:
        if run.text == "\t":
            run._element.getparent().remove(run._element)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(3)
    fmt.space_after = Pt(4)
    fmt.line_spacing = 1.08
    native = paragraph._p.find(qn("m:oMath"))
    display = OxmlElement("m:oMathPara")
    display.append(native)
    paragraph._p.append(display)


def append_section(builder, model, *, chapter_number=None):
    """Append one calculated chapter, keeping the parent's global figure counter."""
    from figures import FIGURE_KEYS, OK_FIGURE_WIDTHS, render_figure

    blocks = model["blocks"]
    section = model.get("section", "ssc")  # Older saved SSC models predate this field.
    if section not in CHAPTERS:
        raise ValueError(f"Неизвестный раздел: {section}")
    if chapter_number is None:
        chapter_number = CHAPTERS[section][0]
    converter = _math_converter()
    section_index = 0
    with tempfile.TemporaryDirectory(prefix="chapter-assets-", dir=builder.asset_root) as temp:
        directory = Path(temp)
        for index, block in enumerate(blocks):
            kind = block["type"]
            following = blocks[index + 1]["type"] if index + 1 < len(blocks) else None
            if kind == "heading":
                level = block.get("level", 1 if index == 0 else 2)
                if level == 1:
                    prefix = f"{chapter_number}."
                else:
                    section_index += 1
                    prefix = f"{chapter_number}.{section_index}."
                p = builder.heading(f"{prefix} {block['text']}", level=level, numbered=False)
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.first_line_indent = Mm(0)
                p.paragraph_format.space_before = Pt(0 if level == 1 else 8)
                p.paragraph_format.space_after = Pt(6)
                p.runs[0].font.size = Pt(16 if level == 1 else 14)
                p.runs[0].font.all_caps = False
            elif kind == "paragraph":
                p = builder.text("", keep_next=following in ("formula", "figure", "table"))
                for run in block.get("runs", [block["text"]]):
                    if isinstance(run, str):
                        p.add_run(re.sub(r"(?<=\d) (?=(?:кГц|МГц|Гц)\b)", "\u00a0", run))
                    else:
                        p._p.append(_native_math(run["mathml"], converter))
                p.paragraph_format.first_line_indent = Mm(10)
            elif kind == "formula":
                _equation(builder, block["mathml"], converter, directory, index)
            elif kind == "table":
                rows = block["rows"]
                table = builder.table(block["columns"], rows, block["text"])
                if len(rows) <= 12:
                    for row in table.rows[:-1]:
                        for cell in row.cells:
                            for paragraph in cell.paragraphs:
                                paragraph.paragraph_format.keep_with_next = True
            elif kind == "figure":
                key = block["key"]
                if key not in FIGURE_KEYS[section]:
                    raise ValueError(f"Неизвестный рисунок: {key}")
                path = directory / f"{key}.png"
                render_figure(key, model, path)
                width = OK_FIGURE_WIDTHS.get(key, 113 if key in ("ag_circuit", "ag_tank") else 153)
                builder.figure(path.relative_to(builder.asset_root), block["text"], width_mm=width)
                caption = builder.document.paragraphs[-1]
                for run in caption.runs:
                    if run.text.startswith(" - "):
                        run.text = " — " + run.text[3:]
                caption.paragraph_format.line_spacing = 1.15
            else:
                raise ValueError(f"Неизвестный тип блока в разделе: {kind}")


def _write_chapters(models, destination, title, *, student=None):
    destination = Path(destination).expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".chapter-word-", dir=destination.parent) as temp:
        root = Path(temp).resolve()
        builder = _builder_class()(profile="rtc", asset_root=root)
        builder.document.core_properties.title = title
        builder.document.core_properties.author = ""
        builder.document.core_properties.comments = ""
        complete = {model.get("section", "ssc") for model in models} == CHAPTERS.keys()
        if complete:
            from note_cover import add_cover_and_assignment
            from note_contents import add_contents, finish_contents, cache_contents_pages
            from note_text import add_abstract, add_intro, add_end

            if student is not None and not isinstance(student, dict):
                raise ValueError("Для титульного листа укажи ФИО, группу и вариант.")
            identity = {}
            for key, limit in (("name", 180), ("group", 30), ("variant", 30), ("year", 4)):
                value = (student or {}).get(key)
                if value is None or value == "":
                    continue
                if not isinstance(value, (str, int)) or len(str(value)) > limit or any(ord(c) < 32 for c in str(value)):
                    raise ValueError("Проверь данные титульного листа.")
                identity[key] = str(value).strip()
            identity.setdefault("year", str(date.today().year))
            if not re.fullmatch(r"[0-9]{4}", identity["year"]):
                raise ValueError("Год на титульном листе должен состоять из четырёх цифр.")
            sections = {model.get("section", "ssc"): model for model in models}
            builder.document.core_properties.author = identity.get("name", "")
            page = builder.document.sections[0]
            page.left_margin, page.right_margin = Mm(30), Mm(15)
            page.top_margin = page.bottom_margin = Mm(20)
            page.different_first_page_header_footer = True
            add_cover_and_assignment(builder, sections, identity)
            add_abstract(builder, sections)
            contents = add_contents(builder)
            add_intro(builder, sections)
        for model in models:
            append_section(builder, model)
        if complete:
            add_end(builder, sections)
            page_fields = finish_contents(builder, contents)
        target = root / "section.docx"
        builder.save(target)
        if complete:
            cache_contents_pages(builder, target, page_fields)
        os.replace(target, destination)


def export_docx(model: dict, destination: Path) -> None:
    """Write a ready-to-insert chapter with no cover, even in a standalone file."""
    _write_chapters([model], destination, model["blocks"][0]["text"])


def export_coursework_docx(models: dict, destination: Path, *, student=None) -> None:
    """Собрать главы, уточнив зависимую мощность БКФ по включённому в документ ОК."""
    title = coursework_title(models)
    chapters = []
    for section, (_, name, _) in CHAPTERS.items():
        if section not in models:
            continue
        model = models[section]
        if not isinstance(model, dict) or model.get("section", "ssc") != section:
            raise ValueError(f"{name}: передана модель другого раздела или неверный формат данных.")
        blocks = model.get("blocks")
        if (not isinstance(model.get("inputs"), dict) or not isinstance(model.get("result"), dict)
                or not isinstance(blocks, list) or not blocks or not isinstance(blocks[0], dict)
                or blocks[0].get("type") != "heading" or not blocks[0].get("text")):
            raise ValueError(f"{name}: нужен сохранённый JSON расчёта с блоками главы.")
        if section == "bkf" and "ok" in models:
            from bkf import with_output_power
            model = with_output_power(model, models["ok"]["result"].get("pair_w"))
        chapters.append(model)
    _write_chapters(chapters, destination, title, student=student)
