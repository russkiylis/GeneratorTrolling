"""Вводные разделы, структурная схема и итоги полной пояснительной записки."""
from pathlib import Path
from shutil import copyfile

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Mm, Pt

from note_cover import DISCIPLINE, TOPIC
from ssc import _format


REFERENCES = (
    "Устройства генерирования и формирования радиосигналов / А. В. Митрофанов, В. В. Полевой, "
    "В. Г. Сафин, А. А. Соловьев. Под общ. ред. А. А. Соловьева. — СПб. : Изд-во СПбГЭТУ «ЛЭТИ», 2011. — 84 с.",
    "Радиопередающие устройства / В. В. Шахгильдян, В. Б. Козырев, А. А. Ляховкин и др. "
    "Под ред. В. В. Шахгильдяна. — 4-е изд., перераб. и доп. — М. : Радио и связь, 2003. — 656 с.",
    "Соловьев А. А. Автогенераторы гармонических колебаний и синтезаторы частоты. "
    "Учебное пособие. — СПб. : Изд-во СПбГЭТУ «ЛЭТИ», 2000. — 94 с.",
)


def _heading(builder, title):
    p = builder.heading(title, level=1, numbered=False, new_page=True)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Mm(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(12)
    p.runs[0].font.size = Pt(16)
    p.runs[0].font.all_caps = False


def add_abstract(builder, models):
    ssc = models["ssc"]["inputs"]
    low, high = (_format(ssc[key]) for key in ("lower_mhz", "upper_mhz"))
    _heading(builder, "Аннотация")
    builder.text(
        f"В работе рассмотрен широкополосный транзисторный радиопередатчик для диапазона "
        f"от {low} до {high} МГц. Рассчитаны опорный кварцевый генератор и пассивный "
        "синтезатор сетки частот. Для двухтактного оконечного каскада определены выходная "
        "мощность и КПД. Рабочий диапазон разделён на поддиапазоны для переключения "
        "выходных фильтров. Для заданного фильтра рассчитаны номиналы элементов "
        "и затухание на частоте второй гармоники."
    )
    p = builder.text("Summary", keep_next=True)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Mm(0)
    p.paragraph_format.space_before = Pt(24)
    p.paragraph_format.space_after = Pt(12)
    p.runs[0].bold = True
    p.runs[0].font.size = Pt(16)
    builder.text(
        f"This project presents the design of a broadband transistor radio transmitter "
        f"for the {low.replace(',', '.')}–{high.replace(',', '.')} MHz band. The calculations cover "
        "a crystal reference oscillator and a passive frequency synthesizer. Output power "
        "and efficiency are determined for the push-pull output stage. The operating band "
        "is divided into sub-bands, each served by a separate low-pass filter. Component "
        "values and second-harmonic attenuation are calculated for the filter specified in the assignment."
    )


def add_intro(builder, models):
    devices = "биполярных" if "beta0" in models["ok"]["result"] else "полевых"
    output_task = ("выбрать транзистор по заданной мощности, определить рабочий режим и КПД."
                   if "power_w" in models["ok"]["inputs"] else "определить его выходную мощность и КПД.")
    _heading(builder, "Введение")
    paragraphs = (
        f"Курсовая работа выполнена по дисциплине «{DISCIPLINE}» на тему «{TOPIC}».",
        "Актуальность работы обусловлена широким применением систем связи, требующих "
        "передатчиков с высокой стабильностью частоты, низким уровнем побочных излучений "
        "и возможностью перестройки в пределах рабочего диапазона.",
        "Целью работы является проектирование и расчёт основных узлов широкополосного "
        "транзисторного радиопередатчика.",
        "В работе решаются четыре задачи. "
        "1) Рассчитать опорный кварцевый генератор, обеспечивающий стабильность опорной частоты. "
        f"2) Рассчитать двухтактный оконечный каскад передатчика на {devices} транзисторах, "
        f"{output_task} "
        "3) Спроектировать синтезатор частот для формирования сетки с заданным шагом "
        "в рабочем диапазоне передатчика. "
        "4) Рассчитать блок коммутируемых фильтров для подавления высших гармоник "
        "в каждом рабочем поддиапазоне.",
        "В результате расчёта определены режимы работы транзисторов, параметры "
        "частотной сетки и номиналы элементов заданного фильтра. Связь между "
        "узлами показана на структурной схеме передатчика.",
        "К расчётам необходимо приложить две принципиальные электрические схемы "
        "с перечнями элементов. Первая схема — автогенератор с кварцевым резонатором, "
        "вторая — двухтактный оконечный каскад.",
    )
    for text in paragraphs:
        paragraph = builder.text(text)
        fmt = paragraph.paragraph_format
        fmt.first_line_indent = Mm(10)
        fmt.line_spacing = 1.5
        fmt.space_after = Pt(0)
    _heading(builder, "Структурная схема радиопередающего устройства")
    builder.text(
        "На рисунке показан путь сигнала от возбудителя до антенны. В состав возбудителя "
        "входят опорный кварцевый генератор (ОКГ), синтезатор сетки частот (ССЧ) "
        "и устройство ввода информационного сигнала (УВИС)."
    )
    image = builder.asset_root / "rpu_structure.png"
    copyfile(Path(__file__).with_name("assets") / image.name, image)
    builder.figure(image.name, "Структурная схема радиопередающего устройства",
                   width_mm=155, alt="Возбудитель, тракт усиления мощности, оконечный каскад, "
                   "блок коммутируемых фильтров, согласующее устройство и антенна")
    builder.text(
        "С выхода возбудителя сигнал поступает в тракт усиления мощности (ТУМ). "
        "Предварительные каскады обеспечивают возбуждение оконечного каскада (ОК), "
        "который отдаёт мощность в выходную цепь передатчика."
    )
    builder.text(
        "Устройство связи, согласования и фильтрации (УССФ) включает блок "
        "коммутируемых фильтров (БКФ) и согласующее устройство (СУ). Рабочая частота "
        "определяет, какой фильтр включается на выходе ОК. После подавления высших "
        "гармоник сигнал через согласующее устройство поступает в антенный фидер."
    )


def add_end(builder, models):
    _heading(builder, "Заключение")
    ag, ok, ssc, bkf = (models[key] for key in ("ag", "ok", "ssc", "bkf"))
    a, o, s, b = (model["inputs"] for model in (ag, ok, ssc, bkf))
    ar, out, grid, bank = (model["result"] for model in (ag, ok, ssc, bkf))
    output_circuit = "коллекторной" if "beta0" in out else "стоковой"
    builder.text(
        f"Опорный автогенератор на транзисторе {a['transistor']} рассчитан на частоту "
        f"{_format(a['quartz_khz'])} кГц. При мощности кварцевого резонатора "
        f"{_format(ar['power_mw'])} мВт и угле отсечки {_format(a['theta_deg'])}° "
        f"выбрана амплитуда импульса коллекторного тока {_format(a['peak_ma'])} мА. "
        "Для этого режима определены элементы контура, цепи обратной связи и цепи смещения."
    )
    target_power = f"Заданная мощность передатчика — {_format(o['power_w'])} Вт. " if "power_w" in o else ""
    builder.text(
        f"Двухтактный оконечный каскад на транзисторах {o['transistor']} рассчитан для "
        f"диапазона от {_format(o['lower_mhz'])} до {_format(o['upper_mhz'])} МГц. "
        f"{target_power}Мощность первой гармоники на выходе двух плеч составляет {_format(out['pair_w'])} Вт, "
        f"КПД {output_circuit} цепи — {_format(out['eta_pct'], 2)} %. Для возбуждения одного "
        f"плеча требуется {_format(out['pin_w'])} Вт, коэффициент усиления по мощности "
        f"составляет {_format(out['kp'], 2)}."
    )
    builder.text(
        "Для пассивного интерполяционного синтезатора рассчитаны частоты ветвей и "
        f"коэффициенты умножения. Шаг сетки составляет {_format(s['step_khz'])} кГц, "
        f"число рабочих частот — {grid['channel_count']}. Первая частота сетки равна "
        f"{_format(grid['lower_khz'] / 1000, 6)} МГц, последняя — "
        f"{_format(grid['last_khz'] / 1000, 6)} МГц."
    )
    order = {3: "третьего", 5: "пятого"}[b.get("filter_order", 3)]
    builder.text(
        f"Число фильтров на выходе передатчика — {_format(bank['count'])}. Коэффициент "
        f"перекрытия каждого поддиапазона составляет {_format(bank['overlap_actual'])}. Фильтр "
        f"нижних частот № {b['branch']} рассчитан по характеристике Чебышёва {order} "
        f"порядка для поддиапазона от {_format(bank['branch_low_mhz'])} до "
        f"{_format(bank['cutoff_mhz'])} МГц. Расчётное затухание на частоте второй гармоники "
        f"{_format(bank['harmonic_mhz'])} МГц составляет {_format(bank['attenuation_db'], 2)} дБ."
    )
    _heading(builder, "Список литературы")
    for n, source in enumerate(REFERENCES, 1):
        p = builder.text(f"{n}.\t{source}")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Mm(8)
        p.paragraph_format.first_line_indent = Mm(-8)
        p.paragraph_format.tab_stops.add_tab_stop(Mm(8))
        p.paragraph_format.space_after = Pt(6)
