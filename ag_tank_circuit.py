"""Расчётная схема ОКГ с кварцем в контуре, рис. 1.6 пособия."""
from figures import Drawing


def circuit(model):
    d = Drawing(650, 515, "Кварцевый резонатор в контуре опорного генератора")
    pnp = model["result"]["polarity"].startswith("p")

    def capacitor(x, top, bottom, plates_y, symbol, index, label_x):
        d.line(f"{x},{top} {x},{plates_y}")
        d.line(f"{x-18},{plates_y} {x+18},{plates_y}")
        d.line(f"{x-18},{plates_y+6} {x+18},{plates_y+6}")
        d.line(f"{x},{plates_y+6} {x},{bottom}")
        d.indexed(label_x, plates_y+1, symbol, index)

    def vertical_resistor(x, top, bottom, symbol, index, label_x):
        cy = (top + bottom) / 2
        d.line(f"{x},{top} {x},{cy-24}")
        d.rect(x-8, cy-24, 16, 48)
        d.line(f"{x},{cy+24} {x},{bottom}")
        d.indexed(label_x, cy+5, symbol, index)

    def coil(x, top, bottom, symbol, index, label_x):
        cy = (top+bottom)/2
        d.line(f"{x},{top} {x},{cy-28}")
        d.parts.append(f'<path d="M{x} {cy-28}' + 'a7 7 0 0 0 0 14'*4 + '"/>')
        d.line(f"{x},{cy+28} {x},{bottom}")
        d.indexed(label_x, cy+6, symbol, index)

    def ground(x,y):
        d.line(f"{x-14},{y} {x+14},{y}")

    # Источник, коллектор, шунтирующий конденсатор и делитель базы.
    d.parts.append('<circle cx="32" cy="55" r="4"/>')
    d.line("36,55 265,55")
    d.indexed(66,35,"E","и.к")
    d.label(34,84,"−" if pnp else "+",23)
    d.rect(265,47,53,16)
    d.indexed(292,35,"R","1")
    d.line("318,55 415,55")
    d.rect(415,47,53,16)
    d.indexed(440,35,"R","2")
    d.line("468,55 508,55 508,69")
    ground(508,69)
    capacitor(110,55,463,207,"C","бл",72)
    vertical_resistor(350,55,171,"R","3",382)

    # VT1: коллектор сверху, эмиттер снизу, база справа.
    d.line("198,55 198,145")
    d.parts.append('<circle cx="214" cy="171" r="32"/>')
    d.line("225,152 225,190")
    d.line("225,163 198,146 198,145")
    d.line("225,180 198,197 198,237")
    if pnp:
        d.parts.append('<path d="M218 184 L205 185 L211 194 Z" fill="#15222b"/>')
    else:
        d.parts.append('<path d="M202 195 L215 194 L210 185 Z" fill="#15222b"/>')
    d.line("225,171 521,171")
    d.line("521,154 521,188")
    d.line("527,154 527,188")
    d.line("527,171 603,171", True)
    d.indexed(530,143,"C","св")
    d.label(601,156,"Выход",19,align="end")
    d.label(167,176,"VT1",18)
    d.line("198,237 350,237")
    capacitor(350,171,237,201,"C","2",390)
    capacitor(350,237,463,326,"C","1",310)
    coil(198,237,348,"L","др",155)
    d.line("154,348 254,348")
    vertical_resistor(154,348,463,"R","э",123)
    capacitor(254,348,463,404,"C","э",289)
    capacitor(459,171,252,208,"C","р",489)
    coil(459,252,348,"L","к",490)
    d.line("420,348 521,348")
    d.line("420,348 420,387")
    d.line("405,387 435,387")
    d.rect(404,393,32,15)
    d.line("405,414 435,414")
    d.line("420,414 420,463")
    d.label(388,408,"ZQ",19)
    vertical_resistor(521,348,463,"R","0",555)
    d.line("110,463 521,463")
    d.line("350,463 350,483")
    ground(350,483)
    for x,y in ((110,55),(198,55),(350,55),(350,171),(459,171),(198,237),(350,237),
                (198,348),(459,348),(154,463),(254,463),(350,463),(420,463)):
        d.dot(x,y)
    return d.svg()
