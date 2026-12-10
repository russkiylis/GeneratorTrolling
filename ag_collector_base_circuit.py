"""Осцилляторная схема: кварц и C3 включены между коллектором и базой."""
from figures import Drawing


def circuit(model):
    d = Drawing(660, 434, "Кварцевый генератор с резонатором между коллектором и базой")
    pnp = model["result"]["polarity"].startswith("p")

    def capacitor(x, top, plates, bottom, symbol, index, label_x):
        d.line(f"{x},{top} {x},{plates}")
        for y in (plates, plates + 6):
            d.line(f"{x - 15},{y} {x + 15},{y}")
        d.line(f"{x},{plates + 6} {x},{bottom}")
        d.indexed(label_x, plates - 8, symbol, index)

    def resistor(x, top, body, bottom, index, label_x):
        d.line(f"{x},{top} {x},{body}")
        d.rect(x - 7, body, 14, 47)
        d.line(f"{x},{body + 47} {x},{bottom}")
        d.indexed(label_x, body + 29, "R", index)

    # Шина питания и дроссель коллектора.
    d.parts.append('<circle cx="35" cy="59" r="4"/>')
    d.indexed(57, 39, "E", "и.к")
    d.label(36, 88, "−" if pnp else "+")
    d.line("39,59 219,59")
    d.parts.append('<path d="M219 59' + 'a9 9 0 0 1 18 0' * 4 + '"/>')
    d.indexed(255, 32, "L", "др")
    d.line("291,59 551,59")
    d.line("551,46 551,72")
    d.line("557,46 557,72")
    d.line("557,59 636,59", arrow=True)
    d.indexed(557, 32, "C", "св")
    d.label(629, 85, "Выход", 17, align="end")

    capacitor(84, 59, 232, 387, "C", "бл", 52)
    resistor(159, 59, 119, 220, "1", 186)
    resistor(159, 220, 287, 387, "2", 185)
    d.line("159,220 227,220")
    d.rect(227,213,50,14)
    d.line("277,220 389,220")
    d.indexed(251,204,"R","3")

    # Кварц последовательно с C3; от узла базы C2 идёт на общий провод.
    d.line("329,59 329,101")
    d.line("314,101 344,101")
    d.rect(314,106,30,12)
    d.line("314,118 344,118")
    d.label(370,115,"ZQ",19)
    capacitor(329, 118, 167, 220, "C", "3", 361)
    capacitor(329, 220, 291, 387, "C", "2", 299)
    capacitor(510, 59, 167, 387, "C", "1", 484)

    # База слева. Коллектор идёт к дросселю, эмиттер — к Rэ и Cэ.
    d.parts.append('<circle cx="412" cy="220" r="27"/>')
    d.line("389,220 401,220")
    d.line("401,204 401,236")
    d.line("401,213 428,197 428,59")
    d.line("401,227 428,243 428,269")
    head = "406,230 417,230 412,238" if pnp else "425,241 413,240 417,233"
    d.parts.append(f'<polygon points="{head}" fill="#15222b"/>')
    d.label(456,218,"VT1",17)
    d.line("391,269 464,269")
    resistor(391, 269, 299, 387, "э", 364)
    capacitor(464, 269, 326, 387, "C", "э", 438)
    d.line("84,387 510,387")
    d.line("329,387 329,406")
    d.line("313,406 345,406")
    for x, y in ((84,59),(159,59),(329,59),(428,59),(510,59),
                 (159,220),(329,220),(428,269),(159,387),(329,387),(391,387),(464,387)):
        d.dot(x,y)
    return d.svg()
