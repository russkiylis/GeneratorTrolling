"""БКФ с ФНЧ Чебышёва третьего и пятого порядков, гл. 3 пособия ЛЭТИ."""

import math
from decimal import Decimal
from fractions import Fraction

from ssc import _format as _decimal, _formula, _freq, _id, _power, _ratio, _row, _sub, _tag, _text


DEFAULTS = {
    "lower_mhz": 2.5, "upper_mhz": 20, "overlap": 1.5, "branch": 6,
    "load_ohm": 50, "power_w": None, "filter_order": 3,
}
FIELD_NAMES = {
    "lower_mhz": "нижняя частота", "upper_mhz": "верхняя частота",
    "overlap": "коэффициент перекрытия", "branch": "номер фильтра",
    "load_ohm": "сопротивление нагрузки", "power_w": "мощность в нагрузке",
    "filter_order": "порядок ФНЧ",
}
# Табл. 3.1 пособия, с. 54. Порядок → δ, дБ → (ε², c₁, l₂, c₃[, l₄, c₅]).
PROTOTYPES = {
    3: {
        0.1: (0.0233, 1.0316, 1.1474, 1.0316),
        0.25: (0.0593, 1.3034, 1.1463, 1.3034),
        0.5: (0.122, 1.5963, 1.0967, 1.5963),
        1: (0.2589, 2.0236, 0.9941, 2.0236),
    },
    5: {
        0.1: (0.0233, 1.1468, 1.3712, 1.9750, 1.3712, 1.1468),
        0.25: (0.0593, 1.3824, 1.3264, 2.2091, 1.3264, 1.3824),
        0.5: (0.122, 1.7058, 1.2296, 2.5408, 1.2296, 1.7058),
        1: (0.2589, 2.1349, 1.0911, 3.0009, 1.0911, 2.1349),
    },
}
RIPPLE_DB = 1
VOLTAGE_FACTOR = 1.3
E24 = (10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30,
       33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91)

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


def _chebyshev(omega, order):
    if order == 3:
        return 4 * omega ** 3 - 3 * omega
    if order == 5:
        return omega * (16 * omega ** 4 - 20 * omega ** 2 + 5)
    raise ValueError("Для ФНЧ поддерживаются порядки 3 и 5.")


def attenuation_db(omega, epsilon2, filter_order=3):
    """Точная характеристика Чебышёва для АЧХ, включая полосу пропускания."""
    return 10 * math.log10(1 + epsilon2 * _chebyshev(omega, filter_order) ** 2)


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
    if values["filter_order"] not in PROTOTYPES:
        raise ValueError("Для ФНЧ поддерживаются порядки 3 и 5.")
    values["filter_order"] = int(values["filter_order"])
    return values


def _nearest_e24(value):
    size = Decimal(str(value))
    step = Decimal(1).scaleb(size.adjusted() - 1)
    # Верхний кандидат — первый номинал следующей декады.
    mantissa = min((*E24, 100), key=lambda k: abs(k * step - size))
    return float(mantissa * step)


def _capacitor(coefficient, angular, load, power, order):
    c_pf = coefficient / (load * angular) * 1e12
    if not math.isfinite(c_pf) or c_pf <= 0:
        raise ArithmeticError
    nominal = None
    if order == 5:
        nominal = _nearest_e24(c_pf)
    elif CAPACITORS[0][0] <= c_pf <= CAPACITORS[-1][0]:
        nominal = min(CAPACITORS, key=lambda item: abs(item[0] - c_pf))[0]
    row = voltage_max = reactive_max = None
    for index, (tabulated_pf, voltage_rating, reactive_rating) in enumerate(CAPACITORS, 1):
        if tabulated_pf == nominal:
            row, voltage_max, reactive_max = index, voltage_rating, reactive_rating
            break
    design_reactive_per_w = VOLTAGE_FACTOR ** 2 * coefficient
    reactive_per_w = (VOLTAGE_FACTOR ** 2 * load * nominal * 1e-12 * angular
                      if nominal is not None else None)
    voltage = VOLTAGE_FACTOR * math.sqrt(2 * load * power) if power is not None else None
    reactive = reactive_per_w * power if power is not None and nominal is not None else None
    cap = {
        "capacitance_pf": c_pf,
        "capacitor_pf": nominal, "capacitor_row": row, "voltage_limit_v": voltage_max,
        "reactive_limit_var": reactive_max, "voltage_v": voltage, "reactive_var": reactive,
        "design_reactive_per_w": design_reactive_per_w,
        "design_reactive_var": design_reactive_per_w * power if power is not None else None,
        "nominal_reactive_per_w": reactive_per_w,
        "ratings_ok": (voltage <= voltage_max and reactive <= reactive_max)
                      if row is not None and reactive is not None else None,
    }
    if any(isinstance(value, float) and not math.isfinite(value) for value in cap.values()):
        raise ArithmeticError
    return cap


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
    omega_stop = 1.0 if exact_ratio == 2 ** count else 2 / actual_k
    epsilon2 = 10 ** (RIPPLE_DB / 10) - 1
    angular = 2 * math.pi * cutoff * 1e6
    order = v["filter_order"]
    _, c1, l2, c3, *_ = PROTOTYPES[order][RIPPLE_DB]
    approximate = order == 5 and omega_stop > 1
    t_stop = 16 * omega_stop ** 5 if approximate else _chebyshev(omega_stop, order)
    l_uh = l2 * load / angular * 1e6
    if not all(math.isfinite(x) and x > 0 for x in (l_uh, angular, 2 * bottom)):
        raise ValueError("Числовой диапазон расчёта превышен. Проверь единицы исходных величин.")
    result = {
        "count": count, "count_raw": raw_count, "overlap_actual": actual_k,
        "bands_mhz": list(map(list, zip(edges, edges[1:]))),
        "branch_low_mhz": bottom, "cutoff_mhz": cutoff, "harmonic_mhz": 2 * bottom,
        "omega_stop": omega_stop, "epsilon2": epsilon2,
        "stop_polynomial": t_stop, "attenuation_method": "leading_term" if approximate else "exact",
        "attenuation_db": 10 * math.log10(1 + epsilon2 * t_stop ** 2),
        "exact_attenuation_db": attenuation_db(omega_stop, epsilon2, order),
        "inductance_uh": l_uh, **_capacitor(c1, angular, load, power, order),
        "is_sqrt_two": exact_ratio ** 2 == 2 ** count,
    }
    if order == 5:
        result["center_capacitor"] = _capacitor(c3, angular, load, power, order)
    return result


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
    order = v["filter_order"]
    order_word = "пятого" if order == 5 else "третьего"
    _, c1, l2, c3, *_ = PROTOTYPES[order][RIPPLE_DB]
    center = r.get("center_capacitor")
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
    t_stop = r["stop_polynomial"]
    tn_stop = _row(_sub("T", order), "(", omega_z, ")")
    approximate = r["attenuation_method"] == "leading_term"
    if approximate:
        paragraph("На частоте второй гармоники оценим полином Чебышёва пятого порядка "
                  "по его старшему члену.")
        formula(tn_stop, "≈", _power(2, _row(5, "−", 1)), "·", _power(omega_z, 5),
                "≈", 16, "·", _power(_num(omega, 4), 5), "≈", _num(t_stop, 4))
        paragraph("Получаем приближённую оценку затухания второй гармоники")
    elif order == 5:
        paragraph("Вторая гармоника совпадает с частотой среза. В этой точке полином "
                  "Чебышёва равен единице.")
        formula(tn_stop, "=", _sub("T", 5), "(", 1, ")", "=", 1)
        paragraph("Затухание на границе полосы пропускания составит")
    else:
        paragraph("Для заданного третьего порядка найдём значение полинома Чебышёва на "
                  "частоте второй гармоники.")

        def cheb_sum(x, exponent, inverse):
            base = _row("(", x, "+", _sqrt(_power(x, 2), "−", 1), ")")
            return _row(_power(base, exponent), "+", _power(base, inverse))

        tn = _row(_sub("T", "n"), "(", _id("Ω"), ")")
        formula(tn, "=", _ratio(cheb_sum(_id("Ω"), _id("n"), _row("−", _id("n"))), 2))
        formula(tn_stop, "≈", _ratio(cheb_sum(_num(omega, 4), order, _row("−", order)), 2),
                "≈", _num(t_stop, 4))
        paragraph("Затухание второй гармоники на нижней частоте настройки составит")
    formula(_sub("a", 2), "=", 10, "·", _log(1, "+", e2, "·", _power(tn_stop, 2)),
            "≈", 10, "·", _log(1, "+", _num(eps, 4), "·", _power(_num(t_stop, 4), 2)),
            "≈", _num(r["attenuation_db"], 3 if approximate else 2), _text(" дБ"))
    paragraph(f"Коэффициенты нормированного ФНЧ {order_word} порядка при согласованной "
              "нагрузке выбираем по следующей таблице.")
    blocks.append({"type": "table", "text": f"Коэффициенты фильтра Чебышёва {order_word} порядка",
                   "columns": ["δ, дБ", "ε²", "c₁", "l₂", "c₃", "l₄", "c₅"][:order + 2],
                   "rows": [[_format(delta), *[_format(value, 4) for value in row]]
                            for delta, row in PROTOTYPES[order].items()]})
    paragraph("При выбранной неравномерности 1 дБ получаем")
    if center:
        formula(_sub("c", 1), "=", _sub("c", 5), "=", _num(c1, 4), ",", _text(" "),
                _sub("c", 3), "=", _num(c3, 4))
        formula(_sub("l", 2), "=", _sub("l", 4), "=", _num(l2, 4))
    else:
        formula(_sub("c", 1), "=", _sub("c", 3), "=", _num(c1, 4), ",", _text(" "),
                _sub("l", 2), "=", _num(l2, 4))
    paragraph("Пересчитаем ёмкости и индуктивность прототипа на заданное "
              "сопротивление нагрузки и граничную частоту выбранного фильтра.")
    formula(w, "=", 2, _id("π"), f_branch, "≈", 2, _id("π"), "·", _num(cutoff), "·",
            _power(10, 6), "≈", _num(2 * math.pi * cutoff, 3), "·", _power(10, 6), _text(" рад/с"))
    denom = _row(2, _id("π"), "·", _num(cutoff), "·", _power(10, 6))
    formula(_sub("C", 1), "=", _sub("C", order), "=", _ratio(_sub("c", 1), _row(r_load, w)),
            "≈", _ratio(_num(c1, 4), _row(_num(load), "·", denom)), "≈", _num(c_pf, 2), pf)
    if center:
        formula(_sub("C", 3), "=", _ratio(_sub("c", 3), _row(r_load, w)),
                "≈", _ratio(_num(c3, 4), _row(_num(load), "·", denom)), "≈",
                _num(center["capacitance_pf"], 2), pf)
    equal_l4 = ["=", _sub("L", 4)] if center else []
    formula(_sub("L", 2), *equal_l4, "=", _ratio(_row(_sub("l", 2), r_load), w),
            "≈", _ratio(_row(_num(l2, 4), "·", _num(load)), denom), "≈", _num(l_uh, 5), uh)
    figure("bkf_nominals", f"ФНЧ № {branch} с расчётными значениями элементов")

    factor = _power(_num(VOLTAGE_FACTOR), 2)
    power_value = f" ({_format(power)} Вт)" if power is not None else ""
    paragraph("Двухтактная схема оконечного каскада и работа транзисторов в классе B "
              "снижают уровень высших гармоник. Поэтому при выборе конденсаторов "
              "достаточно оценить их реактивную мощность по первой гармонике. За Pн принимаем "
              "мощность этой гармоники, которую оба плеча вместе отдают в согласованную "
              f"нагрузку{power_value}.")
    labels = "C₁, C₃ и C₅" if center else "C₁ и C₃"
    if center:
        values = (f"Для крайних конденсаторов подставляем {_format(c_pf, 2)} пФ, "
                  f"для среднего — {_format(center['capacitance_pf'], 2)} пФ.")
    else:
        values = f"Для каждого конденсатора подставляем расчётную ёмкость {_format(c_pf, 2)} пФ."
    paragraph(f"Конденсаторы {labels} включены в поперечные ветви фильтра. При заданном "
              "напряжении ток через конденсатор растёт с частотой, поэтому берём верхнюю "
              f"частоту поддиапазона — {_format(cutoff)} МГц. Амплитуду напряжения на "
              "конденсаторе принимаем в 1,3 раза больше амплитуды на нагрузке. " + values)

    def capacitor_power(cap, index, *left):
        if power is None:
            input_power = p_load
            answer = [_num(cap["design_reactive_per_w"] / 1000, 6), "·",
                      _ratio(p_load, _text("Вт")), _text(" кВ·А")]
        else:
            input_power = _num(power)
            answer = [_num(cap["design_reactive_var"] / 1000, 3), _text(" кВ·А")]
        formula(*left, "=", factor, "·", 2, _id("π"), p_load, r_load, f_branch, _sub("C", index))
        formula(*left, "≈", factor, "·", 2, _id("π"), "·", input_power, "·",
                _num(load), "·", _num(cutoff), "·", _power(10, 6), "·",
                _num(cap["capacitance_pf"], 2), "·", _power(10, "−12"), "≈", *answer)

    capacitor_power(r, f"1,{order}", _sub("P", "Q1"), "=", _sub("P", f"Q{order}"))
    if center:
        capacitor_power(center, 3, _sub("P", "Q3"))

    def selection(cap, symbols):
        nominal = cap["capacitor_pf"]
        if nominal is None:
            return (f"Расчётная ёмкость {symbols} ({_format(cap['capacitance_pf'], 2)} пФ) "
                    "выходит за пределы табличного ряда К15У (1,5–10 000 пФ).")
        if cap["ratings_ok"] is False:
            return f"Для {symbols} нагрузка на ближайший номинал К15У ({_format(nominal)} пФ) превышает допустимую."
        if center:
            return f"{symbols} — {_format(nominal)} пФ."
        return f"Для {symbols} выбираем конденсаторы К15У ёмкостью {_format(nominal)} пФ."

    if center:
        paragraph("Из ряда E24 выбираем ближайшие к расчётным значениям номиналы конденсаторов.")
        paragraph(selection(r, "C₁ и C₅") + " " + selection(center, "C₃"))
        paragraph(f"Катушки L₂ и L₄ индуктивностью {_format(l_uh, 5)} мкГн каждая изготавливаются индивидуально.")
    else:
        paragraph(selection(r, "C₁ и C₃") +
                  f" Катушка индуктивностью {_format(l_uh, 5)} мкГн изготавливается индивидуально.")
    return blocks


def power_unspecified(params):
    power = params.get("power_w")
    return power is None or (isinstance(power, str) and not power.strip())


def calculate(params, *, output_power_w=None):
    """Расчёт БКФ и редактируемая глава из тех же блоков, которые выводятся в браузере."""
    from_output_stage = (output_power_w is not None and isinstance(params, dict)
                         and power_unspecified(params))
    if from_output_stage:
        params = {**params, "power_w": output_power_w}
    values = _parameters(params)
    try:
        result = _model(values)
        for value in result.values():
            if isinstance(value, float) and not math.isfinite(value):
                raise ArithmeticError
        blocks = _report(values, result)
    except ArithmeticError:
        raise ValueError("Проверь порядок величин частот, сопротивления и мощности.") from None
    model = {"section": "bkf", "inputs": values, "result": result, "blocks": blocks}
    if from_output_stage:
        model["power_source"] = "ok"
    return model


def with_output_power(model, power_w):
    """Обновить проверку конденсаторов при сборке БКФ с сохранённой главой ОК."""
    inputs = model["inputs"]
    if (power_w is None or inputs.get("power_w") == power_w
            or (model.get("power_source") != "ok" and not power_unspecified(inputs))):
        return model
    updated = calculate({**inputs, "power_w": None}, output_power_w=power_w)
    # До рисунка с номиналами расчёт не зависит от выходной мощности.
    def after_nominals(blocks):
        return next((i + 1 for i, b in enumerate(blocks) if b.get("key") == "bkf_nominals"), None)

    start = after_nominals(model["blocks"])
    if start is not None:
        updated["blocks"] = model["blocks"][:start] + updated["blocks"][after_nominals(updated["blocks"]):]
    return updated
