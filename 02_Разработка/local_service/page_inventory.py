"""Read-only inventory of published HTML on project and known competitor pages."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlparse
from urllib.error import HTTPError
from urllib.request import Request, build_opener
from competitor_audit import check_url, Redirects


def compact(text, limit=180):
    return ' '.join(text.split())[:limit]


class Inventory(HTMLParser):
    def __init__(self):
        super().__init__(); self.headings=[]; self.actions=[]; self.forms=[]; self.sections=[]
        self.description=None
        self.heading_levels=[]
        self.capture=[]; self.form=None; self.ignored=[]; self.title=''; self.excerpts=[]; self.labels={}

    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag in ('script','style','template','noscript'):
            self.ignored.append(tag)
        if self.ignored: return
        if tag=='meta' and (a.get('name') or '').lower()=='description' and self.description is None:
            self.description=' '.join((a.get('content') or '').split())
        if tag in ('title','h1','h2','h3','h4','h5','h6','button','a','label','p'):
            self.capture.append([tag, [], a])
        if tag=='form':
            self.form={'id':compact(a.get('id') or a.get('class') or '',120),'поля':[]};self.forms.append(self.form)
        if self.form is not None and tag in ('input','textarea','select') and a.get('type') not in ('hidden','submit','button'):
            self.form['поля'].append({'тип':a.get('type') or tag,'название':compact(a.get('placeholder') or a.get('aria-label') or a.get('name') or '',100),'id':a.get('id') or '','обязательное':'required' in a})
        if tag=='input' and a.get('type') in ('button','submit'):
            self.actions.append(compact(a.get('value') or a.get('aria-label') or 'Отправить'))

    def handle_data(self,data):
        if self.ignored:return
        for capture in self.capture:capture[1].append(data)

    def handle_endtag(self,tag):
        if self.ignored:
            if self.ignored[-1]==tag:self.ignored.pop()
            return
        if tag=='form':self.form=None
        for i in range(len(self.capture)-1,-1,-1):
            if self.capture[i][0]!=tag:continue
            _,parts,a=self.capture.pop(i);label=compact(' '.join(parts) or a.get('aria-label') or a.get('title') or '')
            if tag in ('h1','h2','h3','h4','h5','h6'):
                text=' '.join(''.join(parts).split())
                if text:self.heading_levels.append((tag.upper(),text))
            if not label:break
            if tag=='title':self.title=' '.join(''.join(parts).split())
            elif tag in ('h1','h2','h3','h4'):self.headings.append(label)
            elif tag=='label' and a.get('for'):self.labels[a['for']]=label
            elif tag=='p' and len(label)>45:self.excerpts.append(label)
            elif tag in ('button','a'):
                href=a.get('href') or ''
                if tag=='button' or href.startswith(('tel:','mailto:','#')) or any(x in (label+' '+href).lower() for x in ('заяв','консульта','связ','заказ','скач','получ','позвон','отправ','contact','callback','request','modal')):
                    self.actions.append(label)
            break


def check_snippet(url, host):
    hosts={host,'www.'+host}
    try:
        check_url(url,hosts)
        with build_opener(Redirects(hosts)).open(Request(url,headers={'Accept':'text/html','User-Agent':'OrchestraProjectAudit/1.0'}),timeout=10) as response:
            if response.headers.get_content_type()!='text/html':
                raise ValueError('Адрес возвращает другой формат вместо HTML.')
            raw=response.read(2000001)
            if len(raw)>2000000:
                raise ValueError('Размер страницы превышает 2 МБ.')
            parser=Inventory()
            parser.feed(raw.decode(response.headers.get_content_charset() or 'utf-8-sig'))
            parser.close()
            if urlparse(response.url).path.rstrip('/')!=urlparse(url).path.rstrip('/'):
                raise ValueError('Страница перенаправляет на другой адрес. Проверьте URL.')
            h1='\n'.join(text for level,text in parser.heading_levels if level=='H1')
            blocks=[f'{level} · {text}' for level,text in parser.heading_levels if level!='H1']
            return dict(title=parser.title,description=parser.description or '',h1=h1,blocks=blocks,
                        state='',finalUrl=response.url)
    except HTTPError as exc:
        if exc.code in (404,410):
            return dict(state=f'Страница недоступна · HTTP {exc.code}',title='',description='',h1='',blocks=[])
        raise ValueError(f'Проверка не завершена · HTTP {exc.code}. Сохранён предыдущий результат.') from exc
    except (OSError,UnicodeError,LookupError) as exc:
        raise ValueError('Сайт не ответил или HTML не удалось прочитать. Сохранён предыдущий результат.') from exc


def inspect(url):
    host=urlparse(url).hostname or '';hosts={host,host[4:] if host.startswith('www.') else 'www.'+host}
    captured=datetime.now(timezone.utc).isoformat(timespec='seconds')
    try:
        check_url(url,hosts)
        with build_opener(Redirects(hosts)).open(Request(url,headers={'User-Agent':'OrchestraProjectAudit/1.0','Accept':'text/html'}),timeout=7) as response:
            if 'text/html' not in response.headers.get('Content-Type',''):raise ValueError('Ответ не HTML')
            raw=response.read(1600001)
            if len(raw)>1600000:raise ValueError('HTML превышает лимит')
            parsed=Inventory();parsed.feed(raw.decode(response.headers.get_content_charset() or 'utf-8',errors='replace'))
            for form in parsed.forms:
                for field in form['поля']:
                    field['название']=field['название'] or parsed.labels.get(field.pop('id',''),'')
                    field.pop('id',None)
                form['поля']=form['поля'][:12]
            return {'URL':response.url,'дата':captured,'состояние':'HTML прочитан','заголовок':parsed.title,'заголовки блоков':list(dict.fromkeys(parsed.headings))[:25],
                    'кнопки и ссылки для действий':list(dict.fromkeys(parsed.actions))[:24], 'формы':parsed.forms[:5],'фрагменты текста':list(dict.fromkeys(parsed.excerpts))[:8],
                    'ограничение':'Статический HTML, без нажатий и отправки форм. Положение, видимость, JS-элементы, успешность отправки и мобильный вид требуют проверки в браузере.'}
    except (OSError,ValueError,UnicodeError) as exc:
        return {'URL':url,'дата':captured,'состояние':'HTML недоступен','причина':str(exc)[:160],'ограничение':'Наличие или отсутствие элементов не установлено.'}


def inspect_pages(urls):
    with ThreadPoolExecutor(max_workers=4) as pool:return list(pool.map(inspect,urls))


def inspect_rendered_pages(urls):
    """Use a local browser when available; return an explicit gap on failure."""
    import json, os, shutil, subprocess
    from pathlib import Path
    captured=datetime.now(timezone.utc).isoformat(timespec='seconds')
    runtime=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node'
    executable=shutil.which('node') or str(runtime/'bin/node')
    module=runtime/'node_modules/playwright'
    limitation='Наблюдения DOM в двух размерах окна без отправки форм и нажатий. Сторонние сетевые ресурсы отключены; внешний вид зависит от их доступности. Визуальная оценка, интерактивные сценарии и успешность отправки требуют отдельного теста.'
    try:
        for url in urls:
            host=urlparse(url).hostname or ''
            check_url(url,{host})
        env=dict(os.environ)
        if module.is_dir():env['ORCHESTRA_PLAYWRIGHT_MODULE']=str(module)
        run=subprocess.run([executable,str(Path(__file__).with_name('page_browser_audit.cjs'))],
                           input=json.dumps(urls),text=True,capture_output=True,timeout=85,env=env,check=True)
        found={row['URL']:row for row in json.loads(run.stdout)}
        results=[]
        for url in urls:
            row=found.get(url,{})
            screens=row.get('экраны',[])
            success=sum(screen.get('состояние')=='Отрисованный DOM прочитан' for screen in screens)
            results.append({'URL':url,'дата':captured,'состояние':'Браузерный осмотр выполнен' if success==2 else 'Браузерный осмотр частичный' if success else 'Браузерный осмотр недоступен',
                            'экраны':screens,'ограничение':limitation})
        return results
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError) as exc:
        return [{'URL':url,'дата':captured,'состояние':'Браузерный осмотр недоступен','причина':str(exc)[:160],'ограничение':limitation} for url in urls]
