"""Колебательная система, режим и питание ОКГ с кварцем в контуре."""
from ag_report import _angle, _brackets, _cos, _number, _product, _quantity, _scale, _sqrt
from ssc import _formula, _id, _power, _ratio, _row, _sub, _text


def finish_tank_report(v, r):
    blocks = []
    calc, nom = r["calculated"], r["nominals"]

    def heading(text):
        blocks.append(dict(type="heading", level=2, text=text))

    def paragraph(text):
        blocks.append(dict(type="paragraph", text=text))

    def formula(*items):
        blocks.append(_formula(*items))

    def evaluated(symbol, expression, substitution, answer):
        formula(symbol, "=", expression, "≈", substitution, "≈", answer)

    def chosen(symbol, key, unit, divisor=1):
        paragraph("Принимаем номинал")
        formula(symbol, "=", _quantity(nom[key] / divisor, unit))

    def inv(a, b):
        return _ratio(1, _row(a, b))

    def tan(a):
        return _row(_text("tg"), _brackets(a))

    f, omega = _sub("f", "кв"), _sub("ω", "кв")
    rq, c0, iq, pq = (_sub("R", "кв"), _sub("C", 0), _sub("I", "кв"), _sub("P", "кв"))
    delta, re_q, phi, s10 = _id("δ"), _sub("R′", "э.кв"), _sub("φ", "s"), _sub("S", "1.0")
    xk, x1, x2 = _sub("X", "к"), _sub("X", 1), _sub("X", 2)
    product, xl, lk, req = _row(x1, x2), _sub("X", "L"), _sub("L", "к"), _sub("R", "эк")
    r0, c1, c2 = _sub("R", 0), _sub("C", 1), _sub("C", 2)
    ub, ek, uk, ukgr, limit = (_sub("U", "б"), _sub("E", "к"), _sub("U", "к"),
                                _sub("U", "к.гр"), _sub("u", "к.доп"))
    peak, sgr, ib0, ic0, ic1 = (_sub("i", "кm"), _sub("S", "гр"), _sub("I", "б0"),
                                 _sub("I", "к0"), _sub("I", "к1"))
    p0, p1, pc = _sub("P", 0), _sub("P", 1), _sub("P", "к")
    eb, eb0, alpha, beta = _sub("E", "б"), _sub("E", "б0"), _sub("α", 0), _sub("β", 0)
    re, ldr, s0 = _sub("R", "э"), _sub("L", "др"), _sub("S", 0)
    idiv, supply, rdiv = _sub("I", "дел"), _sub("E", "и.к."), _sub("R", "дел")
    r1, r2, ce, cr, cb, cs, load = (_sub("R", 1), _sub("R", 2), _sub("C", "э"),
                                     _sub("C", "р"), _sub("C", "бл"), _sub("C", "св"), _sub("R", "н"))
    om = _scale(r["omega"] / 1e6, 6)
    ph = _angle(r["phi_deg"])
    ic_mA = _number(v["peak_ma"])
    ie = _brackets(ic0, "+", ib0)
    ie_num = _brackets(_scale(r["ic0_ma"], -3), "+", _scale(r["ib0_ua"], -6))
    comma = _text(", ")

    heading("Расчёт параметров колебательной системы")
    paragraph("Определим круговую частоту генерации и вспомогательный параметр кварцевого резонатора.")
    formula(omega, "=", 2, _id("π"), f, "=", _product(2, _id("π"), _scale(v["quartz_khz"], 3)), "≈", om, _text(" рад/с"))
    evaluated(delta, _row(omega, c0, rq), _product(om, _scale(r["c0_pf"], -12), _number(r["rq_ohm"])), _number(r["delta"]))
    paragraph("Активное сопротивление резонатора с учётом шунтирования равно")
    evaluated(re_q, _row(rq, _brackets(1, "−", delta)),
              _product(_number(r["rq_ohm"]), _brackets(1, "−", _number(r["delta"]))), _quantity(r["rq_eff_ohm"], "Ом"))
    paragraph("Для расчёта двух контурных ёмкостей найдём реактивное сопротивление по обходу контура и произведение сопротивлений.")
    evaluated(xk, _row(re_q, tan(phi)), _product(_number(r["rq_eff_ohm"]), tan(ph)), _quantity(r["xk_ohm"], "Ом"))
    evaluated(product, _ratio(re_q, _row(s10, _power(_cos(phi), 2))),
              _ratio(_number(r["rq_eff_ohm"]), _product(_number(r["s10"]), _power(_cos(ph), 2))), _quantity(r["x_product"], "Ом²"))
    paragraph("Кварц шунтируем резистором, сопротивление которого определяется ёмкостью кварцедержателя.")
    evaluated(r0, inv(omega, c0), _ratio(1, _product(om, _scale(r["c0_pf"], -12))), _quantity(calc["r0_ohm"]/1000, "кОм"))
    chosen(r0, "r0_ohm", "кОм", 1000)
    paragraph("По заданной мощности кварца найдём амплитуду тока через резонатор.")
    evaluated(iq, _sqrt(_ratio(_row(2, pq), rq)), _sqrt(_ratio(_product(2, _scale(r["power_mw"], -3)), _number(r["rq_ohm"]))),
              _quantity(r["iq_ma"], "мА"))
    paragraph("Находим сопротивления двух конденсаторов по известным напряжению возбуждения и току кварца.")
    evaluated(x2, _ratio(ub, iq), _ratio(_number(r["ub_v"]), _scale(r["iq_ma"], -3)), _quantity(r["x2_ohm"], "Ом"))
    evaluated(x1, _ratio(_brackets(product), x2), _ratio(_number(r["x_product"]), _number(r["x2_ohm"])), _quantity(r["x1_ohm"], "Ом"))
    paragraph("Рассчитаем контурные ёмкости.")
    for sym, xs, key, xkey in ((c1, x1, "c1_nf", "x1_ohm"), (c2, x2, "c2_nf", "x2_ohm")):
        evaluated(sym, inv(omega, xs), _ratio(1, _product(om, _number(r[xkey]))), _quantity(calc[key], "нФ"))
    paragraph("Выбираем номиналы конденсаторов")
    formula(c1, "=", _quantity(nom["c1_nf"], "нФ"), comma, c2, "=", _quantity(nom["c2_nf"], "нФ"))
    paragraph("По сумме реактивных сопротивлений определим индуктивность контура.")
    evaluated(xl, _row(xk, "+", x1, "+", x2), _row(_number(r["xk_ohm"]), "+", _number(r["x1_ohm"]), "+", _number(r["x2_ohm"])),
              _quantity(r["xl_ohm"], "Ом"))
    evaluated(lk, _ratio(xl, omega), _ratio(_number(r["xl_ohm"]), om), _quantity(calc["lk_uh"], "мкГн"))
    chosen(lk, "lk_uh", "мкГн")
    paragraph("Эквивалентное сопротивление контура на частоте генерации равно")
    evaluated(req, _ratio(_power(x1, 2), rq), _ratio(_power(_number(r["x1_ohm"]), 2), _number(r["rq_ohm"])), _quantity(r["req_ohm"], "Ом"))

    heading("Расчёт энергетических параметров автогенератора")
    paragraph("По допустимому напряжению транзистора выбираем постоянное напряжение между коллектором и эмиттером.")
    formula(ek, "=", _number(v["ek_v"] / r["uc_limit_v"]), limit, "≈", _quantity(v["ek_v"], "В"))
    paragraph("На этих же выводах определим амплитуду первой гармоники напряжения.")
    evaluated(uk, _row(req, ic1), _product(_number(r["req_ohm"]), _scale(r["ic1_ma"], -3)), _quantity(r["uk_v"], "В"))
    paragraph("Сравним полученную амплитуду с граничной.")
    evaluated(ukgr, _row(ek, "−", _ratio(peak, sgr)), _row(_number(v["ek_v"]), "−", _ratio(_scale(v["peak_ma"], -3), _number(r["sgr"]))),
              _quantity(r["ukgr_v"], "В"))
    formula(uk, "<" if r["undertension"] else "≥", ukgr)
    paragraph("При выбранных значениях получен недонапряжённый режим." if r["undertension"]
              else "Условие недонапряжённого режима при выбранных значениях не выполняется.")
    paragraph("Рассчитаем мощность питания, мощность первой гармоники и мощность рассеяния на коллекторе.")
    evaluated(p0, _row(ek, peak, alpha), _product(_number(v["ek_v"]), ic_mA, _number(r["alpha0"])), _quantity(r["p0_mw"], "мВт"))
    evaluated(p1, _ratio(_row(ic1, uk), 2), _ratio(_product(_number(r["ic1_ma"]), _number(r["uk_v"])), 2), _quantity(r["p1_mw"], "мВт"))
    evaluated(pc, _row(p0, "−", p1), _row(_number(r["p0_mw"]), "−", _number(r["p1_mw"])), _quantity(r["pc_mw"], "мВт"))
    paragraph("Найдём долю мощности питания, выделяемую в кварцевом резонаторе.")
    evaluated(_id("η"), _ratio(pq, p0), _ratio(_number(r["power_mw"]), _number(r["p0_mw"])), _number(r["eta"]))
    paragraph("Определим постоянную составляющую тока базы и напряжение смещения.")
    evaluated(ib0, _ratio(_row(peak, alpha), beta), _ratio(_product(_scale(v["peak_ma"], -3), _number(r["alpha0"])), _number(r["beta0"])), _quantity(r["ib0_ua"], "мкА"))
    evaluated(eb, _row(eb0, "−", ub, _cos(_id("θ"))), _row(_number(r["eb0_v"]), "−", _product(_number(r["ub_v"]), _cos(_angle(v["theta_deg"])))), _quantity(r["eb_v"], "В"))

    heading("Расчёт элементов цепей питания")
    paragraph("Для автоматического смещения выбираем эмиттерный резистор, а для развязки по высокой частоте — дроссель.")
    evaluated(re, _ratio(_number(v["re_factor"]), s0), _ratio(_number(v["re_factor"]), _number(r["s0"])), _quantity(calc["re_ohm"], "Ом"))
    chosen(re, "re_ohm", "Ом")
    evaluated(ldr, _ratio(_row(25, req), omega), _ratio(_product(25, _number(r["req_ohm"])), om), _quantity(calc["ldr_uh"], "мкГн"))
    chosen(ldr, "ldr_uh", "мкГн")
    paragraph("Через эмиттерный резистор протекают постоянные составляющие токов коллектора и базы. С учётом падения напряжения на резисторе получаем")
    evaluated(ic0, _row(peak, alpha), _product(ic_mA, _number(r["alpha0"])), _quantity(r["ic0_ma"], "мА"))
    evaluated(supply, _row(ek, "+", re, ie), _row(_number(v["ek_v"]), "+", _product(_number(nom["re_ohm"]), ie_num)), _quantity(r["supply_v"], "В"))
    paragraph("Выбираем ток делителя и рассчитываем сопротивления его резисторов.")
    evaluated(idiv, _row(_number(v["divider_factor"]), ib0), _product(_number(v["divider_factor"]), _scale(r["ib0_ua"], -3)), _quantity(r["idiv_ma"], "мА"))
    evaluated(r2, _ratio(_row(eb, "+", re, ie), idiv),
              _ratio(_row(_number(r["eb_v"]), "+", _product(_number(nom["re_ohm"]), ie_num)), _scale(r["idiv_ma"], -3)), _quantity(calc["r2_ohm"]/1000, "кОм"))
    chosen(r2, "r2_ohm", "кОм", 1000)
    evaluated(r1, _row(_ratio(supply, idiv), "−", r2),
              _row(_ratio(_number(r["supply_v"]), _scale(r["idiv_ma"], -3)), "−", _number(calc["r2_ohm"])), _quantity(calc["r1_ohm"]/1000, "кОм"))
    chosen(r1, "r1_ohm", "кОм", 1000)
    paragraph("Определим ёмкость конденсатора, шунтирующего эмиттерный резистор.")
    evaluated(ce, _ratio(35, _row(omega, re)), _ratio(35, _product(om, _number(nom["re_ohm"]))), _quantity(calc["ce_nf"], "нФ"))
    chosen(ce, "ce_nf", "нФ")
    paragraph("Определим ёмкость разделительного конденсатора в ветви кварца.")
    evaluated(cr, _ratio(80, _row(_power(omega, 2), lk)), _ratio(80, _product(_power(_brackets(om), 2), _scale(calc["lk_uh"], -6))), _quantity(calc["cr_nf"], "нФ"))
    chosen(cr, "cr_nf", "нФ")
    paragraph("Для переменного тока резисторы делителя включены параллельно. Сравним их сопротивление с сопротивлением контура.")
    evaluated(rdiv, _ratio(_row(r1, r2), _row(r1, "+", r2)),
              _ratio(_product(_number(nom["r1_ohm"]), _number(nom["r2_ohm"])), _row(_number(nom["r1_ohm"]), "+", _number(nom["r2_ohm"]))), _quantity(r["rdiv_ohm"], "Ом"))
    formula(_ratio(rdiv, req), "≈", _number(r["rdiv_ohm"]/r["req_ohm"]))
    if r["r3_omissible"]:
        paragraph("Сопротивление делителя достаточно велико, поэтому дополнительный резистор R₃ в цепи базы можно исключить.")
    else:
        paragraph("При выбранных номиналах делитель нагружает контур. Чтобы исключить дополнительный резистор R₃ в цепи базы, нужно заново выбрать сопротивления делителя.")
    paragraph("Блокировочную ёмкость выбираем примерно в сто раз больше большей из двух контурных ёмкостей.")
    formula(cb, "≈", 100, _text("max"), _brackets(c1, ",", c2), "≈", _quantity(calc["cb_nf"], "нФ"))
    chosen(cb, "cb_nf", "нФ")
    paragraph("С базы генератора сигнал через конденсатор связи поступает на вход следующего каскада. Для выбора ёмкости задаём сопротивление этого входа.")
    formula(load, "=", _quantity(v["load_ohm"], "Ом"))
    evaluated(cs, _ratio(100, _row(omega, load)), _ratio(100, _product(om, _number(v["load_ohm"]))), _quantity(calc["cc_nf"], "нФ"))
    chosen(cs, "cc_nf", "нФ")
    return blocks
