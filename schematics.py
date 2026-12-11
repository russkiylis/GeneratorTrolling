"""Выпуск комплекта Э3 и ПЭ3 для проверенной схемы генератора и оконечного каскада."""
from pathlib import Path
import os
import re
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from pypdf import PdfWriter

from note_cover import TEACHER, _short_name
from ssc import _format


def check_profile(models):
    if models.keys() != {'ag', 'ok', 'ssc', 'bkf'}:
        raise ValueError('Для комплекта схем нужны расчёты всех четырёх разделов.')
    ag = models['ag']['inputs']
    ok = models['ok']['inputs']
    ssc = models['ssc']['inputs']
    bkf = models['bkf']['inputs']
    profile = (ag.get('oscillator_type', 2), ag['transistor'], ok['transistor'],
               bkf['filter_order'], bkf['branch'])
    templates = {
        (2, 'ГТ313', '2Т930Б', 3, 8): {'ag': 'ag', 'ok': 'ok_bjt_rc'},
        (2, 'КТ337', 'BLF177', 3, 6): {'ag': 'ag', 'ok': 'ok'},
        (1, 'КТ326', '2Т971А', 3, 4): {'ag': 'ag1', 'ok': 'ok_bjt_rc'},
        (3, 'КТ337', '2Т950Б', 3, 3): {'ag': 'ag3', 'ok': 'ok_bjt'},
    }
    if profile not in templates:
        raise ValueError('Чертежи рассчитаны на ФНЧ третьего порядка и проверенные сочетания приборов: '
                         'КТ326 с 2Т971А (ФНЧ № 4), КТ337 с BLF177 (№ 6), '
                         'КТ337 с 2Т950Б (№ 3), ГТ313 с 2Т930Б (№ 8).')
    if templates[profile]['ok'] == 'ok_bjt_rc' and models['ok']['result']['rkor_nom_ohm'] is None:
        raise ValueError('Э3 этого каскада предусматривает резисторы коррекции базовой цепи. '
                         'Для выбранного диапазона они исключены из расчёта.')
    if profile[0] == 3:
        if models['ok']['result']['rkor_nom_ohm'] is not None:
            raise ValueError('Выбранный диапазон требует дополнительной цепи коррекции в базе. '
                             'Для этой цепи отдельный чертёж пока не подготовлен.')
        tank = models['ag']['result']
        if not tank['r3_omissible']:
            raise ValueError('При выбранном делителе требуется проверить нагрузку контура. '
                             'Чертёж рассчитан на высокоомный делитель без дополнительного резистора.')
    if ag['quartz_khz'] != ssc['quartz_khz']:
        raise ValueError('Укажи одинаковую частоту кварца в АГ и ССЧ.')
    if any(ok[f] != ssc[f] or ok[f] != bkf[f] for f in ('lower_mhz', 'upper_mhz')):
        raise ValueError('Границы диапазона ОК, ССЧ и БКФ должны совпадать.')

    return templates[profile]


def _stamp_fields(student):
    if student is None:
        student = {}
    if not isinstance(student, dict):
        raise ValueError('Проверь данные для штампа.')
    name = ' '.join(str(student.get('name') or '').split())
    group = str(student.get('group') or '').strip()
    variant = str(student.get('variant') or '').strip()
    if group and not re.fullmatch(r'[\w-]{1,16}', group):
        raise ValueError('Для группы используй до 16 букв, цифр или дефисов.')
    if variant and not re.fullmatch(r'[0-9]{1,3}', variant):
        raise ValueError('В поле варианта укажи номер до трёх цифр.')
    return {'student': _short_name(name) if name else '', 'group': group,
            'teacher': TEACHER, 'variant': variant.zfill(3) if variant else '___'}


def write_schematics(models, student, target):
    """Собрать независимый ZIP из пересчитанных моделей. Публиковать только готовый файл."""
    templates = check_profile(models)
    from schematic_cad import write_cad
    from schematic_parts import build_parts, write_parts

    stamp = _stamp_fields(student)
    stamp['supply_label'] = '-' + _format(models['ag']['result']['supply_v'], 2) + ' В'
    stamp['drain_label'] = '+' + _format(models['ok']['result']['ec_v']) + ' В'
    group = stamp['group'] or '____'
    destination = Path(target).expanduser().resolve()
    if destination.suffix.lower() != '.zip':
        raise ValueError('Для комплекта схем выбери файл с расширением .zip.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='scheme-', dir=destination.parent) as temp:
        root = Path(temp) / 'Схемы АГ и ОК'
        root.mkdir()
        writer = PdfWriter()
        for unit, short, number in [('ag', 'АГ', '01'), ('ok', 'ОК', '02')]:
            directory = root / short
            directory.mkdir()
            fields = dict(stamp, code=f"ЛЭТИ.{group}.{stamp['variant']}.{number} Э3")
            parts = build_parts(unit, models[unit])
            write_cad(unit, directory, {item['ref']: item['value'] for item in parts}, fields,
                      templates[unit], designations={item['ref']: item['name'] for item in parts})
            write_parts(unit, directory, parts, fields)
            for filename in (short + '.pdf', short + ' — перечень элементов.pdf'):
                writer.append(directory / filename)
        writer.add_metadata({'/Title': 'Схемы АГ и ОК с перечнями элементов'})
        with (root / 'Схемы АГ и ОК с перечнями.pdf').open('wb') as pdf:
            writer.write(pdf)
        writer.close()
        archive = Path(temp) / 'drawings.zip'
        with ZipFile(archive, 'w', compression=ZIP_DEFLATED) as package:
            for path in sorted(root.rglob('*')):
                if path.is_file():
                    package.write(path, path.relative_to(root))
        os.replace(archive, destination)
