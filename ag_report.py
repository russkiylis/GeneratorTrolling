"""Расчёт ОКГ с кварцем в цепи обратной связи для экрана и Word."""
from math import floor, isclose, log10

from ssc import _format, _formula, _id, _num, _power, _ratio, _row, _sub, _tag, _text


def _number(value, digits=5):
    # Пять значащих цифр сохраняют малые крутизны и не растягивают подстановки.
    places = max(0, digits - 1 - floor(log10(abs(value)))) if value else 0
    return _num(value, places)


def _product(*factors):
    items = [factors[0]]
    for factor in factors[1:]:
        items.extend(["·", factor])
    return _row(*items)


def _brackets(*items):
    return _row("(", *items, ")")


def _sqrt(value):
    return _tag("msqrt", _row(value))


def _scale(value, exponent):
    return _product(_number(value), _power(10, exponent))


def _quantity(value, unit):
    return _row(_number(value), _text(" " + unit))


def _angle(value):
    return _row(_number(value), _text("°"))


def _cos(value):
    return _row(_text("cos"), _brackets(value))


def build_report(inputs, result):
    """Возвращает общие блоки главы в порядке инженерного расчёта ОКГ типа 2."""
    v, r = inputs, result
    calc, chosen = r["calculated"], r["nominals"]
    blocks = []

    def heading(level, text):
        blocks.append({"type": "heading", "level": level, "text": text})

    def paragraph(text):
        blocks.append({"type": "paragraph", "text": text})

    def formula(*items):
        blocks.append(_formula(*items))

    def calculation(symbol, expression, substitution, answer):
        formula(symbol, "=", expression, "≈", substitution, "≈", answer)

    def standard(symbol, key, unit, divisor=1):
        paragraph("Принимаем номинал")
        formula(symbol, "=", _quantity(chosen[key] / divisor, unit))

    pi, theta, beta = _id("π"), _id("θ"), _sub("β", 0)
    alpha0, alpha1 = _sub("α", 0), _sub("α", 1)
    fg, fq, ft = _sub("f", "г"), _sub("f", "кв"), _sub("f", "т")
    pq, rq, c0 = _sub("P", "кв"), _sub("R", "кв"), _sub("C", 0)
    peak, rb, s0 = _sub("i", "кm"), _sub("r", "б"), _sub("S", 0)
    fs, phi = _sub("f", "s"), _sub("φ", "s")
    s10, s1 = _sub("S", "1.0"), _sub("S", 1)
    ic1, ub = _sub("I", "к1"), _sub("U", "б")
    r4, rem, req_tap, req = _sub("R", 4), _sub("R", "эм"), _sub("R′", "эк"), _sub("R", "эк")
    a, k, q, rho = _id("A"), _id("K"), _sub("Q", "к"), _sub("ρ", "к")
    ck, lk, c1, c2, l0 = _sub("C", "к"), _sub("L", "к"), _sub("C", 1), _sub("C", 2), _sub("L", 0)
    delta_sq, rcn = _power(_sub("δ", 1), 2), _sub("R", "к.н")
    uk, ek, limit, sgr = _sub("U", "к"), _sub("E", "к"), _sub("u", "к.доп"), _sub("S", "гр")
    ukgr, p0 = _sub("U", "к.гр"), _sub("P", 0)
    ib0, eb, eb0, re = _sub("I", "б0"), _sub("E", "б"), _sub("E", "б0"), _sub("R", "э")
    ic0, supply, idiv = _sub("I", "к0"), _sub("E", "и.к."), _sub("I", "дел")
    r1, r2, ce = _sub("R", 1), _sub("R", 2), _sub("C", "э")
    cb2, cc, cb1, rn = _sub("C", "бл2"), _sub("C", "св"), _sub("C", "бл1"), _sub("R", "н")
    omega = _sub("ω", "г")

    peak_a = _scale(v["peak_ma"], -3)
    quartz_w = _scale(r["power_mw"], -3)
    # Близкие кварцы из табл. 1.3 различаются на единицы и десятки герц.
    f_khz = _num(v["quartz_khz"], 3)
    f_hz = _product(f_khz, _power(10, 3))
    a0, a1 = _number(r["alpha0"]), _number(r["alpha1"])
    ic1_a = _scale(r["ic1_ma"], -3)
    omega_numeric = _product(_row(2, pi), f_hz)
    angle = _angle(v["theta_deg"])
    thin_comma = _text(", ")

    tank = v.get("oscillator_type") == 3
    collector_base = v.get("oscillator_type") == 1
    location = {1: "между коллектором и базой", 2: "в цепи обратной связи", 3: "в контуре"}[v.get("oscillator_type", 2)]
    heading(1, "Расчёт автогенератора с кварцевым резонатором " + location)
    if collector_base:
        paragraph("Кварцевый резонатор и конденсатор C₃ включены последовательно между коллектором и базой. "
                  "Определим ёмкости C₁, C₂ и C₃ для заданной частоты генерации, выберем режим транзистора "
                  "и рассчитаем элементы цепей питания.")
    elif tank:
        paragraph("Кварцевый резонатор входит в последовательную ветвь контура. Определим "
                  "элементы колебательной системы, режим транзистора и элементы питания "
                  "на заданной частоте генерации.")
    else:
        paragraph("Опорный автогенератор задаёт частоту, от которой работает синтезатор сетки частот. "
                  "Кварцевый резонатор включён в цепь обратной связи. Для заданной частоты "
                  "выберем режим транзистора, рассчитаем колебательный контур и элементы цепей питания.")
    key = {1: "ag_collector_base", 2: "ag_circuit", 3: "ag_tank"}[v.get("oscillator_type", 2)]
    blocks.append({"type": "figure", "key": key,
                   "text": "Схема автогенератора с кварцевым резонатором " + location})
    paragraph(f"В генераторе используется транзистор {v['transistor']} структуры {r['polarity']}. "
              "Токи и напряжения в расчёте приводятся по модулю. Для расчёта используем следующие параметры транзистора.")
    formula(beta, "=", _number(r["beta0"]), thin_comma, rb, "=", _quantity(r["rb_ohm"], "Ом"),
            thin_comma, ft, "=", _quantity(v["ft_mhz"], "МГц"))
    formula(sgr, "=", _quantity(r["sgr"], "А/В"), thin_comma, eb0, "=", _quantity(r["eb0_v"], "В"))
    if collector_base and v["transistor"] == "КТ326":
        paragraph("Для исполнения КТ326Б принимаем предельное постоянное напряжение и ток коллектора. "
                  "Допустимая мощность рассеяния приведена при температуре окружающей среды +30 °C.")
    else:
        paragraph("Допустимые напряжение, ток и мощность коллектора")
    formula(limit, "=", _quantity(r["uc_limit_v"], "В"), thin_comma, _sub("i", "к.доп"), "=",
            _quantity(r["ic_limit_ma"], "мА"), thin_comma, _sub("P", "к.доп"), "=",
            _quantity(r["pc_limit_mw"], "мВт"))
    if collector_base:
        paragraph("На частоте генерации кварц должен иметь индуктивное сопротивление. "
                  "Выбираем кварц, частота последовательного резонанса которого немного ниже частоты генерации.")
        formula(fg, "=", _row(f_khz, _text(" кГц")), thin_comma, fq, "=", _row(_num(r["resonance_khz"], 3), _text(" кГц")))
        formula(_sub("Q", "кв"), "=", _number(r["quartz_q"]))
    else:
        paragraph("Резонансная частота кварца равна частоте генерации. Для этого резонатора заданы")
        formula(fq, "=", fg, "=", _row(f_khz, _text(" кГц")), thin_comma,
                _sub("Q", "кв"), "=", _number(r["quartz_q"]))
    formula(rq, "=", _quantity(r["rq_ohm"], "Ом"), thin_comma, c0, "=", _quantity(r["c0_pf"], "пФ"))
    paragraph("Задаёмся мощностью, рассеиваемой в резонаторе")
    formula(pq, "=", _quantity(r["power_mw"], "мВт"))
    paragraph("Выбираем угол отсечки коллекторного тока. Для этого угла коэффициенты "
              "разложения импульса тока имеют следующие значения")
    formula(theta, "=", angle, thin_comma, alpha0, "=", a0, thin_comma, alpha1, "=", a1)

    heading(2, "Расчёт параметров транзистора")
    if collector_base:
        paragraph("Для облегчённого режима верхнюю границу амплитуды импульса выбирают в пределах "
                  "от 0,2 до 0,5 допустимого тока коллектора.")
        fraction = _brackets(_number(0.2), "…", _number(0.5))
        formula(fraction, _sub("i", "к.доп"), "=", fraction, "·", _quantity(r["ic_limit_ma"], "мА"),
                "=", _number(0.2 * r["ic_limit_ma"]), "…", _quantity(r["peak_limit_ma"], "мА"))
    elif tank:
        paragraph("Для облегчённого режима ориентир при выборе амплитуды импульса тока составляет "
                  "от 0,2 до 0,5 допустимого тока коллектора.")
        formula(_brackets(_number(0.2), "…", _number(0.5)), _sub("I", "к.доп"), "=",
                _brackets(_number(0.2), "…", _number(0.5)), "·", _quantity(r["ic_limit_ma"], "мА"),
                "=", _number(0.2 * r["ic_limit_ma"]), "…", _quantity(r["peak_limit_ma"], "мА"))
    else:
        paragraph("Допустимая амплитуда импульса коллекторного тока определяется мощностью кварца.")
        formula(peak, "<", _sqrt(_ratio(_row(2, pq), _row(_power(alpha1, 2), rq))), "≈",
                _sqrt(_ratio(_product(2, quartz_w), _product(_power(a1, 2), _number(r["rq_ohm"])))),
                "≈", _quantity(r["peak_limit_ma"], "мА"))
    paragraph("Принимаем рабочую амплитуду импульса")
    formula(peak, "=", _quantity(v["peak_ma"], "мА"))
    paragraph("При выбранном токе крутизна транзистора составляет")
    calculation(s0, _ratio(_row(15, peak, beta), _row(15, peak, rb, "+", beta)),
                _ratio(_product(15, peak_a, _number(r["beta0"])),
                       _row(_product(15, peak_a, _number(r["rb_ohm"])), "+", _number(r["beta0"]))),
                _quantity(r["s0"], "А/В"))
    paragraph("Определим граничную частоту по крутизне и фазовый угол крутизны на частоте генерации.")
    calculation(fs, _ratio(ft, _row(s0, rb)),
                _ratio(_number(v["ft_mhz"]), _product(_number(r["s0"]), _number(r["rb_ohm"]))),
                _quantity(r["fs_mhz"], "МГц"))
    def negative_arctan(x):
        return _row("−", _text("arctg"), _brackets(x))
    calculation(phi, negative_arctan(_ratio(fg, fs)),
                negative_arctan(_ratio(_num(v["quartz_khz"] / 1000, 6), _number(r["fs_mhz"]))),
                _angle(r["phi_deg"]))
    paragraph("Средняя крутизна по первой гармонике на низкой частоте равна")
    calculation(s10, _row(s0, alpha1, _brackets(1, "−", _cos(theta))),
                _product(_number(r["s0"]), a1, _brackets(1, "−", _cos(angle))), _quantity(r["s10"], "А/В"))
    paragraph("На частоте генерации учитываем фазовый угол крутизны.")
    calculation(s1, _row(s10, _cos(phi)), _product(_number(r["s10"]), _cos(_angle(r["phi_deg"]))),
                _quantity(r["s1"], "А/В"))
    paragraph("Амплитуда первой гармоники коллекторного тока равна")
    calculation(ic1, _row(alpha1, peak), _product(a1, _number(v["peak_ma"])), _quantity(r["ic1_ma"], "мА"))
    paragraph("Соответствующая амплитуда напряжения возбуждения на базе")
    calculation(ub, _ratio(ic1, s1), _ratio(ic1_a, _number(r["s1"])), _quantity(r["ub_v"], "В"))

    if collector_base:
        from ag_collector_base_report import finish_collector_base_report
        blocks.extend(finish_collector_base_report(v, r))
        return blocks
    if tank:
        from ag_tank_report import finish_tank_report
        blocks.extend(finish_tank_report(v, r))
        return blocks

    heading(2, "Расчёт параметров колебательной системы и цепи обратной связи")
    paragraph("Определим сопротивление резистора в эмиттерной цепи.")
    formula(r4, "=", _ratio(ub, _row(_sqrt(_ratio(_row(2, pq), rq)), "−", peak, alpha1)))
    formula(r4, "≈", _ratio(_number(r["ub_v"]), _row(_sqrt(_ratio(_product(2, quartz_w), _number(r["rq_ohm"]))),
                                                      "−", _product(peak_a, a1))),
            "≈", _quantity(calc["r4_ohm"], "Ом"))
    standard(r4, "r4_ohm", "Ом")
    paragraph("С выбранным резистором сопротивление эмиттерной ветви по переменному току равно")
    calculation(rem, _ratio(r4, _row(1, "+", s10, r4)),
                _ratio(_number(chosen["r4_ohm"]), _row(1, "+", _product(_number(r["s10"]), _number(chosen["r4_ohm"])))),
                _quantity(r["rem_ohm"], "Ом"))
    paragraph("Задаём сопротивление контура со стороны отвода ёмкостного делителя.")
    formula(req_tap, "=", _number(v["tap_ratio"]), rq, "=", _product(_number(v["tap_ratio"]), _number(r["rq_ohm"])),
            "≈", _quantity(r["req_tap_ohm"], "Ом"))
    paragraph("Для выбора отношения ёмкостей найдём вспомогательный параметр")
    calculation(a, _ratio(_row(s10, rem, req_tap), _row(rq, "+", rem, "+", req_tap)),
                _ratio(_product(_number(r["s10"]), _number(r["rem_ohm"]), _number(r["req_tap_ohm"])),
                       _row(_number(r["rq_ohm"]), "+", _number(r["rem_ohm"]), "+", _number(r["req_tap_ohm"]))),
                _number(r["a"]))
    paragraph("Отношение ёмкостей делителя равно")
    formula(k, "=", _ratio(c1, c2), "=", _ratio(a, _row(1, "−", a)), "≈",
            _ratio(_number(r["a"]), _row(1, "−", _number(r["a"]))), "≈", _number(r["k"]))
    paragraph("Определим эквивалентное сопротивление полного контура.")
    calculation(req, _ratio(_row(req_tap, _power(_brackets(1, "+", k), 2)), _power(k, 2)),
                _ratio(_product(_number(r["req_tap_ohm"]), _power(_brackets(1, "+", _number(r["k"])), 2)),
                       _power(_number(r["k"]), 2)), _quantity(r["req_ohm"], "Ом"))
    paragraph("Принимаем добротность контура")
    formula(q, "=", _number(v["q"]))
    paragraph("Найдём волновое сопротивление контура, затем его ёмкость и индуктивность на частоте кварца.")
    calculation(rho, _ratio(req, q), _ratio(_number(r["req_ohm"]), _number(v["q"])), _quantity(r["rho_ohm"], "Ом"))
    calculation(ck, _ratio(1, _row(2, pi, fq, rho)), _ratio(1, _product(omega_numeric, _number(r["rho_ohm"]))),
                _quantity(r["ck_nf"], "нФ"))
    calculation(lk, _ratio(rho, _row(2, pi, fq)), _ratio(_number(r["rho_ohm"]), omega_numeric),
                _quantity(calc["lk_uh"], "мкГн"))
    paragraph("Ёмкость контура образуют два последовательно включённых конденсатора. Для найденного отношения ёмкостей получаем")
    calculation(c2, _ratio(_row(ck, _brackets(1, "+", k)), k),
                _ratio(_product(_number(r["ck_nf"]), _brackets(1, "+", _number(r["k"]))), _number(r["k"])),
                _quantity(calc["c2_nf"], "нФ"))
    calculation(c1, _row(k, c2), _product(_number(r["k"]), _number(calc["c2_nf"])), _quantity(calc["c1_nf"], "нФ"))
    paragraph("Для катушки и конденсаторов контура принимаем номиналы")
    formula(lk, "=", _quantity(chosen["lk_uh"], "мкГн"), thin_comma, c1, "=", _quantity(chosen["c1_nf"], "нФ"),
            thin_comma, c2, "=", _quantity(chosen["c2_nf"], "нФ"))
    paragraph("Для нейтрализации ёмкости кварцедержателя предусмотрена катушка индуктивностью")
    calculation(l0, _ratio(1, _row(_power(_brackets(2, pi, fq), 2), c0)),
                _ratio(1, _product(_power(_brackets(omega_numeric), 2), _scale(r["c0_pf"], -12))),
                _quantity(calc["l0_uh"] / 1000, "мГн"))
    standard(l0, "l0_uh", "мГн", 1000)

    heading(2, "Расчёт энергетических параметров автогенератора")
    paragraph("Найдём параметр, учитывающий нагрузку контура со стороны цепи обратной связи.")
    formula(delta_sq, "=", _product(_power(_brackets(_ratio(_row(1, "+", k), k)), 2),
                                     _ratio(_row(rq, "+", rem), req)))
    formula(delta_sq, "≈",
            _product(_power(_brackets(_ratio(_row(1, "+", _number(r["k"])), _number(r["k"]))), 2),
                     _ratio(_row(_number(r["rq_ohm"]), "+", _number(r["rem_ohm"])), _number(r["req_ohm"]))),
            "≈", _number(r["delta1_sq"]))
    paragraph("С учётом этой нагрузки сопротивление в коллекторной цепи составит")
    formula(rcn, "=", _ratio(req, _row(_power(_brackets(1, "+", k), 2), _brackets(1, "+", _ratio(1, delta_sq)))))
    formula(rcn, "≈", _ratio(_number(r["req_ohm"]),
                              _row(_power(_brackets(1, "+", _number(r["k"])), 2),
                                   _brackets(1, "+", _ratio(1, _number(r["delta1_sq"]))))),
            "≈", _quantity(r["rcn_ohm"], "Ом"))
    paragraph("Амплитуда напряжения первой гармоники на коллекторе")
    calculation(uk, _row(peak, alpha1, rcn), _product(peak_a, a1, _number(r["rcn_ohm"])),
                _quantity(r["uk_v"], "В"))
    paragraph("Выберем постоянное напряжение между коллектором и эмиттером. "
              "Ориентир для облегчённого режима составляет 0,3–0,6 допустимого напряжения коллектора.")
    ek_fraction = v["ek_v"] / r["uc_limit_v"]
    if isclose(ek_fraction, round(ek_fraction, 2), abs_tol=1e-12):
        formula(ek, "=", _number(ek_fraction), limit, "=",
                _product(_number(ek_fraction), _number(r["uc_limit_v"])), "=", _quantity(v["ek_v"], "В"))
    else:
        formula(ek, "=", _quantity(v["ek_v"], "В"))
    paragraph("При выбранном напряжении граничная амплитуда коллекторного напряжения равна")
    calculation(ukgr, _row(ek, "−", _ratio(peak, sgr)),
                _row(_number(v["ek_v"]), "−", _ratio(peak_a, _number(r["sgr"]))), _quantity(r["ukgr_v"], "В"))
    if r["undertension"]:
        formula(uk, "<", ukgr)
        paragraph("Транзистор работает в недонапряжённом режиме.")
    else:
        formula(uk, "≥", ukgr)
        paragraph("При выбранных токе и напряжении условие недонапряжённого режима не выполняется.")
    paragraph("Мощность, потребляемая коллекторной цепью, равна")
    calculation(p0, _row(ek, peak, alpha0), _product(_number(v["ek_v"]), _number(v["peak_ma"]), a0),
                _quantity(r["p0_mw"], "мВт"))
    paragraph("Найдём долю потребляемой мощности, которая выделяется в кварцевом резонаторе.")
    calculation(_id("η"), _ratio(pq, p0), _ratio(_number(r["power_mw"]), _number(r["p0_mw"])), _number(r["eta"]))

    heading(2, "Расчёт элементов цепей питания")
    paragraph("Определим постоянную составляющую тока базы и напряжение смещения.")
    calculation(ib0, _ratio(_row(peak, alpha0), beta), _ratio(_product(peak_a, a0), _number(r["beta0"])),
                _quantity(r["ib0_ua"], "мкА"))
    calculation(eb, _row(eb0, "−", ub, _cos(theta)),
                _row(_number(r["eb0_v"]), "−", _product(_number(r["ub_v"]), _cos(angle))), _quantity(r["eb_v"], "В"))
    paragraph("Для эмиттерного резистора, зашунтированного конденсатором, выбираем коэффициент "
              f"{_format(v['re_factor'])}. При найденной крутизне получаем")
    calculation(re, _ratio(_number(v["re_factor"]), s0), _ratio(_number(v["re_factor"]), _number(r["s0"])),
                _quantity(calc["re_ohm"], "Ом"))
    standard(re, "re_ohm", "Ом")
    paragraph("Средний ток коллектора равен")
    calculation(ic0, _row(peak, alpha0), _product(_number(v["peak_ma"]), a0), _quantity(r["ic0_ma"], "мА"))
    paragraph("При выборе напряжения источника учтём падение напряжения на обоих эмиттерных резисторах.")
    calculation(supply, _row(ek, "+", ic0, _brackets(re, "+", r4)),
                _row(_number(v["ek_v"]), "+", _product(_scale(r["ic0_ma"], -3),
                                                      _brackets(_number(chosen["re_ohm"]), "+", _number(chosen["r4_ohm"])))),
                _quantity(r["supply_v"], "В"))
    paragraph("Ток базового делителя выбираем в пределах от пяти до десяти средних токов базы.")
    formula(idiv, "=", _number(v["divider_factor"]), ib0, "≈",
            _product(_number(v["divider_factor"]), _scale(r["ib0_ua"], -3)), "≈", _quantity(r["idiv_ma"], "мА"))
    paragraph("Рассчитаем сопротивления резисторов базового делителя.")
    calculation(r1, _ratio(_row(ek, "−", eb), idiv),
                _ratio(_row(_number(v["ek_v"]), "−", _number(r["eb_v"])), _number(r["idiv_ma"])),
                _quantity(calc["r1_ohm"] / 1000, "кОм"))
    standard(r1, "r1_ohm", "кОм", 1000)
    calculation(r2, _ratio(_row(eb, "+", supply, "−", ek), idiv),
                _ratio(_row(_number(r["eb_v"]), "+", _number(r["supply_v"]), "−", _number(v["ek_v"])),
                       _number(r["idiv_ma"])), _quantity(calc["r2_ohm"] / 1000, "кОм"))
    standard(r2, "r2_ohm", "кОм", 1000)
    paragraph("Эмиттерный конденсатор шунтирует резистор по переменному току. "
              "Найдём круговую частоту генерации и ёмкость конденсатора.")
    formula(omega, "=", 2, pi, fg, "=", omega_numeric, "≈",
            _scale(r["omega"] / 1e6, 6), _text(" рад/с"))
    calculation(ce, _ratio(_row(25, ic1), _row(omega, ub)),
                _ratio(_product(25, ic1_a), _product(_scale(r["omega"] / 1e6, 6), _number(r["ub_v"]))),
                _quantity(calc["ce_nf"], "нФ"))
    standard(ce, "ce_nf", "нФ")
    paragraph("Ёмкость блокировочного конденсатора базы выбираем значительно больше обеих ёмкостей делителя.")
    formula(cb2, "≫", c1, thin_comma, cb2, "≫", c2)
    formula(cb2, "=", _quantity(chosen["cb2_nf"] / 1000, "мкФ"))
    paragraph("Через разделительный конденсатор сигнал поступает на вход датчика опорных частот. "
              "В расчёте принимаем входное сопротивление датчика")
    formula(rn, "=", _quantity(v["load_ohm"], "Ом"))
    paragraph("Выбираем ёмкость, при которой сопротивление конденсатора на частоте генерации "
              "в сто раз меньше сопротивления нагрузки.")
    calculation(cc, _ratio(100, _row(2, pi, fg, rn)),
                _ratio(100, _product(omega_numeric, _number(v["load_ohm"]))), _quantity(calc["cc_nf"], "нФ"))
    standard(cc, "cc_nf", "нФ")
    caption = "Ёмкость блокировочного конденсатора "
    blocks.append({"type": "paragraph", "text": caption + "Cбл1:",
                   "runs": [caption, _formula(cb1), ":"]})
    cb1_limit = calc["cb1_nf"]
    formula(cb1, ">", 5, _text("max"), _brackets(c1, ",", c2), "≈", _product(5, _number(cb1_limit / 5)),
            "≈", _number(cb1_limit, digits=4), _text(" нФ"))
    standard(cb1, "cb1_nf", "нФ")
    return blocks
