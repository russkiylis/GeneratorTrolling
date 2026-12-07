"""БКФ с ФНЧ Чебышёва третьего порядка, расчёт по гл. 3 пособия ЛЭТИ."""

import math
from fractions import Fraction

from ssc import _format as _decimal, _formula, _freq, _id, _power, _ratio, _row, _sub, _tag, _text


DEFAULTS = {
    "lower_mhz": 2.5, "upper_mhz": 20, "overlap": 1.5, "branch": 6,
    "load_ohm": 50, "power_w": None,
}
FIELD_NAMES = {
    "lower_mhz": "нижняя частота", "upper_mhz": "верхняя частота",
    "overlap": "коэффициент перекрытия", "branch": "номер фильтра",
    "load_ohm": "сопротивление нагрузки", "power_w": "мощность в нагрузке",
}
# Табл. 3.1 пособия, с. 54. Для n = 3: δ (дБ), ε², c₁ = c₃, l₂.
PROTOTYPES = {
    0.1: (0.0233, 1.0316, 1.1474),
    0.25: (0.0593, 1.3034, 1.1463),
    0.5: (0.122, 1.5963, 1.0967),
    1: (0.2589, 2.0236, 0.9941),
}
RIPPLE_DB = 1
_, C_PROTO, L_PROTO = PROTOTYPES[RIPPLE_DB]
VOLTAGE_FACTOR = 1.3

# Табл. 3.2 в печатной нумерации, с. 56. В порядке номеров строк:
# ёмкость, пФ; допустимое ВЧ-напряжение, В; реактивная мощность, вар.
CAPACITORS = (
    (1.5, 6000, 5000), (2.2, 6000, 5000), (3.3, 6000, 5000),
    (4.7, 3500, 4000), (6.8, 3500, 6000), (10, 3500, 6000),
    (15, 3500, 4000), (18, 3500, 4000), (22, 3500, 4000),
    (27, 3500, 6000), (33, 3500, 4000), (39, 3500, 4000),
    (47, 3500, 4000), (56, 3500, 4000), (68, 3500, 4000),
    (82, 4000, 8000), (100, 4000, 8000), (120, 4000, 8000),
    (150, 3500, 6000), (180, 4000, 10000), (220, 3500, 8000),
    (270, 4000, 15000), (330, 3500, 8000), (470, 4000, 20000),
    (680, 4000, 25000), (1000, 4000, 30000), (1500, 4000, 40000),
    (2200, 4000, 50000), (3300, 4000, 60000), (4700, 4000, 70000),
    (6800, 4000, 80000), (10000, 4000, 90000),
)


def _format(value, places=3):
    # Сохраняем значащие цифры в пользовательских подстановках, в том числе
    # если значение столь мало, что обычное округление дало бы ровно ноль.
    if value and (abs(value) < 0.5 * 10**-places or abs(value) >= 1e9):
        mantissa, exponent = f"{value:.{places}e}".split("e")
        superscript = str(int(exponent)).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
        return mantissa.rstrip("0").rstrip(".").replace(".", ",") + "·10" + superscript
    return _decimal(value, places)


def _num(value, places=3):
    return _tag("mn", text=_format(value, places))


def attenuation_db(omega, epsilon2):
    """Затухание по мощности при нормированной частоте omega."""
    t3 = 4 * omega ** 3 - 3 * omega
    return 10 * math.log10(1 + epsilon2 * t3 ** 2)


def _parameters(params):
    if not isinstance(params, dict) or set(params) - DEFAULTS.keys():
        raise ValueError("Проверь названия полей расчёта БКФ.")
    values = {}
    for field, default in DEFAULTS.items():
        raw = params.get(field, default)
        if field == "power_w" and (raw is None or str(raw).strip() == ""):
            values[field] = None
            continue
        try:
            value = float(str(raw).strip().replace(",", "."))
            if not math.isfinite(value) or value <= 0:
                raise ValueError
        except (ValueError, OverflowError):
            raise ValueError(f"В поле «{FIELD_NAMES[field]}» требуется положительное число.") from None
        values[field] = value
    if values["upper_mhz"] <= values["lower_mhz"]:
        raise ValueError("Верхняя частота должна быть выше нижней.")
    if not 1 < values["overlap"] <= 2:
        raise ValueError("Коэффициент перекрытия должен быть больше 1 и не выше 2.")
    if not values["branch"].is_integer():
        raise ValueError("Номер фильтра должен быть целым числом.")
    values["branch"] = int(values["branch"])
    return values


def _model(v):
    low, high, overlap = v["lower_mhz"], v["upper_mhz"], v["overlap"]
    branch, load, power = v["branch"], v["load_ohm"], v["power_w"]
    raw_count = math.log(high / low) / math.log(overlap)
    if not math.isfinite(raw_count) or raw_count > 1000 + 1e-9:
        raise ValueError("Для заданных границ таблица превышает 1000 поддиапазонов.")
    # При точной кратности (например, 1,5³) логарифм может перейти через целое
    # на одну единицу последнего знака. Решаем неравенство по десятичным входам.
    exact_ratio = Fraction(str(high)) / Fraction(str(low))
    count = max(1, math.floor(raw_count))
    if Fraction(str(overlap)) ** count < exact_ratio:
        count += 1
    if count > 1000:
        raise ValueError("Для заданных границ таблица превышает 1000 поддиапазонов.")
    if branch > count:
        raise ValueError(f"Для этого диапазона требуется {count} фильтр(ов). Укажи номер от 1 до {count}.")
    actual_k = (high / low) ** (1 / count)
    edges = [low * actual_k ** i for i in range(count)] + [high]
    bottom, cutoff = edges[branch - 1:branch + 1]
    omega_stop = 2 / actual_k
    epsilon2 = 10 ** (RIPPLE_DB / 10) - 1
    angular = 2 * math.pi * cutoff * 1e6
    c_pf = C_PROTO / (load * angular) * 1e12
    l_uh = L_PROTO * load / angular * 1e6
    if not all(math.isfinite(x) and x > 0 for x in (c_pf, l_uh, angular, 2 * bottom)):
        raise ValueError("Числовой диапазон расчёта превышен. Проверь единицы исходных величин.")
    nominal = row = voltage_max = reactive_max = None
    if CAPACITORS[0][0] <= c_pf <= CAPACITORS[-1][0]:
        row, (nominal, voltage_max, reactive_max) = min(
            enumerate(CAPACITORS, 1), key=lambda item: abs(item[1][0] - c_pf))
    design_reactive_per_w = VOLTAGE_FACTOR ** 2 * load * angular * c_pf * 1e-12
    reactive_per_w = (VOLTAGE_FACTOR ** 2 * load * nominal * 1e-12 * angular
                      if nominal is not None else None)
    voltage = VOLTAGE_FACTOR * math.sqrt(2 * load * power) if power is not None else None
    reactive = reactive_per_w * power if power is not None and nominal is not None else None
    return {
        "count": count, "count_raw": raw_count, "overlap_actual": actual_k,
        "bands_mhz": list(map(list, zip(edges, edges[1:]))),
        "branch_low_mhz": bottom, "cutoff_mhz": cutoff, "harmonic_mhz": 2 * bottom,
        "omega_stop": omega_stop, "epsilon2": epsilon2,
        "attenuation_db": attenuation_db(omega_stop, epsilon2),
        "capacitance_pf": c_pf, "inductance_uh": l_uh,
        "capacitor_pf": nominal, "capacitor_row": row, "voltage_limit_v": voltage_max,
        "reactive_limit_var": reactive_max, "voltage_v": voltage, "reactive_var": reactive,
        "design_reactive_per_w": design_reactive_per_w,
        "design_reactive_var": design_reactive_per_w * power if power is not None else None,
        "nominal_reactive_per_w": reactive_per_w,
        "ratings_ok": (voltage <= voltage_max and reactive <= reactive_max) if reactive is not None else None,
        "is_sqrt_two": exact_ratio ** 2 == 2 ** count,
    }


def _sqrt(*args):
    return _tag("msqrt", _row(*args))


def _root(index, value):
    return _tag("mroot", _row(value), _row(index))


def _log(*args):
    return _row(_text("lg"), "(", *args, ")")


def _report(v, r):
    k = _sub("k", "д")
    low, high, load = v["lower_mhz"], v["upper_mhz"], v["load_ohm"]
    branch, power = v["branch"], v["power_w"]
    bottom, cutoff = r["branch_low_mhz"], r["cutoff_mhz"]
    omega, eps = r["omega_stop"], r["epsilon2"]
    c_pf, l_uh = r["capacitance_pf"], r["inductance_uh"]
    nominal = r["capacitor_pf"]
    w, p_load, r_load = _sub("ω", "гр"), _sub("P", "н"), _sub("R", "н")
    f_low, f_high = _freq("н"), _freq("в")
    f_branch = _freq(f"гр,{branch}")
    f_bottom = _freq(f"н,{branch}")
    f_harm = _freq("2,мин")
    omega_z = _sub("Ω", "з")
    e2 = _power(_id("ε"), 2)
    mhz, pf, uh = [_text(" " + unit) for unit in ("МГц", "пФ", "мкГн")]
    blocks = []

    def heading(level, text):
        blocks.append({"type": "heading", "level": level, "text": text})

    def paragraph(text):
        blocks.append({"type": "paragraph", "text": text})

    def formula(*args):
        blocks.append(_formula(*args))

    def figure(key, caption):
        blocks.append({"type": "figure", "key": key, "text": caption})

    heading(1, "Блок коммутируемых фильтров")
    heading(2, "Расчёт числа коммутируемых фильтров")
    paragraph(f"Рабочий диапазон передатчика составляет {_format(low)}–{_format(high)} МГц. "
              f"При заданном коэффициенте перекрытия {_format(v['overlap'])} "
              "расчётное число фильтров равно")
    formula(_sub("m", "расч"), "=", _ratio(_log(_ratio(f_high, f_low)), _log(k)), "=",
            _ratio(_log(_ratio(_num(high), _num(low))), _log(_num(v["overlap"]))),
            "≈", _num(r["count_raw"], 3))
    paragraph("Принимаем наименьшее целое число фильтров, при котором коэффициент "
              "перекрытия укладывается в заданный предел.")
    formula(_id("m"), "=", r["count"])
    paragraph("Уточним коэффициент перекрытия для принятого числа фильтров.")
    exact_k = [_sqrt(2), "≈"] if r["is_sqrt_two"] else []
    formula(k, "=", _root(_id("m"), _ratio(f_high, f_low)), "=",
            _root(r["count"], _ratio(_num(high), _num(low))),
            "=" if exact_k else "≈", *exact_k, _num(r["overlap_actual"], 4))
    paragraph("Верхняя граница поддиапазона совпадает с частотой среза соответствующего ФНЧ.")
    formula(_freq("гр,i"), "=", f_low, "·", _power(k, _id("i")))
    blocks.append({"type": "table", "text": "Частотные границы поддиапазонов",
                   "columns": ["Номер ФНЧ", "Нижняя частота настройки, МГц", "Частота среза, МГц"],
                   "rows": [[str(i), _format(a, 3), _format(b, 3)]
                            for i, (a, b) in enumerate(r["bands_mhz"], 1)]})

    heading(2, "Определение элементов фильтра")
    paragraph(f"Для подавления высших гармоник на выходе оконечного каскада включён "
              f"блок переключаемых ФНЧ. Рассчитаем фильтр № {branch}, который работает "
              f"при настройке передатчика от {_format(bottom)} до {_format(cutoff)} МГц.")
    figure("bkf_filter", "Электрическая схема фильтра нижних частот")
    paragraph("В начале поддиапазона вторая гармоника ближе всего к частоте среза "
              "и ослабляется слабее всего. Определим её частоту.")
    formula(f_harm, "=", 2, "·", f_bottom, "≈", 2, "·", _num(bottom), "≈",
            _num(r["harmonic_mhz"]), mhz)
    paragraph("Нормализованная частота второй гармоники равна отношению её частоты "
              "к частоте среза выбранного фильтра.")
    formula(omega_z, "=", _ratio(f_harm, f_branch), "=", _ratio(2, k), "≈",
            _ratio(2, _num(r["overlap_actual"], 4)), "≈", _num(omega, 4))
    paragraph("Принимаем неравномерность АЧХ в полосе пропускания 1 дБ. "
              "Соответствующий параметр характеристики Чебышёва равен")
    formula(e2, "=", _power(10, _ratio(_sub("Δ", "дБ"), 10)), "−", 1, "=",
            _power(10, _ratio(RIPPLE_DB, 10)), "−", 1, "≈", _num(eps, 4))
    paragraph("Фильтр работает на согласованную линию. Поэтому сопротивление нагрузки "
              "равно волновому сопротивлению линии.")
    formula(r_load, "=", _sub("ρ", "л"), "=", _num(load), _text(" Ом"))
    paragraph("Для заданного третьего порядка найдём значение полинома Чебышёва на частоте второй гармоники.")

    def cheb_sum(x, exponent, inverse):
        base = _row("(", x, "+", _sqrt(_power(x, 2), "−", 1), ")")
        return _row(_power(base, exponent), "+", _power(base, inverse))

    tn = _row(_sub("T", "n"), "(", _id("Ω"), ")")
    formula(tn, "=", _ratio(cheb_sum(_id("Ω"), _id("n"), _row("−", _id("n"))), 2))
    t_stop = 4 * omega ** 3 - 3 * omega
    t3 = _row(_sub("T", 3), "(", omega_z, ")")
    # Оба слагаемых формулы (3.3) для фильтра третьего порядка.
    formula(t3, "≈", _ratio(cheb_sum(_num(omega, 4), 3, "−3"), 2),
            "≈", _num(t_stop, 4))
    paragraph("Затухание второй гармоники на нижней частоте настройки составит")
    formula(_sub("a", 2), "=", 10, "·", _log(1, "+", e2, "·", _power(t3, 2)),
            "≈", 10, "·", _log(1, "+", _num(eps, 4), "·", _power(_num(t_stop, 4), 2)),
            "≈", _num(r["attenuation_db"], 2), _text(" дБ"))
    paragraph("Коэффициенты нормированного ФНЧ третьего порядка при согласованной "
              "нагрузке выбираем по следующей таблице.")
    blocks.append({"type": "table", "text": "Коэффициенты фильтра Чебышёва третьего порядка",
                   "columns": ["δ, дБ", "ε²", "c₁", "l₂", "c₃"],
                   "rows": [[_format(delta), _format(e2_tab, 4), _format(c, 4),
                             _format(l2, 4), _format(c, 4)]
                            for delta, (e2_tab, c, l2) in PROTOTYPES.items()]})
    paragraph("При выбранной неравномерности 1 дБ получаем")
    formula(_sub("c", 1), "=", _sub("c", 3), "=", _num(C_PROTO, 4), ",", _text(" "),
            _sub("l", 2), "=", _num(L_PROTO, 4))
    paragraph("Пересчитаем ёмкости и индуктивность прототипа на заданное "
              "сопротивление нагрузки и граничную частоту выбранного фильтра.")
    formula(w, "=", 2, _id("π"), f_branch, "≈", 2, _id("π"), "·", _num(cutoff), "·",
            _power(10, 6), "≈", _num(2 * math.pi * cutoff, 3), "·", _power(10, 6), _text(" рад/с"))
    denom = _row(2, _id("π"), "·", _num(cutoff), "·", _power(10, 6))
    formula(_sub("C", 1), "=", _sub("C", 3), "=", _ratio(_sub("c", 1), _row(r_load, w)),
            "≈", _ratio(_num(C_PROTO, 4), _row(_num(load), "·", denom)), "≈", _num(c_pf, 2), pf)
    formula(_sub("L", 2), "=", _ratio(_row(_sub("l", 2), r_load), w),
            "≈", _ratio(_row(_num(L_PROTO, 4), "·", _num(load)), denom), "≈", _num(l_uh, 5), uh)
    figure("bkf_nominals", f"ФНЧ № {branch} с расчётными значениями элементов")

    pq1, pq3 = _sub("P", "Q1"), _sub("P", "Q3")
    factor = _power(_num(VOLTAGE_FACTOR), 2)
    power_value = f" ({_format(power)} Вт)" if power is not None else ""
    paragraph("Двухтактная схема оконечного каскада и работа транзисторов в классе B "
              "снижают уровень высших гармоник. Поэтому при выборе конденсаторов "
              "достаточно оценить их реактивную мощность по первой гармонике. За Pн принимаем "
              "мощность этой гармоники, которую оба плеча вместе отдают в согласованную "
              f"нагрузку{power_value}.")
    paragraph("Конденсаторы C₁ и C₃ включены в поперечные ветви фильтра. При заданном "
              "напряжении ток через конденсатор растёт с частотой, поэтому берём верхнюю "
              f"частоту поддиапазона — {_format(cutoff)} МГц. Амплитуду напряжения на "
              "конденсаторе принимаем в 1,3 раза больше амплитуды на нагрузке. Для каждого "
              f"конденсатора подставляем расчётную ёмкость {_format(c_pf, 2)} пФ.")
    if power is None:
        input_power = p_load
        answer = [_num(r["design_reactive_per_w"], 3), "·", _ratio(p_load, _text("Вт")), _text(" вар")]
    else:
        input_power = _num(power)
        answer = [_num(r["design_reactive_var"] / 1000, 3), _text(" кВ·А")]
    formula(pq1, "=", pq3, "=", factor, "·", 2, _id("π"), p_load, r_load,
            f_branch, _sub("C", "1,3"))
    formula(pq1, "=", pq3, "≈", factor, "·", 2, _id("π"), "·", input_power, "·",
            _num(load), "·", _num(cutoff), "·", _power(10, 6), "·",
            _num(c_pf, 2), "·", _power(10, "−12"), "≈", *answer)

    winding = f"Катушка индуктивностью {_format(l_uh, 5)} мкГн изготавливается индивидуально."
    if nominal is None:
        paragraph(f"Расчётная ёмкость {_format(c_pf, 2)} пФ выходит за пределы "
                  "табличного ряда конденсаторов К15У (1,5–10 000 пФ).")
        paragraph(winding)
    elif r["ratings_ok"] is False:
        paragraph(f"Для ближайшего номинала К15У ({_format(nominal)} пФ) нагрузка превышает допустимую.")
        paragraph(winding)
    else:
        paragraph(f"Для C₁ и C₃ выбираем конденсаторы К15У ёмкостью {_format(nominal)} пФ. " + winding)
    return blocks


def calculate(params):
    """Расчёт БКФ и редактируемая глава из тех же блоков, которые выводятся в браузере."""
    values = _parameters(params)
    try:
        result = _model(values)
        for value in result.values():
            if isinstance(value, float) and not math.isfinite(value):
                raise ArithmeticError
        blocks = _report(values, result)
    except ArithmeticError:
        raise ValueError("Проверь порядок величин частот, сопротивления и мощности.") from None
    return {"section": "bkf", "inputs": values, "result": result, "blocks": blocks}
