"""Варианты групп 3181 и 3182 для локального проекта и распакованного калькулятора."""
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import subprocess

ROOT = Path(__file__).resolve().parent
RUNTIME = Path(os.environ.get('LETI_RUNTIME', Path.home()/'.cache/codex-runtimes/codex-primary-runtime'))


def ok_assignment(data):
    """Распознать заданный прибор или проверенное задание на мощность."""
    from ok_calc import options

    if not isinstance(data, dict):
        return None
    catalog = options()
    transistor = str(data.get('transistor', '')).strip().upper()
    requested = data.get('power_w')
    if requested not in (None, ''):
        # При заданном семействе выбираем только проверенный расчётный профиль.
        # В личном JSON можно указать уже выбранную модель и изменить её режим.
        if transistor == 'БТ':
            for name in catalog['target_transistors']:
                defaults = catalog['defaults_by_transistor'][name]
                if all(data.get(key) == defaults[key] for key in ('power_w', 'lower_mhz', 'upper_mhz')):
                    return {**data, 'transistor': name}
            return None
        if transistor in catalog['target_transistors']:
            return {**data, 'transistor': transistor}
        return None
    if transistor not in catalog['transistors'] or transistor in catalog['target_transistors']:
        return None
    return {**{k: v for k, v in data.items() if k != 'power_w'}, 'transistor': transistor}


def oscillator_assignment(raw_type, transistor, frequency):
    from ag import collector_base_choices, feedback_choices

    name = str(transistor).strip().upper()
    kind = str(raw_type).strip()
    assignment = {"transistor": name, "quartz_khz": frequency}
    if kind in {"2", "2.0"}:
        return {**assignment, **feedback_choices(name, frequency)}
    if kind in {"3", "3.0"}:
        return {**assignment, "oscillator_type": 3}
    if kind in {"1", "1.0"}:
        choices = collector_base_choices(name, frequency)
        if choices:
            return {**assignment, "oscillator_type": 1, **choices}
    return None


def _read_xlsx(path, group):
    from openpyxl import load_workbook

    book=load_workbook(path, read_only=True, data_only=True)
    try:
        rows=list(book.active.values)
    finally:
        book.close()
    header=rows[2] if len(rows)>2 else ()
    if len(header)<10 or 'ССЧ' not in str(header[5]).upper() or 'шаг' not in str(header[9]).lower():
        raise ValueError(f'Не удалось распознать столбцы ведомости {group}.')
    records=[]
    for number,row in enumerate(rows[5:],6):
        if str(row[1]).strip().upper() == 'ФИО':
            break  # Ниже основной ведомости может находиться повторная выписка на одного студента.
        if not isinstance(row[0], (int,float)) or not isinstance(row[1],str) or not row[1].strip():
            continue
        try:
            params={'quartz_khz':float(row[3])*1000,'lower_mhz':float(row[6]),'upper_mhz':float(row[7]),'order':int(row[8]),'step_khz':float(row[9])}
            record={'group':group,'name':row[1].strip(),'variant':str(int(row[0])),'row':number,'type':int(row[5]),'params':params}
            record['ag'] = oscillator_assignment(row[2], row[4], params['quartz_khz'])
            record['ok'] = ok_assignment({
                'transistor': row[10], 'power_w': row[11],
                'lower_mhz': params['lower_mhz'], 'upper_mhz': params['upper_mhz'],
            }) if len(row) >= 12 else None
            if (len(row) >= 16 and str(row[12]).strip().upper() == 'ФНЧ'
                    and str(row[14]).strip() in ('3', '3.0', '5', '5.0')):
                record['bkf'] = {
                    'lower_mhz': params['lower_mhz'], 'upper_mhz': params['upper_mhz'],
                    'filter_order': int(float(row[14])),
                    'overlap': float(row[13]), 'branch': int(row[15]),
                    'power_w': float(row[11]) if row[11] not in (None, '') else None,
                }
                if record['ok'] and 'power_w' in record['ok']:
                    # В ведомости эта величина задана для всего передатчика.
                    # В расчёт БКФ поступает мощность рассчитанной двухтактной ячейки.
                    record['bkf']['power_w'] = None
                if record['ok'] and record['ok']['transistor'] == '2Т950Б':
                    from ok_calc import default_inputs
                    record['bkf']['load_ohm'] = default_inputs('2Т950Б')['load_ohm']
            else:
                record['bkf'] = None
        except (ValueError,TypeError):
            raise ValueError(f'Не удалось прочитать исходные данные. Группа {group}, строка {number}.') from None
        records.append(record)
    return records


@lru_cache(maxsize=8)
def _read_workbook(path,group,mtime,size):
    if path.suffix.lower()=='.xlsx':
        return _read_xlsx(path,group)
    office=RUNTIME/'dependencies/bin/override/soffice'
    if not office.is_file():
        raise ValueError('Для ведомости XLS требуется LibreOffice из среды LETI_RUNTIME.')
    with TemporaryDirectory(prefix='ssc-variants-') as directory:
        tmp=Path(directory)
        try:
            subprocess.run([str(office),f'-env:UserInstallation={(tmp/"profile").as_uri()}','--headless','--convert-to','xlsx','--outdir',directory,str(path)],check=True,timeout=40,capture_output=True)
        except (OSError,subprocess.SubprocessError) as e:
            raise ValueError(f'Не удалось открыть ведомость {path.name} в LibreOffice.') from e
        converted=tmp/(path.stem+'.xlsx')
        if not converted.exists():
            raise ValueError(f'Не удалось прочитать ведомость {path.name}.')
        return _read_xlsx(converted,group)


def variants():
    for filename in ('Варианты.json', 'Варианты.example.json'):
        catalog = ROOT / filename
        if catalog.is_file():
            rows = json.loads(catalog.read_text(encoding='utf-8-sig'))
            for row in rows:
                row['ok'] = ok_assignment(row.get('ok'))
            return rows

    folder=ROOT.parent.parent/'Варианты'
    if os.name == 'nt' or ROOT.parent.name != 'Калькулятор' or not folder.is_dir():
        raise ValueError('В папке калькулятора отсутствует файл Варианты.json.')
    books=[('3181',folder/'3181_УГКИФС_ИСПРАВЛЕННАЯ.xls'),('3182',folder/'3182 (9).xlsx')]
    records=[]
    for group,path in books:
        st=path.stat()
        records.extend(_read_workbook(path,group,st.st_mtime_ns,st.st_size))
    return records
