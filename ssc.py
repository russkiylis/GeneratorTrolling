"""Расчёт пятиразрядного пассивного интерполяционного синтезатора.

Частоты внутри модели выражены в кГц. Для расчёта используются целые
числа и точные дроби. Округление при выводе формул не влияет на выбор ветвей.
"""

from decimal import Decimal, InvalidOperation
from fractions import Fraction
from math import ceil
import re
from xml.etree import ElementTree as ET


DEFAULTS = {
    "lower_mhz": 2.5, "upper_mhz": 20, "step_khz": 5,
    "quartz_khz": 750, "order": 6,
}
REFERENCES = (1, 10, 100, 1000, 10000)
FIELD_NAMES = {
    "lower_mhz": "нижняя частота", "upper_mhz": "верхняя частота",
    "step_khz": "шаг сетки", "quartz_khz": "частота кварца",
    "order": "порядок комбинационной составляющей",
}


def _number(value, key):
    text = str(value).strip().replace(",", ".")
    # Ограничение длины записи защищает обработку случайно вставленного текста.
    if len(text) > 32 or not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", text):
        raise ValueError(f"Проверь поле «{FIELD_NAMES[key]}». Требуется число.")
    try:
        return Fraction(Decimal(text))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Не удалось прочитать поле «{FIELD_NAMES[key]}».") from None


def _json_number(value):
    return int(value) if value.denominator == 1 else float(value)


def _format(value, places=3):
    """Десятичная запятая и группировка тысяч для чисел на чертеже и в тексте."""
    value = Fraction(value)
    if value.denominator == 1:
        return format(value.numerator, ",").replace(",", " ")
    decimal = Decimal(value.numerator) / Decimal(value.denominator)
    return f"{decimal:,.{places}f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")


def _tag(name, *children, text=None, **attrs):
    node = ET.Element(name, attrs)
    node.text = text
    node.extend(children)
    return node


def _id(name):
    return _tag("mi", text=name)


def _num(value, places=3):
    return _tag("mn", text=_format(value, places))


def _text(s):
    return _tag("mtext", text=s)


def _row(*items):
    nodes = []
    for item in items:
        if isinstance(item, ET.Element):
            nodes.append(item)
        elif isinstance(item, (int, Fraction)):
            nodes.append(_num(item))
        else:
            nodes.append(_tag("mo", text=item))
    return _tag("mrow", *nodes)


def _sub(base, index):
    if isinstance(base, str):
        base = _id(base)
    if isinstance(index, int):
        index = _num(index)
    elif isinstance(index, str):
        index = _id(index) if index in {"i", "N", "j"} else _text(index)
    return _tag("msub", base, index)


def _freq(index, boundary=None):
    if boundary:
        index = _row(_id(index) if isinstance(index, str) else _num(index), ",", _text(boundary))
    return _sub("f", index)


def _ratio(num, den):
    return _tag("mfrac", _row(num), _row(den))


def _fraction(value):
    value = Fraction(value)
    if value.denominator == 1:
        return _num(value)
    return _ratio(value.numerator, value.denominator)


def _power(base, exponent):
    return _tag("msup", _row(base), _row(exponent))


def _join(values, operator):
    items = []
    for value in values:
        if items:
            items.append(operator)
        items.append(value)
    return _row(*items)


def _sum(lower, upper, body):
    return _row(_tag("munderover", _tag("mo", text="∑"), _row(lower), _row(upper)), body)


def _linear(node):
    if node.tag == "msqrt":
        return "√(" + "".join(_linear(child) for child in node) + ")"
    if node.tag == "mroot":
        return "корень(" + _linear(node[0]) + ", степень " + _linear(node[1]) + ")"
    if node.tag == "mfrac":
        return "(" + _linear(node[0]) + ")/(" + _linear(node[1]) + ")"
    if node.tag == "msub":
        return _linear(node[0]) + "_{" + _linear(node[1]) + "}"
    if node.tag == "msup":
        return _linear(node[0]) + "^(" + _linear(node[1]) + ")"
    if node.tag == "munderover":
        return f"∑({_linear(node[1])}…{_linear(node[2])}) "
    if node.tag == "mo" and node.text in {"=", "≈", "≥", "+", "−", "·", "∈", "<", "≤", "⇒"}:
        return f" {node.text} "
    return node.text or "".join(_linear(child) for child in node)


def _formula(*parts):
    expression = _row(*parts)
    element = _tag("math", expression, xmlns="http://www.w3.org/1998/Math/MathML", display="block")
    return {"type": "formula", "text": _linear(expression),
            "mathml": ET.tostring(element, encoding="unicode")}


def _ceil_multiple(value, unit):
    return ceil(Fraction(value, unit)) * unit


def _parameters(params):
    if not isinstance(params, dict):
        raise ValueError("Исходные данные должны быть переданы по именам полей.")
    unknown = set(params) - set(DEFAULTS)
    if unknown:
        raise ValueError("Неизвестные поля расчёта: " + ", ".join(sorted(map(str, unknown))))
    values = {k: _number(params.get(k, v), k) for k, v in DEFAULTS.items()}
    lower, upper = values["lower_mhz"] * 1000, values["upper_mhz"] * 1000
    if lower.denominator != 1 or upper.denominator != 1:
        raise ValueError("Для пяти десятичных разрядов укажи границы с точностью до 1 кГц.")
    if not 0 < lower < upper <= 100000:
        raise ValueError("Требуется диапазон 0 < нижняя < верхняя ≤ 100 МГц.")
    if values["step_khz"] not in (1, 2, 5, 10):
        raise ValueError("Для десятичной сетки выбери шаг 1, 2, 5 или 10 кГц.")
    if values["order"].denominator != 1 or values["order"] < 2:
        raise ValueError("Порядок комбинационной составляющей — целое число не меньше 2.")
    if values["quartz_khz"] <= 0:
        raise ValueError("Частота кварца должна быть больше нуля.")
    return values, int(lower), int(upper)


def _model(values, lower, upper):
    p, step = int(values["order"]), int(values["step_khz"])
    count = (upper - lower + step - 1) // step
    last = lower + (count - 1) * step
    a5max = last // 10000
    a5min = lower // 10000
    a = Fraction(p - 1, p + 1)
    bound = a / (1 - a) * upper + a5max * 10000
    # f_i = slope_i * f_1 + intercept_i * f_ш на границе неравенства.
    coefficients = [(1, 0)]
    total_slope, total_intercept = 1, 0
    for i in range(1, 4):
        slope = (p + 1) * total_slope
        intercept = (p + 1) * (total_intercept + 10**i - 1)
        coefficients.append((slope, intercept))
        total_slope += slope
        total_intercept += intercept
    first_lower = (bound - total_intercept) / total_slope
    # Первая ветвь должна иметь положительную частоту, кратную 10 кГц.
    first = max(10, _ceil_multiple(first_lower, 10))
    bases = [first]
    lower_limits = []
    subtotal = first
    for idx in range(1, 4):
        lower_limit = (p + 1) * (subtotal + 10**idx - 1)
        lower_limits.append(lower_limit)
        # Все последующие ветви кратны опоре следующего разряда. Поэтому
        # округляется сумма уже выбранных оснований, а не частота сама по себе.
        next_sum = _ceil_multiple(subtotal + lower_limit, 10 ** (idx + 1))
        bases.append(next_sum - subtotal)
        subtotal = next_sum
    bases.append(subtotal)
    factors = [f // u for f, u in zip(bases, REFERENCES)]
    ref_ratio = Fraction(1000, 1) / values["quartz_khz"]
    return {
        "channel_count": count, "lower_khz": lower, "last_khz": last,
        "a5max": a5max, "a5min": a5min, "A": a, "bound_khz": bound,
        "first_lower_khz": first_lower, "bases_khz": bases,
        "references_khz": list(REFERENCES), "base_factors": factors,
        "sum_widths_khz": [100 - step, 1000 - step, 10000 - step],
        "lower_limits_khz": lower_limits,
        "coefficients": coefficients, "total_slope": total_slope,
        "total_intercept": total_intercept,
        "quartz_divider": ref_ratio.denominator,
        "quartz_multiplier": ref_ratio.numerator,
    }


def _digit_set(digits):
    values = list(digits)
    if len(values) >= 6 and values == list(range(values[0], values[-1] + 1)):
        values = [values[0], "…", values[-1]]
    body = _join(values, _row(";", _text(" ")))
    return _row("{", body, "}")


def _report(values, r):
    p, step = int(values["order"]), int(values["step_khz"])
    lower, last = r["lower_khz"], r["last_khz"]
    bases, factors = r["bases_khz"], r["base_factors"]
    bound, first_lower = r["bound_khz"], r["first_lower_khz"]
    khz, mhz = _text(" кГц"), _text(" МГц")
    fstep, fmax = _freq("ш"), _freq("вых,max")
    fi, fi0 = _freq("i"), _freq("i", "min")
    ai = _sub("a", "i")
    branch_ref = _row(_power(10, _row(_id("i"), "−", 1)), "·", fstep)
    fifth_ref = _row(_power(10, 4), "·", fstep)
    f1, f5 = _freq(1, "min"), _freq(5, "max")
    A = _id("A")
    blocks = []

    def heading(level, text):
        blocks.append({"type": "heading", "level": level, "text": text})

    def paragraph(text):
        blocks.append({"type": "paragraph", "text": text})

    def formula(*parts):
        blocks.append(_formula(*parts))

    def figure(key, caption):
        blocks.append({"type": "figure", "key": key, "text": caption})

    heading(1, "Синтезатор сетки частот")
    paragraph("Синтезатор сетки частот (ССЧ) задаёт рабочую частоту передатчика. "
              "Источником колебаний для всех каналов служит один опорный кварцевый "
              "генератор. Из его сигнала путём деления, умножения и смешения частот "
              "получают колебания с заданными частотами. Совокупность этих частот "
              "образует сетку, а интервал между соседними каналами определяет её шаг. "
              "Благодаря общей опоре относительная стабильность частоты каждого канала "
              "определяется стабильностью кварцевого генератора.")
    heading(2, "Пассивный интерполяционный синтезатор")
    paragraph("Датчик опорных частот (ДОЧ) формирует из колебаний кварцевого "
              "генератора пять опорных сигналов. Частота первого сигнала равна 1 кГц, "
              "а частота каждого следующего в десять раз выше предыдущей. Каждый "
              "из этих сигналов поступает в свою ветвь на умножитель частоты.")
    figure("synth", "Функциональная схема пассивного интерполяционного синтезатора")
    paragraph("Настройку синтезатора задают пять десятичных цифр, которыми записана "
              "частота выбранного канала в килогерцах. Каждая цифра задаёт коэффициент "
              "умножения в соответствующей ветви. При изменении этого коэффициента "
              "на единицу частота на выходе умножителя изменяется на частоту опоры "
              "его ветви. Первые три смесителя последовательно складывают частоты "
              "первых четырёх ветвей. В последнем смесителе выделяется разность "
              "между полученной суммой и частотой пятой ветви.")
    paragraph("Обозначим через aᵢ цифру настройки, а через kᵢ — коэффициент "
              "умножения в i-й ветви. За единицу младшего разряда принимается")
    formula(fstep, "=", 1, khz)
    formula(fi, "=", fi0, "+", ai, "·", branch_ref, ",", _text("   i = 1, …, 4"))
    formula(_sub("k", "i"), "=", _ratio(fi0, branch_ref), "+", ai)
    paragraph("Частота пятой ветви уменьшается при увеличении старшей цифры, поскольку "
              "из суммы первых четырёх частот вычитается пятая.")
    formula(_freq(5), "=", f5, "−", _sub("a", 5), "·", fifth_ref)

    paragraph(f"Для разностного смесителя при заданном порядке комбинационных "
              f"составляющих p = {p} коэффициент допустимого отношения частот равен")
    formula(A, "=", _ratio(_row(_id("p"), "−", 1), _row(_id("p"), "+", 1)), "=",
            _ratio(_row(p, "−", 1), _row(p, "+", 1)), "=", _fraction(r["A"]))
    formula(f5, "≥", _ratio(A, _row(1, "−", A)), fmax, "+",
            _sub("a", _row(5, ",", _text("max"))), "·", fifth_ref)
    formula(f5, "≥", _fraction(r["A"] / (1 - r["A"])), "·", values["upper_mhz"], "+",
            r["a5max"], "·", 10, "=", _num(bound / 1000, 4), mhz)
    previous = _sum(_row(_id("i"), "=", 1), _row(_id("N"), "−", 1), fi0)
    formula(_freq("N", "min"), "≥", "(", _id("p"), "+", 1, ")", "[", previous, "+",
            "(", _power(10, _row(_id("N"), "−", 1)), "−", 1, ")", fstep, "]")
    paragraph("Для предварительной оценки принимаются равенства на нижних границах. "
              "Выразим частоты второй, третьей и четвёртой ветвей через частоту первой.")
    for branch in range(2, 5):
        slope, intercept = r["coefficients"][branch - 1]
        previous_minima = _join([_freq(i, "min") for i in range(1, branch)], "+")
        span = 10**(branch - 1) - 1
        formula(_freq(branch, "min"), "=", p + 1, "(", previous_minima, "+", span, fstep, ")",
                "=", slope, f1, "+", intercept, fstep)
    paragraph("Постоянные слагаемые взаимно сокращаются на выходе при равенстве "
              "суммы четырёх начальных частот максимальной частоте пятой ветви.")
    formula(f5, "=", _sum(_row(_id("i"), "=", 1), 4, fi0), "=",
            r["total_slope"], f1, "+", r["total_intercept"], fstep)
    paragraph(f"При предварительном значении частоты пятой ветви {_format(bound, 4)} кГц "
              "для первой ветви получаем нижнюю оценку")
    first_comparison = "=" if (first_lower * 1000).denominator == 1 else "≈"
    formula(f1, "=", _ratio(_row(_num(bound, 4), "−", r["total_intercept"], "·", 1),
                            r["total_slope"]), first_comparison, first_lower, khz)

    paragraph("Первую частоту выбираем кратной 10 кГц. Сумма частот первых двух ветвей "
              "должна быть кратна 100 кГц, первых трёх — 1000 кГц, всех четырёх — "
              "10 000 кГц. Тогда сумму четырёх начальных частот можно получить в пятой "
              "ветви целым коэффициентом умножения её опоры 10 МГц.")
    paragraph("Для первой ветви выбираем наименьшую положительную частоту, "
              "кратную 10 кГц и не меньшую найденной границы.")
    formula(f1, "=", bases[0], khz)

    branch_intro = (
        "Пересчитаем вторую ветвь при выбранной частоте первой.",
        "В расчёт третьей ветви подставляем принятые частоты первой и второй.",
        "Для четвёртой ветви используем принятые частоты всех трёх предыдущих ветвей.",
    )
    for idx, raw in enumerate(r["lower_limits_khz"], 1):
        prior = sum(bases[:idx])
        chosen_sum = prior + bases[idx]
        f = _freq(idx + 1, "min")
        span = 10**idx - 1
        previous = [_freq(j, "min") for j in range(1, idx+1)]
        paragraph(branch_intro[idx-1])
        formula(f, "≥", "(", _id("p"), "+", 1, ")", "(", _join(previous, "+"),
                "+", span, fstep, ")")
        formula(f, "≥", p + 1, "(", _join(bases[:idx], "+"), "+", span, "·", 1, ")",
                "=", raw, khz)
        minimum = prior + raw
        unit = 10**(idx+1)
        how_many = ("двух", "трёх", "четырёх")[idx-1]
        paragraph(f"Нижняя граница суммы первых {how_many} частот равна")
        formula(_join(previous + [f], "+"), "≥", prior, "+", raw, "=", minimum, khz)
        subtract = ("частоту первой ветви", "сумму первых двух частот",
                    "сумму первых трёх частот")[idx-1]
        paragraph(f"Округляем сумму вверх до кратного {_format(unit)} кГц. "
                  f"Получаем {_format(chosen_sum)} кГц. Чтобы найти частоту "
                  f"этой ветви, вычтем {subtract}.")
        formula(f, "=", chosen_sum, "−", prior, "=", bases[idx], khz)
    formula(f5, "=", _join(bases[:4], "+"), "=", bases[4], khz)

    paragraph("Допустимые цифры определяются шагом настройки и границами рабочего диапазона. "
              "Из них используются сочетания, соответствующие частотам заданной сетки.")
    digit_lists = []
    for unit in REFERENCES:
        digits = sorted({(f // unit) % 10 for f in range(lower, last + 1, step)})
        digit_lists.append(digits)
    # Одинаковые наборы соседних разрядов удобно записывать одной группой.
    groups = []
    for idx, digits in enumerate(digit_lists, 1):
        if groups and groups[-1][1] == digits:
            groups[-1][0].append(idx)
        else:
            groups.append(([idx], digits))
    for indices, digits in groups:
        formula(_join([_sub("a", i) for i in indices], ","), "∈", _digit_set(digits))
    paragraph("Разделим начальную частоту каждой ветви на её опорную частоту. "
              "Для первых четырёх ветвей к полученному числу прибавим цифру настройки, "
              "для пятой — вычтем её.")
    for i in range(0, 4, 2):
        pair = []
        for j in (i, i + 1):
            if pair:
                pair.extend([",", _text("   ")])
            pair.extend([_sub("k", j + 1), "=", _ratio(bases[j], REFERENCES[j]), "+",
                        _sub("a", j + 1), "=", factors[j], "+", _sub("a", j + 1)])
        formula(*pair)
    formula(_sub("k", 5), "=", _ratio(bases[4], REFERENCES[4]), "−", _sub("a", 5),
            "=", factors[4], "−", _sub("a", 5))

    paragraph("Для заданной сетки получаем следующие границы коэффициентов умножения.")
    bounds = [(i + 1, "min", factors[i] + min(digit_lists[i])) for i in range(4)]
    bounds.extend([(5, "max", factors[4] - r["a5min"]),
                   (5, "min", factors[4] - r["a5max"])])
    formula(_join([_row(_sub("k", _row(i, ",", _text(limit))), "=", value)
                   for i, limit, value in bounds], _row(",", _text(" "))))

    figure("references", "Функциональная схема датчика опорных частот")
    return blocks


def calculate(params):
    """Возвращает исходные данные, вычисленные величины и свежие блоки расчёта."""
    values, lower, upper = _parameters(params)
    metrics = _model(values, lower, upper)
    blocks = _report(values, metrics)
    result = {k: _json_number(v) if isinstance(v, Fraction) else v for k, v in metrics.items()}
    return {"inputs": {k: _json_number(v) for k, v in values.items()},
            "result": result, "blocks": blocks}
