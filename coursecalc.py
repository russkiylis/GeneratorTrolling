#!/usr/bin/env python3
"""Расчёт АГ, оконечного каскада, ССЧ и блока ФНЧ по варианту или вручную."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import os
import sys
import tempfile
from urllib.parse import parse_qs, quote, urlsplit
import webbrowser

if __name__ == '__main__':
    sys.dont_write_bytecode = True

import ag
import bkf
import ok_calc
from chapters import CHAPTERS, coursework_title
from figures import FIGURE_KEYS, OK_IMAGES, figure_svg
from ssc import DEFAULTS, calculate
from variants import variants


HERE=Path(__file__).resolve().parent
PAGE=HERE/'Калькулятор курсовой.html'
DOCX_MIME='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
CHAPTER_FILES = {key: f'Раздел {number} — {title}.docx' for key, (number, _, title) in CHAPTERS.items()}


def get_model(params, section='ssc'):
    if section == 'ok':
        if not isinstance(params, dict) or not {'transistor', 'lower_mhz', 'upper_mhz'} <= params.keys():
            raise ValueError('Для ОК укажи транзистор и обе границы рабочего диапазона.')
        from ok_report import build_report
        result = ok_calc.calc_ok(params)
        inputs = result.pop('inputs')
        return {'section': 'ok', 'inputs': inputs, 'result': result, 'blocks': build_report(inputs, result)}
    if section == 'ag':
        return ag.calculate(params)
    if section == 'bkf':
        if not isinstance(params, dict) or not {'lower_mhz', 'upper_mhz', 'overlap', 'branch'} <= params.keys():
            raise ValueError('Для БКФ укажи границы диапазона, коэффициент перекрытия и номер фильтра.')
        return bkf.calculate(params)
    if not isinstance(params,dict) or set(params)!=set(DEFAULTS):
        raise ValueError('Для расчёта нужны частота кварца, границы диапазона, шаг и максимальный порядок.')
    return calculate(params)


def get_coursework_models(params):
    coursework_title(params)
    models = {}
    for section, (_, name, _) in CHAPTERS.items():
        if section not in params:
            continue
        try:
            models[section] = get_model(params.get(section), section)
        except ValueError as exc:
            raise ValueError(f'{name}: {exc}') from exc
    return models


def make_word(model, path, *, coursework=False):
    try:
        from word_section import export_coursework_docx, export_docx
        if coursework:
            export_coursework_docx(model, path)
        else:
            export_docx(model, path)
    except ModuleNotFoundError as exc:
        if exc.name not in {'docx', 'lxml', 'PIL', 'resvg_py'}:
            raise
        raise RuntimeError(
            'Для выгрузки Word открой файл «Открыть калькулятор» для своей системы '
            'и подтверди установку библиотек.'
        ) from exc


def json_data(value):
    return json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False).encode('utf-8')


class Handler(BaseHTTPRequestHandler):
    def reply_figure(self, key, model):
        if key in OK_IMAGES:
            self.reply(OK_IMAGES[key].read_bytes(), 'image/png')
        else:
            self.reply(figure_svg(key, model).encode(), 'image/svg+xml; charset=utf-8')

    def reply(self,body,media,status=200,download=None):
        self.send_response(status)
        self.send_header('Content-Type',media)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        if download:
            ascii_name = next((key.upper() + '.docx' for key, filename in CHAPTER_FILES.items()
                               if download == filename), 'Coursework.docx')
            self.send_header('Content-Disposition',f"attachment; filename={ascii_name}; filename*=UTF-8''"+quote(download,safe=''))
        self.end_headers()
        self.wfile.write(body)

    def request_is_local(self):
        address=self.server.server_port
        host=self.headers.get('Host','')
        local={f'127.0.0.1:{address}',f'localhost:{address}'}
        origin=self.headers.get('Origin')
        return host in local and (not origin or origin in {'http://'+v for v in local})

    def handle_route(self):
        if not self.request_is_local():
            self.reply(json_data({'error':'Открой калькулятор по его локальному адресу.'}),'application/json',403)
            return
        url=urlsplit(self.path)
        section = next((key for key in CHAPTERS if key != 'ssc' and url.path.startswith(f'/api/{key}/')), 'ssc')
        prefix = '/api/' if section == 'ssc' else f'/api/{section}/'
        route = url.path.removeprefix(prefix) if url.path.startswith(prefix) else ''
        coursework = url.path == '/api/coursework/docx'
        is_figure = route.startswith('figure/') and route[7:] in FIGURE_KEYS[section]
        if self.command=='GET':
            if url.path=='/':
                self.reply(PAGE.read_bytes(),'text/html; charset=utf-8')
            elif url.path=='/assets/generator-trolling-icon.png':
                self.reply((HERE/'assets'/'generator-trolling-icon.png').read_bytes(),'image/png')
            elif url.path in {f'/assets/{name}.png' for name in OK_IMAGES}:
                self.reply(OK_IMAGES[Path(url.path).stem].read_bytes(), 'image/png')
            elif url.path == '/api/ag/options':
                self.reply(json_data(ag.options()), 'application/json')
            elif url.path == '/api/ok/options':
                self.reply(json_data(ok_calc.options()), 'application/json')
            elif url.path=='/api/variants':
                self.reply(json_data({'variants':variants()}),'application/json')
            elif is_figure:
                values=parse_qs(url.query)
                if any(len(v)!=1 for v in values.values()):
                    raise ValueError('Ожидалось по одному значению каждого параметра.')
                model=get_model({k:v[0] for k,v in values.items()}, section)
                self.reply_figure(route[7:], model)
            else:
                self.reply(b'','text/plain',404)
            return
        if route not in ('docx', 'calculate') and not is_figure and not coursework:
            self.reply(b'','text/plain',404)
            return
        if self.headers.get_content_type()!='application/json':
            self.reply(json_data({'error':'Требуется JSON.'}),'application/json',415)
            return
        size=int(self.headers.get('Content-Length','0'))
        if not 0<size<=16384:
            raise ValueError('Некорректный размер запроса.')
        payload = json.loads(self.rfile.read(size))
        model = get_coursework_models(payload) if coursework else get_model(payload, section)
        if route=='calculate':
            self.reply(json_data(model),'application/json')
        elif route == 'docx' or coursework:
            with tempfile.TemporaryDirectory(prefix='coursecalc-word-') as directory:
                out=Path(directory)/'section.docx'
                make_word(model, out, coursework=coursework)
                self.reply(out.read_bytes(), DOCX_MIME,
                           download=coursework_title(model) + '.docx' if coursework else CHAPTER_FILES[section])
        else:
            self.reply_figure(route[7:], model)

    def dispatch(self):
        try:
            self.handle_route()
        except (BrokenPipeError,ConnectionResetError):
            pass
        except (ValueError,UnicodeError) as e:
            self.reply(json_data({'error':str(e)}),'application/json',400)
        except Exception as e:
            print(f'Ошибка калькулятора: {e!r}',file=sys.stderr,flush=True)
            self.reply(json_data({'error':'Не удалось выполнить операцию. '+str(e)}),'application/json',500)

    do_GET=dispatch
    do_POST=dispatch


def write_output(path,model):
    path=Path(path).expanduser().resolve()
    if path.suffix.lower() not in {'.docx','.json'}:
        raise ValueError('Выбери файл .docx для раздела или .json для сборки курсовой.')
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        temp=Path(directory)/path.name
        if path.suffix.lower()=='.docx':
            make_word(model,temp)
        else:
            temp.write_bytes(json_data(model))
        os.replace(temp,path)


def run_cli(args):
    if args.input:
        if args.variant is not None or args.group is not None:
            raise ValueError('Выбери один источник: ведомость или JSON с параметрами.')
        params=json.loads(Path(args.input).read_text(encoding='utf-8'))
    elif args.variant is not None:
        group=args.group or '3181'
        record=next((r for r in variants() if r['group']==group and r['variant']==str(args.variant)),None)
        if record is None:
            raise ValueError('В выбранной ведомости нет этой строки варианта.')
        if args.section == 'ag':
            params = record.get('ag')
            if not params:
                raise ValueError('Для этой строки не указаны исходные данные АГ типа 2 в поле ag.')
        elif args.section == 'ok':
            params = record.get('ok')
            if not params:
                raise ValueError('Для этой строки нет расчёта ОК с заданным BLF177 или SD3931. Проверь поле ok в ведомости.')
        elif args.section == 'bkf':
            params = record.get('bkf')
            if not params:
                raise ValueError('Для этой строки нет исходных данных ФНЧ 3-го или 5-го порядка. Проверь поле bkf в ведомости.')
        elif record['type']!=1:
            raise ValueError('Этому варианту задан другой тип ССЧ. Сейчас реализован пассивный интерполяционный.')
        else:
            params=record['params']
    else:
        raise ValueError('Укажи номер варианта через --variant и его группу через --group либо передай свой файл через --input.')
    if args.power_w is not None or args.load_ohm is not None:
        if args.section != 'bkf' or not isinstance(params, dict):
            raise ValueError('Параметры мощности и нагрузки задаются для расчёта БКФ.')
        params = dict(params)
        if args.power_w is not None:
            params['power_w'] = args.power_w
        if args.load_ohm is not None:
            params['load_ohm'] = args.load_ohm
    model=get_model(params, args.section)
    if args.out:
        write_output(args.out,model)
        print(Path(args.out).expanduser().resolve())
    else:
        for block in model['blocks']:
            if block['type']=='table':
                print(block.get('text',''))
                print(' | '.join(block['columns']))
                for row in block['rows']:
                    print(' | '.join(map(str, row)))
            elif block['type']!='figure':
                print(block.get('text',''))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_subparsers(dest='mode',required=True)
    calc=modes.add_parser('calc',help='Рассчитать выбранный раздел по ведомости или своим параметрам.')
    calc.add_argument('--section', choices=list(CHAPTERS), default='ssc', help='Раздел расчёта. По умолчанию ССЧ.')
    calc.add_argument('--power-w',help='Мощность в согласованной нагрузке, Вт (БКФ).')
    calc.add_argument('--load-ohm',help='Волновое сопротивление согласованной линии, Ом (БКФ).')
    calc.add_argument('--group',help='Группа из Варианты.json (по умолчанию 3181).')
    calc.add_argument('--variant',type=int)
    calc.add_argument('--input',help='JSON с исходными параметрами выбранного раздела.')
    calc.add_argument('--out',help='Файл .docx или .json. Без файла формулы печатаются в терминале.')
    combine = modes.add_parser('combine', help='Собрать общий Word из готовых глав АГ, ОК, ССЧ и БКФ.')
    for section, (_, short, _) in CHAPTERS.items():
        combine.add_argument(f'--{section}', type=Path, help=f'JSON с готовой главой {short}.')
    combine.add_argument('--out', type=Path, required=True, help='Общий файл .docx.')
    server=modes.add_parser('serve',help='Открыть калькулятор в браузере')
    server.add_argument('--port',type=int,default=0,help='Локальный порт, по умолчанию — свободный')
    server.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    if args.mode=='calc':
        run_cli(args)
        return
    if args.mode == 'combine':
        if args.out.suffix.lower() != '.docx':
            raise ValueError('Для общей курсовой выбери имя файла с расширением .docx.')
        models = {}
        for section, (_, name, _) in CHAPTERS.items():
            path = getattr(args, section)
            if path is None:
                continue
            source = path.expanduser()
            try:
                models[section] = json.loads(source.read_text(encoding='utf-8-sig'))
            except (ValueError, OSError) as exc:
                raise ValueError(f'{name}: не удалось прочитать {source}: {exc}') from exc
        make_word(models, args.out, coursework=True)
        print(args.out.expanduser().resolve())
        return
    with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as http:
        url=f'http://127.0.0.1:{http.server_port}/'
        print(f'Калькулятор курсовой — {url}\nДля завершения нажми Ctrl+C.',flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,RuntimeError) as exc:
        sys.exit(str(exc))
