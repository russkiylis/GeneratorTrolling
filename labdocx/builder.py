"""All presentation is loaded from formatting/spec.json.

Content files contain semantic blocks. Geometry changes belong in a named,
documented profile, never scattered across laboratory-specific scripts.
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
from datetime import date, datetime, timezone
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Twips, Mm, RGBColor
from PIL import Image
from lxml import etree

from .omml import math, read_math
from .metadata import cover_data

ROOT = Path(__file__).resolve().parents[1]


def xml(tag, **attrs):
    node = OxmlElement(tag)
    for key, value in attrs.items():
        node.set(qn("w:" + key), str(value))
    return node


def field(paragraph, instruction, cached="1"):
    """A real field with an initial cached display value for headless renderers."""
    run = paragraph.add_run()
    run._r.append(xml("w:fldChar", fldCharType="begin"))
    r = paragraph.add_run()
    text = xml("w:instrText")
    text.set(qn("xml:space"), "preserve")
    text.text = " " + instruction + " "
    r._r.append(text)
    paragraph.add_run()._r.append(xml("w:fldChar", fldCharType="separate"))
    paragraph.add_run(str(cached))
    paragraph.add_run()._r.append(xml("w:fldChar", fldCharType="end"))


def stable_save(document, target):
    """Canonical ZIP order/timestamps and fixed metadata make bytes reproducible."""
    epoch = datetime(2000, 1, 1, tzinfo=timezone.utc)
    props = document.core_properties
    props.created = epoch
    props.modified = epoch
    props.last_modified_by = ""
    props.author = ""
    props.revision = 1
    raw = io.BytesIO()
    document.save(raw)
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(raw) as source, ZipFile(target, "w", compression=ZIP_DEFLATED) as dest:
        for name in sorted(source.namelist()):
            info = ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            dest.writestr(info, source.read(name))


class ReportBuilder:
    def __init__(self, *, profile, spec_path=ROOT / "formatting/spec.json", asset_root=None, as_of=None):
        self.spec_path = Path(spec_path)
        self.spec = json.loads(self.spec_path.read_text())
        self.config = copy.deepcopy(self.spec["generation"])
        profiles = self.config["profiles"]
        if profile not in profiles:
            raise ValueError(f"Unknown profile {profile!r}; choose {list(profiles)}")
        for role, overrides in profiles[profile].get("styles", {}).items():
            self.config["styles"][role].update(overrides)
        self.config["numbering"].update(profiles[profile].get("numbering", {}))
        self.profile = profile
        self.generation_date = as_of or date.today()
        if not isinstance(self.generation_date, date):
            raise ValueError("as_of must be a datetime.date")
        self.asset_root = Path(asset_root or ROOT).resolve()
        self.document = Document()
        self.counts = {"Figure": 0, "Table": 0, "Equation": 0}
        self._pending_page_break = False
        self._after_table = False
        self._head_numbers = [0, 0, 0]
        self._setup()

    def _setup(self):
        config = self.config
        page = config["page"]
        section = self.document.sections[0]
        section.page_width = Twips(page["width_twips"])
        section.page_height = Twips(page["height_twips"])
        for key, value in page["margins_twips"].items():
            attr = key + ("_distance" if key in ("header", "footer") else "_margin")
            setattr(section, attr, Twips(value))
        self.width_twips = page["width_twips"] - page["margins_twips"]["left"] - page["margins_twips"]["right"]
        self.width_mm = self.width_twips * 25.4 / 1440
        styles = self.document.styles
        base = styles["Normal"]
        base.font.name = config["base"]["font"]
        base.font.size = Pt(config["base"]["size_pt"])
        for role, values in config["styles"].items():
            name = self.style_name(role)
            style = styles[name] if name in styles else styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            style.base_style = base
            # python-docx's packaged template can carry a blue Title border.
            for border in list(style.element.findall(".//" + qn("w:pBdr"))):
                border.getparent().remove(border)
            style.font.name = values.get("font", config["base"]["font"])
            style.font.size = Pt(values.get("size_pt", config["base"]["size_pt"]))
            style.font.color.rgb = RGBColor(0, 0, 0)
            for key in ("bold", "italic", "all_caps"):
                setattr(style.font, key, values.get(key, False))
            rpr = style.element.get_or_add_rPr()
            fonts = rpr.find(qn("w:rFonts"))
            for key in ("ascii", "hAnsi", "cs", "eastAsia"):
                fonts.set(qn("w:" + key), style.font.name)
            for key in list(fonts.attrib):
                if key.endswith("Theme"):
                    del fonts.attrib[key]
            fmt = style.paragraph_format
            fmt.alignment = {"left": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER,
                             "right": WD_ALIGN_PARAGRAPH.RIGHT, "justify": WD_ALIGN_PARAGRAPH.JUSTIFY}[values.get("alignment", "left")]
            fmt.first_line_indent = Twips(values.get("first_line_twips", 0))
            fmt.left_indent = Twips(values.get("left_twips", 0))
            fmt.right_indent = Twips(0)
            fmt.space_before = Pt(values.get("before_pt", 0))
            fmt.space_after = Pt(values.get("after_pt", 0))
            fmt.line_spacing = values.get("line_multiple", 1.5)
            fmt.keep_with_next = values.get("keep_next", False)
            fmt.keep_together = values.get("keep_together", False)
            fmt.widow_control = True
            fmt.page_break_before = values.get("page_break_before", False)
            if role.startswith("Heading"):
                style.element.get_or_add_pPr().append(xml("w:outlineLvl", val=int(role[-1]) - 1))
        settings = self.document.settings.element
        old_update = settings.find(qn("w:updateFields"))
        if old_update is not None:
            settings.remove(old_update)
        # Word for Mac can show a misleading external-files prompt even for
        # internal SEQ fields when a document requests a blanket update on open.
        settings.insert_element_before(xml("w:updateFields", val="false"),
                                       "w:hdrShapeDefaults", "w:footnotePr", "w:endnotePr", "w:compat", "w:docVars", "w:rsids", "m:mathPr")
        # A Word-native footer; the cover counts as page 1 but has no printed number.
        section.different_first_page_header_footer = False
        footer = section.footer.paragraphs[0]
        footer.style = self.style_name("Footnote")
        field(footer, "PAGE", "1")
        section.first_page_footer.paragraphs[0].style = self.style_name("Footnote")
        self.heading_num = self._numbering("heading")

    @staticmethod
    def style_name(role):
        return "Title" if role == "Title" else "Lab " + role

    def _paragraph(self, role, text=None):
        p = self.document.add_paragraph(style=self.style_name(role))
        if self._after_table:
            style_before = p.style.paragraph_format.space_before
            p.paragraph_format.space_before = Pt(max(style_before.pt if style_before else 0, self.config["table"]["after_pt"]))
            self._after_table = False
        if self._pending_page_break:
            p.paragraph_format.page_break_before = True
            self._pending_page_break = False
        if text:
            p.add_run(text)
        return p

    def text(self, text, *, keep_next=False):
        p = self._paragraph("Body", text)
        if keep_next:
            p.paragraph_format.keep_with_next = True
        return p

    def title_page(self, data):
        if len(self.document.paragraphs) or len(self.document.tables):
            raise ValueError("The cover must be the first block")
        data = cover_data(data, self.config["title"]["metadata_defaults"], self.generation_date)
        self.document.sections[0].different_first_page_header_footer = True
        for line in data["institution"]:
            self._paragraph("TitleInstitution", line)
        self._paragraph("TitleDepartment", data["department"])
        p = self._paragraph("Title", data["document_title"])
        p.paragraph_format.space_before = Pt(self.config["title"]["before_report_pt"])
        for value in (data["work_label"], data["discipline"], data["topic"]):
            if value:
                self._paragraph("TitleMeta", value)
        # One signature row for each performer and reviewer.
        self.document.paragraphs[-1].paragraph_format.space_after = Pt(self.config["title"]["before_authors_pt"])
        widths = self.config["title"]["author_columns_twips"]
        table = self.document.add_table(rows=0, cols=len(widths))
        table.autofit = False
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        borders = xml("w:tblBorders")
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
            borders.append(xml("w:" + side, val="nil"))
        table._tbl.tblPr.insert_element_before(borders, "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook")
        for col, width in zip(table.columns, widths):
            col.width = Twips(width)
        for row_data in data["author_rows"]:
            if len(row_data) != len(widths):
                raise ValueError("Each title author row must have role, signature and name")
            row = table.add_row()
            row._tr.get_or_add_trPr().append(xml("w:cantSplit"))
            for ci, (cell, value, width) in enumerate(zip(row.cells, row_data, widths)):
                cell.width = Twips(width)
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.BOTTOM
                if ci == 1:
                    cell_borders = xml("w:tcBorders")
                    cell_borders.append(xml("w:bottom", val="single", sz=self.config["title"]["signature_border_size_eighth_pt"], color="000000"))
                    cell._tc.get_or_add_tcPr().insert_element_before(cell_borders, "w:shd", "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign")
                p = cell.paragraphs[0]
                p.style = self.style_name("TitleAuthor")
                p.add_run(value)
        p = self._paragraph("TitleCity", data["city"])
        p.paragraph_format.keep_with_next = True
        title_cfg = self.config["title"]
        gap = title_cfg["before_city_pt"] - max(0, len(data["author_rows"]) - 2) * title_cfg["extra_author_row_pt"]
        p.paragraph_format.space_before = Pt(max(title_cfg["minimum_before_city_pt"], gap))
        self._paragraph("TitleCity", str(data["year"]))
        self.page_break()

    def heading(self, text, level=1, *, numbered=True, new_page=False):
        if level not in (1, 2, 3):
            raise ValueError("Heading level must be 1, 2 or 3")
        if numbered and level > 1 and self._head_numbers[level - 2] == 0:
            raise ValueError("A subheading requires its parent heading")
        p = self._paragraph(f"Heading{level}", text)
        if numbered:
            self._head_numbers[level - 1] += 1
            self._head_numbers[level:] = [0] * (3 - level)
            self._set_num(p, self.heading_num, level - 1)
        if level == 1 or new_page:
            p.paragraph_format.page_break_before = True
        return p

    def _numbering(self, kind):
        root = self.document.part.numbering_part.element
        abs_id = max([int(x.get(qn("w:abstractNumId"))) for x in root.findall(qn("w:abstractNum"))] + [-1]) + 1
        num_id = max([int(x.get(qn("w:numId"))) for x in root.findall(qn("w:num"))] + [0]) + 1
        abstract = xml("w:abstractNum", abstractNumId=abs_id)
        abstract.append(xml("w:multiLevelType", val="multilevel" if kind == "heading" else "singleLevel"))
        for level in range(3 if kind == "heading" else 1):
            lvl = xml("w:lvl", ilvl=level)
            lvl.append(xml("w:start", val=1))
            lvl.append(xml("w:numFmt", val="bullet" if kind == "bullet" else "decimal"))
            if kind == "heading":
                label = ".".join("%" + str(i + 1) for i in range(level + 1)) + "."
                lvl.append(xml("w:pStyle", val=self.document.styles[self.style_name(f"Heading{level + 1}")].style_id))
            else:
                label = "•" if kind == "bullet" else "%1."
            lvl.append(xml("w:suff", val="space"))
            lvl.append(xml("w:lvlText", val=label))
            lvl.append(xml("w:lvlJc", val="left"))
            if kind != "heading":
                values = self.config["styles"]["List"]
                pp = xml("w:pPr")
                pp.append(xml("w:ind", left=values.get("left_twips", 708), hanging=abs(values.get("first_line_twips", -354))))
                lvl.append(pp)
            abstract.append(lvl)
        root.insert_element_before(abstract, "w:num", "w:numIdMacAtCleanup")
        num = xml("w:num", numId=num_id)
        num.append(xml("w:abstractNumId", val=abs_id))
        root.append(num)
        return num_id

    @staticmethod
    def _set_num(p, num_id, level=0):
        num = p._p.get_or_add_pPr().get_or_add_numPr()
        num.get_or_add_ilvl().val = level
        num.get_or_add_numId().val = num_id

    def list(self, items, *, ordered=False):
        num = self._numbering("ordered" if ordered else "bullet")
        for item in items:
            p = self._paragraph("List", item)
            self._set_num(p, num)

    def caption(self, kind, text):
        if kind not in ("Figure", "Table"):
            raise ValueError("Caption must belong to a figure or table")
        self.counts[kind] += 1
        p = self._paragraph(kind + "Caption")
        p.add_run(self.config["numbering"][kind.lower() + "_label"] + " ")
        field(p, f"SEQ {kind} \\* ARABIC", self.counts[kind])
        p.add_run(self.config["numbering"]["caption_separator"] + text)
        return p

    def _asset(self, path):
        resolved = (self.asset_root / path).resolve()
        if not resolved.is_relative_to(self.asset_root):
            raise ValueError("Assets must be inside the content directory")
        if not resolved.is_file():
            raise FileNotFoundError(resolved)
        return resolved

    def figure(self, path, caption, *, width_mm=None, alt=None):
        path = self._asset(path)
        width = width_mm or self.config["figure"]["default_width_mm"]
        if width <= 0 or width > self.width_mm:
            raise ValueError(f"Figure width must be in (0, {self.width_mm:.2f}] mm")
        with Image.open(path) as img:
            height = width * img.height / img.width
        if height > self.config["figure"]["max_height_mm"]:
            raise ValueError("Figure too tall: split it or provide an explicit smaller width")
        p = self._paragraph("Figure")
        picture = p.add_run().add_picture(str(path), width=Mm(width))
        picture._inline.docPr.set("descr", alt or caption)
        p.paragraph_format.keep_with_next = True
        self.caption("Figure", caption)
        return p

    def table(self, headers, rows, caption, *, widths_mm=None, alignments=None, page_rows=None, _continuation=False):
        if page_rows is not None:
            if not page_rows or any(type(n) is not int or n <= 0 for n in page_rows) or sum(page_rows) != len(rows):
                raise ValueError("page_rows must contain positive row counts whose sum equals len(rows)")
            start = 0
            parts = []
            for i, count in enumerate(page_rows):
                if i:
                    self.page_break()
                parts.append(self.table(headers, rows[start:start + count], caption, widths_mm=widths_mm,
                                        alignments=alignments, _continuation=i > 0))
                start += count
            return parts
        count = len(headers)
        if not count or any(len(row) != count for row in rows):
            raise ValueError("Table requires headers and rectangular rows")
        widths = widths_mm or [self.width_mm / count] * count
        if len(widths) != count or min(widths) <= 0 or sum(widths) > self.width_mm + 0.01:
            raise ValueError("Table widths must be positive and fit the text area")
        aligns = alignments or ["center"] * count
        if len(aligns) != count or any(a not in ("left", "center", "right") for a in aligns):
            raise ValueError("One valid alignment is required per column")
        # Round once for the entire grid, then distribute the residual twips.
        exact_widths = [w * 1440 / 25.4 for w in widths]
        width_twips = [int(w) for w in exact_widths]
        total = min(self.width_twips, round(sum(exact_widths)))
        residual = total - sum(width_twips)
        by_remainder = sorted(range(count), key=lambda i: (-(exact_widths[i] - width_twips[i]), i))
        for i in by_remainder[:residual]:
            width_twips[i] += 1
        if _continuation:
            p = self._paragraph("TableCaption")
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.add_run("Продолжение таблицы ")
            field(p, "SEQ Table \\c", self.counts["Table"])
        else:
            self.caption("Table", caption)
        table = self.document.add_table(rows=1, cols=count)
        table.autofit = False
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        cfg = self.config["table"]
        pr = table._tbl.tblPr
        pr.find(qn("w:tblW")).set(qn("w:w"), str(total))
        pr.find(qn("w:tblW")).set(qn("w:type"), "dxa")
        borders = xml("w:tblBorders")
        for name in ("top", "left", "bottom", "right", "insideH", "insideV"):
            borders.append(xml("w:" + name, val="single", sz=cfg["border_size_eighth_pt"], color=cfg["border_color"]))
        pr.insert_element_before(borders, "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook")
        margins = xml("w:tblCellMar")
        for key in ("top", "left", "start", "bottom", "right", "end"):
            if key not in cfg["cell_margins_twips"]:
                continue
            value = cfg["cell_margins_twips"][key]
            margins.append(xml("w:" + key, w=value, type="dxa"))
        pr.insert_element_before(margins, "w:tblLook", "w:tblCaption", "w:tblDescription", "w:tblPrChange")
        for col, width in zip(table.columns, width_twips):
            col.width = Twips(width)
        for ri, data in enumerate([headers] + list(rows)):
            row = table.rows[0] if ri == 0 else table.add_row()
            row._tr.get_or_add_trPr().append(xml("w:cantSplit"))
            if ri == 0:
                row._tr.get_or_add_trPr().append(xml("w:tblHeader"))
            for ci, (cell, value, width) in enumerate(zip(row.cells, data, width_twips)):
                cell.width = Twips(width)
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                p = cell.paragraphs[0]
                p.style = self.style_name("TableText")
                p.paragraph_format.alignment = {"center": WD_ALIGN_PARAGRAPH.CENTER, "left": WD_ALIGN_PARAGRAPH.LEFT, "right": WD_ALIGN_PARAGRAPH.RIGHT}[aligns[ci]]
                p.paragraph_format.keep_with_next = ri == 0
                p.add_run(str(value)).bold = cfg["header_bold"] if ri == 0 else False
        self._after_table = True
        return table

    def equation(self, *, expression=None, lines=None, omml_file=None, numbered=True, explanation=None):
        if sum(v is not None for v in (expression, lines, omml_file)) != 1:
            raise ValueError("Equation requires exactly one of expression, lines, omml_file")
        values = lines if lines is not None else [expression]
        if not values:
            raise ValueError("An equation cannot be empty")
        if numbered:
            self.counts["Equation"] += 1
        for i, value in enumerate(values):
            p = self._paragraph("Equation")
            p.paragraph_format.tab_stops.add_tab_stop(Twips(self.width_twips / 2), WD_TAB_ALIGNMENT.CENTER)
            p.paragraph_format.tab_stops.add_tab_stop(Twips(self.width_twips), WD_TAB_ALIGNMENT.RIGHT)
            p.add_run("\t")
            equation = read_math(self._asset(omml_file)) if omml_file is not None else math(value)
            style = self.document.styles[self.style_name("Equation")]
            for run in equation.iter(qn("m:r")):
                rpr = run.find(qn("w:rPr"))
                if rpr is None:
                    rpr = xml("w:rPr")
                    mpr = run.find(qn("m:rPr"))
                    run.insert(1 if mpr is not None else 0, rpr)
                elif not hasattr(rpr, "get_or_add_rFonts"):
                    # A reviewed OMML file is parsed by lxml, so bind its rPr to
                    # python-docx's schema-aware class before modifying properties.
                    from docx.oxml import parse_xml
                    typed = parse_xml(etree.tostring(rpr))
                    run.replace(rpr, typed)
                    rpr = typed
                font = self.config["base"]["math_font"]
                fonts = rpr.get_or_add_rFonts()
                for attr in list(fonts.attrib):
                    del fonts.attrib[attr]
                fonts.set(qn("w:ascii"), font)
                fonts.set(qn("w:hAnsi"), font)
                size = rpr.get_or_add_sz()
                size.set(qn("w:val"), str(int(style.font.size.pt * 2)))
                complex_size = rpr.find(qn("w:szCs"))
                if complex_size is None:
                    complex_size = xml("w:szCs")
                    rpr.insert(rpr.index(size) + 1, complex_size)
                complex_size.set(qn("w:val"), str(int(style.font.size.pt * 2)))
            p._p.append(equation)
            if numbered and i == len(values) - 1:
                p.add_run("\t(")
                field(p, "SEQ Equation \\* ARABIC", self.counts["Equation"])
                p.add_run(")")
            p.paragraph_format.keep_with_next = i < len(values) - 1 or bool(explanation)
        if explanation:
            self._paragraph("Explanation", explanation)

    def page_break(self):
        # Apply to the next block: no trailing empty page from an empty break run.
        self._pending_page_break = True

    def save(self, target):
        stable_save(self.document, target)


def build_report(source, target, *, spec_path=ROOT / "formatting/spec.json", as_of=None):
    source = Path(source)
    data = json.loads(source.read_text())
    if data.get("schema_version") != 2:
        raise ValueError("Content schema_version must be 2; see docs/content-format.md for metadata migration")
    builder = ReportBuilder(profile=data.get("profile", "rtc"), spec_path=spec_path, asset_root=source.parent, as_of=as_of)
    builder.document.core_properties.title = data.get("title", "")
    if "metadata" not in data:
        raise ValueError("metadata is required for a report; use ReportBuilder for coverless fragments")
    builder.title_page(data["metadata"])
    for index, block in enumerate(data["blocks"]):
        kind = block["type"]
        args = {key: value for key, value in block.items() if key != "type"}
        handlers = {"text": builder.text, "heading": builder.heading,
                    "list": builder.list, "table": builder.table, "figure": builder.figure,
                    "equation": builder.equation, "page_break": builder.page_break}
        if kind not in handlers:
            raise ValueError(f"Unknown block type: {kind}")
        if kind == "text" and "keep_next" not in args and index + 1 < len(data["blocks"]):
            # Short introductory paragraphs belong with the following object.
            # This length threshold is a layout heuristic, verified in rendered pages.
            if data["blocks"][index + 1]["type"] in ("figure", "table") and len(args["text"]) <= 400:
                args["keep_next"] = True
        handlers[kind](**args)
    builder.save(target)
    return {"sha256": hashlib.sha256(Path(target).read_bytes()).hexdigest(), "profile": builder.profile,
            "generation_date": builder.generation_date.isoformat(), "counts": builder.counts}
