"""Опорные генераторы с кварцевым резонатором трёх типов."""

import math
from decimal import Decimal

from bkf import E24, _nearest_e24


# Пособие ЛЭТИ, табл. 1.1. Пределы и крутизны приведены по модулю.
_TRANSISTOR_FIELDS = (
    "polarity", "ft_min_mhz", "ft_max_mhz", "sgr", "beta0", "eb0_v",
    "ck_pf", "rb_ohm", "uc_limit_v", "ueb_limit_v", "ic_limit_ma", "pc_limit_mw",
)
_TRANSISTOR_ROWS = {
    "ГТ311": ("n–p–n", 300, 800, 0.05, 50, 0.25, 3,    60, 12, 2,    50, 150),
    "ГТ313": ("p–n–p", 450, 1000, 0.05, 50, 0.25, 3.75, 60, 12, 0.5, 30, 90),
    "ГТ330": ("n–p–n", 1000, 1500, 0.06, 75, 0.25, 2,   30, 13, 1.5, 20, 50),
    "КТ306": ("n–p–n", 500, 650, 0.03, 50, 0.60, 3,    300, 15, 4,    30, 200),
    "КТ316": ("n–p–n", 600, 800, 0.03, 40, 0.60, 4.5,  100, 10, 4,    60, 250),
    "КТ324": ("n–p–n", 600, 800, 0.03, 40, 0.60, 3.75, 100, 10, 4,    20, 25),
    "КТ326": ("p–n–p", 450, 900, 0.03, 60, 0.60, 4,     80, 15, 4,    50, 250),
    "КТ337": ("p–n–p", 500, 600, 0.05, 50, 0.60, 6,     60,  6, 4,    30, 150),
}
TRANSISTORS = {name: dict(zip(_TRANSISTOR_FIELDS, row)) for name, row in _TRANSISTOR_ROWS.items()}

# Пособие, табл. 1.3. Частота (кГц): Rкв (Ом), Qкв, C0 (пФ).
_QUARTZ_ROWS = {
    750: (450, 30000, 10), 999.985: (170, 50000, 6), 1000: (150, 45000, 8),
    1499.972: (270, 30000, 5), 1500: (250, 40000, 7), 1500.034: (470, 40000, 3),
    1999.970: (85, 56000, 5), 2000: (210, 50000, 3.5), 2000.016: (120, 60000, 4),
    2999.955: (50, 58000, 4), 3000: (82, 45000, 5), 3999.931: (44, 58000, 4),
    4000: (50, 68000, 5), 4999.920: (27.5, 91000, 5.7), 5000: (28.7, 88000, 4.6),
    6000: (24.5, 59000, 6.3), 7999.930: (11, 100000, 8), 9000: (15, 32000, 5),
    10000: (35, 34000, 5), 15000: (11, 67000, 7),
}
QUARTZ = {khz: dict(zip(("rq_ohm", "quartz_q", "c0_pf"), row)) for khz, row in _QUARTZ_ROWS.items()}

POWER_MW = 0.2
# Контурные ёмкости и R выбираются точнее. Для катушки контура и
# конденсаторов развязки достаточно более редких номиналов принятого примера.
_E6 = (10, 15, 22, 33, 47, 68)
_E12 = (10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82)
_AUTO_SERIES = {"lk_uh": _E12, "ce_nf": _E6, "cc_nf": _E6, "cb1_nf": _E6}
DEFAULTS = {
    "transistor": "КТ324", "quartz_khz": 6000, "theta_deg": 80, "peak_ma": None,
    "ft_mhz": None, "tap_ratio": 0.25, "q": 50, "ek_v": None, "re_factor": 74,
    "divider_factor": 7, "load_ohm": 100,
}
NOMINAL_LABELS = {
    "r4_ohm": "R₄", "lk_uh": "Lк", "c1_nf": "C₁", "c2_nf": "C₂", "l0_uh": "L₀",
    "re_ohm": "Rэ", "r1_ohm": "R₁", "r2_ohm": "R₂", "ce_nf": "Cэ", "cb2_nf": "Cбл2",
    "cc_nf": "Cсв", "cb1_nf": "Cбл1",
}
TANK_DEFAULTS = {key: value for key, value in DEFAULTS.items() if key not in ("tap_ratio", "q")}
TANK_DEFAULTS.update(transistor="КТ337", quartz_khz=3000, re_factor=88, load_ohm=500)
TANK_NOMINAL_LABELS = {
    "r0_ohm": "R₀", "c1_nf": "C₁", "c2_nf": "C₂", "lk_uh": "Lк",
    "re_ohm": "Rэ", "ldr_uh": "Lдр", "r2_ohm": "R₂", "r1_ohm": "R₁",
    "ce_nf": "Cэ", "cr_nf": "Cр", "cb_nf": "Cбл", "cc_nf": "Cсв",
}
# Для схемы между коллектором и базой резонатор на частоте генерации
# должен иметь индуктивный характер. fг (кГц) → f последовательного резонанса.
COLLECTOR_BASE_QUARTZ = {
    1000: 999.985, 1500: 1499.972, 2000: 1999.970, 3000: 2999.955,
    4000: 3999.931, 5000: 4999.920, 8000: 7999.930,
}
COLLECTOR_BASE_DEFAULTS = {
    "transistor": "КТ326", "quartz_khz": 1000, "theta_deg": 80, "peak_ma": None,
    "ft_mhz": None, "ek_v": None, "re_factor": 75, "rd_ohm": None,
    "rd_lower_factor": 25, "rd_upper_factor": 5, "load_ohm": 500,
}
COLLECTOR_BASE_LABELS = {
    "c1_nf": "C₁", "c2_nf": "C₂", "c3_nf": "C₃", "ldr_uh": "Lдр", "re_ohm": "Rэ",
    "r1_ohm": "R₁", "r2_ohm": "R₂", "r3_ohm": "R₃", "ce_nf": "Cэ", "cb_nf": "Cбл", "cc_nf": "Cсв",
}
_CONFIGS = {
    1: (COLLECTOR_BASE_DEFAULTS, COLLECTOR_BASE_LABELS),
    2: (DEFAULTS, NOMINAL_LABELS),
    3: (TANK_DEFAULTS, TANK_NOMINAL_LABELS),
}


def feedback_choices(transistor, frequency):
    """Выбранный режим ОКГ типа 2, передаваемый в редактируемые поля ведомости."""
    if transistor == "ГТ313" and frequency == 2000:
        # fт из примера § 1.3.4 для ГТ313; для кварца 210 Ом iкm < 2,924 мА.
        # При Eк = 0,5 uк.доп отношение Uк/Uк.гр составляет 0,334.
        return dict(peak_ma=2.5, ft_mhz=900, ek_v=6, re_factor=75, cc_nf=82)
    return {}


def collector_base_choices(transistor, frequency):
    """Выбор деталей для проверенной схемы на 1 МГц, редактируемый в форме."""
    if transistor == "КТ326" and frequency == 1000:
        return dict(peak_ma=6, re_ohm=1000, rd_lower_factor=50, rd_upper_factor=4,
                    rd_ohm=3200, c1_nf=1.8, c2_nf=3.3, c3_nf=1.3, ldr_uh=390,
                    r1_ohm=8200, r2_ohm=5600, ce_nf=150)
    return {}


_FIELD_LABELS = {
    "quartz_khz": "Частота кварца, кГц", "theta_deg": "Угол отсечки θ, °",
    "peak_ma": "Амплитуда импульса iкm, мА", "ft_mhz": "Граничная частота fт, МГц",
    "tap_ratio": "Отношение R′эк/Rкв", "q": "Добротность Qк", "ek_v": "Напряжение Eк, В",
    "re_factor": "Коэффициент при выборе Rэ", "divider_factor": "Отношение Iдел/Iб0",
    "rd_lower_factor": "Множитель при X₂", "rd_upper_factor": "Множитель при Rэ",
    "rd_ohm": "Сопротивление делителя Rд", "load_ohm": "Сопротивление нагрузки Rн, Ом",
    **NOMINAL_LABELS, **TANK_NOMINAL_LABELS, **COLLECTOR_BASE_LABELS,
}


def options():
    """Справочники и начальные настройки для формы АГ."""
    return {
        "transistors": TRANSISTORS, "quartz": {str(k): v for k, v in QUARTZ.items()},
        "collector_base_quartz": {str(k): fq for k, fq in COLLECTOR_BASE_QUARTZ.items()},
        "defaults_by_type": {k: d.copy() for k, (d, _) in _CONFIGS.items()},
        "nominal_labels_by_type": {k: labels.copy() for k, (_, labels) in _CONFIGS.items()},
        "defaults": DEFAULTS.copy(), "nominal_series": {k: list(E24) for k in ("r", "c", "l")},
    }


def _number(raw, key, default=None):
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return default
    try:
        if isinstance(raw, bool):
            raise ValueError
        value = float(str(raw).strip().replace(",", "."))
        if not math.isfinite(value) or value <= 0:
            raise ValueError
    except (ValueError, TypeError, OverflowError):
        raise ValueError(f"Поле «{_FIELD_LABELS[key]}» требует положительного числа.") from None
    return value


def _parameters(params):
    if not isinstance(params, dict) or str(params.get("oscillator_type", 2)) not in ("1", "2", "3"):
        raise ValueError("Поддерживаются ОКГ типов 1, 2 и 3.")
    topology = int(params.get("oscillator_type", 2))
    defaults, labels = _CONFIGS[topology]
    if set(params) - {"oscillator_type"} - defaults.keys() - labels.keys():
        raise ValueError(f"Проверь названия полей расчёта ОКГ типа {topology}.")
    transistor = params.get("transistor", defaults["transistor"])
    if not isinstance(transistor, str) or transistor.strip().upper() not in TRANSISTORS:
        raise ValueError("Выбери транзистор из таблицы 1.1 пособия.")
    values = {"transistor": transistor.strip().upper()}
    if topology != 2:
        values["oscillator_type"] = topology
    for key, default in defaults.items():
        if key != "transistor":
            values[key] = _number(params.get(key), key, default)
    for key in labels:
        if key in params:
            values[key] = _number(params[key], key)
    if topology == 1 and values["quartz_khz"] not in COLLECTOR_BASE_QUARTZ:
        raise ValueError("Для заданной частоты генерации нет кварца с требуемой расстройкой в таблице 1.3.")
    if topology != 1 and values["quartz_khz"] not in QUARTZ:
        raise ValueError("Выбери частоту кварца из таблицы 1.3 пособия, в кГц.")
    device = TRANSISTORS[values["transistor"]]
    if values["ek_v"] is not None and values["ek_v"] > device["uc_limit_v"]:
        raise ValueError(f"Eк превышает допустимое напряжение {device['uc_limit_v']} В для {values['transistor']}.")
    if values["ft_mhz"] is None:
        # В принятом примере с КТ324 взята верхняя граница табличного диапазона.
        bound = "ft_max_mhz" if topology == 3 or values["transistor"] == "КТ324" else "ft_min_mhz"
        values["ft_mhz"] = device[bound]
    for key, low, high in (
        ("theta_deg", 80, 100), ("q", 50, 100), ("tap_ratio", 1 / 5, 1 / 3),
        ("re_factor", 50, 100), ("divider_factor", 5, 10),
        ("rd_lower_factor", 20, 50), ("rd_upper_factor", 4, 6),
        ("ft_mhz", device["ft_min_mhz"], device["ft_max_mhz"]),
    ):
        if key in values and not low <= values[key] <= high:
            bounds = "от 1/5 до 1/3" if key == "tap_ratio" else f"от {low:g} до {high:g}"
            raise ValueError(f"Поле «{_FIELD_LABELS[key]}» должно быть {bounds}.")
    return values


def _select_nominal(key, value, strict_lower):
    series = _AUTO_SERIES.get(key, E24)
    if series == E24 and not strict_lower:
        return _nearest_e24(value)
    size = Decimal(str(value))
    step = Decimal(1).scaleb(size.adjusted() - 1)
    candidates = [k * step for k in (*series, 100)]
    if strict_lower:
        return float(next(n for n in candidates if n > size))
    return float(min(candidates, key=lambda n: abs(n - size)))


def _pulse_coefficients(theta_deg):
    theta = math.radians(theta_deg)
    sine, cosine = math.sin(theta), math.cos(theta)
    if theta_deg == 90:
        alpha0, alpha1 = 1 / math.pi, 0.5
    else:
        denominator = math.pi * (1 - cosine)
        alpha0 = round((sine - theta * cosine) / denominator, 3)
        alpha1 = round((theta - sine * cosine) / denominator, 3)
    return alpha0, alpha1


def _transistor_stage(v, device, alpha0, alpha1):
    rb, beta = device["rb_ohm"], device["beta0"]
    frequency_hz = v["quartz_khz"] * 1000
    theta = math.radians(v["theta_deg"])
    cosine = math.cos(theta)
    peak = v["peak_ma"] / 1000
    ic1 = peak * alpha1
    s0 = 15 * peak * beta / (15 * peak * rb + beta)
    fs_mhz = v["ft_mhz"] / (s0 * rb)
    phi = -math.atan((frequency_hz / 1e6) / fs_mhz)
    s10 = s0 * alpha1 * (1 - cosine)
    s1 = s10 * math.cos(phi)
    ub = ic1 / s1
    return dict(alpha0=alpha0, alpha1=alpha1, s0=s0, fs_mhz=fs_mhz, phi_deg=math.degrees(phi),
                s10=s10, s1=s1, ic1_ma=ic1 * 1000, ub_v=ub)


def _model(v):
    device = TRANSISTORS[v["transistor"]]
    crystal = QUARTZ[v["quartz_khz"]]
    result = {**device, **crystal, "power_mw": POWER_MW}
    calculated, chosen = {}, {}

    def nominal(key, value, *, strict_minimum=None):
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"Для {NOMINAL_LABELS[key]} получается недопустимое значение. Проверь исходные данные.")
        calculated[key] = value
        selected = v.get(key)
        if selected is None:
            if strict_minimum is None:
                selected = _select_nominal(key, value, False)
            else:
                selected = _select_nominal(key, strict_minimum, True)
        if strict_minimum is not None and selected <= strict_minimum:
            raise ValueError(f"Для блокировки питания Cбл1 должен быть больше {strict_minimum:g} нФ "
                             "с учётом ёмкостей C₁ и C₂.")
        chosen[key] = selected
        return selected

    rq, beta = crystal["rq_ohm"], device["beta0"]
    frequency_hz = v["quartz_khz"] * 1000
    omega = math.tau * frequency_hz
    # 1.1. Для 80° коэффициенты разложения у Руденко даны с тремя знаками.
    alpha0, alpha1 = _pulse_coefficients(v["theta_deg"])
    quartz_current = math.sqrt(2 * POWER_MW / 1000 / rq)
    peak_limit_ma = 1000 * quartz_current / alpha1
    if v["peak_ma"] is None:
        # Начальный выбор оставляет запас до границы и даёт удобный шаг в мА.
        step = 0.5 if peak_limit_ma < 5 else 1
        v["peak_ma"] = max(step, round(0.7 * peak_limit_ma / step) * step)
    if v["peak_ma"] >= peak_limit_ma:
        raise ValueError(f"При выбранном кварце и угле iкm должен быть строго меньше {peak_limit_ma:.6g} мА.")
    result.update(_transistor_stage(v, device, alpha0, alpha1), peak_limit_ma=peak_limit_ma)
    peak = v["peak_ma"] / 1000
    ic1 = peak * alpha1
    s0, s10, ub = result["s0"], result["s10"], result["ub_v"]
    cosine = math.cos(math.radians(v["theta_deg"]))

    # 1.2. Для Rэм используется выбранный номинал R4. Геометрию делителя
    # рассчитываем с исходным K, оба номинала ёмкостей выбираем затем.
    r4 = nominal("r4_ohm", ub / (quartz_current - ic1))
    rem = r4 / (1 + s10 * r4)
    req_tap = v["tap_ratio"] * rq
    a = s10 * rem * req_tap / (rq + rem + req_tap)
    k = a / (1 - a)
    req = req_tap * ((1 + k) / k) ** 2
    rho = req / v["q"]
    ck_nf = 1e9 / (omega * rho)
    nominal("lk_uh", 1e6 * rho / omega)
    c2_calc = ck_nf * (1 + k) / k
    c2 = nominal("c2_nf", c2_calc)
    c1 = nominal("c1_nf", k * c2_calc)
    nominal("l0_uh", 1e18 / (omega ** 2 * crystal["c0_pf"]))
    result.update(rem_ohm=rem, req_tap_ohm=req_tap, a=a, k=k, req_ohm=req,
                  rho_ohm=rho, ck_nf=ck_nf, omega=omega)

    # 1.3. Напряжения на p–n–p приводятся по модулю.
    delta1_sq = ((1 + k) / k) ** 2 * (rq + rem) / req
    rcn = req / ((1 + k) ** 2 * (1 + 1 / delta1_sq))
    uk = ic1 * rcn
    residual = peak / device["sgr"]
    limit = device["uc_limit_v"]
    if v["ek_v"] is None:
        ek = round(0.3 * limit, 6)
        if ek <= uk + residual:
            # Переходим к ближайшему полувольту, при котором Uк < Uк.гр.
            ek = min(0.6 * limit, (math.floor(2 * (uk + residual)) + 1) / 2)
        v["ek_v"] = ek
    ek = v["ek_v"]
    ukgr = ek - residual
    p0_mw = ek * v["peak_ma"] * alpha0
    result.update(delta1_sq=delta1_sq, rcn_ohm=rcn, uk_v=uk, ukgr_v=ukgr,
                  undertension=uk < ukgr, p0_mw=p0_mw, eta=POWER_MW / p0_mw)

    # 1.4. Последующие подстановки используют выбранные Rэ, R4 и C1, C2.
    ic0 = peak * alpha0
    ib0 = ic0 / beta
    eb = device["eb0_v"] - ub * cosine
    re = nominal("re_ohm", v["re_factor"] / s0)
    supply = ek + ic0 * (re + r4)
    idiv = v["divider_factor"] * ib0
    if ek <= eb:
        raise ValueError("При Eк ≤ Eб сопротивление R₁ делителя не получается положительным. Увеличь Eк.")
    nominal("r1_ohm", (ek - eb) / idiv)
    nominal("r2_ohm", (eb + ic0 * (re + r4)) / idiv)
    nominal("ce_nf", 25 * ic1 / (omega * ub) * 1e9)
    largest_cap = max(c1, c2)
    cb2 = v.get("cb2_nf")
    if cb2 is None:
        # В примере Руденко 1 мкФ. Для больших ёмкостей делителя увеличиваем
        # этот исходный номинал по декадам. Фиксированный множитель в текст
        # расчёта не входит: в источнике записано только Cбл2 ≫ C1, C2.
        cb2 = 10.0 ** max(3, math.floor(math.log10(largest_cap)) + 2)
    if cb2 <= largest_cap:
        raise ValueError("Cбл2 выбирают значительно больше обеих ёмкостей C₁ и C₂.")
    chosen["cb2_nf"] = cb2
    nominal("cc_nf", 100e9 / (omega * v["load_ohm"]))
    # В последней подстановке образца берут ещё не округлённые C1, C2.
    # Если конкретная ёмкость задана вручную, подставляем именно её.
    cb1_bound = 5 * max(v.get("c1_nf") or calculated["c1_nf"],
                        v.get("c2_nf") or calculated["c2_nf"])
    nominal("cb1_nf", cb1_bound, strict_minimum=max(cb1_bound, 5 * largest_cap))
    result.update(ib0_ua=ib0 * 1e6, eb_v=eb, ic0_ma=ic0 * 1000, supply_v=supply, idiv_ma=idiv * 1000,
                  calculated=calculated, nominals=chosen)
    return result


def calculate(params):
    from ag_report import build_report
    inputs = _parameters(params)
    try:
        if inputs.get("oscillator_type") == 1:
            from ag_collector_base import collector_base_model
            result = collector_base_model(inputs)
        elif inputs.get("oscillator_type") == 3:
            from ag_tank import tank_model
            result = tank_model(inputs)
        else:
            result = _model(inputs)
        blocks = build_report(inputs, result)
    except (ArithmeticError, StopIteration):
        raise ValueError("Введённые значения выходят за числовой диапазон расчёта АГ.") from None
    return {"section": "ag", "inputs": inputs, "result": result, "blocks": blocks}
