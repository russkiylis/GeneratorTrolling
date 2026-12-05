"""Векторные функциональные схемы ПИ и датчика опорных частот."""
from html import escape
from pathlib import Path
import os
import shutil
import subprocess
import sys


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
        d.converter(x-42,162,'n'+'₁₂₃₄₅'[i]+'f',84,58)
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


def figure_svg(key,model):
    if key=='synth':
        return synthesizer(model)
    if key=='references':
        return references(model)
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
