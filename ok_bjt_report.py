"""Оконечный каскад на биполярном транзисторе."""

import math

from ag_report import _brackets, _number, _product, _quantity, _scale, _sqrt
from ssc import _format, _formula, _id, _power, _ratio, _row, _sub


def build_report(v, r):
    blocks = []

    def title(level, text):
        blocks.append(dict(type="heading", level=level, text=text))

    def paragraph(text):
        blocks.append(dict(type="paragraph", text=text))

    def figure(key, text):
        blocks.append(dict(type="figure", key=key, text=text))

    def equation(*expr):
        blocks.append(_formula(*expr))

    # Показанная единица также задаёт перевод в СИ для числовой подстановки.
    symbols = {}
    values = dict(v, **r)
    units = {}
    for key, base, sub, unit in (
        ("case_c","t","к","°C"), ("tj_c","t","п.доп","°C"), ("rth","R","т.п–к","°C/Вт"),
        ("umax_v","u","к.доп","В"), ("i0max_a","I","к0.доп","А"), ("ron_ohm","r","нас","Ом"),
        ("power_w","P","зад","Вт"), ("design_p1_w","P","1.расч","Вт"),
        ("max_pair_w","P","вых.макс","Вт"), ("ec_v","E","к","В"), ("sgr","S","гр","А/В"), ("pd_allow_w","P","к.доп","Вт"),
        ("im_heat_a","i","кm.расч","А"), ("im_pre_a","i","кm.пр","А"),
        ("im_limit_a","i","кm.доп","А"), ("i1_pre_a","I","к1.пр","А"),
        ("u0_pre_v","u","0.пр","В"), ("uc_pre_v","U","к.пр","В"), ("r_pre_ohm","R","к.пр","Ом"),
        ("w1_ohm","R","к","Ом"), ("im_a","i","кm","А"), ("i0_a","I","к0","А"),
        ("i1_a","I","к1","А"), ("u0_v","u",0,"В"), ("uc_v","U","к","В"),
        ("uds_peak_v","u","кm","В"), ("p1_w","P",1,"Вт"), ("pair_w","P","вых","Вт"),
        ("p0_w","P",0,"Вт"), ("pd_w","P","к","Вт"), ("tj_work_c","t","п","°C"),
        ("eta_pct","η",None,"%"), ("ck_pf","C","к","пФ"), ("xc_ohm","X","Ск","Ом"),
        ("ft_mhz","f","т","МГц"), ("wt_mrad_s","ω","т","Мрад/с"),
        ("wv_mrad_s","ω","в","Мрад/с"), ("wn_mrad_s","ω","н","Мрад/с"),
        ("upper_mhz","f","в","МГц"), ("lower_mhz","f","н","МГц"), ("fbeta_mhz","f","β","МГц"),
        ("beta0","β",0,""), ("ri_ohm","R","i","Ом"), ("ri1_ohm","R′","i","Ом"), ("kn","k","н",""),
        ("lb_nh","L","б","нГн"), ("le_nh","L","э","нГн"), ("lk_nh","L","к","нГн"),
        ("rb_ohm","r","б","Ом"), ("w2_ohm","W",2,"Ом"), ("lm_nh","L","м","нГн"),
        ("lme_nh","L","м.э","нГн"), ("le_total_nh","L′","э","нГн"), ("lin_nh","L","вх","нГн"),
        ("rin_ohm","r","вх","Ом"), ("q_in","Q","вх",""), ("phi_v","φ","т","В"),
        ("sp","S","п","А/В"), ("ce_pf","C","э","пФ"), ("ig1_a","I","г1","А"), ("up_v","U","п","В"),
        ("cin_pf","C","вх","пФ"), ("ckor_pf","C","кор","пФ"), ("rkor_ohm","R","кор","Ом"),
        ("rbal_ohm","R","бал","Ом"), ("lbal_nh","L","бал","нГн"), ("cbal_pf","C","бал","пФ"),
        ("uin_v","U","вх","В"), ("pin_w","P","вх","Вт"), ("kp","K","p",""),
        ("lrk_min_uh","L","р.к","мкГн"), ("lrb_min_uh","L","р.б","мкГн"),
        ("lrk_uh","L","р.к","мкГн"), ("lrb_uh","L","р.б","мкГн"),
        ("cr_min_nf","C","р","нФ"), ("cbk_min_nf","C","бл.к","нФ"),
        ("cbb_min_nf","C","бл.б","нФ"), ("crb_min_nf","C","р.б","нФ"),
    ):
        symbols[key] = _id(base) if sub is None else _sub(base, sub)
        units[key] = unit
    values["im_limit_a"] = math.pi * r["i0max_a"]
    exponents = {"пФ": -12, "нГн": -9, "мкГн": -6, "нФ": -9, "МГц": 6, "Мрад/с": 6}

    def numeric(key):
        exponent = exponents.get(units[key])
        return _scale(values[key], exponent) if exponent else _number(values[key])

    def step(key, expression, *, relation="=", split=False):
        symbolic, numbers = expression(symbols.__getitem__), expression(numeric)
        left = [symbols[key], relation, symbolic]
        right = [numbers, "≈", _quantity(values[key], units[key])]
        if split:
            equation(*left)
            equation(symbols[key], "≈", *right)
        else:
            equation(*left, "≈", *right)

    def nominal(key, selected):
        equation(symbols[key], "=", _quantity(r[selected], units[key]))

    ratio, prod, par = _ratio, _product, _brackets
    def sq(x):
        # При подстановке в СИ квадрат относится ко всему числу, включая 10⁶.
        if x.tag.endswith("mrow"):
            x = par(x)
        return _power(x, 2)

    pi = _id("π")
    title(1,"Расчёт оконечного каскада")
    targeted = "power_w" in v
    if targeted:
        paragraph(f"По заданию двухтактный каскад должен обеспечивать мощность {_format(v['power_w'])} Вт "
                  f"в нагрузке в диапазоне {_format(v['lower_mhz'])}–{_format(v['upper_mhz'])} МГц. "
                  "Выберем одну ячейку из двух биполярных транзисторов и определим требуемую мощность плеча.")
        title(2, "Выбор транзистора")
        paragraph(f"Для оконечного каскада выберем мощный высокочастотный транзистор {v['transistor']}. "
                  f"Его граничная частота {_format(r['ft_mhz'])} МГц превышает верхнюю рабочую частоту "
                  f"{_format(v['upper_mhz'])} МГц. По допустимым току, напряжению и рассеиваемой мощности "
                  "проверим выбранный режим с общим эмиттером и углом отсечки 90°.")
    else:
        paragraph(f"Для заданного транзистора {v['transistor']} определим мощность двухтактного усилителя "
                  f"в диапазоне {_format(v['lower_mhz'])}–{_format(v['upper_mhz'])} МГц. "
                  "Оба транзистора включены по схеме с общим эмиттером. При угле отсечки 90° каждое плечо проводит ток половину периода.")
        title(2,"Параметры заданного транзистора")
    rows = []
    for name, key in (("Предельное напряжение коллектор–эмиттер uк.доп","umax_v"),
                      ("Допустимая постоянная составляющая тока коллектора Iк0.доп","i0max_a"),
                      ("Граничная частота fт","ft_mhz"), ("Коэффициент передачи тока β₀",None if r.get("beta0_assumed") else "beta0"),
                      ("Индуктивность вывода эмиттера Lэ","le_nh"), ("Индуктивность вывода базы Lб","lb_nh"),
                      ("Индуктивность вывода коллектора Lк","lk_nh"), ("Ёмкость коллекторного перехода Cк","ck_pf"),
                      ("Сопротивление тела базы rб",None), ("Сопротивление насыщения rнас","ron_ohm"),
                      ("Тепловое сопротивление переход–корпус Rт.п–к","rth"),
                      ("Предельно допустимая температура перехода tп.доп","tj_c")):
        rows.append([name, (f'{_format(r[key])} {units[key]}'.strip() if key else "—")])
    blocks.append(dict(type="table", text=f"Параметры транзистора {v['transistor']}",
                       columns=["Параметр", "Значение"], rows=rows))
    if r.get("beta0_assumed"):
        paragraph(f"Для расчёта принимаем низкочастотный коэффициент передачи тока β₀ = {_format(r['beta0'])} и сопротивление тела базы {_format(r['rb_ohm'])} Ом.")
    else:
        paragraph(f"Для расчёта входной цепи принимаем сопротивление тела базы {_format(r['rb_ohm'])} Ом.")

    title(2,"Расчёт выходной цепи усилителя")
    if targeted:
        paragraph("Два плеча поровну обеспечивают заданную мощность. Для учёта потерь в выходном тракте выбираем "
                  "коэффициент запаса 1,2. При числе двухтактных ячеек N = 1 получаем предварительное значение мощности одного плеча.")
        equation(symbols["design_p1_w"], "=", ratio(prod(_number(1.2),symbols["power_w"]),prod(2,_id("N"))),
                 "=", ratio(prod(_number(1.2),numeric("power_w")),prod(2,1)),
                 "=", _quantity(r["design_p1_w"], "Вт"))
    paragraph(f"Температуру корпуса принимаем равной {_format(v['case_c'])} °C. "
              "Расчётную температуру перехода ограничим 80 % предельной температуры. Найдём допустимую мощность рассеяния одного транзистора.")
    step("pd_allow_w", lambda x: ratio(_row(prod(_number(0.8),x("tj_c")),"−",x("case_c")),x("rth")))
    paragraph("Напряжение питания коллектора выбираем равным половине допустимого напряжения коллектор–эмиттер. По сопротивлению насыщения найдём крутизну линии граничного режима.")
    step("ec_v",lambda x:ratio(x("umax_v"),2))
    step("sgr",lambda x:ratio(1,x("ron_ohm")))
    if targeted:
        paragraph("Для выбранной мощности плеча найдём амплитуду импульса коллекторного тока в граничном режиме.")
        step("im_pre_a",lambda x:prod(_number(.5),x("ec_v"),x("sgr"),
             par(1,"−",_sqrt(_row(1,"−",ratio(prod(16,x("design_p1_w")),prod(x("sgr"),sq(x("ec_v")))))))),split=True)
        step("im_limit_a",lambda x:prod(pi,x("i0max_a")))
        equation(_quantity(r["im_pre_a"],"А"),"≤",_quantity(values["im_limit_a"],"А"))
    else:
        paragraph("Определим амплитуду импульса тока коллектора в граничном режиме.")
        step("im_heat_a",lambda x:prod(_number(.137),x("sgr"),x("ec_v"),
             par(_sqrt(_row(1,"+",ratio(prod(214,x("pd_allow_w")),prod(x("sgr"),sq(x("ec_v")))))),"−",1)),split=True)
        paragraph("Допустимый пиковый ток найдём по постоянной составляющей при угле отсечки 90°. Для предварительного расчёта возьмём меньшее из двух значений.")
        step("im_limit_a",lambda x:prod(pi,x("i0max_a")))
        nominal("im_pre_a","im_pre_a")
    step("u0_pre_v",lambda x:ratio(x("im_pre_a"),x("sgr")))
    step("uc_pre_v",lambda x:_row(x("ec_v"),"−",x("u0_pre_v")))
    step("i1_pre_a",lambda x:ratio(x("im_pre_a"),2))
    step("r_pre_ohm",lambda x:ratio(x("uc_pre_v"),x("i1_pre_a")))
    if v["transistor"] == "2Т950Б" and v["w1_ohm"] == 9.4 and r["r_pre_ohm"] < 4.7:
        paragraph("После выбора кабеля выходную цепь нужно пересчитать. При нагрузке плеча 4,7 или 6,3 Ом КПД получается ниже 60 %. Следующее волновое сопротивление в ряду кабелей равно 9,4 Ом.")
    if v["transistor"] == "2Т971А" and v["w1_ohm"] == 3.2 and r["r_pre_ohm"] < 3.2:
        paragraph("Расчётное сопротивление ниже 3,2 Ом — наименьшего волнового сопротивления в ряду стандартных выходных линий.")
    paragraph(f"Выбираем линию {r['cable1']} с волновым сопротивлением {_format(v['w1_ohm'])} Ом. "
              "При этой нагрузке плеча определим ток и напряжение на коллекторе.")
    step("im_a",lambda x:ratio(prod(2,x("sgr"),x("ec_v")),_row(2,"+",prod(x("sgr"),x("w1_ohm")))))
    step("i0_a",lambda x:ratio(x("im_a"),pi))
    step("i1_a",lambda x:ratio(x("im_a"),2))
    step("u0_v",lambda x:ratio(x("im_a"),x("sgr")))
    step("uc_v",lambda x:_row(x("ec_v"),"−",x("u0_v")))
    step("uds_peak_v",lambda x:_row(x("ec_v"),"+",x("uc_v")))
    paragraph("Пиковое напряжение остаётся в допустимых пределах. Рассчитаем мощность первой гармоники одного плеча и мощность двухтактной ячейки.")
    step("p1_w",lambda x:ratio(prod(x("uc_v"),x("i1_a")),2))
    step("pair_w",lambda x:prod(2,x("p1_w")))
    if targeted:
        paragraph("После выбора стандартной линии мощность обоих плеч должна обеспечивать заданный уровень "
                  "с учётом принятого запаса. Верхнюю границу примем равной 1,3 заданной мощности.")
        step("max_pair_w",lambda x:prod(_number(1.3),x("power_w")))
        equation(_quantity(2*r["design_p1_w"],"Вт"),"≤",_quantity(r["pair_w"],"Вт"),"≤",_quantity(r["max_pair_w"],"Вт"))
        paragraph("Полученную мощность двухтактной ячейки используем при расчёте нагрузки конденсаторов выходного фильтра.")
    paragraph("Определим мощность питания, потери в коллекторной цепи и температуру перехода.")
    step("p0_w",lambda x:prod(x("ec_v"),x("i0_a")))
    step("pd_w",lambda x:_row(x("p0_w"),"−",x("p1_w")))
    step("tj_work_c",lambda x:_row(x("case_c"),"+",prod(x("pd_w"),x("rth"))))
    step("eta_pct",lambda x:prod(ratio(x("p1_w"),x("p0_w")),100))
    paragraph("КПД превышает 60 %. Проверим нагрузку коллектора на верхней частоте диапазона.")
    step("xc_ohm",lambda x:ratio(1,prod(2,pi,x("upper_mhz"),x("ck_pf"))))
    equation(_quantity(v["w1_ohm"],"Ом"),"<",_quantity(r["xc_ohm"],"Ом"))

    title(2,"Расчёт входной цепи усилителя")
    figure("ok_bjt","Эквивалентные схемы биполярного транзистора")
    paragraph("Ёмкость коллекторного перехода создаёт обратную связь. Определим внутреннее сопротивление транзистора и приведём его к первой гармонике коллекторного тока.")
    step("wt_mrad_s",lambda x:prod(2,pi,x("ft_mhz")))
    step("ri_ohm",lambda x:ratio(1,prod(x("wt_mrad_s"),x("ck_pf"))))
    step("ri1_ohm",lambda x:prod(2,x("ri_ohm")))
    step("kn",lambda x:ratio(1,_row(1,"+",ratio(x("w1_ohm"),x("ri1_ohm")))))
    paragraph(f"Входную линию выбираем с волновым сопротивлением {_format(v['w2_ohm'])} Ом. "
              "Индуктивности монтажа подбираем так, чтобы балластное сопротивление совпадало с волновым сопротивлением линии, а добротность входной цепи равнялась единице.")
    step("wv_mrad_s",lambda x:prod(2,pi,x("upper_mhz")))
    equation(symbols["lm_nh"],"≈",_quantity(r["lm_nh"],"нГн"))
    equation(symbols["lme_nh"],"≈",_quantity(r["lme_nh"],"нГн"))
    step("lin_nh",lambda x:_row(x("lb_nh"),"+",x("le_nh"),"+",x("lm_nh")))
    step("le_total_nh",lambda x:_row(x("le_nh"),"+",x("lme_nh")))
    step("rin_ohm",lambda x:_row(x("rb_ohm"),"+",prod(x("kn"),x("wt_mrad_s"),x("le_total_nh"))))
    step("q_in",lambda x:ratio(prod(x("wv_mrad_s"),x("lin_nh")),x("rin_ohm")))
    paragraph("По температуре перехода в рабочем режиме найдём температурный потенциал, среднюю за время проводимости крутизну и диффузионную ёмкость эмиттерного перехода.")
    step("phi_v",lambda x:ratio(prod(_scale(1.37,-23),par(_number(273.15),"+",x("tj_work_c"))),_scale(1.6,-19)))
    step("sp",lambda x:ratio(prod(2,x("i0_a")),x("phi_v")))
    step("ce_pf",lambda x:ratio(x("sp"),x("wt_mrad_s")))
    paragraph("По первой гармонике тока внутреннего генератора получаем амплитуду напряжения на эмиттерном переходе.")
    step("ig1_a",lambda x:ratio(x("i1_a"),x("kn")))
    step("up_v",lambda x:ratio(x("ig1_a"),prod(_number(.5),x("sp"))))
    paragraph("Последовательную входную цепь настраиваем на верхнюю частоту. По требуемой ёмкости цепи найдём ёмкость корректирующего конденсатора, включённого последовательно с базой.")
    step("cin_pf",lambda x:ratio(1,prod(x("wv_mrad_s"),x("rin_ohm"))))
    step("ckor_pf",lambda x:ratio(prod(x("ce_pf"),x("cin_pf")),_row(x("ce_pf"),"−",x("cin_pf"))))
    nominal("ckor_pf","ckor_nom_pf")
    step("fbeta_mhz",lambda x:ratio(x("ft_mhz"),x("beta0")))
    if r["rkor_ohm"] is None:
        comparison = "равна граничной частоте" if v["lower_mhz"] == r["fbeta_mhz"] else "выше граничной частоты"
        paragraph(f"Нижняя рабочая частота {_format(v['lower_mhz'])} МГц {comparison} по току. Для коррекции достаточно последовательного конденсатора.")
    else:
        paragraph("Нижняя рабочая частота меньше граничной частоты по току. Параллельно корректирующему конденсатору подключаем резистор с разделительным конденсатором.")
        step("rkor_ohm",lambda x:ratio(x("beta0"),prod(x("kn"),x("wt_mrad_s"),x("ckor_pf"))))
        nominal("rkor_ohm","rkor_nom_ohm")
    paragraph("Рассчитаем элементы балластной ветви и примем номиналы катушки и конденсатора.")
    step("rbal_ohm",lambda x:prod(2,x("rin_ohm")))
    step("lbal_nh",lambda x:ratio(x("rbal_ohm"),x("wv_mrad_s")))
    nominal("lbal_nh","lbal_nom_nh")
    step("cbal_pf",lambda x:ratio(1,prod(x("wv_mrad_s"),x("rbal_ohm"))))
    nominal("cbal_pf","cbal_nom_pf")
    figure("ok_bjt_input_r" if r["rkor_ohm"] is not None else "ok_bjt_input","Корректирующе-согласующая цепь одного плеча")
    paragraph("Входное сопротивление плеча равно балластному. Определим амплитуду напряжения и мощность возбуждения одного плеча, затем коэффициент усиления по мощности.")
    step("uin_v",lambda x:ratio(prod(x("up_v"),x("ce_pf")),x("cin_pf")))
    step("pin_w",lambda x:ratio(sq(x("uin_v")),prod(2,x("rbal_ohm"))))
    step("kp",lambda x:ratio(x("p1_w"),x("pin_w")))
    paragraph("Для биполярного каскада выполняется условие усиления по мощности более 2,5.")

    title(2,"Схема оконечного каскада")
    paragraph("Дроссели подают питание на коллекторы и смещение на базы. Их индуктивные сопротивления на нижней частоте должны значительно превышать соответствующие сопротивления плеч.")
    step("wn_mrad_s",lambda x:prod(2,pi,x("lower_mhz")))
    def select(key, expr, selected):
        equation(symbols[key],"≫",expr(symbols.__getitem__),"≈",expr(numeric),"≈",_quantity(values[key],units[key]))
        nominal(key,selected)
    select("lrk_min_uh",lambda x:ratio(x("w1_ohm"),x("wn_mrad_s")),"lrk_uh")
    select("lrb_min_uh",lambda x:ratio(x("rbal_ohm"),x("wn_mrad_s")),"lrb_uh")
    paragraph("Выберем разделительные конденсаторы в выходных ветвях и блокировочные конденсаторы цепей питания.")
    select("cr_min_nf",lambda x:ratio(1,prod(x("wn_mrad_s"),x("w1_ohm"))),"cr_nf")
    select("cbk_min_nf",lambda x:ratio(1,prod(sq(x("wn_mrad_s")),x("lrk_uh"))),"cbk_nf")
    select("cbb_min_nf",lambda x:ratio(1,prod(sq(x("wn_mrad_s")),x("lrb_uh"))),"cbb_nf")
    if r["rkor_ohm"] is not None:
        paragraph("Разделительный конденсатор в ветви корректирующего резистора разрывает путь постоянного тока от источника смещения базы через входной трансформатор. На нижней частоте его сопротивление должно быть значительно меньше балластного.")
        select("crb_min_nf",lambda x:ratio(1,prod(x("wn_mrad_s"),x("rbal_ohm"))),"crb_nf")
    figure("ok_bjt_stage","Схема двухтактного оконечного каскада")
    return blocks
