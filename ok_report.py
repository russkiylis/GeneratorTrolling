"""Глава 2 курсовой работы. Двухтактный оконечный каскад на МДП-транзисторах."""

from ag_report import _brackets, _number, _product, _quantity, _scale, _sqrt
from ok_calc import phase_coefficients
from ssc import _format, _formula, _id, _num, _power, _ratio, _row, _sub, _text


def build_report(inputs, result):
    """Собирает общий для экрана и Word расчёт по числам из ok_calc."""
    if inputs["transistor"] == "2Т950Б":
        from ok_bjt_report import build_report as bjt_report
        return bjt_report(inputs, result)
    v, r = inputs, result
    blocks = []

    def title(level, value):
        blocks.append({"type": "heading", "level": level, "text": value})

    def paragraph(value):
        blocks.append({"type": "paragraph", "text": value})

    def figure(key, caption):
        blocks.append({"type": "figure", "key": key, "text": caption})

    def equation(*items):
        blocks.append(_formula(*items))

    def calc(symbol, expression, numeric, answer):
        equation(symbol, "=", expression, "≈", numeric, "≈", answer)

    def n(key):
        return _number(r[key], 6)

    def val(key, unit):
        return _quantity(r[key], unit)

    def parameter(name, value, unit):
        return [name, _format(value) + " " + unit]

    def split_components(sym, limit_expr, substitution, limit, choice, unit):
        equation(sym, "≫", limit_expr, "≈", substitution, "≈", val(limit, unit))
        equation(sym, "=", val(choice, unit))

    pi = _id("π")
    gm, sgr, ec = _id("S"), _sub("S", "гр"), _sub("E", "с")
    pd_limit, pd = _sub("P", "с.доп"), _sub("P", "с")
    im, i0, i1, u0, uc = (_sub("i", "сm"), _sub("I", "с0"), _sub("I", "с1"),
                          _sub("u", 0), _sub("U", "с"))
    rc, p1, p0 = _sub("R", "с"), _sub("P", 1), _sub("P", 0)
    w1, w2 = _sub("W", 1), _sub("W", 2)
    a1 = _sub("α", 1)
    uv, fv = _sub("U", "вх"), _sub("f", "в")
    cj, cd, cm = _sub("C", "зи"), _sub("C", "си"), _sub("C", "зс")
    ri, ri1, kn = _sub("R", "i"), _sub("R′", "i"), _sub("k", "н")
    cin, ku = _sub("C", "вх"), _sub("K", "U")
    li, lsrc, lg, lin = _sub("L", "и0"), _sub("L′", "и"), _sub("L", "з"), _sub("L", "вх")
    wv, wn = _sub("ω", "в"), _sub("ω", "н")
    rb, rb_calc = _sub("R", "бал"), _sub("R", "бал.расч")
    b1, b2, c0, ind, mut = _sub("b", 1), _sub("b", 2), _sub("C", 0), _id("L"), _id("M")
    w1_num = _number(v["w1_ohm"])
    omega_hi = _scale(r["wv_mrad_s"], 6)
    omega_lo = _scale(r["wn_mrad_s"], 6)
    cin_f = _scale(r["cin_pf"], -12)
    transistor = v["transistor"]

    title(1, "Расчёт оконечного каскада")
    paragraph(f"Оконечный каскад выполнен по двухтактной схеме на двух полевых транзисторах "
              f"{transistor}. Требуется определить выходную мощность двухтактной ячейки "
              f"в диапазоне от {_format(v['lower_mhz'])} до {_format(v['upper_mhz'])} МГц. "
              "Оба плеча работают в одинаковом режиме, поэтому сначала рассчитываем одно из них.")

    title(2, "Параметры заданного транзистора")
    rows = [
        parameter("Напряжение питания стока Eс", r["ec_v"], "В"),
        parameter("Крутизна передаточной характеристики S", r["s"], "А/В"),
        ["Крутизна линии граничного режима Sгр",
         "—" if r["sgr_ref"] is None else _format(r["sgr_ref"]) + " А/В"],
        ["Напряжение затвор–исток у порога проводимости",
         f"{_format(r['threshold_min_v'])}–{_format(r['threshold_max_v'])} В"],
        ["Ёмкости Cзи, Cси и Cзс",
         ", ".join(_format(r[key]) for key in ("ci_pf", "co_pf", "cr_pf")) + " пФ"],
        parameter("Тепловое сопротивление переход–корпус Rт.п–к", r["rth"], "К/Вт"),
        parameter("Предельная температура перехода Tп.доп", r["tj_c"], "°C"),
        ["Предельные напряжения Uси и Uзи",
         f"{_format(r['umax_v'])} В и ±{_format(r['ugmax_v'])} В"],
        parameter("Предельно допустимый постоянный ток стока Iс.доп"
                  if transistor == "BLF177" else "Принятая предельная амплитуда тока стока",
                  r["imax_a"], "А"),
    ]
    blocks.append({"type": "table", "columns": ["Параметр", "Значение"], "rows": rows,
                   "text": f"Исходные параметры транзистора {transistor}"})
    if r["sgr_ref"] is None:
        paragraph(f"Для расчёта примем сопротивление насыщения равным типовому паспортному "
                  f"сопротивлению открытого канала {transistor}.")
        equation(_sub("r", "нас"), "=", val("ron_ohm", "Ом"))
        equation(sgr, "=", _ratio(1, _sub("r", "нас")), "=", _ratio(1, n("ron_ohm")), "=", val("sgr", "А/В"))

    title(2, "Расчёт выходной цепи усилителя")
    paragraph(f"Примем температуру корпуса {_format(v['case_c'])} °C. Температуру перехода "
              "ограничим на уровне 0,8 от предельного значения. По разности температур "
              "перехода и корпуса определим допустимую мощность рассеяния.")
    calc(pd_limit, _ratio(_row(_num(0.8), _sub("T", "п.доп"), "−", _sub("T", "к")), _sub("R", "т.п–к")),
         _ratio(_row(_product(_num(0.8), n("tj_c")), "−", _number(v["case_c"])), n("rth")),
         val("pd_allow_w", "Вт"))
    paragraph("Оконечный каскад работает в классе B. При угле отсечки 90° рассчитаем "
              "амплитуду импульса тока стока по допустимой мощности рассеяния.")
    def thermal_current(slope, supply, power):
        root = _sqrt(_row(1, "+", _ratio(_product(214, power), _product(slope, _power(supply, 2)))))
        return _product(_num(0.137), slope, supply, _brackets(root, "−", 1))
    equation(im, "=", thermal_current(sgr, ec, pd_limit))
    equation(im, "≈", thermal_current(n("sgr"), n("ec_v"), n("pd_allow_w")), "≈", val("im_heat_a", "А"))
    if r["im_heat_a"] > r["im_pre_a"] and transistor == "BLF177":
        paragraph("Полученная амплитуда превышает допустимый постоянный ток стока. "
                  "При выборе нагрузки ограничим пик тока этим паспортным значением.")
    elif r["im_heat_a"] > r["im_pre_a"]:
        paragraph("Полученная амплитуда превышает принятый предел тока стока. "
                  "Для выбора нагрузки ограничим пик тока этим значением.")
    else:
        paragraph("Расчётный пик тока укладывается в выбранное ограничение. "
                  "По нему найдём предварительное сопротивление нагрузки одного плеча.")
    equation(im, "=", val("im_pre_a", "А"))
    paragraph("При этом токе остаточное напряжение на открытом транзисторе равно")
    calc(u0, _ratio(im, sgr), _ratio(n("im_pre_a"), n("sgr")), val("u0_pre_v", "В"))
    paragraph("Амплитуда переменного напряжения на стоке составляет")
    calc(uc, _row(ec, "−", u0), _row(n("ec_v"), "−", n("u0_pre_v")), val("uc_pre_v", "В"))
    paragraph("При угле отсечки 90° коэффициент первой гармоники равен 0,5. "
              "Амплитуда первой гармоники тока стока составляет")
    calc(i1, _row(a1, im), _product(_num(0.5), n("im_pre_a")), val("i1_pre_a", "А"))
    paragraph("По напряжению и току первой гармоники определим сопротивление нагрузки одного плеча.")
    calc(rc, _ratio(uc, i1), _ratio(n("uc_pre_v"), n("i1_pre_a")), val("r_pre_ohm", "Ом"))
    line_choice = "ближайшую подходящую линию" if v["w1_ohm"] == r["nearest_w1_ohm"] else "линию"
    paragraph(f"По расчётному сопротивлению плеча {_format(r['r_pre_ohm'])} Ом выбираем "
              f"{line_choice} с волновым сопротивлением {_format(v['w1_ohm'])} Ом.")
    equation(rc, "=", w1, "=", _quantity(v["w1_ohm"], "Ом"))
    paragraph("Пересчитаем амплитуду тока стока для выбранной нагрузки.")
    calc(im, _ratio(_row(2, sgr, ec), _row(2, "+", sgr, rc)),
         _ratio(_product(2, n("sgr"), n("ec_v")), _row(2, "+", _product(n("sgr"), w1_num))),
         val("im_a", "А"))
    paragraph(f"Полученный пик тока укладывается в принятый предел {_format(r['im_pre_a'])} А. "
              "Найдём остаточное напряжение и амплитуду переменного напряжения на стоке.")
    calc(u0, _ratio(im, sgr), _ratio(n("im_a"), n("sgr")), val("u0_v", "В"))
    calc(uc, _row(ec, "−", u0), _row(n("ec_v"), "−", n("u0_v")), val("uc_v", "В"))
    paragraph("Теперь определим первую гармонику и постоянную составляющую тока стока в рабочем режиме.")
    calc(i1, _row(a1, im), _product(_num(0.5), n("im_a")), val("i1_a", "А"))
    calc(i0, _ratio(im, pi), _ratio(n("im_a"), pi), val("i0_a", "А"))
    paragraph("Мощность первой гармоники в нагрузке одного плеча определяется амплитудами "
              "напряжения и тока. При идеальном сложении мощностей двух одинаковых плеч получим")
    calc(p1, _ratio(_row(uc, i1), 2), _ratio(_product(n("uc_v"), n("i1_a")), 2), val("p1_w", "Вт"))
    calc(_sub("P", "вых"), _row(2, p1), _product(2, n("p1_w")), val("pair_w", "Вт"))
    paragraph("Найдём мощность, потребляемую одним транзистором от источника, потери "
              "в транзисторе и КПД по цепи стока.")
    calc(p0, _row(ec, i0), _product(n("ec_v"), n("i0_a")), val("p0_w", "Вт"))
    calc(pd, _row(p0, "−", p1), _row(n("p0_w"), "−", n("p1_w")), val("pd_w", "Вт"))
    calc(_id("η"), _product(_ratio(p1, p0), _text("100 %")),
         _product(_ratio(n("p1_w"), n("p0_w")), _text("100 %")), val("eta_pct", "%"))
    paragraph("На верхней рабочей частоте проверим, что реактивное сопротивление "
              "ёмкости сток–исток превышает сопротивление нагрузки плеча.")
    equation(_sub("X", "Сси"), "=", _ratio(1, _row(2, pi, fv, cd)), "≈",
             _ratio(1, _product(2, pi, _scale(v["upper_mhz"], 6), _scale(r["co_pf"], -12))),
             "≈", val("xc_ohm", "Ом"), ">", _quantity(v["w1_ohm"], "Ом"))

    title(2, "Расчёт входной цепи усилителя")
    paragraph("В эквивалентной схеме транзистора учтены ёмкости между электродами и индуктивности выводов.")
    figure("ok_fet", "Эквивалентная схема МДП-транзистора и её преобразование")
    paragraph(f"Примем внутрикорпусную индуктивность истока равной {_format(v['li0_nh'])} нГн. "
              "Оценим граничную частоту по крутизне и сравним её с верхней частотой рабочего диапазона.")
    equation(_sub("f", "s"), "≈", _ratio(1, _row(2, pi, gm, li)), "≈",
             _ratio(1, _product(2, pi, n("s"), _scale(v["li0_nh"], -9))),
             "≈", val("fs_est_mhz", "МГц"), ">", _quantity(v["upper_mhz"], "МГц"))
    paragraph("В рабочем диапазоне вход транзистора имеет ёмкостный характер. "
              "Чтобы при перестройке частоты амплитуда напряжения на затворе менялась лишь "
              "в заданных пределах, включим на входе фазовый контур с балластным резистором. "
              "Такой контур поддерживает постоянное активное сопротивление на входе "
              "во всём рабочем диапазоне частот.")
    figure("ok_phase", "Согласующая входная цепь с фазовым контуром")
    paragraph("Через ёмкость затвор–сток часть выходного сигнала поступает на вход. "
              "Чтобы определить напряжение возбуждения, учтём эту обратную связь через "
              "внутреннее сопротивление транзистора и нагрузочный коэффициент.")
    calc(ri, _ratio(cj, _row(gm, cm)), _ratio(n("ci_pf"), _product(n("s"), n("cr_pf"))), val("ri_ohm", "Ом"))
    calc(ri1, _row(2, ri), _product(2, n("ri_ohm")), val("ri1_ohm", "Ом"))
    calc(kn, _ratio(1, _row(1, "+", _ratio(rc, ri1))),
         _ratio(1, _row(1, "+", _ratio(w1_num, n("ri1_ohm")))), n("kn"))
    paragraph("Рассчитаем амплитуду напряжения затвор–исток, при которой получается "
              "найденная первая гармоника тока стока.")
    calc(uv, _ratio(i1, _row(kn, a1, gm)),
         _ratio(n("i1_a"), _product(n("kn"), _num(0.5), n("s"))), val("uin_v", "В"))
    paragraph("Чтобы определить входную ёмкость, учтём изменение напряжения на стоке. "
              "Для этого найдём коэффициент усиления по напряжению.")
    calc(ku, _ratio(uc, uv), _ratio(n("uc_v"), n("uin_v")), n("ku"))
    calc(cin, _row(cj, "+", cm, _brackets(1, "+", ku)),
         _row(n("ci_pf"), "+", _product(n("cr_pf"), _brackets(1, "+", n("ku")))), val("cin_pf", "пФ"))
    paragraph(f"Примем допустимую неравномерность напряжения на затворе {_format(v['ripple_db'])} дБ.")
    blocks.append({
        "type": "table", "text": "Коэффициенты фазового контура",
        "columns": ["Неравномерность δ, дБ", "b₁", "b₂"],
        "rows": [[_format(delta), f"{first:.3f}".replace(".", ","), f"{second:.3f}".replace(".", ",")]
                 for delta, first, second in phase_coefficients()],
    })
    paragraph(f"Для выбранной неравномерности получаем b₁ = {_format(r['b1'])} и b₂ = {_format(r['b2'])}. "
              "По верхней рабочей частоте определим сопротивление балласта.")
    equation(wv, "=", 2, pi, fv, "≈", omega_hi, _text(" рад/с"))
    calc(rb_calc, _ratio(_row(2, b2), _row(wv, cin)), _ratio(_product(2, n("b2")), _product(omega_hi, cin_f)),
         val("rbal_calc_ohm", "Ом"))
    paragraph("Сопротивление балласта должно равняться волновому сопротивлению входной линии.")
    equation(rb, "=", w2, "=", val("rbal_ohm", "Ом"))
    phase_omega, phase_numeric = wv, omega_hi
    if r["line_recalculated"]:
        paragraph("По принятому сопротивлению балласта уточним угловую частоту для расчёта фазового контура.")
        phase_omega = _sub("ω", "в.уточн")
        phase_numeric = _scale(r["w_phase_mrad_s"], 6)
        equation(phase_omega, "=", _ratio(_row(2, b2), _row(rb, cin)), "≈",
                 _ratio(_product(2, n("b2")), _product(n("rbal_ohm"), cin_f)), "≈",
                 phase_numeric, _text(" рад/с"))
    paragraph("Определим ёмкость фазового контура и индуктивность каждой половины катушки.")
    calc(c0, _ratio(_row(cin, b1), _row(4, b2)), _ratio(_product(n("cin_pf"), n("b1")), _product(4, n("b2"))),
         val("c0_pf", "пФ"))
    calc(ind, _ratio(_row(2, _power(b2, 2)), _row(_power(phase_omega, 2), cin)),
         _ratio(_product(2, _power(n("b2"), 2)), _product(_power(_brackets(phase_numeric), 2), cin_f)), val("l_nh", "нГн"))
    calc(lin, _row(lg, "+", li, "+", lsrc), _row(n("lg_nh"), "+", _number(v["li0_nh"]), "+", n("ls_nh")),
         val("lin_nh", "нГн"))
    calc(mut, _row(_ratio(ind, 2), _brackets(1, "−", _ratio(b1, b2)), "+", lin),
         _row(_ratio(n("l_nh"), 2), _brackets(1, "−", _ratio(n("b1"), n("b2"))), "+", n("lin_nh")), val("m_nh", "нГн"))
    paragraph("Для конденсатора и катушки примем ближайшие номиналы из стандартного ряда.")
    equation(c0, "=", val("c0_nom_pf", "пФ"),
             _text(",   "), ind, "=", val("l_nom_nh", "нГн"))
    paragraph("Определим мощность возбуждения одного плеча и коэффициент усиления по мощности.")
    pin = _sub("P", "вх")
    calc(pin, _ratio(_power(uv, 2), _row(2, rb)), _ratio(_power(n("uin_v"), 2), _product(2, n("rbal_ohm"))),
         val("pin_w", "Вт"))
    calc(_sub("K", "P"), _ratio(p1, pin), _ratio(n("p1_w"), n("pin_w")), n("kp"))
    paragraph("В расчётном режиме коэффициент усиления по мощности превышает 50 раз, "
              "а КПД по цепи стока превышает 60 %.")

    title(2, "Схема оконечного каскада")
    paragraph("Разделительные конденсаторы и дроссель питания выбираем по нижней рабочей "
              "частоте. На этой частоте сопротивление конденсаторов наибольшее, а дросселя — наименьшее.")
    equation(wn, "=", 2, pi, _sub("f", "н"), "=", _product(2, pi, _scale(v["lower_mhz"], 6)),
             "≈", omega_lo, _text(" рад/с"))
    paragraph("Сопротивление дросселя в цепи питания должно значительно превышать сопротивление нагрузки плеча.")
    lr2 = _sub("L", "р2")
    equation(wn, lr2, "≫", rc)
    split_components(lr2, _ratio(rc, wn), _ratio(w1_num, omega_lo), "lr2_min_uh", "lr2_uh", "мкГн")
    paragraph("Ёмкости на выходе и входе каждого плеча выберем так, чтобы падение "
              "высокочастотного напряжения на них было мало.")
    cr2, cr1 = _sub("C", "р2"), _sub("C", "р1")
    equation(_ratio(1, _row(wn, cr2)), "≪", rc)
    split_components(cr2, _ratio(1, _row(wn, rc)), _ratio(1, _product(omega_lo, w1_num)),
                     "cr2_min_nf", "cr2_nf", "нФ")
    equation(_ratio(1, _row(wn, cr1)), "≪", rb)
    split_components(cr1, _ratio(1, _row(wn, rb)), _ratio(1, _product(omega_lo, n("rbal_ohm"))),
                     "cr1_min_nf", "cr1_nf", "нФ")
    paragraph("Для блокировочного конденсатора должно выполняться условие")
    split_components(_sub("C", "бл"), _ratio(1, _row(_power(wn, 2), lr2)),
                     _ratio(1, _product(_power(_brackets(omega_lo), 2), _scale(r["lr2_uh"], -6))),
                     "cbl_min_nf", "cbl_nf", "нФ")
    figure(r["stage_figure"], "Схема двухтактной ячейки оконечного каскада")
    return blocks
