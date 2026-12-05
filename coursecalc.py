#!/usr/bin/env python3
"""Калькулятор курсовой. Расчёт ССЧ из ведомости или пяти заданных параметров."""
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

from figures import figure_svg
from ssc import DEFAULTS, calculate
from variants import variants


HERE=Path(__file__).resolve().parent
PAGE=HERE/'Калькулятор курсовой.html'
DOCX_MIME='application/vnd.openxmlformats-officedocument.wordprocessingml.document'


def get_model(params):
    if not isinstance(params,dict) or set(params)!=set(DEFAULTS):
        raise ValueError('Для расчёта нужны частота кварца, границы диапазона, шаг и максимальный порядок.')
    return calculate(params)


def make_word(model,path):
    try:
        from word_section import export_docx
        export_docx(model,path)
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
    def reply(self,body,media,status=200,download=None):
        self.send_response(status)
        self.send_header('Content-Type',media)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        if download:
            self.send_header('Content-Disposition',"attachment; filename=SSC.docx; filename*=UTF-8''"+quote(download,safe=''))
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
        if self.command=='GET':
            if url.path=='/':
                self.reply(PAGE.read_bytes(),'text/html; charset=utf-8')
            elif url.path=='/assets/generator-trolling-icon.png':
                self.reply((HERE/'assets'/'generator-trolling-icon.png').read_bytes(),'image/png')
            elif url.path=='/api/variants':
                self.reply(json_data({'variants':variants()}),'application/json')
            elif url.path.startswith('/api/figure/'):
                values=parse_qs(url.query)
                if any(len(v)!=1 for v in values.values()):
                    raise ValueError('Ожидалось по одному значению каждого параметра.')
                model=get_model({k:v[0] for k,v in values.items()})
                self.reply(figure_svg(url.path.rsplit('/',1)[-1],model).encode(),'image/svg+xml; charset=utf-8')
            else:
                self.reply(b'','text/plain',404)
            return
        if url.path not in ('/api/docx','/api/calculate','/api/figure/synth','/api/figure/references'):
            self.reply(b'','text/plain',404)
            return
        if self.headers.get_content_type()!='application/json':
            self.reply(json_data({'error':'Требуется JSON.'}),'application/json',415)
            return
        size=int(self.headers.get('Content-Length','0'))
        if not 0<size<=16384:
            raise ValueError('Некорректный размер запроса.')
        model=get_model(json.loads(self.rfile.read(size)))
        if url.path=='/api/calculate':
            self.reply(json_data(model),'application/json')
        elif url.path=='/api/docx':
            with tempfile.TemporaryDirectory(prefix='ssc-word-') as directory:
                out=Path(directory)/'section.docx'
                make_word(model,out)
                self.reply(out.read_bytes(),DOCX_MIME,download='Раздел 3 — Синтезатор сетки частот.docx')
        else:
            self.reply(figure_svg(url.path.rsplit('/',1)[-1],model).encode(),'image/svg+xml; charset=utf-8')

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
        if record['type']!=1:
            raise ValueError('Этому варианту задан другой тип ССЧ. Сейчас реализован пассивный интерполяционный.')
        params=record['params']
    else:
        raise ValueError('Укажи номер варианта через --variant и его группу через --group либо передай свой файл через --input.')
    model=get_model(params)
    if args.out:
        write_output(args.out,model)
        print(Path(args.out).expanduser().resolve())
    else:
        for block in model['blocks']:
            if block['type']!='figure':
                print(block.get('text',''))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_subparsers(dest='mode',required=True)
    calc=modes.add_parser('calc',help='Рассчитать ССЧ по выбранному варианту или своим параметрам.')
    calc.add_argument('--group',help='Группа из Варианты.json (по умолчанию 3181).')
    calc.add_argument('--variant',type=int)
    calc.add_argument('--input',help='JSON с полями lower_mhz, upper_mhz, step_khz, quartz_khz, order')
    calc.add_argument('--out',help='Файл .docx или .json. Без файла формулы печатаются в терминале.')
    server=modes.add_parser('serve',help='Открыть калькулятор в браузере')
    server.add_argument('--port',type=int,default=0,help='Локальный порт, по умолчанию — свободный')
    server.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    if args.mode=='calc':
        run_cli(args)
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
