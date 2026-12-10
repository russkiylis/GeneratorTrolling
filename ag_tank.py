"""Расчёт ОКГ с резонатором в контуре. Пособие § 1.3.5, принятый пример Поселенина."""
import math

from ag import POWER_MW, QUARTZ, TRANSISTORS, _pulse_coefficients, _transistor_stage
from bkf import _nearest_e24


def tank_model(v):
    device, crystal = TRANSISTORS[v["transistor"]], QUARTZ[v["quartz_khz"]]
    calculated, chosen = {}, {}

    def nominal(key, value):
        if value <= 0 or not math.isfinite(value):
            raise ValueError("Проверь выбранный режим: номинал элемента должен быть положительным.")
        calculated[key] = value
        chosen[key] = v.get(key) or _nearest_e24(value)
        return chosen[key]

    alpha0, alpha1 = _pulse_coefficients(v["theta_deg"])
    if v["peak_ma"] is None:
        v["peak_ma"] = 0.2 * device["ic_limit_ma"]
    if v["peak_ma"] > 0.5 * device["ic_limit_ma"]:
        raise ValueError("Для облегчённого режима выбери iкm не более половины допустимого коллекторного тока.")
    if v["ek_v"] is None:
        v["ek_v"] = round(0.3 * device["uc_limit_v"], 6)
    r = _transistor_stage(v, device, alpha0, alpha1)
    omega = math.tau * v["quartz_khz"] * 1000
    rq, c0 = crystal["rq_ohm"], crystal["c0_pf"] * 1e-12
    phi = math.radians(r["phi_deg"])
    delta = omega * c0 * rq
    rq_eff = rq * (1 - delta)
    xk = rq_eff * math.tan(phi)
    product = rq_eff / (r["s10"] * math.cos(phi)**2)
    nominal("r0_ohm", 1 / (omega * c0))
    iq = math.sqrt(2 * POWER_MW * 1e-3 / rq)
    x2 = r["ub_v"] / iq
    x1 = product / x2
    c1 = nominal("c1_nf", 1e9 / (omega * x1))
    c2 = nominal("c2_nf", 1e9 / (omega * x2))
    xl = xk + x1 + x2
    nominal("lk_uh", 1e6 * xl / omega)
    req = x1**2 / rq

    peak = v["peak_ma"] / 1000
    ic1 = r["ic1_ma"] / 1000
    uk = req * ic1
    ukgr = v["ek_v"] - peak / device["sgr"]
    ic0 = peak * alpha0
    ib0 = ic0 / device["beta0"]
    eb = device["eb0_v"] - r["ub_v"] * math.cos(math.radians(v["theta_deg"]))
    p0 = v["ek_v"] * ic0 * 1000
    p1 = uk * r["ic1_ma"] / 2
    re = nominal("re_ohm", v["re_factor"] / r["s0"])
    nominal("ldr_uh", 25 * req / omega * 1e6)
    supply = v["ek_v"] + re * (ic0 + ib0)
    idiv = v["divider_factor"] * ib0
    r2_calc = (eb + re * (ic0 + ib0)) / idiv
    r2 = nominal("r2_ohm", r2_calc)
    # В подстановке для R1 в образце стоит расчётный R2.
    r1 = nominal("r1_ohm", supply / idiv - r2_calc)
    nominal("ce_nf", 35e9 / (omega * re))
    nominal("cr_nf", 80e9 / (omega**2 * calculated["lk_uh"] * 1e-6))
    rdiv = r1 * r2 / (r1 + r2)
    nominal("cb_nf", 100 * max(c1, c2))
    if chosen["cb_nf"] <= max(c1, c2):
        raise ValueError("Ёмкость Cбл должна значительно превышать обе ёмкости контура.")
    nominal("cc_nf", 100e9 / (omega * v["load_ohm"]))
    return dict(**device, **crystal, **r, peak_limit_ma=0.5 * device["ic_limit_ma"], power_mw=POWER_MW,
                omega=omega, delta=delta, rq_eff_ohm=rq_eff, xk_ohm=xk, x_product=product,
                iq_ma=iq * 1000, x1_ohm=x1, x2_ohm=x2, xl_ohm=xl, req_ohm=req,
                uk_v=uk, ukgr_v=ukgr, undertension=uk < ukgr, p0_mw=p0, p1_mw=p1, pc_mw=p0-p1,
                eta=POWER_MW / p0, ib0_ua=ib0 * 1e6, eb_v=eb, ic0_ma=ic0 * 1000,
                idiv_ma=idiv * 1000, supply_v=supply, rdiv_ohm=rdiv,
                r3_omissible=rdiv > max(req, 20 * x2), calculated=calculated, nominals=chosen)
