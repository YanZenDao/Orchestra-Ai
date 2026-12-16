"""PA43/44. File-driven deterministic proposals. No model and no provider calls."""
import json,re,hashlib,math
from pathlib import Path
from copy import deepcopy
import analytics_findings as af,result_model,entity_details as ed,workflow
RULES=Path(__file__).with_name('Правила_v1.json')
SECTIONS={'Трафик':['traffic'],'Поведение':['traffic','pages'],'Позиции':['positions','queries'],'Обращения':['goals']}
# Explicit semantic aliases only. Visits to disclosed phrases are not a count of phrases.
LABELS={'Переходы из Яндекса':('detail','Детализация источников · Переходы из поисковых систем · Яндекс · Визиты'),'Переходы из Google':('detail','Детализация источников · Переходы из поисковых систем · Google · Визиты'),'Прямые заходы':('slice','Источники трафика · Прямые заходы · Визиты'),'Переходы с сайтов':('slice','Источники трафика · Переходы по ссылкам на сайтах · Визиты'),'Глубина просмотра':('kpi','Глубина просмотра'),'Отказы':('kpi','Отказы'),'Запросы в ТОП-10':('kpi','Запросы в ТОП-10'),'Раскрытые фразы':('kpi','Раскрытые фразы'),'Отправки форм':('kpi','Отправки контактных данных'),'Контактные действия':('kpi','Контактные действия')}
def normalized(text):return re.sub(r'\W+',' ',text.casefold().replace('ё','е')).strip()
def load(path=None):
    try:
        raw=(path or RULES).read_bytes();doc=json.loads(raw);rules=doc['rules'];seen=set()
        if not isinstance(rules,list) or not rules:raise ValueError('нет правил')
        for r in rules:
            if not isinstance(r,dict) or not isinstance(r.get('id'),str) or r['id'] in seen:raise ValueError('повторный или неверный ID')
            seen.add(r['id']);cond=r['condition']
            if any(not isinstance(r.get(k),str) or not r[k].strip() for k in ['subsection','metric','why']):raise ValueError('не заполнен текст правила '+r['id'])
            if cond.get('direction') not in ['drop','rise']:raise ValueError('неверное направление '+r['id'])
            if any(not af.number(cond.get(k)) or cond[k]<0 for k in ['min_percent','min_abs']):raise ValueError('неверный порог '+r['id'])
            if not isinstance(r['solutions'],list) or not 1<=len(r['solutions'])<=3:raise ValueError('нужно 1–3 решения в '+r['id'])
            for s in r['solutions']:
                if any(not isinstance(s.get(k),str) or not s[k].strip() for k in ['title','action','kpi','method']):raise ValueError('не заполнено решение '+r['id'])
                h=s['hours']
                if not isinstance(h,list) or len(h)!=2 or any(not af.number(v) or v<0 for v in h) or h[0]>h[1]:raise ValueError('неверные часы '+r['id'])
            r['why'].format(before='1',after='1',delta='0',percent='0%')
        return doc,hashlib.sha256(raw).hexdigest()
    except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError):raise ValueError('Не удалось прочитать методику. Проверьте файл «Правила_v1.json»: структуру, пороги и часы. Данные проекта сохранены.') from None

def fmt(n):
    n=round(n,2);v=f'{abs(n):,.2f}'.replace(',','\u00a0').replace('.',',');v=v.rstrip('0').rstrip(',')
    return ('−' if n<0 else '')+v

def find(ws,section,path=None,include_hidden=False):
    if section not in {s['id'] for s in ws.snapshot['analytics']['sections']}:raise ValueError('Подраздел не найден')
    doc,file_hash=load(path);fs=af.facts(ws.snapshot,section);model=result_model.get(ws);settings=ws.setting('ruleSuggestions',{});decisions=ws.decisions()
    from app import extract_plan
    tasks=[t for y in extract_plan(ws.root)['years'] for t in y['tasks']];names={normalized(x.get('title','')) for x in decisions+tasks};out=[];findings=[]
    for rule in doc['rules']:
        if section not in SECTIONS.get(rule['subsection'],[]) and rule['subsection']!=fs['title']:continue
        kind,label=LABELS.get(rule['metric'],('kpi',rule['metric']));fact=next((f for f in fs['items'] if f['kind']==kind and f['label']==label and 'previous' in f),None)
        if not fact or fact['previous']<=0:continue
        delta=fact['value']-fact['previous'];pct=delta/fact['previous']*100;c=rule['condition']
        if (delta>=0 if c['direction']=='drop' else delta<=0) or abs(delta)<c['min_abs'] or abs(pct)<c['min_percent']:continue
        why=rule['why'].format(before=fmt(fact['previous']),after=fmt(fact['value']),delta=('+' if delta>0 else '')+fmt(delta),percent=('+' if pct>0 else '')+fmt(round(pct,1))+'%')
        findings.append({'id':rule['id'],'statement':why,'evidence':fact,'status':'Действует'})
        for s in rule['solutions']:
            key='rule-'+hashlib.sha256((rule['id']+'|'+section+'|'+normalized(s['title'])).encode()).hexdigest()[:20]
            fingerprint=af.digest({'rule':rule,'fact':fact,'model':model['data']});saved=settings.get(key,{})
            if saved.get('state')=='taken' or any(d.get('ruleOrigin',{}).get('key')==key for d in decisions) or normalized(s['title']) in names or normalized(s['action']) in {normalized(x.get('scope',x.get('description',''))) for x in decisions+tasks}:continue
            if not include_hidden and saved.get('state')=='dismissed' and saved.get('fingerprint')==fingerprint:continue
            metrics=[m for m in model['data']['metrics'] if normalized(m['name'])==normalized(s['kpi'])]
            out.append({'id':key,'fingerprint':fingerprint,'ruleId':rule['id'],'ruleVersion':doc.get('version'),'title':s['title'],'action':s['action'],'why':why,'kpi':metrics[0]['name'] if metrics else rule['metric'],'kpiMetricIds':[m['id'] for m in metrics],'target':metrics[0].get('target') if metrics else None,'method':s['method'],'hours':s['hours'],'fact':fact,'period':fs['period'],'section':section})
    return {'section':section,'period':fs['period'],'candidates':out,'findings':findings,'rulesVersion':doc.get('version'),'rulesHash':file_hash,'generationCalls':0}

def act(ws,obj,Conflict,now):
    with ws.lock:
        settings=ws.setting('ruleSuggestions',{});old=settings.get(obj.get('id'),{})
        if old.get('state')=='taken' and ws.decision(old.get('decisionId')):return {'decisionId':old['decisionId'],'existing':True}
        candidate=next((c for c in find(ws,obj.get('section'),include_hidden=True)['candidates'] if c['id']==obj.get('id')),None)
        if not candidate or candidate['fingerprint']!=obj.get('fingerprint'):raise Conflict('Данные или методика изменились. Нажмите «Найти решения» ещё раз.')
        action=obj.get('action')
        if action=='dismiss':
            settings[candidate['id']]={'state':'dismissed','fingerprint':candidate['fingerprint'],'reason':ed.text(obj,'reason',3000),'at':now()};ws.set('ruleSuggestions',settings);return {'hidden':True}
        if action!='take':raise ValueError('Выберите действие с предложением')
        id='d-'+candidate['id'];model=result_model.get(ws);ids=candidate['kpiMetricIds'];binding=result_model.bind(model,{},ids) if ids else None
        d={'id':id,'title':candidate['title'],'priority':'P2','direction':'Развитие проекта','directions':['Развитие проекта'],'problem':candidate['why'],'goal':'Улучшить показатель «'+candidate['kpi']+'»'+(' до '+fmt(candidate['target']) if af.number(candidate['target']) else ''),'tasks':candidate['action'],'rationale':candidate['why'],'scope':candidate['action'],'forecast':'Прогноз эффекта нужно уточнить до согласования; правило не оценивает прирост.','kpi':candidate['kpi'],'kpiMetricIds':ids,'kpiBinding':binding,'analyticsSections':[candidate['section']],'lifecycleStage':'На проработке','lifecycleHistory':[{'at':now(),'actor':'Менеджер проекта','from':None,'to':'На проработке','reason':'Взять в работу · методика '+candidate['ruleId']}],'planTaskIds':[],'planTasks':[],'clientDecision':'Не направлено','readiness':'На проработке','ruleOrigin':{'key':candidate['id'],'ruleId':candidate['ruleId'],'version':candidate['ruleVersion'],'fingerprint':candidate['fingerprint'],'evidence':candidate['fact']},'aiDraft':False}
        detail={'materials':[],'briefs':[],'testing':{'state':'Не начато','method':candidate['method'],'baseline':fmt(candidate['fact']['value']),'target':candidate['kpi'],'hypothesis':candidate['action']},'estimate':workflow.estimate({'hoursMin':candidate['hours'][0],'hoursMax':candidate['hours'][1],'rate':2500,'breakdown':candidate['action'],'basis':'Типовая оценка методики '+candidate['ruleId']})}
        settings[candidate['id']]={'state':'taken','fingerprint':candidate['fingerprint'],'decisionId':id,'at':now()}
        with ws.db() as c:
            c.execute('INSERT INTO decisions(id,data,stage,updated) VALUES(?,?,?,?)',(id,json.dumps(d,ensure_ascii=False),'Черновик',now()));c.execute('INSERT INTO entity_details VALUES(?,?,?,?,?)',('decision',id,json.dumps(detail,ensure_ascii=False),1,now()));c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',('ruleSuggestions',json.dumps(settings,ensure_ascii=False)))
        return {'decisionId':id,'existing':False}
