"""Векторные схемы и характеристики узлов передатчика для сайта и Word."""
from html import escape
from math import ceil
from pathlib import Path
import os
import shutil
import subprocess
import sys


OK_FIGURE_WIDTHS = {'ok_fet': 149, 'ok_phase': 75, 'ok_stage': 156, 'ok_stage_match2': 156,
                    'ok_bjt': 149, 'ok_bjt_input': 103, 'ok_bjt_input_r': 103, 'ok_bjt_stage': 156}
FIGURE_KEYS = {'ag': ('ag_circuit', 'ag_tank', 'ag_collector_base'), 'ok': tuple(OK_FIGURE_WIDTHS),
               'ssc': ('synth', 'references'), 'bkf': ('bkf_filter', 'bkf_response', 'bkf_nominals')}
OK_IMAGES = {key: Path(__file__).with_name('assets') / (key + '.png') for key in OK_FIGURE_WIDTHS}


class Drawing:
    def __init__(self, width, height, title):
        self.parts = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img">
<title>{escape(title)}</title>
<defs><marker id="arr" viewBox="0 0 10 8" refX="10" refY="4" markerWidth="7" markerHeight="6" orient="auto"><path d="M0 0L10 4L0 8Z" fill="#15222b"/></marker></defs>
<rect width="100%" height="100%" fill="white"/><g stroke="#15222b" stroke-width="1.7" stroke-linejoin="round" fill="none">''']

    def line(self, coords, arrow=False):
        attribute = ' marker-end="url(#arr)"' if arrow else ''
        self.parts.append(f'<polyline points="{coords}"{attribute}/>')

    def rect(self, x, y, width, height):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}"/>')

    def dot(self, x, y):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="3" fill="#15222b"/>')

    def label(self, x, y, text, size=21, italic=False, align="middle"):
        style = 'italic' if italic else 'normal'
        self.parts.append(f'<text x="{x}" y="{y}" text-anchor="{align}" font-family="Times New Roman,DejaVu Serif,serif" font-style="{style}" font-size="{size}" fill="#101b23" stroke="none">{escape(str(text))}</text>')

    def indexed_frequency(self, x, y, index):
        self.parts.append(f'<text x="{x}" y="{y}" text-anchor="middle" font-family="Times New Roman,serif" font-size="22" font-style="italic" fill="#101b23" stroke="none">f<tspan dy="4" font-size="15">{index}</tspan></text>')

    def indexed(self, x, y, symbol, index, size=23, align="middle"):
        self.parts.append(
            f'<text x="{x}" y="{y}" text-anchor="{align}" font-family="Times New Roman,'
            f'DejaVu Serif,serif" font-style="italic" font-size="{size}" fill="#101b23" '
            f'stroke="none">{escape(symbol)}<tspan dy="{size*.23:g}" '
            f'font-size="{size*.73:g}">{escape(index)}</tspan></text>'
        )

    def converter(self, x, y, operation, w=70, h=42):
        self.rect(x, y, w, h)
        self.line(f'{x},{y} {x+w},{y+h}')
        self.label(x+w*.22, y+h*.85, 'f', 20, True)
        self.label(x+w*.68, y+h*.39, operation, 18, True)

    def svg(self):
        return ''.join(self.parts)+'</g></svg>'


def frequency(khz):
    val, unit = (khz/1000,'МГц') if khz >= 1000 else (khz,'кГц')
    return f'{val:g}'.replace('.', ',')+' '+unit


def synthesizer(model):
    d=Drawing(910,300,'Пассивный интерполяционный синтезатор')
    xs=[65,223,402,581,760]
    names=['f₁','f₂','f₃','f₄','f₅']
    for i,x in enumerate(xs):
        d.converter(x-42,162,'k'+'₁₂₃₄₅'[i]+'f',84,58)
        d.line(f'{x},260 {x},220',True)
        d.label(x,286,frequency(model['result']['references_khz'][i]),21)
        if i==0:
            d.line(f'{x},162 {x},65 {xs[1]-42},65',True)
            d.label(x+18,141,names[i],21,True)
        else:
            d.line(f'{x},162 {x},100',True)
            d.label(x+23,140,names[i],21,True)
            left=x-42
            d.rect(left,30,84,70)
            d.line(f'{left},30 {left+84},100')
            d.label(left+22,84,'+' if i<4 else '−',28)
            # Обозначение полосового фильтра на выходе преобразователя.
            for dy in (0,6,12):
                y=43+dy
                d.parts.append(f'<path d="M{x-3} {y} q8 4 16 0 t16 0" stroke-width="1.45"/>')
            end=xs[i+1]-42 if i<4 else 892
            d.line(f'{left+84},65 {end},65',True)
            d.indexed_frequency((left+84+end)/2,52,{1:'Σ1',2:'Σ2',3:'Σ3',4:'вых'}[i])
    return d.svg()


def references(model):
    d=Drawing(900,250,'Датчик опорных частот')
    r=model['result']
    q=model['inputs']['quartz_khz']
    d.rect(12,58,69,42)
    d.label(46,85,'ОКГ')
    x=81
    for val,typ in [(r['quartz_divider'],'div'),(r['quartz_multiplier'],'mul')]:
        if val==1:
            continue
        nx=x+90
        d.line(f'{x},79 {nx},79',True)
        d.label((x+nx)/2,65,frequency(q),17)
        d.converter(nx,58,'f/'+str(val) if typ=='div' else str(val)+'f')
        x=nx+70
        q=q/val if typ=='div' else q*val
    trunk=max(370,x+24)
    d.line(f'{x},79 {trunk},79')
    d.dot(trunk,79)
    d.line(f'{trunk},79 {trunk},28 {trunk+30},28',True)
    d.converter(trunk+30,7,'10f')
    def output(start,y,idx):
        d.line(f'{start},{y} 877,{y}',True)
        d.label(868,y-7,frequency(r['references_khz'][idx]),20,align='end')
    output(trunk+100,28,4)
    tap=trunk+35
    d.line(f'{trunk},79 {tap},79')
    output(tap,79,3)
    y=79
    for idx in [2,1,0]:
        d.dot(tap,y)
        y2=y+47
        d.line(f'{tap},{y} {tap},{y2} {tap+18},{y2}',True)
        d.converter(tap+18,y2-21,'f/10')
        x=tap+88
        tap=x+19
        d.line(f'{x},{y2} {tap},{y2}')
        output(tap,y2,idx)
        y=y2
    return d.svg()


def _coil(d, x, y, radius, turns=4):
    arcs = " ".join(f"a{radius},{radius} 0 0 1 {2*radius},0" for _ in range(turns))
    d.parts.append(f'<path d="M{x},{y} {arcs}"/>')


def _shunt_capacitor(d, x, top, bottom):
    middle = (top + bottom) / 2
    for plate in (middle - 4, middle + 4):
        d.line(f"{x-20},{plate} {x+20},{plate}")
    d.line(f"{x},{top} {x},{middle-4}")
    d.line(f"{x},{middle+4} {x},{bottom}")
    d.dot(x, top)
    d.dot(x, bottom)


def _label_number(value, places):
    rounded = f"{value:.{places}f}".rstrip("0").rstrip(".")
    if value and rounded == "0":
        rounded = f"{value:.3g}"
    return rounded.replace(".", ",")


def bkf_filter():
    """Общая лестничная схема из рис. 3.1а, с нумерацией от нагрузки."""
    d = Drawing(840, 212, "Лестничная схема ФНЧ с источником тока и нагрузкой")
    top, bottom = 68, 182
    d.line(f"51,{top} 267,{top}")
    _coil(d, 267, top, 11)
    d.line(f"355,{top} 424,{top}")
    d.parts.append(f'<path d="M424,{top} H475" stroke-dasharray="5 5"/>')
    d.line(f"475,{top} 497,{top}")
    _coil(d, 497, top, 11)
    d.line(f"585,{top} 804,{top}")
    d.line(f"51,{bottom} 804,{bottom}")

    center = (top + bottom) / 2
    d.line(f"51,{top} 51,{center-20}")
    d.line(f"51,{center+20} 51,{bottom}")
    d.parts.append(f'<circle cx="51" cy="{center}" r="20"/>')
    d.line(f"51,{center+13} 51,{center-12}", True)
    for x, name in ((115, "вых"), (723, "н")):
        d.line(f"{x},{top} {x},{center-22}")
        d.rect(x-7, center-22, 14, 44)
        d.line(f"{x},{center+22} {x},{bottom}")
        d.dot(x, top)
        d.dot(x, bottom)
        if name == "вых":
            d.indexed(x+15, center+4, "R", name, align="start")
        else:
            d.indexed(x-15, center+4, "R", name, align="end")

    for x, index in ((224, "n"), (393, "n−2"), (642, "1")):
        _shunt_capacitor(d, x, top, bottom)
        d.indexed(x+12, center+30, "C", index, align="start")
    d.line("158,52 206,52", True)
    d.indexed(179, 40, "I", "1")
    d.indexed(311, 40, "L", "n−1")
    d.indexed(541, 40, "L", "2")
    d.line(f"797,{center} 797,{top+3}", True)
    d.line(f"797,{center} 797,{bottom-3}", True)
    d.indexed(787, center+4, "U", "н", align="end")
    return d.svg()


def bkf_nominals(model):
    r = model["result"]
    order = model["inputs"].get("filter_order", 3)
    d = Drawing(800, 205, f"ФНЧ {order}-го порядка с расчётными значениями элементов")
    top, bottom = 80, 173
    outer_c = r["capacitance_pf"]
    if order == 5:
        capacitors = [(154, "C₅", outer_c), (400, "C₃", r["center_capacitor"]["capacitance_pf"]),
                      (646, "C₁", outer_c)]
        coils = [(277, "L₄"), (523, "L₂")]
    else:
        capacitors = [(224, "C₃", outer_c), (581, "C₁", outer_c)]
        coils = [(402, "L₂")]

    start = 56
    for center, name in coils:
        d.line(f"{start},{top} {center-60},{top}")
        _coil(d, center-60, top, 15)
        d.label(center, 42, f"{name} = {_label_number(r['inductance_uh'], 5)} мкГн")
        start = center + 60
    d.line(f"{start},{top} 744,{top}")
    d.line(f"56,{bottom} 744,{bottom}")
    for x, name in ((56, "Вход"), (744, "Выход")):
        d.label(x, top-24, name)
        for y in (top, bottom):
            d.parts.append(f'<circle cx="{x}" cy="{y}" r="3.7" fill="white"/>')
    for x, name, capacitance in capacitors:
        _shunt_capacitor(d, x, top, bottom)
        d.label(x, bottom+23, f"{name} = {_label_number(capacitance, 2)} пФ")
    return d.svg()


def bkf_response(model):
    from bkf import attenuation_db

    r = model["result"]
    cutoff = r["cutoff_mhz"]
    stop = r["omega_stop"]
    epsilon2 = r["epsilon2"]
    order = model["inputs"].get("filter_order", 3)
    # Normalized frequency is the common coordinate for the trace and both scales.
    xmax = max(1, stop) * 1.14
    ystep = 5
    ymax = max(ystep, ystep * ceil(attenuation_db(xmax, epsilon2, order) / ystep))
    left, right, top, bottom = 107, 797, 50, 235
    def x(omega):
        return left + omega / xmax * (right-left)
    def y(attenuation):
        return top + attenuation / ymax * (bottom-top)

    d = Drawing(825, 345, f"АЧХ фильтра Чебышёва {order}-го порядка. Частота в МГц и в долях частоты среза.")
    d.label(left, top-22, "Передача, дБ", 21, align="start")
    for db in range(0, ymax+1, ystep):
        ordinate = y(db)
        d.parts.append(f'<path d="M{left},{ordinate} H{right}" stroke="#c6cdd0" stroke-width="1"/>')
        d.line(f"{left-5},{ordinate} {left},{ordinate}")
        d.label(left-11, ordinate+6, "0" if db == 0 else f"−{db}", 19, align="end")
    d.line(f"{left},{top-6} {left},{bottom} {right},{bottom}")

    harmonics = [r["branch_low_mhz"], cutoff, r["harmonic_mhz"]]
    normalized = [f/cutoff for f in harmonics]
    # Keep adjacent labels readable even for a very narrow tuning band.
    label_x = [x(value) for value in normalized]
    gap = 78
    for i in range(1, len(label_x)):
        label_x[i] = max(label_x[i], label_x[i-1]+gap)
    label_x[-1] = min(label_x[-1], right-9)
    for i in (1, 0):
        label_x[i] = min(label_x[i], label_x[i+1]-gap)

    d.label(left-27, bottom+49, "f, МГц", 20, align="end")
    d.indexed(left-16, bottom+85, "Ω = f / f", "гр", size=18, align="end")
    for ordinate in (bottom+49, bottom+85):
        d.label(left, ordinate, "0", 19)
    for hz, omega, column in zip(harmonics, normalized, label_x):
        pos = x(omega)
        d.parts.append(f'<path d="M{pos},{top} V{bottom}" stroke="#919da3" '
                       'stroke-width="1" stroke-dasharray="4 5"/>')
        d.line(f"{pos},{bottom} {pos},{bottom+4} {column},{bottom+20}")
        d.label(column, bottom+49, _label_number(hz, 3), 20)
        d.label(column, bottom+85, _label_number(omega, 4), 20)

    points = []
    for tick in range(401):
        w = xmax * tick / 400
        points.append(f"{x(w):.2f},{y(attenuation_db(w, epsilon2, order)):.2f}")
    d.parts.append(f'<polyline points="{" ".join(points)}" stroke-width="2.8"/>')
    for omega in normalized:
        d.dot(x(omega), y(attenuation_db(omega, epsilon2, order)))
    stop_attenuation = attenuation_db(stop, epsilon2, order)
    d.label(x(stop)-9, y(stop_attenuation)+22, f"−{_label_number(stop_attenuation, 2)} дБ", 19, align="end")
    return d.svg()


def ag_circuit(model):
    """ОКГ с кварцем в обратной связи, обозначения схемы 1.5."""
    inputs = model['inputs']
    pnp = model['result']['polarity'].startswith('p')
    d = Drawing(690, 563, 'Автогенератор с кварцевым резонатором в цепи обратной связи')

    # Блокировка источника и общий провод.
    d.parts.append('<circle cx="44" cy="56" r="5"/>')
    d.line('49,56 118,56 118,370')
    d.indexed(70,33,'E','и.к')
    d.label(66,87,'−' if pnp else '+',27)
    d.line('100,370 136,370')
    d.line('100,378 136,378')
    d.line('118,378 118,520 471,520')
    d.indexed(104,363,'C','бл1',23,'end')
    d.line('284,520 284,539')
    d.line('263,539 305,539')

    # Контур: C2 от источника до отвода, C1 от отвода до коллектора.
    d.line('118,56 280,56')
    d.line('280,40 280,72')
    d.line('289,40 289,72')
    d.line('289,56 555,56 555,184')
    d.indexed(256,40,'C','2')
    d.line('404,56 404,82')
    d.line('385,82 423,82')
    d.line('385,90 423,90')
    d.line('404,90 404,204')
    d.indexed(374,95,'C','1',23,'end')
    d.line('118,126 187,126')
    d.parts.append('<path d="M187 126' + 'a12 12 0 0 1 24 0' * 4 + '"/>')
    d.line('283,126 485,126')
    d.indexed(232,100,'L','к')
    d.line('485,109 485,143')
    d.line('493,109 493,143')
    d.line('493,126 648,126',arrow=True)
    d.indexed(504,109,'C','св')
    # Пересечение вывода Ссв и правого провода отвода без точки.
    d.label(645,111,'Выход',18,align='end')

    # Делитель питания базы и Cбл2, соединённый с базой и общим проводом.
    d.line('118,240 165,240')
    d.rect(165,232,62,16)
    d.line('227,240 363,240')
    d.indexed(191,222,'R','1')
    d.line('284,240 284,370')
    d.line('266,370 302,370')
    d.line('266,378 302,378')
    d.line('284,378 284,520')
    d.indexed(273,358,'C','бл2',23,'end')
    d.line('284,328 206,328 206,410')
    d.rect(197,410,18,62)
    d.line('206,472 206,520')
    d.indexed(190,446,'R','2',23,'end')

    # Коллектор сверху, эмиттер снизу. Стрелка направлена к базе для p–n–p.
    d.parts.append('<circle cx="386" cy="240" r="35"/>')
    d.line('363,220 363,260')
    d.line('363,231 404,209 404,204')
    d.line('363,249 404,271 404,308')
    direction = '395,266 374,255' if pnp else '373,254 395,266'
    d.line(direction,arrow=True)
    d.label(371,294, inputs['transistor'],18,align='end')

    # Кварц и нейтрализующая индуктивность параллельно между отводом и эмиттером.
    d.line('555,184 481,184 481,219')
    d.line('464,219 498,219')
    d.rect(461,225,40,16)
    d.line('464,247 498,247')
    d.line('481,247 481,308')
    d.label(477,207,'ZQ',18,align='end')
    d.line('555,184 555,210')
    d.parts.append('<path d="M555 210' + 'a10 10 0 0 1 0 20' * 4 + '"/>')
    d.line('555,290 555,308 404,308')
    d.indexed(582,253,'L','0',23,'start')

    # R4 последовательно с параллельной цепью Rэ и Cэ.
    d.line('404,308 404,332')
    d.rect(395,332,18,51)
    d.indexed(382,363,'R','4',23,'end')
    d.line('404,383 404,402')
    d.line('363,420 363,402 471,402 471,449')
    d.rect(354,420,18,60)
    d.line('363,480 363,520')
    d.indexed(386,469,'R','э',23,'start')
    d.line('452,449 490,449')
    d.line('452,457 490,457')
    d.line('471,457 471,520')
    d.indexed(491,484,'C','э',23,'start')
    for x,y in ((118,56),(118,126),(118,240),(284,240),(284,328),
                (404,56),(404,126),(555,184),(404,308),(481,308),(404,402),
                (206,520),(284,520),(363,520)):
        d.dot(x,y)
    return d.svg()


def figure_svg(key,model):
    if key == "ag_collector_base":
        from ag_collector_base_circuit import circuit
        return circuit(model)
    if key == "ag_tank":
        from ag_tank_circuit import circuit
        return circuit(model)
    if key == "ag_circuit":
        return ag_circuit(model)
    if key=='synth':
        return synthesizer(model)
    if key=='references':
        return references(model)
    if key == 'bkf_filter':
        return bkf_filter()
    if key == 'bkf_nominals':
        return bkf_nominals(model)
    if key == 'bkf_response':
        return bkf_response(model)
    raise ValueError('Неизвестная схема.')


def _windows_inkscape():
    executable = shutil.which('inkscape.com') or shutil.which('inkscape.exe')
    if executable:
        return executable
    for variable in ('ProgramFiles', 'ProgramW6432', 'ProgramFiles(x86)'):
        root = os.environ.get(variable)
        if root:
            for filename in ('inkscape.com', 'inkscape.exe'):
                path = Path(root) / 'Inkscape' / 'bin' / filename
                if path.is_file():
                    return str(path)
    return None


def render_figure(key, model, destination: Path):
    if key in OK_IMAGES:
        shutil.copyfile(OK_IMAGES[key], destination)
        return
    svg = figure_svg(key, model)
    try:
        from resvg_py import svg_to_bytes
    except ImportError:
        pass
    else:
        destination.write_bytes(svg_to_bytes(svg_string=svg, width=2000))
        return
    converter = shutil.which('rsvg-convert')
    if not converter and sys.platform == 'darwin':
        homebrew = Path('/opt/homebrew/bin/rsvg-convert')
        if homebrew.is_file():
            converter = str(homebrew)
    if converter:
        command = [converter, '--width', '2000', '--output', str(destination)]
    elif sys.platform == 'win32' and (inkscape := _windows_inkscape()):
        command = [inkscape, '--pipe', '--export-type=png', '--export-width=2000',
                   f'--export-filename={destination.resolve()}']
    else:
        raise RuntimeError('Для схем в Word открой запускалку калькулятора и подтверди установку библиотек из комплекта.')
    subprocess.run(command, input=svg.encode('utf-8'), check=True, timeout=60)
