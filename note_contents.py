"""Оглавление записки и обновляемые в Word ссылки на страницы разделов."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt


def add_contents(builder):
    """Оставить место для содержания между аннотацией и введением."""
    title = builder.document.add_paragraph("Содержание")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fmt = title.paragraph_format
    fmt.page_break_before = True
    fmt.first_line_indent = Mm(0)
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(10)
    fmt.keep_with_next = True
    title.runs[0].bold = True
    title.runs[0].font.name = "Times New Roman"
    title.runs[0].font.size = Pt(16)
    return title


def _element(tag, **attrs):
    node = OxmlElement("w:" + tag)
    for name, value in attrs.items():
        node.set(qn("w:" + name), str(value))
    return node


def _field(paragraph, kind):
    node = _element("fldChar", fldCharType=kind)
    paragraph.add_run()._r.append(node)


def _instruction(paragraph, text):
    node = _element("instrText")
    node.set(qn("xml:space"), "preserve")
    node.text = " " + text + " "
    paragraph.add_run()._r.append(node)


def _bookmark(paragraph, end_paragraph, identifier, name):
    start = _element("bookmarkStart", id=identifier, name=name)
    container = paragraph._p
    container.insert(1 if container.pPr is not None else 0, start)
    end_paragraph._p.append(_element("bookmarkEnd", id=identifier))


def _toc_style(document, level):
    name = f"TOC {level}"
    styles = document.styles
    style = styles[name] if name in styles else styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    style.base_style = styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(14)
    fmt = style.paragraph_format
    fmt.alignment = WD_ALIGN_PARAGRAPH.LEFT
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(2)
    fmt.line_spacing = 1.0
    fmt.first_line_indent = Mm(0)
    fmt.left_indent = Mm(4 if level == 2 else 0)
    fmt.keep_with_next = False
    fmt.keep_together = True
    section = document.sections[0]
    width = section.page_width - section.left_margin - section.right_margin
    fmt.tab_stops.add_tab_stop(width, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    return style


def finish_contents(builder, title):
    """Создать поле TOC по уже записанным заголовкам и вернуть кэш полей PAGEREF."""
    doc = builder.document
    levels = {builder.style_name("Heading1"): 1, builder.style_name("Heading2"): 2,
              "Heading 1": 1, "Heading 2": 2}
    structural = {"введение", "структурная схема радиопередающего устройства",
                  "заключение", "список литературы", "список использованных источников"}
    styles = {level: _toc_style(doc, level) for level in (1, 2)}
    fields = {}
    paragraphs = doc.paragraphs
    first = next(i for i, p in enumerate(paragraphs) if p._p is title._p) + 1
    next_id = 1 + max((int(b.get(qn("w:id"))) for b in doc.element.xpath(".//w:bookmarkStart")), default=0)
    prior = title._p
    first_heading = None
    for heading in paragraphs[first:]:
        level = levels.get(heading.style.name)
        if heading.text.strip().casefold() in structural:
            level = 1
        if not level:
            continue
        # Explicit outline levels also cover unnumbered sections with a custom style.
        props = heading._p.get_or_add_pPr()
        outline = props.find(qn("w:outlineLvl"))
        if outline is None:
            props.append(_element("outlineLvl", val=level - 1))
        else:
            outline.set(qn("w:val"), str(level - 1))
        number = len(fields) + 1
        anchor = f"GTSection{number:03}"
        _bookmark(heading, heading, next_id + number, anchor)
        entry = doc.add_paragraph(style=styles[level])
        prior.addnext(entry._p)
        prior = entry._p
        if first_heading is None:
            first_heading = heading
            _field(entry, "begin")
            _instruction(entry, r'TOC \o "1-2" \h \z \u \b GTCourseBody')
            _field(entry, "separate")
        link = _element("hyperlink", anchor=anchor, history=1)
        entry._p.append(link)
        text = entry.add_run(heading.text)
        link.append(text._r)
        entry.add_run("\t")
        _field(entry, "begin")
        _instruction(entry, "PAGEREF " + anchor + r" \h")
        _field(entry, "separate")
        fields[anchor] = entry.add_run("…")
        _field(entry, "end")
    if first_heading is not None:
        _field(entry, "end")
        _bookmark(first_heading, paragraphs[-1], next_id, "GTCourseBody")
    settings = doc.settings.element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = _element("updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")
    return fields


def cache_contents_pages(builder, docx_path, fields):
    """Предзаполнить номера по реальной вёрстке, когда доступен внешний рендерер.

    В остальных установках номера рассчитывает Word при открытии. Рендерер
    используется только для определения страниц: исходные формулы остаются OMML.
    """
    office = shutil.which("soffice")
    if not office:
        candidates = [
            Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
            Path(os.environ.get("ProgramFiles", "")) / "LibreOffice/program/soffice.exe",
        ]
        office = next((str(path) for path in candidates if path.is_file()), None)
    pdfinfo = shutil.which("pdfinfo")
    if not office or not pdfinfo or not fields:
        return False
    pdf_format = 'pdf:writer_pdf_Export:{"ExportBookmarksToPDFDestination":{"type":"boolean","value":"true"}}'
    try:
        with tempfile.TemporaryDirectory(prefix="course-contents-") as tmp:
            directory = Path(tmp)
            source = Path(docx_path).resolve()
            subprocess.run([office, "-env:UserInstallation=" + (directory / "profile").as_uri(),
                            "--headless", "--convert-to", pdf_format, "--outdir", str(directory), str(source)],
                           check=True, capture_output=True, timeout=60)
            listing = subprocess.run([pdfinfo, "-dests", str(directory / (source.stem + ".pdf"))],
                                     check=True, capture_output=True, timeout=10)
    except (subprocess.SubprocessError, OSError):
        return False
    pages = {name: page for page, name in re.findall(r'^\s*(\d+)\s+\[.*?\]\s+"(GTSection\d+)"',
                                                     listing.stdout.decode("ascii", "replace"), re.M)}
    if not fields.keys() <= pages.keys():
        return False
    for name, run in fields.items():
        run.text = pages[name]
    builder.save(docx_path)
    return True
