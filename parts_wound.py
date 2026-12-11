"""Номенклатура моточных изделий, резонаторов и полупроводников для ПЭ3."""
from math import pi, sqrt

from ssc import _format


# Паспортные обозначения, допуски и частоты первого собственного резонанса.
# https://www.bourns.com/docs/product-datasheets/8250_series.pdf
# https://www.bourns.com/docs/product-datasheets/rlb.pdf
# https://www.bourns.com/docs/product-datasheets/78f_series.pdf
# Верхняя частота в МГц задаёт границу применения соответствующей позиции АГ.
_AG_COILS = {
    5.6: ("78F5R6J-RC", 5, 32.0),
    27: ("8250-270K-RC", 10, 36.0),
    68: ("RLB0712-680KL", 10, 5.0),
    # https://www.3lcoil.com/assets/proupfiles/ec.pdf (EC24, 390 мкГн)
    390: ("EC24-391K", 10, 2.8),
    4700: ("8250-472K-RC", 10, 1.7),
}


def _ag_coil(ref, model, value):
    v, nom = model["inputs"], model["result"]["nominals"]
    if v.get("oscillator_type", 2) == 1:
        key = "ldr_uh"
    elif v.get("oscillator_type", 2) == 3:
        key = "ldr_uh" if ref == "L1" else "lk_uh"
    else:
        key = "lk_uh" if ref == "L1" else "l0_uh"
    if key == "lk_uh" and v["quartz_khz"] == 2000 and nom[key] in (4.7, 6.8):
        # T50-2: AL = 4,9 нГн/виток², паспортная контрольная частота Q — 1,8 МГц.
        # https://datasheets.micrometals.com/T50-2-DataSheet.pdf
        turns = round(sqrt(1000 * nom[key] / 4.9))
        return f"Катушка на T50-2, {turns} вит. — {value}"
    if key == "l0_uh" and nom[key] == 1800 and v["quartz_khz"] == 2000:
        # Собственный резонанс одиночного 8250-182K-RC слишком близок к 2 МГц.
        # У каждой из десяти последовательных секций по 180 мкГн он не ниже 10 МГц.
        return f"Сборка 10 × 8250-181K-RC посл. — {value}"
    spec = _AG_COILS.get(nom[key])
    if spec and v["quartz_khz"] / 1000 < spec[2]:
        part, tolerance, _ = spec
        return f"{part} — {value} ± {tolerance} %"
    return f"Катушка по расчёту — {value} (индивидуальная намотка)"


def _resonator(model, value):
    # Частота и корпус — по ТУ. Rкв — условие подбора конкретного экземпляра
    # по исходным данным дисциплины. ТУ задают предел, а не точное значение.
    # РГ-02: https://www.meteor.su/sites/default/files/products/files/rg-02.pdf
    # РК170: https://ipelectron.ru/upload/iblock/f2b/f2b007c326f786079bb3170f4b4e6768.pdf
    freq = model["inputs"]["quartz_khz"]
    if 200 <= freq <= 750:
        kind = "РГ-02 (УГ)" if freq > 550 else "РГ-02 (УД)"
    elif 750 < freq <= 7999.999:
        kind = "РК170БА"
    else:
        return f"Резонатор кварцевый — {value}, по параметрам расчёта"
    resistance = _format(model["result"]["rq_ohm"])
    return f"Резонатор {kind} — {value} (подбор Rкв ≈ {resistance} Ом)"


def _ok_coil(ref, model, value):
    v, r = model["inputs"], model["result"]
    if v["transistor"] == "BLF177" and ref in ("L1", "L2", "L3", "L4"):
        # Две магнитно связанные половины в каждом плече, см. схему ОК.
        # T50-2: AL = 4,9 нГн/виток². Для 120 нГн достаточно пяти витков
        # на обмотку (номинальная оценка 122,5 нГн, с подгонкой к 120 нГн).
        # https://datasheets.micrometals.com/T50-2-DataSheet.pdf
        core = " на T50-2" if r["l_nom_nh"] == 120 and v["upper_mhz"] <= 20 else ""
        return f"Обмотка фазовой катушки{core} — {value}"
    if "beta0" in r and ref in ("L1", "L2"):
        # https://www.coilcraft.com/en-us/kits/rf/c457/
        if r["lbal_nom_nh"] == 36 and v["upper_mhz"] <= 40:
            return f"1111SQ-36NJEC — {value} ± 5 %"
        # https://www.coilcraft.com/en-us/products/rf/ceramic-core-chip-inductors/0805-(2012)/0805hq/0805hq-51n/
        if r["lbal_nom_nh"] == 51 and v["upper_mhz"] <= 20 and r["pin_w"] <= 1:
            return f"0805HQ-51NXJRC — {value} ± 5 %"
        # https://www.coilcraft.com/en-us/kits/rf/c319/ (SRF ≥ 900 МГц, Irms = 3 А)
        if r["lbal_nom_nh"] == 130 and v["upper_mhz"] <= 30 and r["pin_w"] <= 3:
            return f"132-11SMJLD — {value} ± 5 %"
        return f"Катушка балласта — {value} (индивидуальная намотка)"

    # Для дросселей существенны постоянный ток и модуль импеданса в полосе.
    # Оценка ВЧ-тока на нижней частоте по напряжению соответствующего плеча.
    if v["transistor"] == "BLF177":
        inductance = r["lr2_uh"]
        if inductance == 6.8 and v["upper_mhz"] <= 20:
            # https://www.coilcraft.com/en-us/products/power/shielded-inductors/ferrite-drum/mss-mos/mss1260/mss1260-682/
            # SRF 27 МГц, Isat (10 %) 7,4 А, Irms при нагреве на 40 °C — 5,9 А.
            i_ac = r["uc_v"] / (2 * pi * v["lower_mhz"] * inductance)
            if r["i0_a"] + i_ac <= 7.4 and sqrt(r["i0_a"]**2 + i_ac**2 / 2) <= 5.9:
                return f"MSS1260-682MLD — {value} ± 20 %"
    else:
        inductance = r["lrb_uh"] if ref in ("L3", "L4") else r["lrk_uh"]
        # MSS1260-472MLD: SRF 33 МГц, Isat 9,2 А, Irms 7 А (нагрев на 40 °C).
        # https://www.coilcraft.com/en-us/products/power/shielded-inductors/ferrite-drum/mss-mos/mss1260/
        if inductance == 4.7 and v["upper_mhz"] <= 20:
            i_ac = r["uc_v"] / (2 * pi * v["lower_mhz"] * inductance)
            if r["i0_a"] + i_ac <= 9.2 and sqrt(r["i0_a"]**2 + i_ac**2 / 2) <= 7:
                return f"MSS1260-472MLD — {value} ± 20 %"
        # WE-PD 744770147: 3 А, Isat (10 %) 3,3 А. Лист 2 паспорта задаёт
        # модуль импеданса в т.ч. выше собственного резонанса 7,9 МГц.
        # На всём поддиапазоне 2,5–40 МГц по графику |Z| > 200 Ом.
        # https://www.we-online.com/components/products/datasheet/744770147.pdf
        if (inductance == 47 and v["lower_mhz"] >= 2.5 and v["upper_mhz"] <= 40
                and max(v["w1_ohm"], r["rbal_ohm"]) * 10 <= 200
                and r["i0_a"] + r["uc_v"] / (2 * pi * v["lower_mhz"] * inductance) <= 3):
            return f"WE-PD 744770147 — {value} ± 20 %"
        # https://www.we-online.com/components/products/datasheet/744770168.pdf
        # Листы 1–2: Iном = 2,5 А, Iнас(10%) = 2,7 А; в полосе 2,5–30 МГц
        # даже после собственного резонанса модуль импеданса больше 250 Ом.
        if (inductance == 68 and v["lower_mhz"] >= 2.5 and v["upper_mhz"] <= 30
                and max(v["w1_ohm"], r["rbal_ohm"]) * 10 <= 250):
            i_ac = r["uc_v"] / (2 * pi * v["lower_mhz"] * inductance)
            if r["i0_a"] + i_ac <= 2.7 and sqrt(r["i0_a"]**2 + i_ac**2 / 2) <= 2.5:
                return f"WE-PD 744770168 — {value} ± 20 %"
    return f"Дроссель ВЧ — {value} (индивидуальная намотка)"


def wound_designation(unit, ref, model, value):
    """Полное наименование для одной ранее рассчитанной позиции Э3."""
    if ref.startswith("L"):
        return _ag_coil(ref, model, value) if unit == "ag" else _ok_coil(ref, model, value)
    if ref.startswith("VT"):
        # КТ337Б: h21э ≥ 50, граничная частота 600 МГц, Uкэ 6 В.
        # https://r9al.ru/data/transistors/rus/kt337/index.htm
        # ГТ313Б, германиевый p–n–p, от 450 МГц. Справочный лист:
        # https://datasheet.datasheetarchive.com/originals/scans/Scans-048/DSAGER000352.pdf#page=120
        device = {"КТ337": "КТ337Б", "КТ326": "КТ326Б", "ГТ313": "ГТ313Б"}.get(value, value)
        return f"Транзистор {device}"
    if ref == "ZQ1":
        return _resonator(model, value)
    if ref.startswith("TW"):
        role = "входной" if ref == "TW1" else "выходной"
        return f"ТДЛ {role}, кабель {value}"
    raise ValueError(f"Неизвестная позиция в перечне элементов: {ref}")
