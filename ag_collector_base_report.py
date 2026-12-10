"""Колебательная система, режим и питание ОКГ с кварцем между коллектором и базой."""
from ag_report import _angle, _brackets, _cos, _number, _product, _quantity, _scale, _sqrt
from ssc import _formula, _id, _num, _power, _ratio, _row, _sub, _text


def finish_collector_base_report(v, r):
    blocks = []
    calc, nom = r["calculated"], r["nominals"]

    def heading(label):
        blocks.append({"type": "heading", "level": 2, "text": label})

    def paragraph(label):
        blocks.append({"type": "paragraph", "text": label})

    def formula(*items):
        blocks.append(_formula(*items))

    def evaluated(symbol, expression, substitution, answer):
        formula(symbol, "=", expression, "≈", substitution, "≈", answer)

    def chosen(symbol, key, unit):
        formula(symbol, "=", _quantity(nom[key], unit))

    fg, fq, alpha, qq = _sub("f", "г"), _sub("f", "кв"), _sub("α", "г"), _sub("Q", "кв")
    rq, iq, pq, xq = _sub("R", "кв"), _sub("I", "кв"), _sub("P", "кв"), _sub("X", "э.кв")
    xk, x1, x2, x3 = _sub("X", "к"), _sub("X", 1), _sub("X", 2), _sub("X", 3)
    phi, s1, ub, ic1 = _sub("φ", "s"), _sub("S", 1), _sub("U", "б"), _sub("I", "к1")
    ic0, peak, ib0, beta = _sub("I", "к0"), _sub("i", "кm"), _sub("I", "б0"), _sub("β", 0)
    uk, ek, ukgr, zeq = _sub("U", "к"), _sub("E", "к"), _sub("U", "к.гр"), _sub("Z", "эк")
    p0, eb, supply, re = _sub("P", 0), _sub("E", "б"), _sub("E", "и.к"), _sub("R", "э")
    rd, r1, r2 = _sub("R", "д"), _sub("R", 1), _sub("R", 2)
    omega = _sub("ω", "г")
    om = _product(2, _id("π"), _num(round(v["quartz_khz"] * 1000), 0))
    phnum = _angle(r["phi_deg"])
    coma = _text(", ")

    heading("Расчёт параметров колебательной системы")
    paragraph("Найдём обобщённую расстройку кварца на частоте генерации и соответствующее ей реактивное сопротивление.")
    fg_hz = _num(round(v["quartz_khz"] * 1000), 0)
    fq_hz = _num(round(r["resonance_khz"] * 1000), 0)
    evaluated(alpha, _ratio(_row(2, qq, _brackets(fg, "−", fq)), fq),
              _ratio(_product(2, _number(r["quartz_q"]), _brackets(fg_hz, "−", fq_hz)), fq_hz), _number(r["detuning"]))
    evaluated(xq, _row(rq, alpha), _product(_number(r["rq_ohm"]), _number(r["detuning"])), _quantity(r["xq_ohm"], "Ом"))
    paragraph("Из условия баланса фаз получаем суммарное реактивное сопротивление трёх ёмкостей.")
    evaluated(xk, _row(xq, "−", rq, _text("tg"), _brackets(phi)),
              _row(_number(r["xq_ohm"]), "−", _product(_number(r["rq_ohm"]), _row(_text("tg"), _brackets(phnum)))),
              _quantity(r["xk_ohm"], "Ом"))
    paragraph("Баланс амплитуд определяет произведение сопротивлений первой и второй ёмкостей.")
    product = _row(x1, x2)
    evaluated(product, _ratio(rq, _row(s1, _cos(phi))),
              _ratio(_number(r["rq_ohm"]), _product(_number(r["s1"]), _cos(phnum))), _quantity(r["x_product"], "Ом²"))
    paragraph("По выбранной мощности определим амплитуду тока кварца. Напряжение на C₂ равно напряжению возбуждения базы.")
    evaluated(iq, _sqrt(_ratio(_row(2, pq), rq)),
              _sqrt(_ratio(_product(2, _scale(r["power_mw"], -3)), _number(r["rq_ohm"]))), _quantity(r["iq_ma"], "мА"))
    evaluated(x2, _ratio(ub, iq), _ratio(_number(r["ub_v"]), _scale(r["iq_ma"], -3)), _quantity(r["x2_ohm"], "Ом"))
    paragraph("По известному произведению найдём X₁. На C₃ приходится оставшаяся часть суммарного сопротивления.")
    evaluated(x1, _ratio(_brackets(product), x2), _ratio(_number(r["x_product"]), _number(r["x2_ohm"])), _quantity(r["x1_ohm"], "Ом"))
    evaluated(x3, _row(xk, "−", x1, "−", x2), _row(_number(r["xk_ohm"]), "−", _number(r["x1_ohm"]), "−", _number(r["x2_ohm"])), _quantity(r["x3_ohm"], "Ом"))
    paragraph("Рассчитаем ёмкости конденсаторов на частоте генерации.")
    for n, x in enumerate((x1, x2, x3), 1):
        evaluated(_sub("C", n), _ratio(1, _row(2, _id("π"), fg, x)),
                  _ratio(1, _product(om, _number(r[f"x{n}_ohm"]))), _quantity(calc[f"c{n}_nf"], "нФ"))
    paragraph("Выбираем стандартные номиналы")
    formula(_sub("C", 1), "=", _quantity(nom["c1_nf"], "нФ"), coma, _sub("C", 2), "=", _quantity(nom["c2_nf"], "нФ"),
            coma, _sub("C", 3), "=", _quantity(nom["c3_nf"], "нФ"))

    heading("Расчёт режима работы транзистора")
    paragraph("Определим амплитуду напряжения на коллекторе.")
    def impedance(resistance, reactance, second, third):
        return _sqrt(_row(_power(resistance, 2), "+", _power(_brackets(reactance, "−", second, "−", third), 2)))
    evaluated(uk, _row(iq, impedance(rq, xq, x2, x3)), _product(_scale(r["iq_ma"], -3),
              impedance(_number(r["rq_ohm"]), _number(r["xq_ohm"]), _number(r["x2_ohm"]), _number(r["x3_ohm"]))), _quantity(r["uk_v"], "В"))
    paragraph("Выберем постоянное напряжение на коллекторе и сравним амплитуду с граничной.")
    factor = _number(v["ek_v"] / r["uc_limit_v"])
    formula(ek, "=", factor, _sub("u", "к.доп"), "=", _product(factor, _quantity(r["uc_limit_v"], "В")), "=", _quantity(v["ek_v"], "В"))
    evaluated(ukgr, _row(ek, "−", _ratio(peak, _sub("S", "гр"))),
              _row(_number(v["ek_v"]), "−", _ratio(_scale(v["peak_ma"], -3), _number(r["sgr"]))), _quantity(r["ukgr_v"], "В"))
    formula(uk, "<" if r["undertension"] else "≥", ukgr)
    paragraph("Транзистор работает в недонапряжённом режиме." if r["undertension"] else "Условие недонапряжённого режима не выполняется.")
    paragraph("Модуль сопротивления колебательной системы на частоте генерации равен")
    evaluated(zeq, _ratio(uk, ic1), _ratio(_number(r["uk_v"]), _scale(r["ic1_ma"], -3)), _quantity(r["zeq_ohm"], "Ом"))
    paragraph("Найдём постоянную составляющую тока коллектора и потребляемую мощность.")
    evaluated(ic0, _row(_sub("α", 0), peak), _product(_number(r["alpha0"]), _number(v["peak_ma"])), _quantity(r["ic0_ma"], "мА"))
    evaluated(p0, _row(ek, ic0), _product(_number(v["ek_v"]), _number(r["ic0_ma"])), _quantity(r["p0_mw"], "мВт"))
    paragraph("Рассчитаем мощность рассеяния и коэффициент полезного действия.")
    evaluated(_sub("P", "к"), _row(p0, "−", pq), _row(_number(r["p0_mw"]), "−", _number(r["power_mw"])), _quantity(r["pc_mw"], "мВт"))
    evaluated(_id("η"), _ratio(pq, p0), _ratio(_number(r["power_mw"]), _number(r["p0_mw"])), _number(r["eta"]))
    paragraph("Для расчёта цепи питания найдём постоянный ток базы и напряжение смещения.")
    evaluated(ib0, _ratio(ic0, beta), _ratio(_scale(r["ic0_ma"], -3), _number(r["beta0"])), _quantity(r["ib0_ua"], "мкА"))
    evaluated(eb, _row(_sub("E", "б0"), "−", ub, _cos(_id("θ"))),
              _row(_number(r["eb0_v"]), "−", _product(_number(r["ub_v"]), _cos(_angle(v["theta_deg"])))), _quantity(r["eb_v"], "В"))

    heading("Расчёт элементов цепей питания")
    paragraph("Примем сопротивление дросселя на рабочей частоте в 25 раз больше модуля сопротивления контура.")
    evaluated(_sub("L", "др"), _ratio(_row(25, zeq), omega), _ratio(_product(25, _number(r["zeq_ohm"])), om), _quantity(calc["ldr_uh"], "мкГн"))
    chosen(_sub("L", "др"), "ldr_uh", "мкГн")
    paragraph("Для стабилизации режима выбираем сопротивление в эмиттерной цепи.")
    evaluated(re, _ratio(_number(v["re_factor"]), _sub("S", 0)), _ratio(_number(v["re_factor"]), _number(r["s0"])), _quantity(calc["re_ohm"], "Ом"))
    chosen(re, "re_ohm", "Ом")
    paragraph("К постоянному напряжению на транзисторе прибавим падение напряжения на эмиттерном резисторе.")
    magnitude = _row("|", supply, "|")
    evaluated(magnitude, _row(ek, "+", re, _brackets(ic0, "+", ib0)), _row(_number(v["ek_v"]), "+",
              _product(_number(nom["re_ohm"]), _brackets(_scale(r["ic0_ma"], -3), "+", _scale(r["ib0_ua"], -6)))), _quantity(r["supply_v"], "В"))
    if r["polarity"].startswith("p"):
        paragraph("Для транзистора структуры p–n–p шина коллекторного питания имеет отрицательный потенциал относительно общего провода.")
        formula(supply, "=", _quantity(-r["supply_v"], "В"))
    paragraph("Выберем сопротивление делителя смещения между нижней границей по нагрузке контура и верхней границей по термостабильности.")
    formula(_number(v["rd_lower_factor"]), x2, "<", rd, "<", _number(v["rd_upper_factor"]), re)
    formula(_quantity(r["rd_min_ohm"], "Ом"), "<", rd, "<", _quantity(r["rd_max_ohm"], "Ом"))
    formula(rd, "=", _quantity(v["rd_ohm"], "Ом"))
    paragraph("Определим оба сопротивления делителя.")
    evaluated(r1, _ratio(_row(magnitude, rd), _row(ic0, re, "+", eb)),
              _ratio(_product(_number(r["supply_v"]), _number(v["rd_ohm"])),
                     _row(_product(_scale(r["ic0_ma"], -3), _number(nom["re_ohm"])), "+", _number(r["eb_v"]))),
              _quantity(calc["r1_ohm"], "Ом"))
    evaluated(r2, _ratio(_row(rd, r1), _row(r1, "−", rd)),
              _ratio(_product(_number(v["rd_ohm"]), _number(calc["r1_ohm"])), _row(_number(calc["r1_ohm"]), "−", _number(v["rd_ohm"]))),
              _quantity(calc["r2_ohm"], "Ом"))
    paragraph("Принимаем номиналы делителя и последовательного резистора в цепи базы")
    formula(r1, "=", _quantity(nom["r1_ohm"], "Ом"), coma, r2, "=", _quantity(nom["r2_ohm"], "Ом"),
            coma, _sub("R", 3), "=", _quantity(nom["r3_ohm"], "Ом"))
    paragraph("Найдём ёмкость конденсатора, шунтирующего эмиттерный резистор.")
    evaluated(_sub("C", "э"), _ratio(_row(25, ic1), _row(omega, ub)),
              _ratio(_product(25, _scale(r["ic1_ma"], -3)), _product(om, _number(r["ub_v"]))), _quantity(calc["ce_nf"], "нФ"))
    chosen(_sub("C", "э"), "ce_nf", "нФ")
    paragraph("Для блокировки питания выбираем ёмкость, значительно превышающую обе контурные ёмкости.")
    formula(_sub("C", "бл"), "≫", _text("max"), _brackets(_sub("C", 1), ",", _sub("C", 2)), "=", _quantity(max(nom["c1_nf"], nom["c2_nf"]), "нФ"))
    chosen(_sub("C", "бл"), "cb_nf", "нФ")
    paragraph("Для расчёта конденсатора связи зададим входное сопротивление следующего каскада.")
    formula(_sub("R", "н"), "=", _quantity(v["load_ohm"], "Ом"))
    evaluated(_sub("C", "св"), _ratio(100, _row(omega, _sub("R", "н"))),
              _ratio(100, _product(om, _number(v["load_ohm"]))), _quantity(calc["cc_nf"], "нФ"))
    chosen(_sub("C", "св"), "cc_nf", "нФ")
    return blocks
