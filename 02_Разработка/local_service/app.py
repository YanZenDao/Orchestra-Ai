"""Laptop-only OSR service. No public listener, no LLM calls, no media mirroring."""
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlparse,parse_qs,quote,unquote
from io import BytesIO
from zipfile import ZipFile
import argparse,json,os,sqlite3,hashlib,secrets,threading,time,traceback,sys,subprocess,re,mimetypes,shutil,csv,unicodedata,base64
from datetime import datetime,timezone
from contextlib import contextmanager
import native_plan,indexer,entity_details,project_features,material_files,workflow,competitor_audit,external_reviews,project_library,platform_catalog,lifecycle,generation_bridge,autosave,project_registry,result_model,analytics_findings,rule_engine,approval_plan,testing_plan
from drive import Drive,NotConnected
import local_plan
import openai_generation
import research_pilot,research_delivery,vector_seo,vector_ai,vector_growth

HERE=Path(__file__).resolve().parent
PRODUCT_ROOT=HERE.parents[1]
PROFILE_PATH=Path(os.environ.get('OSR_PROJECT_CONFIG',str(PRODUCT_ROOT/'03_Интеграции/gst.local.json')))
PROFILE=json.loads(PROFILE_PATH.read_text())
rule_engine.RULES=Path(PROFILE.get('rulesPath','__rules_path_not_configured__'))
ROOT=Path(PROFILE['localRoot']).resolve()
SOURCE=Path(PROFILE['frontendAssets']).resolve()
FRONTEND=Path(PROFILE['frontendSource']).resolve()
sys.path.insert(0,str(ROOT/'scripts'));sys.path.insert(0,str(SOURCE/'vendor'))
from extract_gst_mvp_plan import extract as extract_plan
PLAN=PROFILE['planRelativePath']
PLAN_ID=PROFILE['planDriveId']
FOLDERS={'00_Управление','01_Документы_и_договоры','02_Материалы_клиента','03_Сопровождение_и_развитие','05_Аналитика_и_исходники','06_Конкуренты'}
SECTIONS={'account':'Паспорт проекта','work':'Управление развитием','competitors':'Конкуренты','analytics':'Аналитика','results':'Результаты','reports':'Отчётность','commercial':'Документы и финансы','materials':'Материалы клиента'}
SYSTEM_REFERENCES={'ГСТ_Реестр_синхронизации.json','Реестр_синхронизации.csv','ГСТ_Правила_хранения_и_синхронизации.md','ГСТ_Итог_упорядочения_2026-10-20.md'}
STAGES=['Черновик','Одобрено менеджером','В доработках','Согласовано клиентом','В плане реализации','Замер результата','Отложено']
now=lambda:datetime.now(timezone.utc).isoformat()
sha=indexer.sha
def dumps(obj):return json.dumps(obj,ensure_ascii=False,default=str)
def versioned_assets(html):
    # Keep already-open browsers from combining layers from different releases.
    def replace(match):
        path=HERE/match[2]
        return match[1]+'/'+match[2]+'?v='+sha(path.read_bytes())[:16]+'"' if path.is_file() else match[0]
    return re.sub(r'((?:src|href)=")/([A-Za-z0-9_.-]+\.(?:js|css))"',replace,html)

def atomic(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.name+'.osr-tmp');tmp.write_bytes(raw);os.replace(tmp,path)
class Conflict(Exception): pass
class LocalSessionExpired(PermissionError): pass

def render_shell(snapshot):
    """Product-owned UI source; customer snapshots and assets remain external."""
    fonts=''
    family,prefix=('Inter','Inter') if PROFILE.get('researchPilot') else ('Open Sans','OpenSans')
    for weight,name in [(400,'Regular'),(700,'Bold')]:
        p=Path.home()/'Library/Fonts'/(prefix+'-'+name+'.ttf')
        if p.exists():fonts+='@font-face{font-family:"'+family+'";font-style:normal;font-weight:'+str(weight)+';font-display:swap;src:url(data:font/ttf;base64,'+base64.b64encode(p.read_bytes()).decode()+') format("truetype")}\n'
    snapshot=json.loads(dumps(snapshot))
    if not PROFILE.get('researchPilot'):
        snapshot['name']='АО НПЦ ГСТ';snapshot['strategy']['goal']='Формируем решения для развития компании на основе аналитики данных.';snapshot['strategy']['summary']='Расширяем поисковую видимость, развиваем бренд предприятия, усиливаем конкуренцию, увеличиваем трафик, вовлеченность и конверсию.'
    payload=dumps(snapshot).replace('<','\\u003c')
    return (FRONTEND/'dashboard-mvp.template.html').read_text().replace('__FONTS__',fonts).replace('__STYLE__',(FRONTEND/'mvp.css').read_text()+'\n'+(FRONTEND/'ui-polish.css').read_text()).replace('__BRAND_LOGO__',(FRONTEND/'uralmedias.svg').read_text()).replace('__DATA__',payload).replace('__SCRIPT__',(FRONTEND/'mvp.js').read_text())

class Workspace:
    def __init__(self,root,state,origin):
        self.root=Path(root).resolve();self.state=Path(state).resolve();self.state.mkdir(parents=True,exist_ok=True);self.state.chmod(0o700)
        self.dbpath=self.state/'workspace.sqlite';self.drive=Drive(self.state,origin);self.lock=threading.RLock();self.jobs_lock=threading.Lock();self.ai_lock=threading.Lock();self.origin=origin
        self.plan_master=PROFILE.get('planMaster','cloud')
        if self.plan_master not in ('cloud','local'):raise ValueError('Неизвестный источник рабочего плана')
        with self.db() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS kv(key TEXT PRIMARY KEY,value TEXT);
            CREATE TABLE IF NOT EXISTS entity_details(kind TEXT,entity TEXT,data TEXT,version INTEGER DEFAULT 1,updated TEXT,PRIMARY KEY(kind,entity));
            CREATE TABLE IF NOT EXISTS decisions(id TEXT PRIMARY KEY,data TEXT,version INTEGER DEFAULT 1,stage TEXT DEFAULT 'Черновик',updated TEXT);
            CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY,title TEXT,hash TEXT,drive_id TEXT,url TEXT,state TEXT,updated TEXT,error TEXT);
            CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(path UNINDEXED,location UNINDEXED,body,tokenize='unicode61');
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,kind TEXT,state TEXT,data TEXT,result TEXT,created TEXT,updated TEXT);
            CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,kind TEXT,target TEXT,data TEXT,created TEXT);
            CREATE TABLE IF NOT EXISTS drafts(id TEXT PRIMARY KEY,data TEXT,state TEXT,created TEXT);
            CREATE TABLE IF NOT EXISTS threads(id TEXT PRIMARY KEY,section TEXT,title TEXT,entity TEXT,created TEXT);
            CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,thread TEXT,role TEXT,text TEXT,created TEXT);
            CREATE TABLE IF NOT EXISTS pairs(id TEXT PRIMARY KEY,path TEXT,hash TEXT,version TEXT,updated TEXT);
            ''')
            c.execute('PRAGMA journal_mode=WAL')
        self.dbpath.chmod(0o600)
        self.snapshot=json.loads((self.root/'00_Управление/Дашборд_проекта/Данные_дашборда.json').read_text())
        with self.db() as c:
            c.execute("UPDATE jobs SET state='interrupted',updated=? WHERE state='running'",(now(),))
            for d in self.snapshot['decisions']:c.execute('INSERT OR IGNORE INTO decisions(id,data,updated) VALUES(?,?,?)',(d['id'],dumps(d),now()))
            for name in SYSTEM_REFERENCES:c.execute("UPDATE files SET state='system_reference' WHERE path=?",('00_Управление/'+name,))
        self.audit('service','startup',{'mode':'loopback','generationEnabled':bool(PROFILE.get('openai',{}).get('enabled') and openai_generation.key(PROFILE))})
        if self.setting('sourceDecisions') is None:self.set('sourceDecisions',{d['id']:d for d in self.snapshot['decisions']})
        self.merge_plan_sources()
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.dbpath,timeout=30);c.row_factory=sqlite3.Row
        try:yield c;c.commit()
        except: c.rollback();raise
        finally:c.close()
    def audit(self,kind,target,data):
        with self.db() as c:c.execute('INSERT INTO audit(kind,target,data,created) VALUES(?,?,?,?)',(kind,target,dumps(data),now()))
    def setting(self,key,default=None):
        with self.db() as c:r=c.execute('SELECT value FROM kv WHERE key=?',(key,)).fetchone()
        return json.loads(r[0]) if r else default
    def set(self,key,value):
        with self.db() as c:c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',(key,dumps(value)))
    def registry(self):return json.loads((self.root/'Контекст проекта/sync_registry.json').read_text())
    def permitted(self,path):
        p=Path(path)
        if p.is_absolute() or '..' in p.parts or not p.parts or p.parts[0] not in FOLDERS:raise ValueError('Путь вне рабочих папок проекта')
        full=self.root/p
        if not full.resolve().is_relative_to(self.root) or any((self.root/Path(*p.parts[:i])).is_symlink() for i in range(1,len(p.parts)+1)):raise ValueError('Символьные ссылки не обрабатываются')
        return full
    def decisions(self):
        with self.db() as c:rows=c.execute('SELECT * FROM decisions ORDER BY rowid').fetchall()
        return [{**json.loads(r['data']),'version':r['version'],'stage':r['stage'],'updated':r['updated']} for r in rows]
    def decision(self,id):return next((d for d in self.decisions() if d['id']==id),None)
    def save_decision(self,id,obj):
        with self.lock:
            old=self.decision(id)
            if old and obj.get('stage',old['stage'])!=old['stage'] and self.setting('lifecycleMigration'):raise ValueError('Этап меняется через единый маршрут решения')
            if not old:raise ValueError('Решение не найдено')
            if obj.get('version')!=old['version']:raise Conflict('Решение уже изменено. Обновите страницу и сравните правки.')
            allowed={'title','scope','forecast','kpi','priority','direction','problem','goal','effort','dependencies','readiness','note','rationale','tasks'}
            data={k:v for k,v in old.items() if k not in ('version','stage','updated')}
            for k in allowed:
                if k in obj:
                    if not isinstance(obj[k],str) or len(obj[k])>14000:raise ValueError('Недопустимое поле '+k)
                    data[k]=obj[k].strip()
            if 'status' in obj:raise ValueError('Статус меняется действиями в карточке решения')
            if 'priority' in obj and obj['priority'] not in project_features.PRIORITIES:raise ValueError('Выберите приоритет из списка')
            if not data.get('title'):raise ValueError('Нужно название решения')
            if 'analyticsSections' in obj:data['analyticsSections']=self.validate_analytics(obj['analyticsSections'])
            if 'directions' in obj:
                if not isinstance(obj['directions'],list) or not 1<=len(obj['directions'])<=12 or any(not isinstance(v,str) or not 1<=len(v)<=150 for v in obj['directions']):raise ValueError('Выберите направления решения')
                data['directions']=list(dict.fromkeys(obj['directions']));data['direction']=' · '.join(data['directions'])
            stage=obj.get('stage',old['stage'])
            if stage not in STAGES:raise ValueError('Неизвестный этап')
            if stage=='Одобрено менеджером' and stage!=old['stage']:
                if old['stage']!='Черновик':raise ValueError('Этот переход недоступен на текущем этапе')
                if any(not data.get(k) for k in ['scope','forecast','kpi']):raise ValueError('Перед согласованием заполните изменение, прогноз и KPI')
            # Client/execution states are only advanced through the plan workflow.
            if stage in STAGES[2:6] and stage!=old['stage']:raise ValueError('Этот этап меняется через согласование и запись в план')
            with self.db() as c:
                c.execute('UPDATE decisions SET data=?,version=version+1,stage=?,updated=? WHERE id=?',(dumps(data),stage,now(),id))
            self.audit('decision',id,{'before':old,'after':data,'stage':stage});return self.decision(id)
    def validate_analytics(self,value):
        allowed={s['id'] for s in self.snapshot['analytics']['sections']}
        if not isinstance(value,list) or len(value)>len(allowed) or any(not isinstance(v,str) or v not in allowed for v in value):raise ValueError('Неизвестный подраздел аналитики')
        return list(dict.fromkeys(value))
    def create_decision(self,obj,*,growth=None):
        title=str(obj.get('title','')).strip()
        if not title:raise ValueError('Укажите название')
        match=next((d for d in self.decisions() if d['title'].strip().casefold()==title.casefold()),None)
        if match:return {'decision':match,'existing':True}
        id='d-'+secrets.token_hex(6);d={k:str(obj.get(k,''))[:14000] for k in ['title','direction','scope','forecast','kpi','problem','goal','effort','dependencies']};d.update(id=id,priority=obj.get('priority','P2'),clientDecision='Не направлено',readiness='Черновик менеджера',planTasks=[],planTaskIds=[])
        d['analyticsSections']=self.validate_analytics(obj.get('analyticsSections',[]))
        with self.db() as c:
            stamp=now()
            if growth:
                if growth.get('origin'):d['growthOrigin']=growth['origin']
                if growth.get('branch'):
                    d['growthBranch']=growth['branch'];d['growthWorkflow']=True
                d['rationale']=growth['rationale']
                if growth.get('steps'):
                    d['growthSteps']=growth['steps'];d['tasks']='\n'.join(growth['steps'])
                if growth.get('primaryKpi'):d['growthPrimaryKpi']=growth['primaryKpi']
                if growth.get('forecastRange'):d['forecastRange']=growth['forecastRange']
                rng=d.get('forecastRange',{})
                testing={'state':'Не начато','method':d['kpi'],'target':rng.get('base') or d['kpi'],'hypothesis':d['scope'],
                         'forecast':d['forecast'],'forecastRange':rng}
                if rng.get('baseline'):testing['baseline']=rng['baseline']
                c.execute('INSERT INTO entity_details VALUES(?,?,?,?,?)',
                          ('decision',id,dumps({'testing':testing,'materials':[],'briefs':[]}),1,stamp))
            c.execute('INSERT INTO decisions(id,data,updated) VALUES(?,?,?)',(id,dumps(d),stamp))
        self.audit('decision-created',id,{'title':title});return {'decision':self.decision(id),'existing':False}
    def bootstrap(self):
        # Read screens remain usable while a network refresh owns the write lock.
        if self.lock.acquire(blocking=False):
            try:self.merge_plan_sources()
            finally:self.lock.release()
        data=json.loads(dumps(self.snapshot));data['plan']=extract_plan(self.root);data['decisions']=self.decisions()
        if not PROFILE.get('researchPilot'):
            data['name']='АО НПЦ ГСТ';data['strategy']['goal']='Формируем решения для развития компании на основе аналитики данных.';data['strategy']['summary']='Расширяем поисковую видимость, развиваем бренд предприятия, усиливаем конкуренцию, увеличиваем трафик, вовлеченность и конверсию.'
        data['planHash']=sha(self.permitted(PLAN).read_bytes());data['planMaster']=self.plan_master
        data['planLocalPath']=str(self.permitted(PLAN))
        data['accountConfig']=project_features.account(self);data['accountMetrics']=project_features.positions(self);data['contextCatalog']=project_features.context_catalog(self)
        with self.db() as c:details={(r['kind'],r['entity']):json.loads(r['data']) for r in c.execute('SELECT kind,entity,data FROM entity_details')}
        current_tasks={t['id'] for year in data['plan']['years'] for t in year['tasks']}
        historical={}
        for d in data['decisions']:
            for id in d.get('planTaskIds',[]):
                if id not in current_tasks:
                    saved=next((t for t in d.get('planTasks',[]) if t.get('id')==id),{})
                    historical.setdefault(id,{'id':id,'title':saved.get('title') or id})
        for kind,id in details:
            if kind=='task' and id not in current_tasks:historical.setdefault(id,{'id':id,'title':id})
        data['historicalPlanTasks']=historical
        for decision in data['decisions']:
            detail=details.get(('decision',decision['id']),{});decision['workflowStatus']=project_features.workflow_status(decision,detail.get('testing'));decision['materialPreviews']=detail.get('materials',[])[:3]
        with self.db() as c:data['taskTesting']={r['entity']:json.loads(r['data']).get('testing',{}) for r in c.execute("SELECT entity,data FROM entity_details WHERE kind='task'")}
        workflow.enrich(self,data);testing_plan.enrich(data);external_reviews.enrich(self,data);data['approvalDrafts']=approval_plan.records(self);platform_catalog.enrich(self,data);result_model.enrich(self,data);lifecycle.enrich(self,data);project_registry.enrich(self,data);analytics_findings.enrich(self,data)
        if PROFILE.get('researchPilot'):
            research_delivery.enrich(self,data)
        if PROFILE.get('vectorLive'):
            current=vector_growth.stats(self)
            historical=data.get('vectorStudyStats',{})
            data['vectorStudyStats']={k:v+historical.get(k,0) for k,v in current.items()}
        with self.db() as c:files=[dict(r) for r in c.execute('SELECT * FROM files ORDER BY path')];jobs=[dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY created DESC LIMIT 20')]
        known={x['path'] for x in data['files']}
        for f in files:
            if f['path'] not in known:data['files'].append({'title':f['title'],'path':f['path'],'url':f['url'] or '', 'master':'Не определён','group':'Служебные материалы' if f['state']=='system_reference' else 'Входящие материалы','archive':False,'date':f['updated'][:10]})
        with self.db() as c:
            counts=dict(c.execute('SELECT state,count(*) FROM files GROUP BY state').fetchall());chunks=c.execute('SELECT count(*) FROM chunks').fetchone()[0]
        drive_status=self.drive.connection_status()
        ai_status=openai_generation.status(self,PROFILE,now)
        codex_status=openai_generation.codex_status(self,PROFILE)
        vector_status=vector_ai.status(self,PROFILE.get('vectorAI',{})) if PROFILE.get('researchPilot') else None
        return {'project':data,'personal':self.setting('personal',{}),'status':{'mode':'laptop','driveConnected':drive_status['state']=='connected','driveStatus':drive_status,'aiEnabled':ai_status['available'] or codex_status['available'],'openai':ai_status,'codexCli':codex_status,'vectorAI':vector_status,'generationCalls':ai_status['calls']+codex_status['calls'],'modelTokens':ai_status['tokens']+codex_status['tokens'],'indexCounts':counts,'chunks':chunks,'lastRefresh':self.setting('lastRefresh'), 'registryCloudPending':self.setting('registryCloudPending',False)},'files':files,'jobs':jobs,'sections':SECTIONS}
    def search(self,q,section='all'):
        with self.db() as c:
            return indexer.search(c,q,section)
    def open_plan(self):
        path=self.permitted(PLAN)
        if self.plan_master!='local':raise ValueError('Рабочий оригинал плана находится в Google.')
        if not path.is_file():raise ValueError('Локальный XLSM не найден.')
        try:
            result=subprocess.run(['/usr/bin/open','-a','Microsoft Excel',str(path)],capture_output=True,timeout=8)
        except (OSError,subprocess.TimeoutExpired):
            raise ValueError('Не удалось открыть Excel. Откройте локальный XLSM по указанному пути.') from None
        if result.returncode:raise ValueError('Не удалось открыть Excel. Проверьте установку приложения.')
        return {'opened':True,'path':str(path)}
    def refresh_local(self,section='all'):
        normalize=lambda s:unicodedata.normalize('NFC',s)
        reg={normalize(p['localPath']):p for p in self.registry()['pairs']};changed=0;unchanged=0;seen=set();errors=[]
        # macOS commonly exposes decomposed Cyrillic й/ё. It is one file,
        # not a second incoming document or a remote rename.
        with self.db() as c:
            for row in c.execute('SELECT path FROM files').fetchall():
                old=row['path'];canonical=normalize(old)
                if old==canonical:continue
                exists=c.execute('SELECT path FROM files WHERE path=?',(canonical,)).fetchone()
                if exists:c.execute('DELETE FROM chunks WHERE path=?',(old,));c.execute('DELETE FROM files WHERE path=?',(old,))
                else:c.execute('UPDATE files SET path=? WHERE path=?',(canonical,old));c.execute('UPDATE chunks SET path=? WHERE path=?',(canonical,old))
        section_roots={'analytics':{'05_Аналитика_и_исходники'},'competitors':{'06_Конкуренты'},'results':{'03_Сопровождение_и_развитие'},'commercial':{'01_Документы_и_договоры'},'materials':{'02_Материалы_клиента'},'work':{'00_Управление'},'account':{'00_Управление'},'reports':{'03_Сопровождение_и_развитие'}}
        roots=section_roots.get(section,FOLDERS)
        for folder in sorted(roots):
            for path in sorted((self.root/folder).rglob('*')):
                if not path.is_file() or path.is_symlink() or path.suffix.lower() not in indexer.EXT or path.name.startswith(('~$','.')):continue
                rel=normalize(str(path.relative_to(self.root)))
                if '/Дашборд_проекта/' in rel or any(x in path.parts for x in ['База знаний 3','90_Резервные_копии','99_Архив']):continue
                try:self.permitted(rel)
                except ValueError:continue
                seen.add(rel);pair=reg.get(rel,{})
                if path.stat().st_size>40*1024*1024:continue
                digest=sha(path.read_bytes())
                with self.db() as c:old=c.execute('SELECT * FROM files WHERE path=?',(rel,)).fetchone()
                if old and old['hash']==digest and old['state']!='index_error':
                    if pair:
                        with self.db() as c:c.execute("UPDATE files SET drive_id=?,url=?,state=CASE WHEN state='inbox' THEN 'registered' ELSE state END WHERE path=?",(pair.get('driveId'),pair.get('driveUrl'),rel))
                    unchanged+=1;continue
                state='registered' if pair else ('system_reference' if rel.startswith('00_Управление/') and Path(rel).name in SYSTEM_REFERENCES else 'inbox');error='';pieces=[]
                try:
                    for loc,text in indexer.extract(path):
                        pieces.extend((rel,loc,chunk) for chunk in indexer.chunks(text))
                    if not pieces:state='needs_ocr' if path.suffix.lower()=='.pdf' else 'empty'
                except Exception as e:state='index_error';error=type(e).__name__;errors.append({'path':rel,'error':error})
                with self.db() as c:
                    c.execute('INSERT OR REPLACE INTO files VALUES(?,?,?,?,?,?,?,?)',(rel,path.name,digest,pair.get('driveId'),pair.get('driveUrl'),state,now(),error))
                    c.execute('DELETE FROM chunks WHERE path=?',(rel,));c.executemany('INSERT INTO chunks VALUES(?,?,?)',pieces)
                changed+=1
        # Missing files stay visible for review; never propagate deletion.
        with self.db() as c:
            for r in c.execute('SELECT path,state FROM files').fetchall():
                if r['state'] in ('cloud_inbox','system_reference'):continue
                if r[0].split('/')[0] in roots and r[0] not in seen and not (self.root/r[0]).exists():c.execute("UPDATE files SET state='missing_local' WHERE path=?",(r[0],))
        return {'indexedChanged':changed,'unchanged':unchanged,'errors':errors,'tokens':0}
    def merge_plan_sources(self):
        """Field-wise merge of refreshed cloud-master projection and LK drafts."""
        with self.lock:
            raw=self.permitted(PLAN).read_bytes();digest=sha(raw)
            if self.setting('planSourceHash')==digest:return
            import openpyxl,warnings
            with warnings.catch_warnings():warnings.simplefilter('ignore');w=openpyxl.load_workbook(BytesIO(raw),data_only=True)
            s=w['Доработки'];previous=self.setting('sourceDecisions',{});next_sources={};decisions=self.decisions();conflicts=[]
            keys=['priority','direction','title','scope','forecast','kpi','existingPlan','changeType','sourceUrl','clientDecision','clientComment','next','readiness','materialTitle']
            for row in range(2,s.max_row+1):
                vals=[str(s.cell(row,c).value or '').strip() for c in range(1,15)]
                if not vals[2] or not vals[0].startswith(('P','Р','Выс','Сре','Низ')):continue
                incoming=dict(zip(keys,vals));incoming['row']=row;incoming['sourceUrl']=s.cell(row,9).hyperlink.target if s.cell(row,9).hyperlink else '';incoming['materialUrl']=s.cell(row,14).hyperlink.target if s.cell(row,14).hyperlink else ''
                d=next((d for d in decisions if d['title']==incoming['title']),None) or next((d for d in decisions if d.get('row')==row),None)
                if not d:
                    id='d-'+sha(incoming['title'].encode())[:12];incoming.update(id=id,planTasks=[],planTaskIds=[])
                    with self.db() as c:c.execute('INSERT OR IGNORE INTO decisions(id,data,updated) VALUES(?,?,?)',(id,dumps(incoming),now()))
                    next_sources[id]=incoming;continue
                id=d['id'];base=previous.get(id,d);data={k:v for k,v in d.items() if k not in ('version','stage','updated')};changed=False
                for k,v in incoming.items():
                    before=base.get(k)
                    if v==before:continue
                    if data.get(k)==before or k in ('clientDecision','clientComment','row'):
                        data[k]=v;changed=True
                    elif data.get(k)!=v:conflicts.append({'decision':id,'field':k,'local':data.get(k),'source':v})
                if changed:
                    with self.db() as c:c.execute('UPDATE decisions SET data=?,version=version+1,updated=? WHERE id=?',(dumps(data),now(),id))
                next_sources[id]={**base,**incoming}
            self.set('sourceDecisions',next_sources);self.set('planSourceHash',digest)
            if conflicts:self.set('decisionSourceConflicts',conflicts);self.audit('decision-source-conflict','plan',conflicts)
    def backup(self,label,raw):
        p=self.state/'versions'/(datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+label+'-'+sha(raw)[:12]+'.bin');atomic(p,raw);return str(p)
    def baseline(self,pair):
        with self.db() as c:r=c.execute('SELECT hash FROM pairs WHERE id=?',(pair['driveId'],)).fetchone()
        return r[0] if r else pair.get('baselineRemoteSha256')
    def register_file(self,rel):
        with self.lock:
            path=self.permitted(rel)
            with self.db() as c:row=c.execute('SELECT * FROM files WHERE path=?',(rel,)).fetchone()
            if not row or row['state'] not in ('inbox','cloud_inbox'):raise ValueError('Файл не находится во входящих')
            if not self.drive.configured():raise NotConnected('Сначала подключите Google Drive')
            if path.suffix.lower() not in indexer.EXT:raise ValueError('Этот формат не включён в рабочее зеркало')
            reg=self.registry()
            if row['drive_id']:
                meta,_=self.drive.metadata(row['drive_id'])
                if meta.get('mimeType','').startswith('application/vnd.google-apps.'):raise ValueError('Нативный Google-документ требует отдельного экспорта; Office-файлом не заменяется')
                raw=self.drive.download(row['drive_id'])
                if path.exists() and sha(path.read_bytes())!=sha(raw):self.backup('register-conflict-cloud',raw);raise Conflict('В этой папке уже есть другая локальная версия. Автоматическая замена остановлена.')
                if len(raw)>40*1024*1024:raise ValueError('Файл больше 40 МБ — нужна отдельная загрузка')
                atomic(path,raw);master='cloud'
            else:
                raw=path.read_bytes()
                if len(raw)>40*1024*1024:raise ValueError('Файл больше 40 МБ — нужна отдельная загрузка')
                parent=reg['cloudRootId']
                for name in Path(rel).parts[:-1]:parent=self.drive.folder(parent,name)
                if any(f['name']==path.name for f in self.drive.children(parent)):raise Conflict('В облаке уже есть одноимённый файл. Обновите облачный каталог и сверьте версии.')
                meta=self.drive.create_file(parent,path.name,raw);master='local'
            pair={'localPath':rel,'driveId':meta['id'],'driveUrl':'https://drive.google.com/file/d/'+meta['id']+'/view','master':master,'drivePath':'ГСТ/'+rel}
            self.capture_registry_baselines();reg['pairs'].append(pair);atomic(self.root/'Контекст проекта/sync_registry.json',(dumps(reg)+'\n').encode());self.verified(pair,raw,meta)
            with self.db() as c:c.execute("UPDATE files SET drive_id=?,url=?,state='registered',updated=? WHERE path=?",(pair['driveId'],pair['driveUrl'],now(),rel))
            self.refresh_local();self.flush_registry();self.audit('file-registered',rel,{'driveId':meta['id'],'master':master});return {'saved':True,'verified':True,'url':pair['driveUrl']}
    def capture_registry_baselines(self):
        for rel in ['Контекст проекта/sync_registry.json','00_Управление/Реестр_синхронизации.csv']:
            key='registryBase:'+rel
            if self.setting(key) is None:self.set(key,sha((self.root/rel).read_bytes()))
    def flush_registry(self):
        if not self.setting('registryCloudPending'):return
        try:
            for rel,id in [('Контекст проекта/sync_registry.json','1vJ_jn-OD4T1hiqy3LmciMgP391WOWXDE'),('00_Управление/Реестр_синхронизации.csv','1TZh44yferS_dT23PCOPQUzaarFgomny9')]:
                local=(self.root/rel).read_bytes();meta,etag=self.drive.metadata(id);remote=self.drive.download(id)
                if sha(remote)==sha(local):self.set('registryBase:'+rel,sha(local));continue
                if sha(remote)!=self.setting('registryBase:'+rel):raise Conflict('Облачный реестр изменён отдельно. Требуется объединение реестров; рабочие документы не откатываются.')
                self.backup('registry-before-upload',remote);self.drive.update(id,local,etag);self.set('registryBase:'+rel,sha(local))
            self.set('registryCloudPending',False)
        except Exception as e:self.audit('registry-sync-pending','registry',{'reason':str(e)});self.set('registryCloudPending',True)
    def verified(self,pair,raw,meta):
        self.capture_registry_baselines()
        digest=sha(raw);reg=self.registry()
        for p in reg['pairs']:
            if p['driveId']==pair['driveId']:
                p.update(baselineLocalSha256=digest,baselineRemoteSha256=digest,bytes=len(raw),state='equal_verified',remoteModified=meta.get('modifiedTime'),verifiedAt=now())
        atomic(self.root/'Контекст проекта/sync_registry.json',(dumps(reg)+'\n').encode())
        path=self.root/'00_Управление/Реестр_синхронизации.csv'
        from io import StringIO
        buf=StringIO();w=csv.writer(buf,delimiter=';',lineterminator='\r\n');w.writerow(['Локальный и облачный относительный путь','Оригинал','Drive URL','Drive ID','SHA-256','Побайтовая проверка','Проверка структуры','Статус'])
        for p in reg['pairs']:w.writerow([p['localPath'],p.get('master'),p.get('driveUrl'),p['driveId'],p.get('baselineLocalSha256'),p.get('verifiedAt'),p.get('structureVerifiedAt'),p.get('state')])
        atomic(path,('\ufeff'+buf.getvalue()).encode())
        with self.db() as c:c.execute('INSERT OR REPLACE INTO pairs VALUES(?,?,?,?,?)',(pair['driveId'],pair['localPath'],digest,str(meta.get('version','')),now()))
        self.set('registryCloudPending',True)
    def refresh_cloud(self,section='all'):
        if not self.drive.configured():raise NotConnected('Google Drive не подключён. Локальные данные можно обновлять отдельно.')
        report=[];pairs=self.registry()['pairs'];scope={'work':'00_Управление','account':'00_Управление','competitors':'06_Конкуренты','analytics':'05_Аналитика_и_исходники','commercial':'01_Документы_и_договоры','materials':'02_Материалы_клиента','results':'03_Сопровождение_и_развитие','reports':'03_Сопровождение_и_развитие'}.get(section)
        for pair in pairs:
            rel=pair['localPath']
            if self.plan_master=='local' and (pair['driveId']==PLAN_ID or rel==PLAN):continue
            if rel.split('/')[0] not in FOLDERS or (scope and not rel.startswith(scope+'/')) or '/Дашборд_проекта/' in rel:continue
            path=self.permitted(rel)
            if path.suffix.lower() not in indexer.EXT:continue
            meta,etag=self.drive.metadata(pair['driveId'],with_etag=False)
            if meta.get('trashed'):report.append({'path':rel,'state':'removed_remote_review'});continue
            if meta.get('mimeType','').startswith('application/vnd.google-apps.'):report.append({'path':rel,'state':'native_document_manual'});continue
            if int(meta.get('size',0))>40*1024*1024:continue
            with self.db() as c:known=c.execute('SELECT * FROM pairs WHERE id=?',(pair['driveId'],)).fetchone()
            same_version=known and known['version']==str(meta.get('version',''))
            local=path.read_bytes() if path.exists() else None;base=self.baseline(pair)
            if same_version and local is not None and sha(local)==base:continue
            strong_ids={PLAN_ID,'1BDZYpNuM6X485DkXg4SXa9KXUb53ZoXt','1zEqWCv1ogU7JZFgpMrplnVSwFxBGfIlT','1gaWRj-N_JPq8UWrff1vLHbQr5_Cw3YXG'}
            if local is not None and sha(local)==base and meta.get('md5Checksum')==hashlib.md5(local).hexdigest() and pair['driveId'] not in strong_ids:
                with self.db() as c:c.execute('INSERT OR REPLACE INTO pairs VALUES(?,?,?,?,?)',(pair['driveId'],rel,base,str(meta.get('version','')),now()))
                report.append({'path':rel,'state':'unchanged_checksum'});continue
            remote=self.drive.download(pair['driveId']);rh=sha(remote);lh=sha(local) if local is not None else None
            if lh==rh:self.verified(pair,remote,meta);report.append({'path':rel,'state':'equal_verified'});continue
            if lh is None or (lh==base and pair.get('master')=='cloud'):
                if local:self.backup('local-before-download',local)
                atomic(path,remote);self.verified(pair,remote,meta);report.append({'path':rel,'state':'downloaded'})
            elif rh==base and pair.get('master')=='local':
                current,etag=self.drive.metadata(pair['driveId'])
                if str(current.get('version'))!=str(meta.get('version')):report.append({'path':rel,'state':'conflict'});continue
                self.backup('cloud-before-upload',remote);updated=self.drive.update(pair['driveId'],local,etag);self.verified(pair,local,updated);report.append({'path':rel,'state':'uploaded'})
            else:
                if local:self.backup('conflict-local',local)
                self.backup('conflict-remote',remote);report.append({'path':rel,'state':'conflict'})
        # Discover new cloud documents without downloading media or guessing their master.
        knownids={p['driveId']:p for p in pairs};queue=[(self.registry()['cloudRootId'],'')];new=0
        while queue:
            fid,prefix=queue.pop()
            for f in self.drive.children(fid):
                rel=prefix+unicodedata.normalize('NFC',f['name']);top=rel.split('/')[0]
                if top not in FOLDERS:continue
                if top=='00_Управление' and f['name'] in SYSTEM_REFERENCES:continue
                if f['name'].startswith('_ОСР_'):continue
                if scope and top!=scope:continue
                if f['mimeType']=='application/vnd.google-apps.folder':queue.append((f['id'],rel+'/'));continue
                if f['id'] in knownids:
                    old=knownids[f['id']]['localPath']
                    if unicodedata.normalize('NFC',old)!=rel:report.append({'path':old,'newCloudPath':rel,'state':'moved_remote_review'})
                    continue
                if Path(rel).suffix.lower() not in indexer.EXT:continue
                try:self.permitted(rel)
                except ValueError:continue
                with self.db() as c:
                    old=c.execute('SELECT path FROM files WHERE drive_id=?',(f['id'],)).fetchone()
                    if not old:
                        samepath=c.execute('SELECT * FROM files WHERE path=?',(rel,)).fetchone()
                        if samepath and not samepath['drive_id']:
                            c.execute("UPDATE files SET drive_id=?,url=?,state='cloud_inbox',updated=? WHERE path=?",(f['id'],'https://drive.google.com/file/d/'+f['id']+'/view',now(),rel));new+=1
                        elif not samepath:
                            c.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?,?)',(rel,f['name'],'',f['id'],'https://drive.google.com/file/d/'+f['id']+'/view','cloud_inbox',now(),''));new+=1
        self.flush_registry();return {'files':report,'newCloudFiles':new,'tokens':0}
    def rebuild(self,section):
        # Source extractors are deterministic and retain existing semantic limitations.
        next_snapshot=json.loads(dumps(self.snapshot))
        scripts=[]
        if section in ('all','analytics'):scripts.append(('analytics','extract_gst_mvp_analytics.py'))
        if section in ('all','competitors','results','reports','commercial','materials'):scripts.append(('research','extract_gst_mvp_research.py'))
        result=[]
        for key,script in scripts:
            p=subprocess.run([sys.executable,str(self.root/'scripts'/script)],cwd=self.root,capture_output=True,text=True,timeout=240)
            if p.returncode:result.append({'section':key,'state':'extract_failed','message':p.stderr[-450:]});continue
            f=self.root/'tmp/gst_mvp_20261025'/(key+'.json')
            if f.exists():next_snapshot[key]=json.loads(f.read_text());result.append({'section':key,'state':'updated'})
        analytics_findings.commit_snapshot(self,next_snapshot,now);return result
    def start_refresh(self,source,section):
        if source not in ('local','cloud','both') or section not in (*SECTIONS,'all'):raise ValueError('Недопустимый источник или раздел')
        return self.job('refresh',{'source':source,'section':section},lambda:self.refresh(source,section))
    def refresh(self,source,section):
        result={}
        with self.lock:
            if source in ('cloud','both'):
                try:result['cloud']=self.refresh_cloud(section)
                except NotConnected as e:result['cloud']={'state':'not_connected','message':str(e)}
            if source in ('local','both'):result['local']=self.refresh_local(section)
            if source in ('cloud','both') and result.get('cloud',{}).get('state')!='not_connected':result['local']=self.refresh_local(section)
            if result.get('local',{}).get('indexedChanged'):result['derived']=self.rebuild(section)
            self.set('lastRefresh',{'at':now(),**result})
        return result
    def job(self,kind,data,fn):
        if not self.jobs_lock.acquire(blocking=False):raise Conflict('Другая операция уже выполняется. Дождитесь её завершения.')
        id='job-'+secrets.token_hex(6)
        with self.db() as c:c.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)',(id,kind,'running',dumps(data),'{}',now(),now()))
        def run():
            try:
                result=fn();state='done'
                if result.get('cloud',{}).get('state')=='not_connected' or any(f.get('state')=='conflict' for f in result.get('cloud',{}).get('files',[])) or result.get('local',{}).get('errors') or any(d.get('state')=='extract_failed' for d in result.get('derived',[])):state='partial'
            except Exception as e:result={'error':str(e)};state='failed'
            finally:
                with self.db() as c:c.execute('UPDATE jobs SET state=?,result=?,updated=? WHERE id=?',(state,dumps(result),now(),id))
                self.jobs_lock.release()
        threading.Thread(target=run,daemon=True).start();return {'jobId':id}
    def plan_preview(self,obj):
        raw=self.permitted(PLAN).read_bytes();base=sha(raw);kind=obj.get('kind','edit');values={};sheet=obj.get('year','2026');existing=None
        if self.setting('lifecycleMigration') and kind!='edit':raise ValueError('Используйте единый маршрут решения: требуется согласование и явная связь с мероприятием. XLSM не изменён.')
        if obj.get('expectedPlanHash') and obj['expectedPlanHash']!=base:raise Conflict('План изменился после открытия карточки. Обновите страницу и сравните изменения.')
        if kind=='edit':
            plan=extract_plan(self.root);task=next((t for y in plan['years'] for t in y['tasks'] if t['id']==obj.get('taskId')),None)
            if not task:raise ValueError('Мероприятие не найдено')
            sheet=task['year'];fields={'title':'B','status':'C','source':'D','description':'F'}
            for key,col in fields.items():
                if key in obj.get('fields',{}):values[col+str(task['row'])]=str(obj['fields'][key])
            if not values or not str(obj['fields'].get('title',task['title'])).strip():raise ValueError('Пустое мероприятие')
            if self.plan_master=='local':
                pending=local_plan.pending(self)
                if pending:
                    saved=json.loads(pending['data'])
                    if saved.get('request',{}).get('taskId')==task['id']:
                        return {'draftId':pending['id'],**saved,'similar':[],'cloudConnected':False,'action':'Завершить локальное сохранение','before':task}
                    raise Conflict('В плане есть незавершённое сохранение. Сначала откройте и повторите его.')
        elif kind=='decision':
            d=self.decision(obj.get('decisionId'));sheet='Доработки'
            if not d or d['stage'] not in STAGES[1:6]:raise ValueError('Сначала одобрите решение как менеджер')
            obj['decisionVersion']=d['version']
            import openpyxl,warnings
            with warnings.catch_warnings():warnings.simplefilter('ignore');w=openpyxl.load_workbook(BytesIO(raw),data_only=True)
            s=w[sheet];rows=[r for r in range(2,s.max_row+1) if str(s.cell(r,1).value or '').startswith(('P','Р','Выс','Сре','Низ')) and s.cell(r,3).value]
            match=next((r for r in rows if str(s.cell(r,3).value).strip().casefold()==d['title'].strip().casefold()),None)
            if d.get('row') in rows:match=d['row']
            if obj.get('existingQueueRow'):
                if obj['existingQueueRow'] not in rows:raise ValueError('Выбранное предложение не найдено')
                match=obj['existingQueueRow']
            if match:existing={'row':match,'title':str(s.cell(match,3).value)}
            row=match or max(rows,default=1)+1
            vals=[d.get('priority','P2'),d.get('direction',''),d['title'],d.get('scope',''),d.get('forecast',''),d.get('kpi',''),d.get('existingPlan',''),'Уточнение' if match else 'Новое предложение',d.get('sourceUrl',''),'Предложено','','Согласовать с клиентом',d.get('readiness',''),d.get('materialUrl','')]
            if not match:values={chr(65+i)+str(row):v for i,v in enumerate(vals)}
            # Existing proposals are linked, never blindly replaced.
            obj['queueRow']=row
        elif kind in ('client_approval','execution','measure'):
            d=self.decision(obj.get('decisionId'))
            if not d or not d.get('row'):raise ValueError('Сначала свяжите решение с листом «Доработки»')
            obj['decisionVersion']=d['version']
            row=d['row'];sheet='Доработки'
            if kind=='client_approval':
                proof=str(obj.get('confirmation','')).strip()
                if d['stage']!='В доработках' or len(proof)<8:raise ValueError('Нужно основание фактического согласования клиента: дата и ссылка или комментарий')
                values={'J'+str(row):'Согласовано','K'+str(row):proof};obj['nextStage']='Согласовано клиентом'
            elif kind=='execution':
                if d['stage']!='Согласовано клиентом':raise ValueError('Нет зафиксированного согласования клиента')
                plan=extract_plan(self.root);tasks=next(y['tasks'] for y in plan['years'] if y['year']=='2026')
                matched=next((t for t in tasks if t['id'] in d.get('planTaskIds',[]) or t['title'].strip().casefold()==d['title'].strip().casefold()),None)
                if matched:obj['executionTask']=matched;obj['nextStage']='В плане реализации'
                else:
                    import openpyxl,warnings
                    with warnings.catch_warnings():warnings.simplefilter('ignore');w=openpyxl.load_workbook(BytesIO(raw),data_only=True)
                    row=w['2026'].max_row+1;sheet='2026';seq=max(t['sequence'] for t in tasks)+1
                    values={'A'+str(row):seq,'B'+str(row):d['title'],'C'+str(row):'Запланировано','D'+str(row):'Согласованное решение ЛК','F'+str(row):d.get('scope','')+'\nПроверка: '+d.get('kpi','')}
                    obj['executionTask']={'id':'plan-2026-'+str(row),'row':row,'year':'2026','title':d['title']};obj['nextStage']='В плане реализации'
            else:
                if d['stage']!='В плане реализации':raise ValueError('Решение ещё не включено в реализацию')
                obj['nextStage']='Замер результата';values={}
        else:raise ValueError('Неизвестная операция')
        updated=native_plan.patch(raw,sheet,values,append=kind=='decision' and not existing) if values else raw
        id='draft-'+secrets.token_hex(8);data={'request':obj,'base':base,'sheet':sheet,'values':values,'existing':existing,'afterHash':sha(updated),'planMaster':self.plan_master}
        self.backup('plan-preview-base',raw)
        with self.db() as c:c.execute('INSERT INTO drafts VALUES(?,?,?,?)',(id,dumps(data),'preview',now()))
        similar=[]
        if kind=='decision' and not existing:
            words=lambda t:{x[:7] for x in re.findall(r'[а-яa-z0-9]+',t.casefold()) if len(x)>3}
            dw=words(d['title']+' '+d.get('scope',''))
            for other in self.decisions():
                if other['id']==d['id'] or not other.get('row'):continue
                ow=words(other['title']+' '+other.get('scope',''));score=len(dw&ow)/max(1,len(dw|ow))
                if score>=.15:similar.append({'title':other['title'],'row':other['row'],'score':round(score,2)})
            similar=sorted(similar,key=lambda x:-x['score'])[:5]
        action='Связать существующее предложение' if existing else 'Сохранить в локальный план' if self.plan_master=='local' else 'Сохранить в облачный план'
        return {'draftId':id,**data,'similar':similar,'cloudConnected':self.drive.configured(),'action':action,'before':task if kind=='edit' else None}
    def plan_commit(self,id):
        with self.lock:
            with self.db() as c:r=c.execute('SELECT * FROM drafts WHERE id=?',(id,)).fetchone()
            if not r:raise ValueError('Черновик не найден')
            if r['state']=='done':return {'state':'done','idempotent':True}
            d=json.loads(r['data']);request=d['request']
            if self.setting('lifecycleMigration') and request.get('kind')!='edit':raise ValueError('Прежний черновик маршрута устарел. Откройте решение; XLSM не изменён.')
            if d.get('planMaster','cloud')!=self.plan_master:raise Conflict('Источник плана изменился. Подготовьте предпросмотр заново.')
            if request.get('decisionVersion') and self.decision(request['decisionId'])['version']!=request['decisionVersion']:raise Conflict('Решение изменилось после предварительного просмотра. Подготовьте запись заново.')
            if self.plan_master=='local':
                if request['kind']!='edit':raise ValueError('Для нового мероприятия откройте согласованное решение.')
                local_plan.write(self,self.permitted(PLAN),id,r['state'],d['base'],d['afterHash'],lambda raw:native_plan.patch(raw,d['sheet'],d['values']),Conflict)
                with self.db() as c:
                    c.execute("UPDATE drafts SET state='done' WHERE id=?",(id,))
                    c.execute('INSERT INTO audit(kind,target,data,created) VALUES(?,?,?,?)',('local-plan-write-verified',id,dumps({'hash':d['afterHash'],'sheet':d['sheet']}),now()))
                return {'state':'done','verified':True,'hash':d['afterHash'],'message':'Локальный план сохранён и проверен.'}
            local=self.permitted(PLAN).read_bytes()
            if sha(local)!=d['base']:raise Conflict('Локальный план изменился после просмотра. Подготовьте запись заново.')
            if d.get('existing'):
                # Linking is a local relationship; does not change the client's proposal decision.
                self.link_queue(request['decisionId'],d['existing']['row'])
                with self.db() as c:c.execute("UPDATE drafts SET state='done' WHERE id=?",(id,))
                return {'state':'linked','row':d['existing']['row'],'planChanged':False}
            if not d['values'] and request.get('nextStage'):
                self.advance_decision(request)
                with self.db() as c:c.execute("UPDATE drafts SET state='done' WHERE id=?",(id,))
                return {'state':'linked','planChanged':False}
            if not self.drive.configured():
                with self.db() as c:c.execute("UPDATE drafts SET state='waiting_drive' WHERE id=?",(id,))
                return {'state':'waiting_drive','message':'Правка сохранена в очереди. Облачный и локальный план пока не изменены.'}
            pair=next(p for p in self.registry()['pairs'] if p['driveId']==PLAN_ID)
            meta,etag=self.drive.metadata(PLAN_ID);remote=self.drive.download(PLAN_ID)
            if sha(remote)!=d['base']:
                self.backup('plan-conflict-cloud',remote);self.backup('plan-conflict-local',local)
                raise Conflict('Облачный план изменился. Обе версии сохранены, замена остановлена.')
            updated=native_plan.patch(remote,d['sheet'],d['values'],append=request['kind']=='decision')
            self.backup('plan-before-save',remote);self.audit('plan-write-start',id,{'base':sha(remote),'after':sha(updated)})
            fresh=self.drive.update(PLAN_ID,updated,etag)
            atomic(self.permitted(PLAN),updated);self.verified(pair,updated,fresh)
            self.flush_registry()
            if request['kind']=='decision':self.link_queue(request['decisionId'],request['queueRow'])
            if request.get('nextStage'):self.advance_decision(request)
            with self.db() as c:c.execute("UPDATE drafts SET state='done' WHERE id=?",(id,))
            self.audit('plan-write-verified',id,{'hash':sha(updated),'sheet':d['sheet']});return {'state':'done','verified':True,'hash':sha(updated)}
    def advance_decision(self,request):
        id=request['decisionId'];d=self.decision(id);stage=request['nextStage']
        data={k:v for k,v in d.items() if k not in ('version','stage','updated')}
        if request['kind']=='client_approval':data['clientDecision']='Согласовано';data['clientComment']=request['confirmation']
        if request.get('executionTask'):
            task=request['executionTask'];data['planTaskIds']=list(dict.fromkeys(data.get('planTaskIds',[])+[task['id']]))
            if not any(t['id']==task['id'] for t in data.get('planTasks',[])):data.setdefault('planTasks',[]).append(task)
        with self.db() as c:c.execute('UPDATE decisions SET data=?,stage=?,version=version+1,updated=? WHERE id=?',(dumps(data),stage,now(),id))
        self.audit('approval-stage',id,{'stage':stage,'confirmation':request.get('confirmation')})
    def link_queue(self,id,row):
        d=self.decision(id)
        if not d:raise ValueError('Решение не найдено')
        d['row']=row;data={k:v for k,v in d.items() if k not in ('version','stage','updated')}
        with self.db() as c:c.execute("UPDATE decisions SET data=?,stage='В доработках',version=version+1,updated=? WHERE id=?",(dumps(data),now(),id))
        self.audit('queue-linked',id,{'row':row,'clientApproved':False})
    def chat(self,section,thread=None,entity=None):
        if section not in SECTIONS:raise ValueError('Раздел не найден')
        sql='SELECT * FROM threads WHERE section=?'
        args=[section]
        if entity is not None:
            sql+=" AND coalesce(entity,'')=?"
            args.append(entity)
        with self.db() as c:
            threads=[dict(r) for r in c.execute(sql+' ORDER BY created DESC',args)]
            if thread and thread not in {t['id'] for t in threads}:raise ValueError('Обсуждение из другой карточки недоступно')
            selected=thread or (threads[0]['id'] if threads else None)
            messages=[dict(r) for r in c.execute('SELECT * FROM messages WHERE thread=? ORDER BY id',(selected,))] if selected else []
        config=PROFILE.get('vectorAI',{}) if PROFILE.get('researchPilot') else {}
        return {'threads':threads,'selected':selected,'messages':messages,
                'generationEnabled':bool(vector_ai.token(self,config)),'tokens':0}
    def save_message(self,obj):
        section=obj.get('section');thread=obj.get('thread')
        entity=str(obj.get('entity') or '')[:110]
        vector=PROFILE.get('researchPilot')
        chat=self.chat(section,thread,entity if vector else None)
        text=str(obj.get('text','')).strip()
        if not text or len(text)>16000:raise ValueError('Напишите сообщение до 16 000 символов')
        reply=None
        if vector and obj.get('generate') is True:
            history=chat['messages'] if thread else []
            reply=vector_ai.answer(self,PROFILE.get('vectorAI',{}),section,entity,text,history,Conflict)
        with self.db() as c:
            if not thread:
                thread='chat-'+secrets.token_hex(8)
                c.execute('INSERT INTO threads VALUES(?,?,?,?,?)',(thread,section,text[:80],entity,now()))
            c.execute('INSERT INTO messages(thread,role,text,created) VALUES(?,?,?,?)',(thread,'user',text,now()))
            if reply:
                c.execute('INSERT INTO messages(thread,role,text,created) VALUES(?,?,?,?)',(thread,'assistant',reply,now()))
        self.audit('message',thread,{'section':section,'characters':len(text),'generated':bool(reply)})
        return {'thread':thread,'saved':True,'generated':bool(reply)}
    def context(self,section,q):
        hits=self.search(q,section)[:6];facts={'goal':self.setting('personal',{}).get('gst',{}).get('_account',{}).get('goal','Формируем решения для развития компании на основе аналитики данных.'),'tasks':project_features.account(self)['tasks'],'passport':workflow.passport(self)['data'],'strategy':[d['title'] for d in project_features.account(self)['selectedDirections']],'section':SECTIONS.get(section),'decisions':[{k:d.get(k) for k in ['id','title','forecast','kpi','stage']} for d in self.decisions() if q.casefold() in dumps(d).casefold()][:4]}
        return {'facts':facts,'sources':hits,'characters':len(dumps(facts))+sum(len(x['fragment']) for x in hits),'tokensUsed':0,'notice':'Предпросмотр контекста. Отправки в модель не было.'}

class Handler(BaseHTTPRequestHandler):
    server_version='OSRLocal/1'
    def log_message(self,*args):pass # Never log OAuth codes or document paths.
    @property
    def ws(self):return self.server.workspace
    @property
    def session_cookie(self):
        port=urlparse(self.server.origin).port
        return 'osr_session' if port==8765 else 'osr_session_'+str(port)
    def send(self,obj,status=200,ctype='application/json; charset=utf-8',cookie=False,headers=None):
        raw=obj if isinstance(obj,bytes) else dumps(obj).encode();self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY')
        for key,value in (headers or {}).items():self.send_header(key,value)
        if cookie:self.send_header('Set-Cookie',self.session_cookie+'='+self.server.session+'; HttpOnly; SameSite=Strict; Path=/')
        self.end_headers();self.wfile.write(raw)
    def guard(self,post=False,root=False):
        if self.headers.get('Host')!=self.server.origin.split('//')[1]:raise PermissionError('Недопустимый Host')
        if root:return
        cookies=self.headers.get('Cookie','').split('; ')
        if post and self.headers.get('Origin')!=self.server.origin:raise PermissionError('Запрос с другого сайта отклонён')
        if self.session_cookie+'='+self.server.session not in cookies or (post and self.headers.get('X-OSR-CSRF')!=self.server.csrf):
            raise LocalSessionExpired('Сессия кабинета устарела. Обновите страницу.')
    def do_GET(self):
        try:
            u=urlparse(self.path);q=parse_qs(u.query);path=u.path
            if path=='/oauth/callback':
                self.guard(root=True);self.ws.drive.callback(q);return self.send('<meta charset="utf-8"><h1>Google Drive подключён</h1><a href="/#system/connections">Вернуться в ЛК</a>'.encode(),ctype='text/html; charset=utf-8')
            if path=='/api/session':
                self.guard(root=True)
                if (self.headers.get('X-OSR-Reconnect')!='1' or self.headers.get('Sec-Fetch-Site') not in (None,'same-origin')
                        or self.headers.get('Origin') not in (None,self.server.origin)):
                    raise PermissionError('Запрос с другого сайта отклонён')
                return self.send({'csrf':self.server.csrf},cookie=True)
            self.guard(root=path in ('/','/index.html','/health'))
            if path=='/health':return self.send({'service':'osr-laptop','project':'gst','version':1})
            if path in ('/','/index.html'):
                html=render_shell(self.ws.snapshot);html=html.replace('</head>','<script>window.OSR_BOOTSTRAP_PENDING=true;</script><link rel="stylesheet" href="/local.css"></head>');html=html.replace('</body>','<script>window.OSR_LOCAL={csrf:'+dumps(self.server.csrf)+'};</script><script src="/local.js"></script><script src="/iteration.js"></script><script src="/sections.js"></script><script src="/workflow.js"></script><script src="/compact.js"></script><script src="/refinement.js"></script><script src="/stage1a.js"></script><script src="/stage1b.js"></script><script src="/stage1c.js"></script><script src="/pa03.js"></script><script src="/pa05.js"></script><script src="/rules.js"></script><script src="/approval.js"></script><script src="/testing.js"></script><script src="/pa46.js"></script><script src="/openai.js"></script></body>')
                if PROFILE.get('researchPilot'):
                    html=html.replace('</head>','<link rel="stylesheet" href="/research_pilot.css"><link rel="stylesheet" href="/vector_ui.css"></head>').replace('</body>','<script src="/research_pilot.js"></script><script src="/vector_ui.js"></script><script src="/vector_seo_ui.js"></script><script src="/vector_ai_ui.js"></script><script src="/vector_growth_ui.js"></script><script src="/gst_analytics_ui.js"></script></body>')
                return self.send(versioned_assets(html).encode(),ctype='text/html; charset=utf-8',cookie=True)
            if PROFILE.get('researchPilot') and path=='/api/vector/ai':
                return self.send(vector_ai.read(self.ws,PROFILE.get('vectorAI',{}),{key:value[0] for key,value in q.items()}))
            if PROFILE.get('researchPilot') and path=='/api/vector/seo':return self.send(vector_seo.read(self.ws,q,PROFILE))
            if PROFILE.get('vectorLive') and path=='/api/vector/seo/publication':
                import vector_seo_documents
                name,raw=vector_seo_documents.publication_download(self.ws,PROFILE.get('clientSource'),
                    q.get('study',[''])[0],int(q.get('index',['0'])[0]))
                return self.send(raw,ctype='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                                 headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(name,safe='')})
            if PROFILE.get('vectorLive') and path=='/api/vector/seo/document':
                import vector_seo_documents
                name,raw=vector_seo_documents.download(PROFILE.get('clientSource'),q.get('url',[''])[0],q.get('revision',[''])[0])
                return self.send(raw,ctype='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                                 headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(name,safe='')})
            if PROFILE.get('vectorLive') and path=='/api/vector/seo/source':
                import gst_seo_sources
                original=gst_seo_sources.source_file(PROFILE.get('clientSource'),q.get('id',[''])[0])
                return self.send(original.read_bytes(),ctype=mimetypes.guess_type(original.name)[0] or 'application/octet-stream',
                                 headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(original.name,safe='')})
            if PROFILE.get('vectorLive') and path=='/api/vector/analytics':
                import gst_analytics
                return self.send(gst_analytics.read(self.ws,PROFILE['clientSource'],q.get('id',[None])[0]))
            if PROFILE.get('vectorLive') and path=='/api/vector/growth' and 'target_kind' in q:
                return self.send(vector_growth.suggestions(self.ws,PROFILE,q['target_kind'][0],q.get('q',[''])[0][:200]))
            if PROFILE.get('vectorLive') and path=='/api/vector/growth' and 'batch_id' in q:
                return self.send(vector_growth.batch_work(self.ws,q.get('batch_id',[''])[0]))
            if PROFILE.get('vectorLive') and path=='/api/vector/growth' and 'decision_id' in q:
                return self.send(vector_growth.decision_work(self.ws,q['decision_id'][0]))
            if PROFILE.get('researchPilot') and path=='/api/vector/growth':return self.send(vector_growth.read(self.ws,q.get('id',[None])[0]))
            if PROFILE.get('researchPilot') and path=='/api/research':
                return self.send(research_pilot.read(self.ws,q.get('id',[None])[0],q.get('decision',[None])[0]))
            if PROFILE.get('researchPilot') and path in ('/research_pilot.css','/research_pilot.js','/vector_ui.css','/vector_ui.js','/vector_seo_ui.js','/vector_ai_ui.js','/vector_growth_ui.js','/gst_analytics_ui.js'):
                asset=HERE/path[1:];return self.send(asset.read_bytes(),ctype=mimetypes.guess_type(asset.name)[0])
            if path=='/api/bridge/package':
                package=self.ws.setting('generationPackages',{}).get(q.get('id',[''])[0])
                if not package:raise ValueError('Пакет не найден')
                return self.send(package)
            if path=='/api/catalog/links':return self.send(platform_catalog.links(self.ws,q.get('id',[''])[0]))
            if path=='/api/bootstrap':return self.send(self.ws.bootstrap())
            if path=='/api/document-file':
                raw,name=project_library.read_document(self.ws,q.get('id',[''])[0]);return self.send(raw,ctype='application/octet-stream',headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(name),'Content-Security-Policy':"sandbox; default-src 'none'"})
            if path=='/api/material-file':
                raw,name=material_files.read(self.ws,q.get('kind',[''])[0],q.get('id',[''])[0],q.get('material',[''])[0]);return self.send(raw,ctype='application/octet-stream',headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(name),'Content-Security-Policy':"sandbox; default-src 'none'"})
            if path=='/api/entity':return self.send(entity_details.get(self.ws,q.get('kind',['decision'])[0],q.get('id',[''])[0]))
            if path=='/api/search':return self.send({'results':self.ws.search(q.get('q',[''])[0],q.get('section',['all'])[0]),'tokens':0})
            if path=='/api/jobs':
                with self.ws.db() as c:rows=[dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY created DESC LIMIT 30')]
                return self.send(rows)
            if path=='/api/drafts':
                with self.ws.db() as c:rows=[dict(r) for r in c.execute('SELECT * FROM drafts ORDER BY created DESC LIMIT 30')]
                return self.send(rows)
            if path=='/api/audit':
                with self.ws.db() as c:rows=[dict(r) for r in c.execute('SELECT * FROM audit ORDER BY id DESC LIMIT 100')]
                return self.send(rows)
            if path=='/api/chat':
                entity=q.get('entity',[''])[0] if PROFILE.get('researchPilot') else None
                return self.send(self.ws.chat(q.get('section',['work'])[0],q.get('thread',[None])[0],entity))
            if path=='/api/context':return self.send(self.ws.context(q.get('section',['work'])[0],q.get('q',[''])[0]))
            if path=='/api/file':
                rel=q.get('path',[''])[0];p=self.ws.permitted(rel)
                with self.ws.db() as c:r=c.execute('SELECT path FROM files WHERE path=?',(rel,)).fetchone()
                if not r or not p.is_file():raise ValueError('Документ не зарегистрирован или отсутствует')
                ctype=mimetypes.guess_type(p.name)[0] or 'application/octet-stream'
                if p.suffix.lower() in ('.html','.md','.txt','.csv','.json','.tsv'):ctype='text/plain; charset=utf-8'
                return self.send(p.read_bytes(),ctype=ctype)
            local=HERE/path.lstrip('/') if path in ('/local.js','/local.css','/iteration.js','/sections.js','/workflow.js','/compact.js','/refinement.js','/stage1a.js','/stage1b.js','/stage1c.js','/pa03.js','/pa05.js','/rules.js','/approval.js','/testing.js','/pa46.js','/openai.js') else SOURCE/'dist'/unquote(path.lstrip('/'))
            if not local.resolve().is_relative_to((HERE if path in ('/local.js','/local.css','/iteration.js','/sections.js','/workflow.js','/compact.js','/refinement.js','/stage1a.js','/stage1b.js','/stage1c.js','/pa03.js','/pa05.js','/rules.js','/approval.js','/testing.js','/pa46.js','/openai.js') else SOURCE/'dist').resolve()) or not local.is_file():return self.send({'error':'Не найдено'},404)
            return self.send(local.read_bytes(),ctype=mimetypes.guess_type(local.name)[0] or 'application/octet-stream')
        except Exception as e:self.error(e)
    def do_POST(self):
        try:
            self.guard(post=True);n=int(self.headers.get('Content-Length','0'))
            path=urlparse(self.path).path
            if n<0 or n>(14500000 if path in ('/api/material/upload','/api/document/upload','/api/vector/seo') else 2000000):raise ValueError('Слишком большой запрос')
            obj=json.loads(self.rfile.read(n) or '{}');path=urlparse(self.path).path
            if obj.get('project','gst')!='gst':raise PermissionError('Проект не подключён к этому сервису')
            if path=='/api/material/upload':return self.send(material_files.add(self.ws,obj,Conflict,now))
            if path=='/api/solution-request':return self.send(project_features.solution_request(self.ws,obj,Conflict,now))
            if path=='/api/testing/calculate':return self.send(testing_plan.calculate(obj))
            if path=='/api/testing/action':return self.send(testing_plan.act(self.ws,obj,Conflict,now))
            if path=='/api/approval-plan/preview':return self.send(approval_plan.preview(self.ws,obj,Conflict,now))
            if path=='/api/approval-plan/commit':return self.send(approval_plan.commit(self.ws,obj,Conflict,now))
            if path=='/api/reviews/create':return self.send(external_reviews.create(self.ws,obj,now))
            if path=='/api/reviews/update':return self.send(external_reviews.update(self.ws,obj,now))
            if path=='/api/competitor-audit':return self.send(competitor_audit.run(self.ws,obj,now))
            if path=='/api/plan/check':
                local=self.ws.permitted(PLAN).read_bytes()
                if self.ws.plan_master=='local':return self.send({'equal':sha(local)==obj.get('planHash'),'localHash':sha(local),'message':'Локальный план изменился. Обновите данные карточки.'})
                if not self.ws.drive.configured():return self.send({'equal':False,'message':'Для сверки подключите Drive. Локальный план сохранён.'})
                meta,etag=self.ws.drive.metadata(PLAN_ID);remote=self.ws.drive.download(PLAN_ID)
                return self.send({'equal':sha(local)==sha(remote),'localHash':sha(local),'cloudHash':sha(remote),'message':'Версии различаются. Используйте обновление из Drive; сохранение без сравнения не выполняется.'})
            if path=='/api/plan/open':return self.send(self.ws.open_plan())
            if path=='/api/rules/find':return self.send(rule_engine.find(self.ws,obj.get('section')))
            if path=='/api/rules/action':return self.send(rule_engine.act(self.ws,obj,Conflict,now))
            if path=='/api/analysis/build':return self.send(analytics_findings.assemble(self.ws,obj,now))
            if path=='/api/analysis/import':return self.send(analytics_findings.import_response(self.ws,obj,Conflict,now))
            if path=='/api/analysis/review':return self.send(analytics_findings.review(self.ws,obj,Conflict,now))
            if PROFILE.get('researchPilot') and path=='/api/vector/ai':
                return self.send(vector_ai.run(self.ws,PROFILE.get('vectorAI',{}),obj,Conflict,now))
            if PROFILE.get('researchPilot') and path=='/api/vector/seo':return self.send(vector_seo.action(self.ws,obj,now,PROFILE))
            if PROFILE.get('researchPilot') and path=='/api/vector/growth':return self.send(vector_growth.act(self.ws,PROFILE,obj,now,Conflict))
            if PROFILE.get('researchPilot') and path=='/api/research':
                if obj.get('action') in ('handoff','release','measure','monitor_import'):
                    return self.send(research_delivery.workflow(self.ws,obj,Conflict,now))
                return self.send(research_pilot.save(self.ws,obj,now))
            if path=='/api/bridge/build':return self.send(generation_bridge.assemble(self.ws,obj,now))
            if PROFILE.get('researchPilot') and path=='/api/bridge/generate-qwen':
                return self.send(vector_ai.generate_package(self.ws,PROFILE.get('vectorAI',{}),obj,Conflict,now))
            if path=='/api/bridge/generate':return self.send(openai_generation.generate(self.ws,obj,PROFILE,now))
            if path=='/api/bridge/generate-codex':return self.send(openai_generation.generate(self.ws,obj,PROFILE,now,provider='codex-cli'))
            if path=='/api/bridge/import':return self.send(generation_bridge.import_response(self.ws,obj,Conflict,now))
            if path=='/api/lifecycle':
                if PROFILE.get('researchPilot') and obj.get('target') in ('Внедрение','Тест','Подтверждено','Не подтверждено') and obj.get('id') in research_delivery.origins(self.ws):
                    raise ValueError('Зафиксируйте передачу, релиз и замер в связанном мероприятии.')
                return self.send(lifecycle.advance(self.ws,obj,Conflict,now,allow_local_rework=bool(PROFILE.get('researchPilot'))))
            if path=='/api/document/registry':return self.send(project_registry.save(self.ws,obj,Conflict,now))
            if path=='/api/autosave':
                if obj.get('action')=='check':return self.send(autosave.check(self.ws,obj.get('entry',{})))
                return self.send(autosave.save(self.ws,obj,Conflict,now))
            if path=='/api/catalog/title':return self.send(platform_catalog.rename(self.ws,obj,Conflict,now))
            if path=='/api/catalog/link':return self.send(platform_catalog.mutate(self.ws,obj,Conflict,now))
            if path=='/api/participants':return self.send(project_library.save_participants(self.ws,obj,Conflict,now))
            if path=='/api/document/upload':return self.send(project_library.upload_document(self.ws,obj,Conflict,now))
            if path=='/api/passport':return self.send(workflow.save_passport(self.ws,obj,Conflict,now))
            if path=='/api/batch':return self.send(workflow.save_batch(self.ws,obj,Conflict,now))
            if path=='/api/observations':return self.send(workflow.observation_update(self.ws,obj,Conflict,now))
            if path=='/api/account':return self.send(project_features.save_account(self.ws,obj,Conflict,now))
            if path=='/api/personal':self.ws.set('personal',obj['data']);return self.send({'saved':True})
            if path=='/api/refresh':return self.send(self.ws.start_refresh(obj.get('source','local'),obj.get('section','all')))
            if path=='/api/files/register':return self.send(self.ws.register_file(obj['path']))
            if path=='/api/decision':return self.send(self.ws.save_decision(obj['id'],obj))
            if path=='/api/decision/create':return self.send(self.ws.create_decision(obj))
            if path=='/api/entity':return self.send(entity_details.mutate(self.ws,obj,Conflict,now))
            if path=='/api/plan/preview':return self.send(self.ws.plan_preview(obj))
            if path=='/api/plan/commit':return self.send(self.ws.plan_commit(obj['draftId']))
            if path=='/api/drive/configure':self.ws.drive.configure(obj);return self.send({'configured':True})
            if path=='/api/drive/connect':return self.send({'url':self.ws.drive.auth_url()})
            if path=='/api/chat/message':return self.send(self.ws.save_message(obj))
            if path=='/api/generate':return self.send({'error':'Генерация отключена по вашему решению. Сообщения и контекст можно сохранять без токенов.'},409)
            return self.send({'error':'Операция не найдена'},404)
        except Exception as e:self.error(e)
    def error(self,e):
        if isinstance(e,LocalSessionExpired):
            return self.send({'error':str(e),'code':'local_session_expired'},403)
        status=403 if isinstance(e,PermissionError) else 409 if isinstance(e,(Conflict,NotConnected)) else 400
        self.send({'error':str(e) if isinstance(e,(ValueError,PermissionError,Conflict,NotConnected)) else 'Операция не завершена: '+type(e).__name__},status)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--port',type=int,default=8765);ap.add_argument('--state',default=str(Path(PROFILE['runtimeState']).expanduser()));args=ap.parse_args()
    origin='http://127.0.0.1:'+str(args.port);ws=Workspace(ROOT,args.state,origin)
    restored=ws.setting('runtimeSnapshot')
    if restored:ws.snapshot=restored
    lifecycle.migrate(ws,now)
    external_reviews.start_polling(ws,now)
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler);server.workspace=ws;server.origin=origin;server.csrf=secrets.token_urlsafe(32);server.session=secrets.token_urlsafe(32)
    atomic(Path(args.state)/'service.pid',str(os.getpid()).encode())
    print('ЛК ОСР: '+origin,flush=True);server.serve_forever()
if __name__=='__main__':main()
