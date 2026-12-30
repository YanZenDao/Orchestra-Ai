"""Imports and observations for the local Vector SEO workspace."""
import base64
from collections import defaultdict
import csv
import hashlib
import io
import json
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

from openpyxl import load_workbook


KINDS = ('core', 'positions', 'serp', 'technical')
PAGE_SIZE = 80
MAX_FILE = 8_000_000


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def value(cell):
    return str(cell if cell is not None else '').strip()


def keyword(text):
    return ' '.join(text.split()).casefold()


# Query keys in exported observations are kept verbatim for historical comparisons.
QUERY_PREFIX = re.compile(r'^\s*(?:(?:key[_ -]phrase|search[_ -]phrase|query|keyword)\s*:\s*)+',re.I)
QUERY_OPERATOR = re.compile(r'(?<!\S)(?:site|url|inurl|host|link|related|cache)\s*:\s*\S+',re.I)
QUERY_URL = re.compile(r'(?<!\S)(?:https?://|www\.)\S+',re.I)


def clean_query(text):
    text = QUERY_PREFIX.sub('',value(text))
    text = QUERY_OPERATOR.sub(' ',text)
    text = QUERY_URL.sub(' ',text)
    text = re.sub(r'(?<!\S)#(?=[0-9a-f]{0,7}\d)[0-9a-f]{4,8}(?=\s|$)',' ',text,flags=re.I)
    text = re.sub(r'(?<!\S)u/trfnthbyehu(?=\s|$)','екатеринбург',text,flags=re.I)
    text = re.sub(r'[<>\[\]\u200b\ufeff]','',text)
    if re.match(r'^с уважением\b',text,re.I) and re.search(r'\bтел\s*:',text,re.I):
        return ''
    return ' '.join(text.split())


def clean_core(conn):
    """Keep the source row while publishing a distinct, unmeasured working phrase."""
    rows = conn.execute("SELECT key,payload,source FROM vector_seo_rows WHERE kind='core'").fetchall()
    for key,raw,source in rows:
        item = json.loads(raw)
        phrase = clean_query(item.get('query'))
        revised_key = keyword(phrase)
        if phrase == item.get('query'):
            continue
        conn.execute('INSERT OR REPLACE INTO vector_seo_rows VALUES (?,?,?,?,?,?,?)',
                     ('core_original',key,'','','',raw,source))
        if revised_key == key:
            item['query'] = phrase
            conn.execute("UPDATE vector_seo_rows SET payload=? WHERE kind='core' AND key=?",(dump(item),key))
            continue
        if revised_key:
            working = dict(query=phrase,group=item.get('group',''),frequencies={})
            conn.execute('INSERT OR IGNORE INTO vector_seo_rows VALUES (?,?,?,?,?,?,?)',
                         ('core',revised_key,'','','',dump(working),source))
            conn.execute('''INSERT OR IGNORE INTO vector_seo_targets(key,url)
                            SELECT ?,url FROM vector_seo_targets WHERE key=?''',(revised_key,key))
            conn.execute('''INSERT OR IGNORE INTO vector_seo_core_edits(key,grp,excluded,manual_target)
                            SELECT ?,grp,excluded,manual_target FROM vector_seo_core_edits WHERE key=?''',(revised_key,key))
        conn.execute("DELETE FROM vector_seo_rows WHERE kind='core' AND key=?",(key,))


def domain(text):
    return value(text).lower().removeprefix('www.')


def checked_url(text, relative=False):
    if not text:
        return ''
    if any(ord(char) < 33 or char == '\\' for char in text):
        raise ValueError('URL содержит недопустимые символы.')
    if relative and text.startswith('/') and not text.startswith('//'):
        return text
    parts = urlsplit(text)
    if parts.scheme in ('http', 'https') and parts.hostname and not (parts.username or parts.password):
        return text
    raise ValueError('Укажите полный URL http(s) или путь страницы от /.') if relative else ValueError('Ожидается полный URL http(s).')


def calendar_day(cell):
    if isinstance(cell, date):
        return cell.isoformat()[:10]
    text = value(cell)
    for fmt in ('%Y-%m-%d', '%d.%m.%Y', '%Y-%m-%d %H:%M:%S', '%d.%m.%Y %H:%M:%S'):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    return ''


def number(cell, *, position=False):
    text = value(cell).replace(' ', '').replace('\u00a0', '')
    if text in ('', '-', '--', '—'):
        return None
    if not re.fullmatch(r'\d+(?:\.0+)?', text):
        raise ValueError('Некорректное число в выгрузке: ' + text[:80])
    result = int(text.split('.')[0])
    if position and result < 1:
        raise ValueError('Позиция должна быть больше нуля.')
    return result


def file_rows(raw, suffix, kind=None):
    if suffix == '.xlsx':
        try:
            with ZipFile(io.BytesIO(raw)) as archive:
                if sum(member.file_size for member in archive.infolist()) > 90_000_000:
                    raise ValueError('Распакованный XLSX слишком большой.')
            book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        except (ValueError, KeyError, OSError) as exc:
            raise ValueError('Не удалось открыть XLSX. ' + str(exc)) from exc
        except Exception as exc:
            raise ValueError('Не удалось открыть XLSX.') from exc
        try:
            yield from (book['Полное СЯ'] if kind=='core' and 'Полное СЯ' in book.sheetnames else book.worksheets[0]).values
        finally:
            book.close()
    else:
        try:
            source = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            source = raw.decode('cp1251')
        first = source.splitlines()[0] if source.splitlines() else ''
        delimiter = max((';', '\t', ','), key=first.count)
        yield from csv.reader(io.StringIO(source), delimiter=delimiter)


def headers(row):
    return [value(item).casefold() for item in row]


def field(row, columns, *aliases):
    return next((row[columns.index(alias)] for alias in aliases
                 if alias in columns and columns.index(alias) < len(row)), '')


def records(kind, rows, scope, owner):
    first = next(rows, ())
    columns = headers(first)
    get = lambda row, *names: value(field(row, columns, *names))
    query_names = ('запрос', 'запросы', 'name', 'query')
    day_names = ('дата', 'date')
    if kind == 'core' and any(label in columns for label in query_names):
        frequency_col = next((name for name in columns if name.startswith(('[частота]', 'частотность'))), 'frequency')
        for row in rows:
            phrase = get(row, *query_names)
            if not phrase:
                continue
            group = get(row, 'group_name', 'группа', 'имя группы')
            frequencies = {}
            region_aliases = {'мск':'Москва','рф':'Россия','екб':'Екатеринбург','мгн':'Магнитогорск','без региона':'Без региона'}
            for i, label in enumerate(columns):
                matched = re.fullmatch(r'(баз\.|фраз\.) (.+)',label)
                if matched and i<len(row):
                    measure = 'широкая' if matched[1]=='баз.' else 'в кавычках'
                    region = region_aliases.get(matched[2],matched[2].capitalize())
                    measured = number(row[i])
                    if measured is not None:
                        frequencies[region+' · '+measure] = measured
                elif ' · ' in label and i<len(row):
                    region, measure = label.rsplit(' · ',1)
                    if measure in ('широкая','в кавычках') and (measured:=number(row[i])) is not None:
                        frequencies[region.capitalize()+' · '+measure] = measured
            yield keyword(phrase), '', '', '', dict(query=phrase, group=group,
                folder=get(row, 'group_folder_path', 'путь группы'), frequency=number(get(row, frequency_col)), frequencies=frequencies,
                target=checked_url(get(row, 'target_url', 'целевой url', 'целевая ссылка', 'предварительный url', 'url'), relative=True),
                frequencySource=frequency_col if frequency_col in columns else '')
        return
    if kind == 'technical' and 'url' in columns and any(name in columns for name in ('check', 'проверка')):
        for row in rows:
            url = get(row, 'url')
            check = get(row, 'check', 'проверка')
            if not url and not check:
                continue
            day = calendar_day(field(row, columns, *day_names))
            state = get(row, 'state', 'статус')
            if not (url and check and day and state):
                raise ValueError('Для каждой технической проверки нужны URL, проверка, статус и дата.')
            url = checked_url(url, relative=True)
            yield url, '', day, check, dict(url=url, check=check, state=state,
                detail=get(row, 'detail', 'подробности'), title=get(row, 'page_title', 'title страницы'),
                description=get(row, 'page_description', 'description страницы'), h1=get(row,'h1'))
        return
    if kind in ('positions', 'serp') and any(name in columns for name in day_names):
        if not any(label in columns for label in query_names) or not any(name in columns for name in ('позиция', 'position')):
            raise ValueError('В таблице нужны запрос, дата и позиция.')
        for row in rows:
            phrase = get(row, *query_names)
            if not phrase:
                continue
            day = calendar_day(field(row, columns, *day_names))
            rank = number(get(row, 'позиция', 'position'), position=True)
            url = checked_url(get(row, 'url', 'посадочная'), relative=kind == 'positions')
            host = get(row, 'домен', 'domain') or (urlsplit(url).hostname if url else '') or (owner if kind == 'positions' else '')
            if not day or not host or (kind == 'serp' and rank is None):
                raise ValueError('Проверьте дату, домен и позицию в выгрузке.')
            data = dict(query=phrase, domain=host, rank=rank, url=url)
            if kind == 'serp':
                data.update(snippetTitle=get(row, 'snippet_title', 'заголовок сниппета'),
                            snippetDescription=get(row, 'snippet_description', 'описание сниппета'))
            yield keyword(phrase), scope, day, domain(host) if kind == 'positions' else str(rank), data
        return
    if kind == 'positions':
        single = any(label in columns for label in query_names)
        dates = first if single else next(rows, ())
        if not any(label in headers(dates) for label in query_names):
            raise ValueError('Не найдена строка отчёта позиций с запросами.')
        host = owner if single else ''
        groups = []
        for i, cell in enumerate(dates):
            if not single and i < len(first) and value(first[i]):
                host = value(first[i])
            day = calendar_day(cell)
            if day and host:
                groups.append((i, day, host))
        if not groups or not any(domain(host) == domain(owner) for _, _, host in groups):
            raise ValueError('В датированных столбцах не найдено обозначение вашего сайта.')
        for row in rows:
            phrase = value(row[0]) if row else ''
            if not phrase:
                continue
            for i, day, host in groups:
                if i >= len(row) or not value(row[i]):
                    continue
                rank = number(row[i], position=True)
                yield keyword(phrase), scope, day, domain(host), dict(query=phrase, domain=host, rank=rank, url='')
        return
    if kind == 'serp' and len(first) >= 3 and value(first[2]) == '1':
        ranks = [(i, int(value(cell))) for i, cell in enumerate(first) if i >= 2 and value(cell).isdigit()]
        for row in rows:
            phrase = value(row[0]) if row else ''
            if not phrase:
                continue
            day = calendar_day(row[1] if len(row) > 1 else '')
            if not day:
                raise ValueError('В снимке выдачи не удалось прочитать дату.')
            for i, rank in ranks:
                host = value(row[i]) if i < len(row) else ''
                if not host or host in ('-', '--', '—'):
                    continue
                url = checked_url(host) if host.startswith(('http://', 'https://')) else ''
                yield keyword(phrase), scope, day, str(rank), dict(query=phrase,
                    domain=urlsplit(url).hostname if url else host, rank=rank, url=url)
        return
    raise ValueError('Заголовки файла не соответствуют выбранному виду выгрузки.')


def init(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS vector_seo_imports(
        id TEXT PRIMARY KEY, kind TEXT, name TEXT, scope TEXT, owner TEXT, imported TEXT, amount INTEGER)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS vector_seo_rows(
        kind TEXT, key TEXT, scope TEXT, day TEXT, entry TEXT, payload TEXT, source TEXT,
        PRIMARY KEY(kind,key,scope,day,entry))''')
    conn.execute('CREATE INDEX IF NOT EXISTS vector_seo_scope ON vector_seo_rows(kind,scope,key,day)')
    conn.execute('CREATE TABLE IF NOT EXISTS vector_seo_targets(key TEXT PRIMARY KEY, url TEXT)')
    conn.execute('CREATE TABLE IF NOT EXISTS vector_seo_favorites(domain TEXT PRIMARY KEY)')


def ingest(conn, obj, now):
    kind = obj.get('kind')
    if kind not in KINDS:
        raise ValueError('Выберите вид выгрузки.')
    name = Path(value(obj.get('name'))).name[:180]
    suffix = Path(name).suffix.lower()
    if suffix not in ('.csv', '.tsv', '.xlsx'):
        raise ValueError('Поддерживаются CSV, TSV и XLSX.')
    scope = ''
    owner = ''
    if kind in ('positions', 'serp'):
        context = [value(obj.get(field))[:100] for field in ('engine', 'region', 'device')]
        if not all(context):
            raise ValueError('Укажите поисковик, регион и устройство.')
        scope = ' / '.join(context)
        owner = value(obj.get('owner'))[:160]
        if kind == 'positions' and not owner:
            raise ValueError('Укажите свой домен или его обозначение в заголовке Топвизора.')
        current = conn.execute('SELECT owner FROM vector_seo_imports WHERE scope=? AND owner<>\'\' LIMIT 1', (scope,)).fetchone()
        if current and owner and domain(current[0]) != domain(owner):
            raise ValueError('Для этого поискового контекста уже используется другое обозначение своего сайта: ' + current[0])
    try:
        raw = base64.b64decode(value(obj.get('content')), validate=True)
    except ValueError as exc:
        raise ValueError('Не удалось прочитать файл.') from exc
    if not 0 < len(raw) <= MAX_FILE:
        raise ValueError('Загрузите файл размером до 8 МБ.')
    source = hashlib.sha256(dump([kind, scope, owner, suffix]).encode() + raw).hexdigest()
    receipt = conn.execute('SELECT amount FROM vector_seo_imports WHERE id=?', (source,)).fetchone()
    if receipt:
        return {'count': receipt[0], 'duplicate': True}
    parsed = {}
    file = file_rows(raw, suffix, kind)
    try:
        for i, row in enumerate(records(kind, file, scope, owner)):
            if i >= 500_000:
                raise ValueError('В файле больше 500 000 наблюдений. Разбейте его по датам или группам.')
            key, context, day, entry, payload = row
            if kind=='core':
                previous=conn.execute("SELECT payload FROM vector_seo_rows WHERE kind='core' AND key=?",(key,)).fetchone()
                if previous:
                    old=json.loads(previous[0])
                    payload={**old,**{k:v for k,v in payload.items() if v not in ('',None,{})},
                             'frequencies':{**old.get('frequencies',{}),**payload.get('frequencies',{})}}
            parsed[(key, context, day, entry)] = dump(payload)
    finally:
        file.close()
    if not parsed:
        raise ValueError('В файле не найдено данных для импорта.')
    conn.executemany('INSERT OR REPLACE INTO vector_seo_rows VALUES (?,?,?,?,?,?,?)',
        ((kind, *key, payload, source) for key, payload in parsed.items()))
    if kind == 'positions':
        conn.executemany('INSERT OR IGNORE INTO vector_seo_rows VALUES (?,?,?,?,?,?,?)',
            (('core', key, '', '', '', dump({'query': json.loads(payload)['query']}), source)
             for (key, _, _, _), payload in parsed.items()))
    conn.execute('INSERT INTO vector_seo_imports VALUES (?,?,?,?,?,?,?)',
                 (source, kind, name, scope, owner, now(), len(parsed)))
    if kind in ('core','positions'):
        import vector_seo_workspace
        vector_seo_workspace.init(conn)
        clean_core(conn)
    return {'count': len(parsed), 'duplicate': False}


def action(ws, obj, now, profile=None):
    if value(obj.get('action')).startswith('workspace-'):
        import vector_seo_workspace
        return vector_seo_workspace.action(ws,obj,now,profile or {})
    with ws.lock, ws.db() as conn:
        init(conn)
        if obj.get('action') == 'import':
            return ingest(conn, obj, now)
        if obj.get('action') == 'assign':
            import vector_seo_workspace
            vector_seo_workspace.init(conn)
            key=keyword(value(obj.get('key')))
            url=checked_url(value(obj.get('url'))[:2000],relative=True)
            current=conn.execute('SELECT url FROM vector_seo_targets WHERE key=?',(key,)).fetchone()
            before=current['url'] if current else ''
            vector_seo_workspace.assign(conn,key,url)
            if before!=url:
                vector_seo_workspace.record_assignments(conn,[dict(key=key,before=before,after=url)],now)
            return {'ok':True}
        if obj.get('action') == 'favorite':
            key = domain(obj.get('domain'))[:160]
            if not key:
                raise ValueError('Укажите домен конкурента.')
            if obj.get('enabled') is True:
                conn.execute('INSERT OR IGNORE INTO vector_seo_favorites VALUES (?)', (key,))
            else:
                conn.execute('DELETE FROM vector_seo_favorites WHERE domain=?', (key,))
            return {'ok': True}
        raise ValueError('Неизвестное действие SEO.')


def competitor_snapshot(conn, scope, requested_day, site, core):
    days = [row[0] for row in conn.execute(
        "SELECT DISTINCT day FROM vector_seo_rows WHERE kind='serp' AND scope=? ORDER BY day DESC", (scope,))]
    day = requested_day if requested_day in days else next(iter(days), '')
    scope_parts = scope.split(' / ', 2)
    region = re.sub(r'\s+\([^)]*\)$', '', scope_parts[1]).strip() if len(scope_parts)>1 else ''
    demand = {row['key']: row['frequencies'].get(region+' · в кавычках')
              for row in core if row['status'] != 'excluded'}
    measured_keys = set()
    sites = defaultdict(dict)
    for row in conn.execute("""SELECT key,payload FROM vector_seo_rows
        WHERE kind='serp' AND scope=? AND day=? ORDER BY CAST(entry AS INTEGER), key""", (scope, day)):
        if row['key'] not in demand:
            continue
        item = json.loads(row['payload'])
        measured_keys.add(row['key'])
        host, rank = domain(item.get('domain')), item.get('rank')
        if not host or not isinstance(rank, int) or rank < 1:
            continue
        urls = sites[host].setdefault(row['key'], {})
        url = item.get('url') or ''
        urls.setdefault(url, dict(query=item['query'], rank=rank, url=url))
    demand_keys = {key for key in measured_keys if demand[key] is not None}
    total_demand = sum(demand[key] for key in demand_keys)
    metrics = {}
    for host, matches in sites.items():
        best = {key:min(item['rank'] for item in hits.values()) for key,hits in matches.items()}
        urls = {url.split('#',1)[0] for hits in matches.values() for url in hits if url}
        top10 = [key for key, rank in best.items() if rank <= 10]
        top3 = [key for key, rank in best.items() if rank <= 3]
        metrics[host] = dict(visible=len(best), top10=len(top10), top3=len(top3), landings=len(urls) if urls else None,
            demand10=sum(demand[key] for key in top10 if key in demand_keys) if not top10 or demand_keys.intersection(top10) else None,
            demand3=sum(demand[key] for key in top3 if key in demand_keys) if not top3 or demand_keys.intersection(top3) else None,
            average=round(sum(best.values())/len(best),1))
    site_rows = sorted((item for hits in sites.get(site, {}).values()
                        for item in hits.values() if item['url'] or len(hits)==1),
                       key=lambda item:(item['rank'],item['query'],item['url']))
    return dict(days=days,day=day,region=region,queryCount=len(measured_keys),demandCount=len(demand_keys),
                totalDemand=total_demand,metrics=metrics,siteRows=site_rows)


def read(ws, args, profile=None):
    get = lambda key: args.get(key, [''])[0]
    with ws.db() as conn:
        init(conn)
        import vector_seo_workspace
        vector_seo_workspace.init(conn)
        if get('view') in vector_seo_workspace.VIEWS:
            view=get('view')
            result=vector_seo_workspace.read(conn,args,view)
            if profile and profile.get('vectorLive') and (view=='texts' or view=='page' and get('documents')=='1'):
                import vector_seo_documents
                vector_seo_documents.attach(profile.get('clientSource'),result,view,get('url'),get('revision'))
            return result
        imports = [dict(row) for row in conn.execute(
            'SELECT * FROM vector_seo_imports ORDER BY rowid DESC LIMIT 50')]
        scopes = [row[0] for row in conn.execute("SELECT DISTINCT scope FROM vector_seo_imports WHERE scope<>'' ORDER BY scope")]
        scope_dates = {}
        if get('view')=='competitors':
            scope_dates = dict(conn.execute(
                "SELECT scope,MAX(day) FROM vector_seo_rows WHERE kind='serp' AND scope<>'' GROUP BY scope ORDER BY MAX(day) DESC,scope"))
            scopes = list(scope_dates)
        scope = get('scope') if get('scope') in scopes else (scopes[0] if scopes else '')
        owner = conn.execute("SELECT owner FROM vector_seo_imports WHERE scope=? AND owner<>'' LIMIT 1", (scope,)).fetchone()
        favorites = [row[0] for row in conn.execute('SELECT domain FROM vector_seo_favorites ORDER BY domain')]
        counts = dict(conn.execute('SELECT kind, COUNT(*) FROM vector_seo_rows GROUP BY kind'))
        query = keyword(get('q'))
        kind = get('view') if get('view') in ('technical', 'core') else 'core'
        selected = keyword(get('keyword'))
        page = min(99999, max(0, int(get('page') or 0)))
        filter_sql = 'WHERE r.kind=? AND (instr(r.key,?) OR instr(coalesce(t.url,\'\'),?))'
        if get('assigned') == '1':
            filter_sql += ' AND t.url IS NOT NULL'
        params = (kind, query, query)
        lookup = ' FROM vector_seo_rows r LEFT JOIN vector_seo_targets t ON t.key=r.key '
        total = conn.execute('SELECT COUNT(*)'+lookup+filter_sql, params).fetchone()[0]
        sql = '''SELECT r.key,r.day,r.payload,t.url,i.name,e.grp FROM vector_seo_rows r
                 LEFT JOIN vector_seo_targets t ON t.key=r.key LEFT JOIN vector_seo_imports i ON i.id=r.source
                 LEFT JOIN vector_seo_core_edits e ON e.key=r.key '''
        def pack(row):
            payload=json.loads(row['payload'])
            if row['grp'] is not None and 'query' in payload:
                payload['group']=row['grp']
            return dict(payload, key=row['key'], day=row['day'], assigned=row['url'] or '', source=row['name'] or '')
        ordering='r.key,r.day DESC,r.entry'
        if kind=='technical':
            field={'url':'r.key','check':"json_extract(r.payload,'$.check')",
                   'state':"json_extract(r.payload,'$.state')",'day':'r.day'}.get(get('sort'))
            if field:
                direction='DESC' if get('order')=='desc' else 'ASC'
                ordering=f"NULLIF({field},'') IS NULL,{field} {direction},r.key,r.day DESC,r.entry"
        rows = [pack(row) for row in conn.execute(sql+filter_sql+' ORDER BY '+ordering+' LIMIT ? OFFSET ?',
                                                 (*params, PAGE_SIZE, page*PAGE_SIZE))]
        if get('assigned') == '1':
            for row in rows:
                metadata = conn.execute(sql+'''WHERE r.kind='technical' AND r.key=?
                    AND (coalesce(json_extract(r.payload,'$.title'),'')<>''
                         OR coalesce(json_extract(r.payload,'$.description'),'')<>''
                         OR coalesce(json_extract(r.payload,'$.h1'),'')<>'')
                    ORDER BY r.day DESC LIMIT 1''',(row['assigned'],)).fetchone()
                if metadata:
                    row['metadata'] = pack(metadata)
        evidence = {}
        map_rows = []
        monitoring = []
        comparison = {}
        view = get('view')
        registry = {}
        if view=='competitors':
            registry={'domains':vector_seo_workspace.source_rows(conn,'competitor'),
                      'client':vector_seo_workspace.source_rows(conn,'client_competitor'),
                      'landings':vector_seo_workspace.source_rows(conn,'landing')}
        if view == 'competitors' and not selected:
            site = domain(get('site'))
            comparison = competitor_snapshot(conn, scope, get('day'), site, vector_seo_workspace.core_rows(conn))
            map_rows = sorted(comparison['metrics'], key=lambda host:
                (-comparison['metrics'][host]['visible'], comparison['metrics'][host]['average'], host))[:100]
        if view == 'positions' and not selected and owner:
            monitoring = [dict(json.loads(row['payload']), assigned=row['url'], day=row['day'],
                previousDay=row['previousDay'], previousRank=row['previousRank']) for row in conn.execute('''
                WITH trail AS (
                    SELECT r.day,r.payload,t.url,
                        ROW_NUMBER() OVER (PARTITION BY r.key ORDER BY r.day DESC) AS point,
                        LEAD(r.day) OVER (PARTITION BY r.key ORDER BY r.day DESC) AS previousDay,
                        LEAD(json_extract(r.payload,'$.rank')) OVER (PARTITION BY r.key ORDER BY r.day DESC) AS previousRank
                    FROM vector_seo_rows r JOIN vector_seo_targets t ON t.key=r.key
                    WHERE r.kind='positions' AND r.scope=? AND r.entry=?
                ) SELECT * FROM trail WHERE point=1 ORDER BY day DESC LIMIT 100''', (scope, domain(owner[0])))]
        if selected:
            record = conn.execute(sql+"WHERE r.kind='core' AND r.key=?", (selected,)).fetchone()
            positions = [pack(row) for row in conn.execute(sql+'''WHERE r.kind='positions' AND r.key=? AND r.scope=?
                AND r.day IN (SELECT DISTINCT day FROM vector_seo_rows WHERE kind='positions' AND key=? AND scope=?
                    ORDER BY day DESC LIMIT 60) ORDER BY r.day DESC,r.entry LIMIT 6000''', (selected, scope, selected, scope))]
            days = [row[0] for row in conn.execute(
                "SELECT DISTINCT day FROM vector_seo_rows WHERE kind='serp' AND key=? AND scope=? ORDER BY day DESC",
                (selected, scope))]
            day = get('day') if get('day') in days else (days[0] if days else '')
            serp = [pack(row) for row in conn.execute(sql+'''WHERE r.kind='serp' AND r.key=? AND r.scope=?
                AND r.day=? ORDER BY CAST(r.entry AS INTEGER)''', (selected, scope, day))]
            query_row = pack(record) if record else {'query': get('keyword')}
            urls = sorted(set(url for url in (query_row.get('assigned'), query_row.get('target'),
                *(r['url'] for r in serp if r.get('url'))) if url))
            # The evidence only uses the most recent recorded instance of each check per exact URL.
            technical = {}
            for url in urls:
                technical[url] = [pack(row) for row in conn.execute(sql+'''WHERE r.kind='technical' AND r.key=?
                    AND r.day=(SELECT MAX(day) FROM vector_seo_rows WHERE kind=r.kind AND key=r.key AND entry=r.entry)
                    ORDER BY r.day DESC LIMIT 40''', (url,))]
            evidence = {'core':query_row,'positions':positions,'serp':serp,'days':days,'day':day,'technical':technical}
        return dict(imports=imports, counts=counts, rows=rows, total=total, page=page, pageSize=PAGE_SIZE,
                    scopes=scopes, scopeDates=scope_dates, scope=scope, owner=owner[0] if owner else '', favorites=favorites, evidence=evidence,
                    mapRows=map_rows, monitoring=monitoring, competitorRegistry=registry, comparison=comparison)
