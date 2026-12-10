"""Порядок глав курсовой для калькулятора, отдельных файлов и общего Word."""

CHAPTERS = {
    'ag': (1, 'АГ', 'Опорный кварцевый генератор'),
    'ok': (2, 'ОК', 'Оконечный каскад'),
    'ssc': (3, 'ССЧ', 'Синтезатор сетки частот'),
    'bkf': (4, 'БКФ', 'Блок коммутируемых фильтров'),
}


def coursework_title(sections):
    if not isinstance(sections, dict) or len(sections) < 2 or sections.keys() - CHAPTERS.keys():
        raise ValueError('Для общего Word выбери как минимум два раздела из АГ, ОК, ССЧ и БКФ.')
    names = [short for key, (_, short, _) in CHAPTERS.items() if key in sections]
    return 'Курсовая работа — ' + ', '.join(names[:-1]) + ' и ' + names[-1]
