"""Read the GST SEO originals into the isolated Vector database."""

from datetime import datetime
import csv
import hashlib
import json
from pathlib import Path
import re
import threading
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from openpyxl import load_workbook

import vector_seo as seo

OWNER = 'vector.example'
SITE = 'https://'+OWNER
FREQUENCY = {'РФ широкая':'Россия · широкая','РФ в кавычках':'Россия · в кавычках',
             'МСК широкая':'Москва · широкая','МСК в кавычках':'Москва · в кавычках',
             'ЕКБ широкая':'Екатеринбург · широкая','ЕКБ в кавычках':'Екатеринбург · в кавычках'}
MATERIALS = Path('03_Сопровождение_и_развитие/04_SEO_материалы')
DECEMBER = MATERIALS.parent/'10_Генерация контента/Тексты страниц'
SOURCES = {
    'map': MATERIALS/'Вектор_SEO-карта_2027.xlsx',
    'competitors': MATERIALS/'Вектор_SEO-конкуренты_2027.xlsx',
    'client-competitors': Path('00_Управление/Паспорт проекта.xlsx'),
    'snippets': MATERIALS/'SEO документы/01_Вектор_СЯ_кластеризация_сниппеты.xlsx',
    'crawl': MATERIALS/'Исходники_аудита_2026-12-10/crawl.json',
    'texts': MATERIALS/'SEO документы/06_Вектор_ТЗ_на_внедрение_SEO_сниппетов_и_текстов.docx',
    'december': DECEMBER/'Вектор_Декабрь_2026_ТЗ_на_внедрение.docx',
    'programmer': DECEMBER/'Вектор_Декабрь_2026_ТЗ_ответы_программисту.docx',
}
# Version the mapping independently of file bytes so existing imports gain newly supported sheets.
IMPORT_VERSION = 5
APPROVED = MATERIALS/'Согласованные материалы'
RELEASE = {
    'map': APPROVED/SOURCES['map'].name,
    'snippets': APPROVED/'SEO документы'/SOURCES['snippets'].name,
    'approved-tz': APPROVED/'10_Генерация контента/Тексты страниц/Вектор_ТЗ_на_SEO_тексты_и_сниппеты_24.12.2026.docx',
    'approved-core': APPROVED/'02_Стратегия_2027/Вектор_Семантическое_ядро_2027_рабочее.csv',
    'distribution': APPROVED/'Назначения.csv',
}


def approved_files(root):
    registry = root/'Контекст проекта/sync_registry.json'
    if not registry.is_file():
        return {}
    item = json.loads(registry.read_text()).get('pendingSeoApproved20261224',{})
    if item.get('status')!='approved-local-awaiting-nas':
        return {}
    hashes = {f['localPath']:f['sha256'] for f in item['files']}
    for rel in RELEASE.values():
        path = (root/rel).resolve()
        if not path.is_relative_to(root.resolve()) or hashlib.sha256(path.read_bytes()).hexdigest()!=hashes.get(str(rel)):
            raise ValueError('Проверьте редакцию SEO Вектор по реестру: '+rel.name)
    return RELEASE


def source_file(root, source):
    if not root or source=='client-competitors':
        raise ValueError('Оригинал не подключён к этому кабинету.')
    root=Path(root).resolve()
    files={**SOURCES,**approved_files(root)}
    if source not in files:
        raise ValueError('Оригинал не подключён к этому кабинету.')
    path=(root/files[source]).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('Рабочий оригинал недоступен.')
    return path



def public_url(cell):
    if hasattr(cell, 'value'):
        text = seo.value(cell.hyperlink.target if cell.hyperlink else cell.value)
    else:
        text = seo.value(cell)
    if not text.startswith(('http://','https://','/')) or text.startswith('//'):
        return ''
    try:
        return seo.checked_url(urljoin(SITE,text))
    except ValueError:
        return ''


def scope_for(path):
    region = 'Москва (SERP)' if 'Moscow_SERP' in path.name else 'Москва (ru)'
    return 'Яндекс / '+region+' / Устройство не указано'


def reference(family, path):
    return family+' · '+path.name


def file_key(path):
    info=path.stat()
    return [int(info.st_mtime_ns),info.st_size]


def original_files(root):
    top = root/'Выгрузки'/'Топвизор'
    tables = sorted(path for path in top.rglob('*.xlsx') if not path.name.startswith('~$'))
    text_core = next(iter(top.rglob('export.csv')),None)
    release=approved_files(root)
    originals=[root/rel for rel in {**SOURCES,**release}.values() if (root/rel).is_file()]
    scans=sorted((root/MATERIALS).glob('Исходники_аудита_????-??-??/crawl.json'))
    reviews=sorted((root/MATERIALS).glob('Сверка_????-??-??_до_проверки_NAS/Назначения.csv'))
    return ([text_core] if text_core else [])+tables+originals+[p for p in scans if p not in originals]+([] if release else reviews[-1:])



def base_rows(path):
    rows = seo.file_rows(path.read_bytes(),'.csv')
    next(rows, None)
    titles = next(rows, ())
    for row in rows:
        phrase=seo.value(row[0]) if row else ''
        if not phrase:
            continue
        frequencies={label.replace('/Yandex/',' · '):value for label,cell in zip(titles[2:],row[2:])
                     if (value:=seo.number(cell)) is not None}
        yield 'core', seo.keyword(phrase), '', '', '', dict(query=phrase,group=seo.value(row[1]),
                                                            frequencies=frequencies)


def position_rows(path, scope):
    rows = seo.file_rows(path.read_bytes(),'.xlsx')
    is_matrix = '(VS)' in path.name
    report_name = 'Вектор' if is_matrix else OWNER
    try:
        for key,context,day,entry,payload in seo.records('positions',rows,scope,report_name):
            if is_matrix and entry==seo.domain(report_name):
                entry=payload['domain']=OWNER
            yield 'positions',key,context,day,entry,payload
    finally:
        rows.close()


def serp_rows(path, scope):
    rows = seo.file_rows(path.read_bytes(),'.xlsx')
    headings = next(rows, ())
    snippets = 'Сниппеты' in path.parent.name
    try:
        for row in rows:
            phrase = seo.value(row[0]) if row else ''
            day = seo.calendar_day(row[1]) if len(row)>1 else ''
            if not phrase or not day:
                continue
            for rank,cell in zip(headings[2:],row[2:]):
                text=seo.value(cell)
                if not text or text in ('-', '--', '—') or not seo.value(rank).isdigit():
                    continue
                pieces=re.split(r'\r?\n\s*\r?\n',text,maxsplit=2) if snippets else [text]
                url=public_url(pieces[0])
                host=seo.domain(urlsplit(url).hostname or pieces[0])
                if not host:
                    continue
                yield 'serp',seo.keyword(phrase),scope,day,str(rank),dict(
                    query=phrase,domain=host,rank=int(rank),url=url,
                    snippetTitle=pieces[1] if len(pieces)>1 else '',
                    snippetDescription=pieces[2] if len(pieces)>2 else '')
    finally:
        rows.close()


def columns(sheet):
    all_rows = iter(sheet.rows)
    keys = [cell.value for cell in next(all_rows)]
    for row in all_rows:
        yield dict(zip(keys,row))


def worksheet_url(cell):
    url=public_url(cell)
    # The source calls these paths working URLs. Preserve the wording alongside the URL.
    if not url and (match:=re.search(r'рабочий URL (/[^\s,;]+)',seo.value(cell.value),re.I)):
        url=public_url(match[1])
    return url


def approved_rows(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        rows=list(csv.DictReader(stream,delimiter=';'))
    keys=set()
    for row in rows:
        phrase=seo.value(row['Запрос'])
        key=seo.keyword(phrase)
        if not key or key in keys:
            raise ValueError('Повтор или пустой запрос в согласованных назначениях.')
        keys.add(key)
        stage=row['Статус назначения']
        address=row['Статус адреса']
        url=seo.checked_url(seo.value(row['URL подтверждённый']))
        topic=seo.value(row['Проектный путь / тема'])
        project_path=seo.checked_url(topic,relative=True) if address=='Плановый путь' else ''
        if (address=='Действует')!=bool(url) or project_path and not project_path.startswith('/'):
            raise ValueError('Несогласованный адрес в строке '+phrase)
        item=dict(query=phrase,title=row['Страница'],role=row['Роль'],stage=stage,
                  url=url,projectPath=project_path,pathLabel=topic,monitor=row['Мониторинг 68']=='Да',
                  position03=seo.number(row['МСК 03.12'],position=True),
                  position07=seo.number(row['МСК 07.12'],position=True),
                  serp=row['Выдача 07.12 · позиция и URL'],reason=row['Замечание'],sourceId='distribution')
        yield 'distribution',key,'','2026-12-24','',item
        if stage=='Оптимизация':
            yield 'optimization',key,'','','',item
            if url or project_path:
                yield 'assign',key,'','','',dict(target=url or project_path)
        elif stage=='Проверить спрос':
            yield 'review',key,'','2026-12-24',url,item


def map_rows(path):
    approved=APPROVED.name in path.parts
    workbook=load_workbook(path,data_only=True)
    try:
        for sheet,kind in [('Полное СЯ','core'),('Кандидаты на расширение','candidate')]:
            for row in columns(workbook[sheet]):
                cell=lambda key:seo.value(row[key].value)
                phrase=cell('Запрос')
                if not phrase:
                    continue
                frequency={label: amount for column,label in FREQUENCY.items()
                           if (amount:=seo.number(row[column].value)) is not None}
                yield kind,seo.keyword(phrase),'','','',dict(query=phrase,group=cell('Рабочий кластер'),
                    frequency=frequency.get('Москва · в кавычках'),frequencySource='Москва · в кавычках',
                    frequencies=frequency,target=worksheet_url(row['Целевая / предложенная страница']),
                    targetLabel=cell('Целевая / предложенная страница'),check=cell('Следующая проверка'),
                    priority=cell('Приоритет'),webmasterClicks=seo.number(cell('Клики')),
                    webmasterImpressions=seo.number(cell('Показы')),sourceId='map')
        for row in ([] if approved else columns(workbook['СЯ для оптимизации'])):
            cell=lambda key:seo.value(row[key].value)
            phrase=cell('Запрос')
            path_cell=row['Целевая страница / рабочий путь']
            url=worksheet_url(path_cell)
            if not phrase:
                continue
            key=seo.keyword(phrase)
            yield 'optimization',key,'','','',dict(query=phrase,url=url,title=cell('Страница'),
                role=cell('Роль'),release=cell('Выпуск'),pathLabel=seo.value(path_cell.value),sourceId='map')
            if url:
                yield 'assign',key,'','','',dict(target=url)
        for row in ([] if approved else columns(workbook['Страницы сайта'])):
            url=public_url(row['Публичный адрес'])
            day=seo.calendar_day(row['Последняя проверка'].value)
            status=seo.value(row['HTTP'].value)
            if url and day and status:
                title=seo.value(row['Title в HTML'].value)
                desc=seo.value(row['Description в HTML'].value)
                canonical=seo.value(row['Canonical в HTML'].value)
                yield 'technical',url,'',day,'HTML и индексация',dict(url=url,check='HTML и индексация',state='HTTP '+status,
                        http=status,title=title,description=desc,canonical=canonical,
                        detail=seo.value(row['Следующее действие'].value),
                        indexStatus=seo.value(row['Статус Вебмастера'].value))
        for row in columns(workbook['SEO-карта']):
            cell=lambda key:seo.value(row[key].value)
            title=cell('Страница')
            if not title:
                continue
            path_cell=row['URL / рабочий путь']
            url=worksheet_url(path_cell)
            if approved and 'рабочий URL ' in seo.value(path_cell.value):
                url=urlsplit(url).path
            yield 'roadmap',url or 'pending:'+seo.keyword(title),'','','',dict(url=url,title=title,
                publish=cell('Выпуск'),topic=cell('Основная фраза'),plan=cell('Что обновляем'),linked=bool(path_cell.hyperlink),
                pathLabel=cell('URL / рабочий путь'),approval=cell('Согласование'),implementation=cell('Внедрение'),
                verification=cell('Проверка'),sourceId='map')
    finally:
        workbook.close()


def competitor_rows(path):
    workbook=load_workbook(path,data_only=True)
    try:
        for row in columns(workbook['Карта конкурентов']):
            cell=lambda key:seo.value(row[key].value)
            domain=cell('Домен')
            if domain:
                yield 'competitor',seo.domain(domain),'','2026-09-24','',dict(domain=domain,company=cell('Компания'),
                    why=cell('Почему смотрим'),role=cell('Роль в работе'),top10=cell('Фраз ТОП-10, 24.09'),
                    top3=cell('Фраз ТОП-3, 24.09'),sourceId='competitors')
        for row in columns(workbook['Посадочные и решения']):
            url=public_url(row['Посадочная'])
            if url:
                cell=lambda key:seo.value(row[key].value)
                comparison=cell('Что сравниваем')
                yield 'landing',url,'','',comparison,dict(url=url,topic=comparison,company=cell('Компания'),
                    observation=cell('Что увидели'),application=cell('Как применить в Вектор'),status=cell('Статус'))
    finally:
        workbook.close()

def client_competitor_rows(path):
    workbook = load_workbook(path, data_only=True)
    try:
        started = False
        for heading, address in workbook['Общая информация'].iter_rows(max_col=2):
            name = seo.value(heading.value)
            if not started:
                started = seo.keyword(name) == 'конкуренты'
                continue
            url = public_url(address) if address.value or address.hyperlink else ''
            if not url:
                if name:
                    break
                continue
            host = seo.domain(urlsplit(url).hostname)
            yield 'client_competitor', host, '', '', '', dict(domain=host, company=name or host, url=url)
    finally:
        workbook.close()


def workbook_values(path, sheet):
    workbook=load_workbook(path,data_only=True)
    try:
        yield from columns(workbook[sheet])
    finally:
        workbook.close()


def snippet_rows(path):
    for row in workbook_values(path,'Сниппеты'):
        cell=lambda key:seo.value(row[key].value)
        state=cell('Статус')
        url=public_url(row['URL'])
        project=state.removeprefix('Проект · ') if state.startswith('Проект · /') else ''
        if project:
            url=seo.checked_url(project,relative=True)
        title=cell('Название страницы')
        yield 'snippet',url or 'topic:'+seo.keyword(title),'','','',dict(url=url,pageTitle=title,state=state,
            title=cell('Title'),description=cell('Description'),h1=cell('H1'),
            blocks=[f'{h} · {cell(h)}' for h in ('H2','H3','H4','H5') if cell(h)],
            queries=cell('Запросы').splitlines(),reason=cell('SEO-обоснование'),sourceId='snippets')


def crawl_rows(path):
    day=path.parent.name[-10:]
    for row in json.loads(path.read_text())['pages']:
        url=public_url(row['url'])
        if not url or ('ctype' in row and 'html' not in row['ctype']):
            continue
        status=str(row.get('status') or '')
        if not status:
            continue
        if status!='200' or (row.get('final') and row['final']!=url):
            yield 'technical',url,'',day,'HTML · метатеги и H1',dict(url=url,http=status,
                state=row.get('indexability') or 'HTTP '+status,check='HTML · метатеги и H1',
                detail=row.get('final',''),indexStatus=row.get('indexability',''))
            continue
        headers=row.get('h1',[])
        h1='\n'.join(headers) if isinstance(headers,list) else seo.value(headers)
        blocks=[f'H{level} · {value}' for level in range(2,7) for value in (row.get(f'h{level}') or [])
                if isinstance(value,str)] if all(isinstance(row.get(f'h{level}',[]),list) for level in range(2,7)) else []
        yield 'technical',url,'',day,'HTML · метатеги и H1',dict(url=url,http='200',state='HTTP 200',
            check='HTML · метатеги и H1',title=row.get('title',''),description=row.get('desc',''),h1=h1,
            blocks=blocks,canonical=row.get('canonical',''),robots=row.get('robots',''),indexStatus=row.get('indexability',''))


def document_blocks(path):
    ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    attr=lambda local:'{'+ns['w']+'}'+local
    with ZipFile(path) as archive:
        body=ET.fromstring(archive.read('word/document.xml')).find('w:body',ns)
    def paragraph(element):
        parts=('\t' if node.tag==attr('tab') else '\n' if node.tag==attr('br') else node.text or ''
               for node in element.iter() if node.tag in (attr('t'),attr('tab'),attr('br')))
        style=element.find('w:pPr/w:pStyle',ns)
        return {'text':''.join(parts).strip(),'style':style.get(attr('val'),'') if style is not None else ''}
    for child in body:
        if child.tag==attr('p'):
            block=paragraph(child)
            if block['text']:
                yield block
        elif child.tag==attr('tbl'):
            yield {'table':[['\n'.join(paragraph(p)['text'] for p in cell.findall('w:p',ns))
                             for cell in row.findall('w:tc',ns)] for row in child.findall('w:tr',ns)]}


def document_rows(path, source):
    blocks=list(document_blocks(path))
    original=source=='texts'
    day='2026-12-24' if source=='approved-tz' else '2026-08-27' if original else '2026-12-11'
    title=next((b['text'] for b in blocks if b.get('style')=='Title'),path.stem)
    route=re.compile(r'^(?:URL:\s*)?((?:https?://vector\.example)?/[a-z\d][\w/.-]*)(?:\s*\([^)]*\))?$',re.I)
    yield 'seo_material',source,'',day,'',dict(id=source,title=title,kind='document',urls=[],sourceId=source)
    start,end=0,len(blocks)
    if original:
        start=next(i for i,b in enumerate(blocks) if b.get('text','').startswith('4. Тексты и H-структура'))+1
        end=next(i for i in range(start,len(blocks)) if blocks[i].get('style')=='Heading1')
    level='Heading2' if original or source=='approved-tz' else 'Heading1'
    boundaries=[i for i in range(start,end) if blocks[i].get('style')==level]+[end]
    for i,j in zip(boundaries,boundaries[1:]):
        if source=='approved-tz':
            line=blocks[i+1].get('text','') if i+1<j else ''
            if 'Сниппеты, строка' not in line:
                continue
            address=line.split('    /    ',1)[0].strip()
            urls=[public_url(address)] if address.startswith('/') else []
            if not urls and blocks[i]['text'] in ('БЕЛАЗ — подбор системы','Экскаваторы'):
                urls=['/tekhnika/belaz' if blocks[i]['text'].startswith('БЕЛАЗ') else '/tekhnika/ekskavatory']
            key=source+':'+seo.keyword(blocks[i]['text'])
            yield 'seo_material',key,'',day,'',dict(id=key,title=blocks[i]['text'],urls=urls,kind='section',
                blocks=blocks[i+1:j],sourceId=source)
            continue
        urls=list(dict.fromkeys(public_url(m[1]) for b in blocks[i+1:j] if (m:=route.match(b.get('text','')))))
        if not urls:
            continue
        key=f'{source}:{urlsplit(urls[0]).path}'
        yield 'seo_material',key,'',day,'',dict(id=key,title=blocks[i]['text'],urls=urls,kind='text' if original else 'section',
            blocks=blocks[i+1:j],sourceId=source)


def review_rows(path):
    day=path.parent.name.split('_')[1]
    with path.open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream,delimiter=';'):
            if not row['Статус назначения'].startswith('ТЗ ·'):
                continue
            url=public_url(row['URL подтверждённый'])
            phrase=seo.value(row['Запрос'])
            if url and phrase:
                yield 'review',seo.keyword(phrase),'',day,url,dict(query=phrase,url=url,
                    role=row['Роль'],stage=row['Статус назначения'],reason=row['Замечание'],source=row['Основание'])


def approved_core_rows(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream,delimiter=';'):
            phrase=seo.value(row['Запрос Топвизора'])
            if not phrase:
                continue
            frequencies={label:amount for label in FREQUENCY.values()
                         if (amount:=seo.number(row[label.replace(' · ',' ')])) is not None}
            yield 'core',seo.keyword(phrase),'','','',dict(query=phrase,group=row['Кластер для работы'],
                frequency=frequencies.get('Москва · в кавычках'),frequencySource='Москва · в кавычках',
                frequencies=frequencies,priority=row['Приоритет'],check=row['Действие'],sourceId='approved-core')


def connection_records(path):
    if path.name==RELEASE['approved-tz'].name:
        return 'seo_material','',document_rows(path,'approved-tz')
    if path.name==RELEASE['approved-core'].name:
        return 'approved-core','',approved_core_rows(path)
    if path.name=='Назначения.csv' and approved_files(path.parents[3]):
        return 'distribution','',approved_rows(path)
    if path.name=='Назначения.csv':
        return 'review','',review_rows(path)
    source=next((key for key,rel in SOURCES.items() if path.name==rel.name),None)
    if source=='map':
        return 'core','',map_rows(path)
    if source=='competitors':
        return 'landing','',competitor_rows(path)
    if source=='client-competitors':
        return 'client_competitor','',client_competitor_rows(path)
    if source=='snippets':
        return 'snippet','',snippet_rows(path)
    if source=='crawl':
        return 'technical','',crawl_rows(path)
    if source in ('texts','december','programmer'):
        # The programmer copy repeats the same wording. Keep it as a separate original download.
        rows=document_rows(path,source)
        return 'seo_material','',rows if source!='programmer' else (r for r in rows if r[-1]['kind']=='document')
    if path.suffix=='.csv':
        return 'core','',base_rows(path)
    scope=scope_for(path)
    if path.name.startswith('snapshot_'):
        return 'serp',scope,serp_rows(path,scope)
    return 'positions',scope,position_rows(path,scope)


def put(conn, path, now, reindex=False):
    family,scope,rows=connection_records(path)
    uid=hashlib.sha256((path.parent.name+' · '+path.name).encode()+path.read_bytes()).hexdigest()
    existing=conn.execute('SELECT 1 FROM vector_seo_imports WHERE id=?',(uid,)).fetchone()
    source=next((key for key,rel in SOURCES.items() if path.name==rel.name),None)
    if existing and not reindex:
        return
    if source:
        # Remove stale rows of the same original; preserve edits, manual URL assignments and other imports.
        name=reference(SOURCES[source].parent.name,path)
        if source=='map':
            conn.execute('''DELETE FROM vector_seo_targets WHERE NOT EXISTS
                (SELECT 1 FROM vector_seo_core_edits e WHERE e.key=vector_seo_targets.key AND e.manual_target=1)
                AND EXISTS (SELECT 1 FROM vector_seo_rows r JOIN vector_seo_imports i ON r.source=i.id
                    WHERE (i.name=? OR i.kind='distribution') AND r.kind='optimization' AND r.key=vector_seo_targets.key
                    AND (json_extract(r.payload,'$.url')=vector_seo_targets.url OR json_extract(r.payload,'$.projectPath')=vector_seo_targets.url))''',(name,))
            conn.execute("DELETE FROM vector_seo_rows WHERE kind IN ('distribution','review','optimization') AND source IN (SELECT id FROM vector_seo_imports WHERE kind IN ('review','distribution'))")
        conn.execute('''DELETE FROM vector_seo_rows WHERE kind IN ('candidate','competitor','client_competitor','landing','optimization','roadmap','seo_material','snippet') AND source IN
                        (SELECT id FROM vector_seo_imports WHERE name=?)''',(name,))
    count=0
    if family in ('review','distribution'):
        conn.execute("DELETE FROM vector_seo_rows WHERE kind='review'")
    for kind,key,scope_,day,entry,content in rows:
        if kind=='assign':
            import vector_seo_workspace
            vector_seo_workspace.init(conn)
            if conn.execute('SELECT 1 FROM vector_seo_core_edits WHERE key=? AND (manual_target=1 OR excluded=1)',(key,)).fetchone():
                continue
            conn.execute('INSERT OR IGNORE INTO vector_seo_targets VALUES (?,?)',(key,content['target']))
            continue
        if kind=='serp':
            previous=conn.execute('SELECT payload FROM vector_seo_rows WHERE kind=? AND key=? AND scope=? AND day=? AND entry=?',
                                  (kind,key,scope_,day,entry)).fetchone()
            if previous:
                previous=json.loads(previous[0])
                if previous.get('domain')==content.get('domain'):
                    content={**previous,**{k:v for k,v in content.items() if v}}
        if kind=='core':
            previous=conn.execute("SELECT payload FROM vector_seo_rows WHERE kind='core' AND key=?",(key,)).fetchone()
            if previous and family!='approved-core':
                prior=json.loads(previous[0]); content={**prior,**content,
                    'frequencies':{**prior.get('frequencies',{}),**content.get('frequencies',{})}}
            elif previous:
                content={**json.loads(previous[0]),**content}
        conn.execute('INSERT OR REPLACE INTO vector_seo_rows VALUES (?,?,?,?,?,?,?)',
                     (kind,key,scope_,day,entry,seo.dump(content),uid))
        count+=1
    conn.execute('INSERT OR REPLACE INTO vector_seo_imports VALUES (?,?,?,?,?,?,?)',
                 (uid,family,reference(path.parent.name,path),scope,OWNER if scope else '',now(),count))


def refresh(ws, root, now):
    files=original_files(root)
    manifest={str(path):file_key(path) for path in files}
    existing=ws.setting('gstSeoSync',{})
    if existing.get('files')==manifest and existing.get('version')==IMPORT_VERSION and not existing.get('errors'):
        return existing,False
    errors=[]
    with ws.lock,ws.db() as conn:
        seo.init(conn)
        import vector_seo_workspace
        vector_seo_workspace.init(conn)
        package=approved_files(root)
        staged={root/rel for rel in package.values()}
        for path in files:
            if path in staged:
                continue
            conn.execute('SAVEPOINT source')
            try:
                put(conn,path,now,reindex=existing.get('version',0)<2 and path.name in (SOURCES['map'].name,SOURCES['competitors'].name))
            except (OSError,ValueError,TypeError,KeyError,StopIteration,ET.ParseError) as exc:
                conn.execute('ROLLBACK TO source')
                errors.append({'file':path.name,'message':str(exc)[:240]})
            finally:
                conn.execute('RELEASE source')
        if staged:
            conn.execute('SAVEPOINT approved_package')
            try:
                if any(existing.get('files',{}).get(str(p))!=manifest[str(p)] for p in staged) or existing.get('version')!=IMPORT_VERSION:
                    for rel in package.values():
                        put(conn,root/rel,now,reindex=True)
                    totals=dict(conn.execute("SELECT kind,COUNT(*) FROM vector_seo_rows WHERE kind IN ('snippet','distribution','optimization') GROUP BY kind"))
                    if totals!={'snippet':46,'distribution':261,'optimization':57}:
                        raise ValueError('Проверьте комплект назначений и сниппетов Вектор.')
            except (OSError,ValueError,TypeError,KeyError,StopIteration,ET.ParseError) as exc:
                conn.execute('ROLLBACK TO approved_package')
                raise ValueError('Ошибка проверки согласованной редакции Вектор') from exc
            finally:
                conn.execute('RELEASE approved_package')
        seo.clean_core(conn)
        counts=dict(conn.execute('SELECT kind,count(*) FROM vector_seo_rows GROUP BY kind'))
    summary={'version':IMPORT_VERSION,'files':manifest,'errors':errors,'counts':counts,'at':now()}
    ws.set('gstSeoSync',summary)
    return summary,True


def start(ws, profile, now):
    def worker():
        import time
        import vector_growth
        root=Path(profile['clientSource'])
        while True:
            try:
                summary,_=refresh(ws,root,now)
                if summary['counts']:
                    vector_growth.autoseo(ws,profile.get('vectorAI',{}),summary,now)
            except Exception as exc:
                ws.audit('seo-auto','gst',{'error':type(exc).__name__,'message':str(exc)[:230]})
            time.sleep(20*60)
    threading.Thread(target=worker,daemon=True,name='gst-seo-sources').start()
