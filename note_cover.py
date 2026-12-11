"""Титульный лист и задание на курсовую работу по широкополосному передатчику."""

from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.shared import Mm, Pt

from ssc import _format


TOPIC = "Широкополосный транзисторный радиопередатчик"
DISCIPLINE = "Генерирование колебаний и формирование радиосигналов"
TEACHER = "Сафин В. Г."


def _short_name(name):
    parts = name.split()
    if len(parts) == 3 and all(part.isalpha() and len(part) > 1 for part in parts[1:]):
        return f"{parts[0]} {parts[1][0]}. {parts[2][0]}."
    return " ".join(parts) or "________________"


def _line(document, text, *, center=False, bold=False, before=0, after=0, new_page=False):
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
    fmt = paragraph.paragraph_format
    fmt.first_line_indent = Mm(0)
    fmt.space_before, fmt.space_after = Pt(before), Pt(after)
    fmt.line_spacing = 1.5
    fmt.page_break_before = new_page
    run = paragraph.add_run(text)
    run.font.name, run.font.size, run.bold = "Times New Roman", Pt(14), bold
    return paragraph


def _signature(document, label, name, *, before=0):
    paragraph = _line(document, f"{label}\t________________\t{name}", before=before)
    stops = paragraph.paragraph_format.tab_stops
    stops.add_tab_stop(Mm(67), WD_TAB_ALIGNMENT.CENTER)
    stops.add_tab_stop(Mm(139), WD_TAB_ALIGNMENT.CENTER)


def add_cover_and_assignment(builder, models, student):
    """Поместить титул и задание первыми. Новый лист после задания задаёт следующий раздел."""
    document = builder.document
    document.sections[0].different_first_page_header_footer = True
    name = _short_name(str(student.get("name") or ""))
    group = str(student.get("group") or "______")
    variant = str(student.get("variant") or "______")
    year = str(student.get("year") or "______")

    for text in ("МИНОБРНАУКИ РОССИИ", "САНКТ-ПЕТЕРБУРГСКИЙ ГОСУДАРСТВЕННЫЙ",
                 "ЭЛЕКТРОТЕХНИЧЕСКИЙ УНИВЕРСИТЕТ", "«ЛЭТИ» ИМ. В. И. УЛЬЯНОВА (ЛЕНИНА)",
                 "Кафедра РЭС"):
        _line(document, text, center=True, bold=True)
    _line(document, "КУРСОВАЯ РАБОТА", center=True, bold=True, before=150)
    discipline = DISCIPLINE.replace("формирование ", "формирование\n")
    _line(document, f"по дисциплине «{discipline}»", center=True, bold=True)
    _line(document, f"Тема: «{TOPIC}»", center=True, bold=True)
    _signature(document, f"Студент гр. {group}", name, before=140)
    _signature(document, "Преподаватель", TEACHER, before=5)
    _line(document, "Санкт-Петербург", center=True, before=65)
    _line(document, year, center=True)

    _line(document, "ЗАДАНИЕ", center=True, bold=True, new_page=True)
    _line(document, "НА КУРСОВУЮ РАБОТУ", center=True, bold=True, after=8)
    _line(document, f"Студент: {name}")
    _line(document, f"Группа {group}     Вариант № {variant}")
    _line(document, f"Тема работы: «{TOPIC}»")

    ag = models["ag"]["inputs"]
    ok = models["ok"]["inputs"]
    ssc = models["ssc"]["inputs"]
    bkf = models["bkf"]["inputs"]
    headers = ["Тип ОКГ,\nтранзистор", "Частота кварца, МГц", "Тип ССЧ", "Диапазон частот, МГц",
               "Шаг сетки, кГц", "Порядок комбинаций", "Транзистор ОК", "Фильтр"]
    filter_data = " / ".join(_format(bkf[key]) for key in ("overlap", "filter_order", "branch"))
    oscillator_type = ag.get("oscillator_type", 2)
    if oscillator_type == 1:
        headers[1] = "Частота ОКГ, МГц"
    output_assignment = ok["transistor"]
    if "power_w" in ok:
        headers[6] = "Тип транзистора ОК"
        output_assignment = "БТ"
    values = [f"{oscillator_type}, {ag['transistor']}", _format(ag["quartz_khz"] / 1000), "ПИ",
              f"{_format(ssc['lower_mhz'])}–{_format(ssc['upper_mhz'])}", _format(ssc["step_khz"]),
              _format(ssc["order"]), output_assignment, "ФНЧ\n" + filter_data]
    table = builder.table(headers, [values], "Исходные данные", widths_mm=[24, 19, 11, 22, 16, 24, 22, 25])
    caption = document.paragraphs[-1]
    caption.paragraph_format.space_before = Pt(16)
    for run in caption.runs:
        if run.text.startswith(" - "):
            run.text = " — " + run.text[3:]
    for row in table.rows:
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for para in cell.paragraphs:
                para.paragraph_format.line_spacing = 1.0
                for run in para.runs:
                    run.font.size = Pt(11)
    location = {1: "между коллектором и базой", 2: "в цепи обратной связи",
                3: "в колебательном контуре"}[oscillator_type]
    _line(document, f"Тип ОКГ — автогенератор с кварцевым резонатором {location}.", before=24)
    devices = "биполярные" if "beta0" in models["ok"]["result"] else "полевые"
    _line(document, f"Транзисторы оконечного каскада — {devices}.")
    if "power_w" in ok:
        _line(document, f"Заданная выходная мощность передатчика — {_format(ok['power_w'])} Вт.")
    _line(document, "Тип ССЧ — пассивный интерполяционный.")
    _line(document, "Предполагаемый объём пояснительной записки — не менее 20 страниц.", before=6, after=30)
    for label in ("Дата выдачи задания", "Дата сдачи работы", "Дата защиты работы"):
        _line(document, f"{label}: ____________________")
    _signature(document, "Студент", name, before=84)
    _signature(document, "Преподаватель", TEACHER, before=5)
