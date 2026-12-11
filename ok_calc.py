"""Двухтактный ОК: расчёт на предельную или заданную выходную мощность."""

import math
from decimal import Decimal, ROUND_HALF_UP

from bkf import E24, _nearest_e24


# Учебные Cзи/Cси/Cзс — столбцы приложения 2. Для BLF177 те же числа
# в паспорте названы Cis/Cos/Crs. Для SD3931 воспроизводим § 2.1 Струлёва.
_DEVICES = {
    # Лист «Параметры БТ» расчётной книги, строка 6. В приложении 1
    # сопротивление тела базы пропущено; для расчёта в книге указано 0,5 Ом.
    "2Т930Б": dict(ec_v=25, umax_v=50, i0max_a=10, ft_mhz=900, beta0=55,
                   le_nh=0.2, lb_nh=1.4, lk_nh=1.6, ck_pf=145, rb_ohm=0.5,
                   ron_ohm=0.5, sgr_ref=None, rth=1, tj_c=160),
    # Прил. 1, с. 79. Для rб в таблице прочерк; в учебном расчёте принимаем
    # 0,5 Ом, как у Поселенина и Руденко для строки с таким же пропуском.
    "2Т950Б": dict(ec_v=65 / 2, umax_v=65, i0max_a=7, ft_mhz=120, beta0=55,
                   le_nh=2.1, lb_nh=2.3, lk_nh=4, ck_pf=165, rb_ohm=0.5,
                   ron_ohm=1, sgr_ref=None, rth=1.75, tj_c=200),
    # В строке 2Т971А приложения 1 нет β₀ и rб. Это выбранные
    # параметры модели, отмеченные в тексте расчёта, а не паспортные данные.
    "2Т971А": dict(ec_v=50 / 2, umax_v=50, i0max_a=17, ft_mhz=390, beta0=50,
                   beta0_assumed=True, le_nh=0.2, lb_nh=0.6, lk_nh=0.1,
                   ck_pf=65, rb_ohm=0.5, ron_ohm=0.2, sgr_ref=None, rth=0.60, tj_c=160),
    "BLF177": dict(ec_v=50, s=6.2, sgr_ref=None, ron_ohm=0.2, ci_pf=480,
                   co_pf=190, cr_pf=14, tj_c=200, rth=0.8, imax_a=16,
                   umax_v=125, ugmax_v=20, threshold_min_v=2, threshold_max_v=4.5),
    "SD3931": dict(ec_v=100, s=2.54, sgr_ref=3.5, ron_ohm=None, ci_pf=500,
                   co_pf=134, cr_pf=6, tj_c=200, rth=0.45, imax_a=7.5,
                   umax_v=250, ugmax_v=20, threshold_min_v=1.5, threshold_max_v=4),
}
_PROFILES = {
    "2Т930Б": dict(lower_mhz=2.5, upper_mhz=30, case_c=70, w1_ohm=6.3,
                   w2_ohm=25, load_ohm=50, power_w=60),
    "2Т950Б": dict(lower_mhz=2.5, upper_mhz=40, case_c=60, w1_ohm=9.4,
                   w2_ohm=9.4, load_ohm=75),
    "2Т971А": dict(lower_mhz=2.5, upper_mhz=20, case_c=60, w1_ohm=3.2,
                   w2_ohm=6.3, load_ohm=50),
    "BLF177": dict(lower_mhz=2.5, upper_mhz=20, case_c=60, w1_ohm=6.3,
                   ripple_db=0.25, li0_nh=1, load_ohm=50),
    "SD3931": dict(lower_mhz=1.5, upper_mhz=20, case_c=70, w1_ohm=37.5,
                   ripple_db=0.1, li0_nh=1, load_ohm=75),
}
# Номиналы разделительных элементов по принятой схеме (§ 2.4 Струлёва):
# Lр2 (мкГн), Cр2, Cр1, Cбл (нФ).
_DECOUPLING = {"BLF177": (6.8, 82, 56, 6.8), "SD3931": (47, 47, 68, 22)}

# Прил. 3. По одному исполнению на каждое табличное W.
_LINES = {
    3.2: "РП-3-7-11", 4.7: "РП-4-7-11", 6.3: "РП-6-7-11",
    9.4: "РП-9-7-11", 12.5: "РП-12-5-11", 18.8: "РП-18-5-11",
    19.0: "КВФ-19", 25.0: "КВФ-25", 30.0: "РП-30-5-11", 37.5: "КВФ-37",
}
# Таблица у рис. 2.8: δ (дБ), b1 и b2.
_PHASE = {0.1: (0.416, 0.710), 0.25: (0.548, 0.844),
          0.5: (0.680, 0.930), 1.0: (0.852, 0.988)}
_LABELS = {"power_w": "заданная выходная мощность передатчика, Вт", "lower_mhz": "нижняя частота", "upper_mhz": "верхняя частота",
           "case_c": "температура корпуса", "w1_ohm": "сопротивление выходной линии",
           "ripple_db": "неравномерность входной цепи", "li0_nh": "внутренняя индуктивность истока",
           "w2_ohm": "сопротивление входной линии", "load_ohm": "сопротивление фидера"}


def default_inputs(transistor="BLF177"):
    if not isinstance(transistor, str) or transistor.strip().upper() not in _DEVICES:
        raise ValueError("Для этого транзистора нет расчёта ОК. Доступны " + ", ".join(_DEVICES) + ".")
    name = transistor.strip().upper()
    return {"transistor": name, **_PROFILES[name]}


def options():
    return {"defaults": default_inputs(), "transistors": list(_DEVICES),
            "defaults_by_transistor": {name: default_inputs(name) for name in _DEVICES},
            "target_transistors": [name for name, profile in _PROFILES.items() if "power_w" in profile],
            "uncorrected_min_mhz": {name: d["ft_mhz"] / d["beta0"] for name, d in _DEVICES.items() if "beta0" in d},
            "ripples_db": list(_PHASE), "lines_ohm": list(_LINES)}


def phase_coefficients():
    """Строки таблицы фазового контура в порядке возрастания неравномерности."""
    return [(ripple, b1, b2) for ripple, (b1, b2) in _PHASE.items()]


def _inputs(params):
    if not isinstance(params, dict):
        raise ValueError("Исходные данные для ОК должны быть объектом.")
    values = default_inputs(params.get("transistor", "BLF177"))
    if params.keys() - values.keys():
        raise ValueError("Проверь поля задания. Мощность можно задавать для профиля 2Т930Б.")
    for key, raw in params.items():
        if key == "transistor":
            continue
        try:
            number = float(str(raw).strip().replace(",", "."))
            if not math.isfinite(number) or number <= 0:
                raise ValueError
        except (ValueError, TypeError, OverflowError):
            raise ValueError(f"Поле «{_LABELS[key]}» требует положительного конечного числа.") from None
        values[key] = number
    if values["lower_mhz"] >= values["upper_mhz"]:
        raise ValueError("Верхняя частота диапазона должна быть больше нижней.")
    if not 60 <= values["case_c"] <= 80:
        raise ValueError("Температуру корпуса выбирают в пределах 60–80 °C.")
    if "li0_nh" in values and not 1 <= values["li0_nh"] <= 2:
        raise ValueError("Внутренняя индуктивность истока должна быть от 1 до 2 нГн.")
    if "ripple_db" in values and values["ripple_db"] not in _PHASE:
        raise ValueError("Выбери неравномерность из таблицы фазового контура: 0,1, 0,25, 0,5 или 1 дБ.")
    if "w2_ohm" in values and values["w2_ohm"] not in _LINES:
        raise ValueError("Для балласта выбери волновое сопротивление входной линии из приложения 3.")
    if values["w1_ohm"] not in _LINES:
        raise ValueError("Для нагрузки плеча требуется волновое сопротивление кабеля из приложения 3.")
    return values


def _decoupling_nominal(minimum, preferred):
    # В проверенных примерах реактивные сопротивления отличаются минимум
    # на порядок. Сохраняем принятый номинал, пока при новых частотах его хватает.
    if not math.isfinite(minimum) or minimum <= 0:
        raise ValueError("Проверь нижнюю частоту в МГц: номинал элемента выходит за диапазон расчёта.")
    target = Decimal(str(minimum)) * 10
    if Decimal(str(preferred)) >= target:
        return preferred
    step = Decimal(1).scaleb(target.adjusted() - 1)
    return float(next(k * step for k in (*E24, 100) if k * step >= target))


def _output(v, d):
    ec, rc = d["ec_v"], v["w1_ohm"]
    sgr = d["sgr_ref"] if d["sgr_ref"] is not None else 1 / d["ron_ohm"]
    pd_allow = (0.8 * d["tj_c"] - v["case_c"]) / d["rth"]
    peak_limit = math.pi * d["i0max_a"] if "i0max_a" in d else d["imax_a"]
    requested = v.get("power_w")
    preliminary = {}
    if requested is None:
        im_heat = 0.137 * ec * sgr * (math.sqrt(1 + 214 * pd_allow / (sgr * ec**2)) - 1)
        im_pre = min(im_heat, peak_limit)
        max_peak = im_pre
        preliminary.update(im_heat_a=im_heat, r_heat_ohm=(ec - im_heat / sgr) / (im_heat / 2))
    else:
        # Лист «Расчет УМ на БТ на Pзад.»: C9=C34=1, C12 и E35.
        design_p1 = 1.2 * requested / 2
        discriminant = 1 - 16 * design_p1 / (sgr * ec**2)
        if discriminant < 0:
            raise ValueError("Одна ячейка при этом питании не обеспечивает заданную мощность.")
        # Рационализованный малый корень формулы C16.
        im_pre = 8 * design_p1 / (ec * (1 + math.sqrt(discriminant)))
        max_peak = peak_limit
        if im_pre > peak_limit:
            raise ValueError("Требуемый пиковый ток превышает допустимый для одного транзистора.")
        preliminary.update(design_p1_w=design_p1, max_pair_w=1.3 * requested)
    u0_pre = im_pre / sgr
    uc_pre = ec - u0_pre
    i1_pre = 0.5 * im_pre
    r_pre = uc_pre / i1_pre
    im = 2 * sgr * ec / (2 + sgr * rc)
    if im > max_peak:
        raise ValueError(f"При W₁ = {rc:g} Ом ток {im:.2f} А превышает допустимый "
                         f"в этом расчёте {max_peak:.2f} А. Увеличь сопротивление линии.")
    i0, i1 = im / math.pi, im / 2
    u0 = im / sgr
    uc = ec - u0
    p1, p0 = i1 * uc / 2, i0 * ec
    eta = 100 * p1 / p0
    if ec + uc > d["umax_v"] or p0 - p1 > pd_allow:
        raise ValueError("При выбранной нагрузке превышен предел по напряжению или рассеиваемой мощности транзистора.")
    if requested is not None and not (preliminary["design_p1_w"] <= p1 and 2 * p1 <= preliminary["max_pair_w"]):
        raise ValueError(f"При W₁ = {rc:g} Ом два плеча дают {2*p1:.2f} Вт. Для задания {requested:g} Вт "
                         f"требуется от {2*preliminary['design_p1_w']:.2f} до {preliminary['max_pair_w']:.2f} Вт "
                         "с учётом запаса. Подбери выходную линию.")
    if eta <= 60:
        raise ValueError(f"КПД при выбранной нагрузке равен {eta:.2f} %. Требуется больше 60 %.")
    # W в таблице указано с точностью 0,1 Ом: 50/(2·2²) = 6,25 ≈ 6,3 Ом.
    feeder = Decimal(str(v["load_ohm"]))
    output_connection = "cell"
    for connection, voltage_ratio in (("direct", 1), ("tdl2", 2)):
        arm_from_feeder = feeder / (2 * voltage_ratio**2)
        if arm_from_feeder.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) == Decimal(str(rc)):
            output_connection = connection
            break
    warnings = []
    if output_connection == "cell":
        warnings.append(f"Рассчитана двухтактная ячейка при нагрузке плеча {rc:g} Ом. "
                        f"Для фидера {v['load_ohm']:g} Ом требуется отдельное согласование выхода.")
    return dict(sgr=sgr, pd_allow_w=pd_allow, **preliminary, im_pre_a=im_pre, r_pre_ohm=r_pre,
                u0_pre_v=u0_pre, uc_pre_v=uc_pre, i1_pre_a=i1_pre,
                nearest_w1_ohm=(min(_LINES, key=lambda w: abs(w - r_pre)) if requested is not None
                                else min(w for w in _LINES if w >= r_pre)),
                im_a=im, i0_a=i0, i1_a=i1, u0_v=u0, uc_v=uc, uds_peak_v=ec + uc,
                p1_w=p1, pair_w=2 * p1, p0_w=p0, pd_w=p0-p1, eta_pct=eta,
                cable1=_LINES[rc], drain_pair_ohm=2 * rc, n_out=math.sqrt(v["load_ohm"] / (2 * rc)),
                output_connection=output_connection,
                arm_from_feeder_ohm=float(arm_from_feeder) if output_connection != "cell" else None,
                stage_figure="ok_stage",
                warnings=warnings)


def _phase_circuit(v, d, output):
    s, ci, cr = d["s"], d["ci_pf"], d["cr_pf"]
    rc, li0 = v["w1_ohm"], v["li0_nh"]
    ri = ci / (s * cr)
    kn = 1 / (1 + rc / (2 * ri))
    uin = output["i1_a"] / (kn * 0.5 * s)
    ku = output["uc_v"] / uin
    cin = ci + cr * (1 + ku)
    rin = 1000 * kn * s * li0 / ci
    ws = 1e6 / (rin * cin)
    fs_est = 1000 / (math.tau * s * li0)
    wv = math.tau * v["upper_mhz"]  # 10^6 рад/с
    phase_by_example = fs_est > v["upper_mhz"]
    phase_by_excel = ws > wv
    if phase_by_example != phase_by_excel:
        raise ValueError(f"По оценке граничной частоты в принятой работе получается {fs_est:.2f} МГц, "
                         f"по входной модели Excel — {ws/math.tau:.2f} МГц. При верхней частоте "
                         f"{v['upper_mhz']:g} МГц эти условия дают разные входные цепи. "
                         "Расчёт фазового контура для такого выбора требует уточнения.")
    if not phase_by_example:
        raise ValueError(f"Граница входной цепи {ws / math.tau:.2f} МГц, верхняя частота "
                         f"{v['upper_mhz']:g} МГц. Условие для фазового контура не выполнено. "
                         "Ветвь с последовательной коррекцией (рис. 2.6) пока не реализована.")
    xc = 1e6 / (wv * d["co_pf"])
    if rc >= xc:
        raise ValueError(f"Нагрузка {rc:g} Ом должна быть меньше сопротивления стоковой "
                         f"ёмкости {xc:.2f} Ом на верхней частоте.")
    b1, b2 = _PHASE[v["ripple_db"]]
    rbal_calc = 2 * b2 * 1e6 / (wv * cin)
    # При табличной точности 0,1 Ом исходное значение может уже совпасть с W.
    # Иначе берём ближайшую линию снизу: тогда пересчёт по C53 Excel Сафина
    # сдвигает границу контура вверх, сохраняя весь заданный диапазон.
    lines_in_band = [w for w in _LINES if w <= round(rbal_calc, 1)]
    if not lines_in_band:
        raise ValueError("Для рассчитанного балласта нет достаточно низкоомной линии "
                         "в приложении 3. При имеющихся линиях фазовый контур "
                         "не покрывает заданную верхнюю частоту.")
    w2 = max(lines_in_band)
    line_matches = w2 == round(rbal_calc, 1)
    # В C53 подставляется принятое в C52 сопротивление, в том числе при малом округлении.
    w_phase = 2 * b2 * 1e6 / (w2 * cin)
    c0 = cin * b1 / (4 * b2)
    inductance = 2e9 * b2**2 / (w_phase**2 * cin)  # нГн, C55
    lg, ls = 4, 5  # нГн, внешние выводы затвора и истока у Струлёва.
    lin = lg + li0 + ls
    mutual = inductance * (1 - b1 / b2) / 2 + lin
    if mutual >= inductance:
        raise ValueError("Расчётная взаимная индуктивность не может быть равна "
                         "или больше индуктивности половины катушки. Для такого "
                         "выбора фазовый контур с отводом неприменим.")
    pin = uin**2 / (2 * w2)  # C57, сопротивление уже выбрано по линии
    kp = output["p1_w"] / pin
    if kp <= 50:
        raise ValueError(f"При выбранной входной цепи Kp = {kp:.2f}. Для полевого каскада требуется Kp > 50.")
    return dict(ri_ohm=ri, ri1_ohm=2*ri, kn=kn, uin_v=uin, ku=ku, cin_pf=cin,
                cout_pf=d["co_pf"]+cr, rin_ohm=rin, xc_ohm=xc, ws_mrad_s=ws,
                wv_mrad_s=wv, fs_mhz=ws/math.tau, fs_est_mhz=fs_est,
                b1=b1, b2=b2, rbal_calc_ohm=rbal_calc, rbal_ohm=w2, w2_ohm=w2, cable2=_LINES[w2],
                w_phase_mrad_s=w_phase, f_phase_mhz=w_phase/math.tau,
                line_recalculated=not math.isclose(w_phase, wv, rel_tol=1e-12),
                c0_pf=c0, l_nh=inductance, lg_nh=lg, ls_nh=ls, lin_nh=lin, m_nh=mutual,
                c0_nom_pf=_nearest_e24(c0), l_nom_nh=_nearest_e24(inductance),
                pin_w=pin, pin_pair_w=2*pin, kp=kp, line_matches=line_matches)


def _decoupling(v, w2):
    wn = math.tau * v["lower_mhz"]  # 10^6 рад/с
    lr2_pref, cr2_pref, cr1_pref, cbl_pref = _DECOUPLING[v["transistor"]]
    lr2_min = v["w1_ohm"] / wn
    lr2 = _decoupling_nominal(lr2_min, lr2_pref)
    cr2_min = 1000 / (wn * v["w1_ohm"])
    cr1_min = 1000 / (wn * w2)
    cbl_min = 1000 / (wn**2 * lr2)
    return dict(wn_mrad_s=wn, lr2_min_uh=lr2_min, lr2_uh=lr2, cr2_min_nf=cr2_min,
                cr2_nf=_decoupling_nominal(cr2_min, cr2_pref), cr1_min_nf=cr1_min,
                cr1_nf=_decoupling_nominal(cr1_min, cr1_pref), cbl_min_nf=cbl_min,
                cbl_nf=_decoupling_nominal(cbl_min, cbl_pref))


def _bjt_input(v, d, output):
    # Лист «Расчет УМ на БТ на Pmax», C41–C65. Подбираем обе монтажные
    # индуктивности по условиям C40: Qвх = 1, 2rвх = W выбранной линии.
    wt, wv = math.tau * d["ft_mhz"], math.tau * v["upper_mhz"]  # Мрад/с
    w2 = v["w2_ohm"]
    xc = 1e6 / (wv * d["ck_pf"])
    if v["w1_ohm"] >= xc:
        raise ValueError("Сопротивление нагрузки плеча должно быть меньше сопротивления коллекторной ёмкости.")
    f_beta = d["ft_mhz"] / d["beta0"]
    if v["upper_mhz"] <= f_beta:
        raise ValueError("Верхняя частота должна превышать граничную частоту транзистора по току.")
    ri = 1e6 / (wt * d["ck_pf"])
    kn = 1 / (1 + v["w1_ohm"] / (2 * ri))
    rin = w2 / 2
    lin = 1000 * rin / wv
    lm = lin - d["lb_nh"] - d["le_nh"]
    le_total = 1000 * (rin - d["rb_ohm"]) / (kn * wt)
    lme = le_total - d["le_nh"]
    if not 0 <= lme <= lm:
        raise ValueError("Выбранные линии не позволяют получить Qвх = 1 с такими индуктивностями монтажа.")
    tj = v["case_c"] + output["pd_w"] * d["rth"]
    # Температурный потенциал при полученной температуре перехода, как в
    # принятых работах (§2.3); C53 Excel приводит частный случай при 20 °С.
    phi = 1.37e-23 * (273.15 + tj) / 1.6e-19
    sp = 2 * output["i0_a"] / phi
    ce = 1e6 * sp / wt
    ig = output["i1_a"] / kn
    up = ig / (0.5 * sp)
    cin = 1e6 / (wv * rin)
    if ce <= cin:
        raise ValueError("Диффузионная ёмкость не превышает требуемую входную ёмкость. Измени входную линию.")
    ckor = ce * cin / (ce - cin)
    rkor = d["beta0"] * 1e6 / (kn * wt * ckor) if v["lower_mhz"] < f_beta else None
    lbal, cbal = 1000 * w2 / wv, 1e6 / (wv * w2)
    uin = up * ce / cin
    pin = uin**2 / (2 * w2)
    kp = output["p1_w"] / pin
    if kp <= 2.5:
        raise ValueError(f"При выбранной входной линии Kp = {kp:.2f}. Для биполярного каскада требуется больше 2,5.")
    return dict(ri_ohm=ri, ri1_ohm=2*ri, kn=kn, xc_ohm=xc, wv_mrad_s=wv, wt_mrad_s=wt,
                tj_work_c=tj, phi_v=phi, sp=sp, ce_pf=ce, ig1_a=ig, up_v=up, cin_pf=cin,
                lin_nh=lin, lm_nh=lm, le_total_nh=le_total, lme_nh=lme, rin_ohm=rin,
                q_in=wv*lin/(1000*rin), fbeta_mhz=f_beta, ckor_pf=ckor,
                ckor_nom_pf=_nearest_e24(ckor), rkor_ohm=rkor,
                rkor_nom_ohm=_nearest_e24(rkor) if rkor is not None else None,
                rbal_ohm=w2, w2_ohm=w2, cable2=_LINES[w2], lbal_nh=lbal, cbal_pf=cbal,
                lbal_nom_nh=_nearest_e24(lbal), cbal_nom_pf=_nearest_e24(cbal),
                uin_v=uin, pin_w=pin, pin_pair_w=2*pin, kp=kp)


def _bjt_decoupling(v, phase):
    wn = math.tau * v["lower_mhz"]
    lrk_min, lrb_min = v["w1_ohm"] / wn, v["w2_ohm"] / wn
    # Предпочтительные номиналы принятой схемы. При другой нижней частоте
    # номиналы пересчитываются с тем же запасом по реактивному сопротивлению.
    choke, bypass, base_coupling = {
        "2Т930Б": (68, 1.5, 100), "2Т950Б": (47, 2.2, 220), "2Т971А": (4.7, 100, 100)
    }[v["transistor"]]
    lrk = _decoupling_nominal(lrk_min, choke)
    lrb = _decoupling_nominal(lrb_min, choke)
    cr_min = 1000 / (wn * v["w1_ohm"])
    cbk_min, cbb_min = 1000 / (wn**2 * lrk), 1000 / (wn**2 * lrb)
    crb_min = 1000 / (wn * phase["rbal_ohm"])
    return dict(wn_mrad_s=wn, lrk_min_uh=lrk_min, lrb_min_uh=lrb_min, lrk_uh=lrk, lrb_uh=lrb,
                cr_min_nf=cr_min, cr_nf=_decoupling_nominal(cr_min, 470),
                cbk_min_nf=cbk_min, cbk_nf=_decoupling_nominal(cbk_min, bypass),
                cbb_min_nf=cbb_min, cbb_nf=_decoupling_nominal(cbb_min, bypass),
                crb_min_nf=crb_min, crb_nf=_decoupling_nominal(crb_min, base_coupling) if phase["rkor_ohm"] is not None else None)


def calc_ok(params):
    """Вернуть величины главы 2 в единицах, указанных в именах полей."""
    v = _inputs(params)
    device = _DEVICES[v["transistor"]]
    try:
        output = _output(v, device)
        if "beta0" in device:
            phase = _bjt_input(v, device, output)
            decoupling = _bjt_decoupling(v, phase)
            output["stage_figure"] = "ok_bjt_stage"
        else:
            phase = _phase_circuit(v, device, output)
            decoupling = _decoupling(v, phase["w2_ohm"])
    except ArithmeticError:
        raise ValueError("Числа выходят за диапазон расчёта ОК. Проверь частоты в МГц и сопротивление в Ом.") from None
    result = {"inputs": v, **device, **output, **phase, **decoupling}
    if any(isinstance(x, float) and not math.isfinite(x) for x in result.values()):
        raise ValueError("Числа выходят за диапазон расчёта ОК. Проверь частоты и сопротивление нагрузки.")
    return result
