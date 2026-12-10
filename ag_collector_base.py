"""Кварц между коллектором и базой: раздел 1.3.3 пособия, примеры Струлёва и Ставского."""
import math

from ag import COLLECTOR_BASE_QUARTZ, POWER_MW, QUARTZ, TRANSISTORS, _pulse_coefficients, _transistor_stage
from bkf import _nearest_e24


def collector_base_model(v):
    device = TRANSISTORS[v["transistor"]]
    # Для фактически установленного КТ326Б в справочном листе указано
    # 200 мВт при +30 °C. Значение 250 мВт относится к исполнению 2Т326Б.
    if v["transistor"] == "КТ326":
        device = dict(device, pc_limit_mw=200)
    fg = v["quartz_khz"]
    fq = COLLECTOR_BASE_QUARTZ[fg]
    crystal = QUARTZ[fq]
    rq = crystal["rq_ohm"]
    omega = math.tau * fg * 1000
    calculated, nominals = {}, {}

    def nominal(key, value):
        if value <= 0 or not math.isfinite(value):
            raise ValueError("Проверь выбранный режим: расчётное значение элемента должно быть положительным.")
        calculated[key] = value
        nominals[key] = v.get(key) or _nearest_e24(value)
        return nominals[key]

    limit_ma = 0.5 * device["ic_limit_ma"]
    if v["peak_ma"] is None:
        v["peak_ma"] = 0.2 * device["ic_limit_ma"]
    if v["peak_ma"] > limit_ma:
        raise ValueError("Для облегчённого режима выбери амплитуду не выше половины допустимого тока коллектора.")
    if v["ek_v"] is None:
        v["ek_v"] = round(0.3 * device["uc_limit_v"], 6)
    peak_ma, ek = v["peak_ma"], v["ek_v"]
    a0, a1 = _pulse_coefficients(v["theta_deg"])
    r = _transistor_stage(v, device, a0, a1)
    phi = math.radians(r["phi_deg"])
    # Разность в герцах позволяет точно вычесть две частоты табличной пары.
    diff_hz = round((fg - fq) * 1000)
    detuning = 2 * crystal["quartz_q"] * diff_hz / (fq * 1000)
    xq = rq * detuning
    xk = xq - rq * math.tan(phi)
    product = rq / (r["s1"] * math.cos(phi))
    iq = math.sqrt(2 * POWER_MW / 1000 / rq)
    x2 = r["ub_v"] / iq
    x1 = product / x2
    x3 = xk - x1 - x2
    if x3 <= 0:
        raise ValueError("При выбранном режиме X₃ ≤ 0. Измени амплитуду тока или частоту генерации.")
    c1 = nominal("c1_nf", 1e9 / (omega * x1))
    c2 = nominal("c2_nf", 1e9 / (omega * x2))
    nominal("c3_nf", 1e9 / (omega * x3))

    ic0 = a0 * peak_ma / 1000
    ib0 = ic0 / device["beta0"]
    eb = device["eb0_v"] - r["ub_v"] * math.cos(math.radians(v["theta_deg"]))
    uk = iq * math.hypot(rq, xq - x2 - x3)
    ukgr = ek - peak_ma / 1000 / device["sgr"]
    zeq = uk / (r["ic1_ma"] / 1000)
    p0 = ek * ic0 * 1000

    nominal("ldr_uh", 25 * zeq * 1e6 / omega)
    re = nominal("re_ohm", v["re_factor"] / r["s0"])
    supply = ek + (ic0 + ib0) * re
    low, high = v["rd_lower_factor"] * x2, v["rd_upper_factor"] * re
    if low >= high:
        raise ValueError("Для Rд нет значений между выбранными границами. Измени множители при X₂ и Rэ или номинал Rэ.")
    if v["rd_ohm"] is None:
        middle = (low + high) / 2
        rounded = _nearest_e24(middle)
        v["rd_ohm"] = rounded if low < rounded < high else middle
    rd = v["rd_ohm"]
    if not low < rd < high:
        raise ValueError(f"Выбери Rд строго между {low:.1f} и {high:.1f} Ом.")
    r1 = supply * rd / (ic0 * re + eb)
    nominal("r1_ohm", r1)
    nominal("r2_ohm", rd * r1 / (r1 - rd))
    # Элемент на схеме выбран в перечне, формулой его номинал не определяется.
    nominals["r3_ohm"] = v.get("r3_ohm") or 100
    nominal("ce_nf", 25 * r["ic1_ma"] / 1000 / (omega * r["ub_v"]) * 1e9)
    nominal("cb_nf", 100 * max(c1, c2))
    if nominals["cb_nf"] <= max(c1, c2):
        raise ValueError("Выбери Cбл значительно больше обеих контурных ёмкостей C₁, C₂.")
    nominal("cc_nf", 100e9 / (omega * v["load_ohm"]))
    return dict(**device, **crystal, **r, resonance_khz=fq, detuning=detuning, diff_hz=diff_hz,
                xq_ohm=xq, xk_ohm=xk, x_product=product, iq_ma=iq * 1000, x1_ohm=x1,
                x2_ohm=x2, x3_ohm=x3, omega=omega, peak_limit_ma=limit_ma, uk_v=uk, ukgr_v=ukgr,
                zeq_ohm=zeq, undertension=uk < ukgr, power_mw=POWER_MW, p0_mw=p0, pc_mw=p0-POWER_MW,
                eta=POWER_MW / p0, ic0_ma=ic0 * 1000, ib0_ua=ib0 * 1e6, eb_v=eb,
                supply_v=supply, rd_min_ohm=low, rd_max_ohm=high, calculated=calculated, nominals=nominals)
