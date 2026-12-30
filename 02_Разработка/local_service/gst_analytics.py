"""Read GST's original reports and keep the metric definitions and slices from the exports."""
from collections import Counter
import csv
from datetime import datetime, time
from functools import lru_cache
import hashlib
from pathlib import Path
import math
import re
import unicodedata
import warnings
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

FAMILIES = {
    'Яндекс Метрика': {
        'Источники, сводка': ('traffic', 'Источники трафика', 'Источник трафика'),
        'Поисковые системы': ('traffic', 'Поисковые системы', 'Поисковая система'),
        'Страницы входа': ('pages', 'Страницы входа', 'Страница входа'),
        'Поисковые фразы': ('queries', 'Поисковые фразы', 'Поисковая фраза'),
        'Устройства': ('audience', 'Устройства', 'Тип устройства'),
        'География, город': ('audience', 'Города', 'Город'),
        'Периодичность возврата': ('audience', 'Повторные визиты', 'Периодичность (детально)'),
        'Воронка': ('goals', 'Воронка', ''),
        'Средние показатели по рынку': ('audience', 'Сравнение с рынком', ''),
    },
    'Яндекс Вебмастер': {
        'Статистика поисковых запросов': ('webmaster', 'Запросы в поиске', 'Query'),
        'Мониторинг запросов': ('webmaster', 'Мониторинг запросов', 'Query'),
        'Страницы в поиске': ('webmaster', 'Страницы в поиске', ''),
        'Статистика обхода': ('webmaster', 'Обход страниц', ''),
        'Заголовки и описания': ('webmaster', 'Заголовки и описания', ''),
        'Индекс качества': ('webmaster', 'Индекс качества', ''),
        'Диагностика': ('webmaster', 'Диагностика', ''),
        'Переобход страниц': ('webmaster', 'Переобход страниц', ''),
    },
}
PERIOD = re.compile(r'\b(20\d\d-\d\d-\d\d)\b')
MONTH_METRIC = re.compile(r'^(20\d\d-\d\d)_(shows|clicks|position|ctr|demand)$')


def value(cell):
    if isinstance(cell, (datetime, time)):
        return cell.isoformat()
    if isinstance(cell, float):
        return round(cell, 6) if math.isfinite(cell) else None
    return cell


@lru_cache(maxsize=96)
def parse(path, stamp, marker):
    if path.suffix.lower() == '.csv':
        with path.open(encoding='utf-8-sig', errors='replace', newline='') as source:
            sample = source.read(4096)
            source.seek(0)
            dialect = csv.Sniffer().sniff(sample, delimiters=';,\t')
            return parse_rows(csv.reader(source, dialect), marker)
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore', message='Workbook contains no default style')
        book = load_workbook(path, data_only=True, read_only=True)
    try:
        # Some Webmaster exports declare an A1-only used range.
        book.active.reset_dimensions()
        return parse_rows(book.active.values, marker)
    finally:
        book.close()


def parse_rows(rows, marker):
    notes = []
    rows = iter(rows)
    for row in rows:
        if not any(row):
            continue
        alternate={'Источник трафика':'Период','Query':'Indicator'}.get(marker)
        key=next((heading for heading in (marker,alternate) if heading and heading in row),None)
        if not marker or key:
            dimension=row.index(key) if key else 0
            indices = [dimension, *(i for i, col in enumerate(row) if col and i != dimension
                                    and not str(col).startswith('Страница входа, ур.'))]
            headers = [str(row[i]) for i in indices]
            break
        notes.extend(str(col) for col in row if col)
        if len(notes) > 24:
            raise ValueError('Заголовки отчёта не найдены')
    else:
        raise ValueError('В экспорте нет таблицы')
    total, data = None, []
    for row in rows:
        if not any(row):
            continue
        cleaned = [value(row[i]) if i < len(row) else None for i in indices]
        if row[0] == 'Итого и средние':
            cleaned[0] = row[0]
            total = cleaned
        else:
            data.append(cleaned)
    return headers, data, total, notes


def exports(root):
    root = Path(root) / 'Выгрузки'
    reports = []
    for provider, folders in FAMILIES.items():
        for path in sorted((root / provider).glob('*/*')):
            folder = unicodedata.normalize('NFC', path.parent.name)
            if folder not in folders or path.is_symlink() or not path.is_file() or path.name.startswith(('~$', '.')):
                continue
            section, title, marker = folders[folder]
            stamp = path.stat().st_mtime_ns
            row = {'id':hashlib.sha256(str(path.relative_to(root)).encode()).hexdigest()[:16],
                   'title':title,'source':provider,'section':section,'file':path.name,'period':'',
                   'format':path.suffix.lower().lstrip('.')}
            reports.append(row)
            if row['format'] not in ('xlsx','csv'):
                row['status']='Справочный материал'
                continue
            try:
                labels, rows, total, notes = parse(path,stamp,marker)
            except (OSError,ValueError,TypeError,KeyError,BadZipFile,InvalidFileException,csv.Error):
                row['status']='Требуется проверка формата'
                continue
            dates = PERIOD.findall(' '.join(notes) or path.name)
            if len(dates)<2 and labels[0]=='Indicator':
                dates=PERIOD.findall(labels[1])
            if len(dates)<2 and 'Dates range' in labels and rows:
                dates=PERIOD.findall(str(rows[0][labels.index('Dates range')]))
            months = sorted(set(m[1] for key in labels if (m:=MONTH_METRIC.match(key))))
            row.update(labels=labels,rows=rows,total=total,notes=notes,months=months,start=dates[0] if dates else '',
                       end=dates[1] if len(dates)>1 else '',status='Доступен')
            row['period']=' — '.join(dates[:2]) if len(dates)>1 else (' — '.join([months[0],months[-1]]) if months else '')
    return reports


def number(raw, label=''):
    if raw is None or raw=='' or isinstance(raw,bool):
        return None
    if isinstance(raw,str) and re.fullmatch(r'\d+:\d\d:\d\d(?:\.\d+)?', raw):
        hours, minutes, seconds=map(float,raw.split(':'))
        return round(hours*3600+minutes*60+seconds)
    try:
        n=float(str(raw).replace(' ','').replace(',','.'))
    except ValueError:
        return None
    if not math.isfinite(n):
        return None
    return round(n*100,2) if label=='Отказы' else round(n,3)


def unit(label):
    if label in ('Отказы','CTR %') or 'Конверсия' in label:
        return '%'
    if label=='Время на сайте':
        return 'с'
    return ''


def metric_title(label):
    return {'Отказы':'Доля отказов','Visitors':'Посетители','Impressions':'Показы','Clicks':'Клики',
            'CTR %':'CTR','Avg. position':'Средняя позиция'}.get(label,label.removeprefix('Достижения цели (').removesuffix(')') if label.startswith('Достижения цели (') else label)


def metric(report, label, limit=8):
    idx=report['labels'].index(label)
    compare={}
    for row in report['rows']:
        if not row[0]:
            continue
        name=str(row[0])
        if report['labels'][0]=='Источник трафика' and len(row)>1 and row[1] not in ('Не определено',None,''):
            name+=' · '+str(row[1])
        point=number(row[idx],label)
        if point is not None:
            compare.setdefault(name,point)
    volume=sorted(compare.items(),key=lambda item:-item[1])
    if label in ('Отказы','Глубина просмотра','Время на сайте') and 'Визиты' in report['labels']:
        visit_order=[name for name,_ in metric(report,'Визиты',limit)['rows']]
        volume=[(name,compare[name]) for name in visit_order if name in compare]
    total=number(report['total'][idx],label) if report['total'] else None
    return {'id':label,'title':metric_title(label),'unit':unit(label),'rows':volume[:limit],'value':total}


def time_series(report):
    labels=report['labels']
    rows=report['rows']
    if labels[0]=='Период':
        return [{'id':label,'title':label.removesuffix(' (Визиты)'),'rows':[
            [period[0],n] for row in rows if (period:=PERIOD.findall(str(row[0]))) and (n:=number(row[i])) is not None]}
            for i,label in enumerate(labels[1:],1)]
    if labels[0]=='Indicator':
        return [{'id':str(row[0]),'title':metric_title(str(row[0])),'rows':sorted(
            [label,n] for i,label in enumerate(labels) if PERIOD.fullmatch(label) and (n:=number(row[i])) is not None)}
            for row in rows if row[0] in ('Impressions','Clicks','CTR %','Avg. position')]
    return []


def chartable(report):
    labels=report.get('labels',[])
    return [label for label in labels[1:] if label in ('Визиты','Посетители','Отказы','Глубина просмотра','Время на сайте',
        'Impressions','Clicks','CTR %','Avg. position') or label.startswith(('Достижения цели (','Конверсия','Целевые визиты','Визиты с целью'))]


def own_position_series(ws):
    with ws.db() as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='vector_seo_rows'").fetchone():
            return []
        rows=conn.execute("""SELECT r.scope,r.day,count(*),sum(CASE WHEN json_extract(r.payload,'$.rank')<=10 THEN 1 ELSE 0 END)
            FROM vector_seo_rows r JOIN vector_seo_imports i ON i.id=r.source AND i.owner=r.entry
            WHERE r.kind='positions' AND json_extract(r.payload,'$.rank') BETWEEN 1 AND 100
            GROUP BY r.scope,r.day ORDER BY r.day""").fetchall()
    series={}
    for scope, day, visible, top in rows:
        series.setdefault(scope,[]).append([day,top,visible])
    return [{'scope':scope,'rows':points} for scope,points in series.items()]


def target_top10(ws):
    brand=re.compile(r'(?<![\w])(?:вектор|vector)(?![\w])',re.I)
    with ws.db() as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='vector_seo_targets'").fetchone():
            return None
        rows=conn.execute("""SELECT r.key,r.scope,r.day,json_extract(r.payload,'$.rank'),t.url,
                   coalesce(json_extract(c.payload,'$.group'),'')
            FROM vector_seo_rows r JOIN vector_seo_imports i ON i.id=r.source AND i.owner=r.entry
            JOIN vector_seo_targets t ON t.key=r.key
            LEFT JOIN vector_seo_rows c ON c.kind='core' AND c.key=r.key
            WHERE r.kind='positions' ORDER BY r.day DESC,r.scope,r.key""").fetchall()
    eligible=[r for r in rows if not brand.search(r[0]) and 'бренд' not in r[5].lower() and r[5]!='О компании']
    if not eligible:
        return None
    day,scope=eligible[0][2],eligible[0][1]
    measured={row[0]:(row[3],row[4]) for row in eligible if (row[2],row[1])==(day,scope) and row[3] is not None}
    top=sorted(([key,rank] for key,(rank,_) in measured.items() if rank<=10),key=lambda row:(row[1],row[0]))
    return {'title':'Целевые запросы в ТОП-10','href':'seo/positions','view':'gst-ranks','rows':top[:10],
            'value':len(top),'measured':len(measured),'note':f'Топвизор · {scope} · {day}. Запросы с назначенным URL. Бренд Вектор исключён.'}


def overview(ws, reports):
    metrika=[r for r in reports if r['source']=='Яндекс Метрика' and r.get('labels') and r.get('start')]
    traffic=[r for r in metrika if r['title']=='Источники трафика' and 'Визиты' in r['labels']]
    monthly=[r for r in metrika if r['title']=='Источники трафика' and r['labels'][0]=='Период']
    points={}
    for report in sorted(monthly,key=lambda r:(r['end'],r['start'])):
        series=next((x for x in time_series(report) if x['id']=='Итого и средние (Визиты)'),None)
        if series:
            points.update(series['rows'])
    cards=[]
    if points:
        line=sorted(points.items())
        covered=min(points)
        historic=[]
        for report in sorted(traffic,key=lambda r:(r['end'],r['start'])):
            if report['end']<covered and report['total']:
                historic.append([report['period'],metric(report,'Визиты')['value']])
        cards.append({'title':'Динамика визитов по месяцам','href':'analytics/traffic?export='+monthly[-1]['id'],
             'view':'gst-history','rows':line,'historic':historic,
             'note':f'Яндекс Метрика · «Источники, сводка» · {len(line)} мес. · {line[0][0][:7]} — {line[-1][0][:7]}'})
    if traffic:
        paired=[r for r in traffic if 'Посетители' in r['labels']]
        latest=max(paired or traffic,key=lambda r:(r['end'],r['start']))
        for label,title,units in [('Визиты','Визиты по источникам','визитов'),
                                  ('Посетители','Уникальные посетители по источникам','посетителей')]:
            if label in latest['labels']:
                cards.append({**metric(latest,label,6),'title':title,'href':'analytics/traffic?export='+latest['id'],
                    'unit':units,'view':'bars','note':'Яндекс Метрика · '+latest['period']})
    for name,title,route in [('Поисковые фразы','Поисковые фразы','queries'),
                            ('Страницы входа','Страницы входа','pages'),
                            ('Устройства','Визиты по устройствам','audience')]:
        choices=[report for report in metrika if report['title']==name and 'Визиты' in report['labels']]
        if choices:
            latest=max(choices,key=lambda r:(r['end'],r['start']))
            cards.append({**metric(latest,'Визиты',6),'title':title,
                          'href':'analytics/'+route+'?export='+latest['id'],'unit':'визитов','view':'bars',
                          'note':'Яндекс Метрика · '+latest['period']+(' · Органический поиск' if
                            any("= 'Переходы из поисковых систем'" in note and ' или' not in note for note in latest['notes']) else '')})
    ranks=target_top10(ws)
    if ranks:
        cards.insert(-1,ranks)
    return cards


def metadata(report):
    return {**{k:v for k,v in report.items() if k not in ('rows','labels','total','notes')},
            'series':bool(report.get('labels') and report['labels'][0] in ('Период','Indicator'))}


def read(ws, root, report_id=None):
    records=exports(root)
    if report_id:
        report=next((r for r in records if r['id']==report_id),None)
        if not report or report.get('status')!='Доступен':
            raise ValueError('Отчёт недоступен')
        metrics=[metric(report,label) for label in chartable(report)]
        # A Webmaster monthly report needs a fixed query; never sum position or CTR over queries.
        candidates=[]
        if report['months'] and 'Query' in report['labels']:
            month_cols=[(i,m[1],m[2]) for i,label in enumerate(report['labels']) if (m:=MONTH_METRIC.match(label))]
            for row in report['rows'][:40]:
                if row[0]:
                    candidates.append({'label':str(row[0]),'points':[[month,tag,number(row[i])] for i,month,tag in month_cols
                                                                    if number(row[i]) is not None]})
        if not metrics and not candidates and report['source']=='Яндекс Вебмастер':
            key=next((x for x in ('status','currentHttpCode','event','httpCode') if x in report['labels']),None)
            if key:
                idx=report['labels'].index(key)
                counts=Counter(str(row[idx]) for row in report['rows'] if row[idx] not in ('',None))
                metrics=[{'id':key,'title':'Статусы записей','unit':'','rows':counts.most_common(10),'value':None}]
        return {'report':metadata(report),'labels':report['labels'],'total':report['total'],'notes':report['notes'],
                'metrics':metrics,'trend':candidates,'series':time_series(report),'rows':report['rows'],'count':len(report['rows'])}
    return {'reports':[metadata(r) for r in records],'overview':overview(ws,records),'positions':own_position_series(ws)}
