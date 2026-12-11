"""Каталожные наименования для графы «Наименование» перечня АГ и ОК."""

from decimal import Decimal
from math import tau

from bkf import E24
from ssc import _format


# К10-17а/б, ОЖ0.460.172 ТУ: М47 и М1500 — Е24, Н90 — Е6.
# https://static.chipdip.ru/lib/050/doc000050444.pdf
# Более поздний каталог «Кулон»: для Н90 напряжение повышено до 50 В.
# https://optochip.org/docum/store/f/d/196/1496826606-17-11773.pdf#page=22
# Для ёмкостей вне этих исполнений — выводной К10-67б (МП0, 20 вар)
# и К10-79 (Н30, 470 нФ, 100 В, 1,5 вар). Таблицы самих изготовителей:
# https://giricond.ru/upload/pdf/KATALOG_2023.pdf#page=5
# https://giricond.ru/upload/pdf/KATALOG_2023.pdf#page=23
_E6 = (10, 15, 22, 33, 47, 68)


def _in_series(value, series):
    value = Decimal(str(value))
    return value > 0 and value.scaleb(1 - value.adjusted()) in series


def _capacitor(unit, model, ref, pf, nominal):
    result = model["result"]
    # У разделительного конденсатора выхода проверяем ток первой гармоники
    # на нижней частоте (максимальный Xс) и постоянное смещение с ВЧ-пульсацией.
    bipolar = "beta0" in result
    if bipolar:
        output_refs = ("C9", "C10") if result.get("rkor_nom_ohm") is not None else ("C7", "C8")
    else:
        output_refs = ("C8", "C9")
    if unit == "ok" and ref in output_refs:
        reactance = 1e6 / (tau * model["inputs"]["lower_mhz"] * pf)
        peak = result["i1_a"]
        # Для проверки берём минимальную ёмкость в поле допуска.
        reactive_va = peak**2 * reactance / 2
        if (3000 <= pf <= 430000 and _in_series(pf, E24)
                and reactive_va / .95 <= 20 and result["ec_v"] + peak * reactance / .95 <= 100):
            return f"К10-67б-100 В-{nominal} ±5 %-МП0"
        if (pf == 470000 and reactive_va / .8 <= 1.5
                and result["ec_v"] + peak * reactance / .8 <= 100):
            return f"К10-79-100 В-{nominal} ±20 %-Н30"
        # У К10-67б на 50 В диапазон МП0 включает 0,47 мкФ (с. 4–5 каталога).
        if (pf == 470000 and reactive_va / .95 <= 20 and result["ec_v"] + peak * reactance / .95 <= 50):
            return f"К10-67б-50 В-{nominal} ±5 %-МП0"
        return None

    # Выводы блокировки стокового питания находятся на шине +50 В.
    # В полевой схеме три одинаковых конденсатора перечислены одной группой.
    supply_bypass = unit == "ok" and not bipolar and ref in ("C5", "C6", "C7")
    if supply_bypass and result["ec_v"] >= 50:
        if 3000 <= pf <= 430000 and _in_series(pf, E24):
            return f"К10-67б-100 В-{nominal} ±5 %-МП0"
        return None

    series = "К10-17а" if unit == "ag" else "К10-17б"
    if 16 <= pf <= 15000 and _in_series(pf, E24):
        return f"{series}-М47-{nominal} ±5 %"
    if 15000 < pf <= 39000 and _in_series(pf, E24):
        return f"{series}-М1500-{nominal} ±5 %"
    if 6800 <= pf <= 1500000 and _in_series(pf, _E6):
        return f"{series}-Н90-{nominal} +80/−20 %"
    if 3000 <= pf <= 430000 and _in_series(pf, E24):
        return f"К10-67б-100 В-{nominal} ±5 %-МП0"
    return None


def passive_designation(unit, model, ref, value, measure):
    """Вернуть строку ПЭ3 с точным номиналом этой позиции из расчёта."""
    number, label = value, measure
    if measure in ("пФ", "нФ", "Ом") and value >= 1000:
        number, label = value / 1000, {"пФ": "нФ", "нФ": "мкФ", "Ом": "кОм"}[measure]
    nominal = f"{_format(number, 9)} {label}"
    if ref.startswith("C") and measure in ("нФ", "пФ"):
        # Decimal сохраняет принадлежность Е24, в том числе для 0,82 нФ.
        pf = float(Decimal(str(value)) * (1000 if measure == "нФ" else 1))
        return _capacitor(unit, model, ref, pf, nominal) or f"Конденсатор {nominal} (тип требует подбора)"
    if ref.startswith("R") and measure == "Ом":
        # С2-23-0,125 с допуском 5 %: ряд Е24 по ОЖ0.467.081 ТУ.
        # https://reom.ru/catalog/detail/rezistory-s2-23/
        if unit == "ag" and 1 <= value <= 1e6 and _in_series(value, E24):
            return f"С2-23-0,125-{nominal} ±5 %"
        # Каталог ЭРКОН, с. 125–126, исполнение 1 с двумя выводами,
        # номинальная мощность при монтаже на теплоотвод. Для промежуточных
        # сопротивлений завод предусматривает согласование при заказе.
        # https://www.erkon-nn.ru/upload/erkon_catalog_2021.pdf#page=126
        if (unit == "ok" and model["result"].get("rkor_nom_ohm") is not None and ref in ("R3", "R4")
                and model["result"]["pin_w"] <= 2 and _in_series(value, E24)):
            return f"С2-23-2-{nominal} ±5 %"
        # Низкоиндуктивный LTO 30, в свободном воздухе при 25 °C — 2,25 Вт.
        # https://www.vishay.com/docs/50049/lto30.pdf
        if (unit == "ok" and ref in ("R3", "R4") and value == 82
                and model["result"]["pin_w"] <= 2.25):
            return f"LTO030F82R00FTE3 — {nominal} ±1 %"
        if unit == "ok" and 5.11 <= value <= 150:
            for rating in (10, 16, 25, 40, 50, 100):
                if model["result"]["pin_w"] <= rating:
                    custom = "" if value in (12.5, 25, 37.5, 50, 75, 100) else " (на заказ)"
                    return f"Р1-17-{rating}-1-{nominal} ±1 %{custom}"
        return f"Резистор {nominal} (тип требует подбора)"
    raise ValueError("Для строки конденсатора ожидаются пФ или нФ, для резистора — Ом.")
