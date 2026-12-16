"""PA05/43: deterministic facts, numeric-checked findings; optional external bridge."""
import json,hashlib,secrets,re,math
from copy import deepcopy
from pathlib import Path
import project_registry,generation_bridge as bridge,workflow,project_features,result_model
HERE=Path(__file__).parent

def digest(value):return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,allow_nan=False).encode()).hexdigest()
def number(x):return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
def key(*parts):return hashlib.sha256('|'.join(map(str,parts)).encode()).hexdigest()[:14]
def previous(section,view):
    pid=section.get('defaultPeriod','') if view is section else view.get('id','');m=re.fullmatch(r'(\d{4})-(Q[1-4]|\d{2})',pid)
    if not m:return None
    if m[2].startswith('Q'):
        y,q=int(m[1]),int(m[2][1]);wanted=f'{y if q>1 else y-1}-Q{q-1 if q>1 else 4}'
    else:
        y,month=int(m[1]),int(m[2]);wanted=f'{y if month>1 else y-1}-{month-1 if month>1 else 12:02}'
    return next((v for v in section.get('snapshots',[]) if v.get('id')==wanted and v.get('scope') and v.get('scope')==view.get('scope')),None)

def facts(snapshot,section_id,period=None):
    section=deepcopy(next((s for s in snapshot['analytics']['sections'] if s['id']==section_id),None))
    if not section:raise ValueError('Подраздел аналитики не найден')
    project_registry.comparisons(section)
    pid=period or section['defaultPeriod'];view=section if pid==section['defaultPeriod'] else next((v for v in section.get('snapshots',[]) if v['id']==pid),None)
    if not view:raise ValueError('Период не найден')
    old=previous(section,view);sources=snapshot['analytics'].get('sources',[]);out=[];gaps=[]
    def add(kind,label,value,unit,anchor,urls,note='',prior=None,share=None):
        if not number(value):gaps.append(label+': значение неизвестно');return
        f={'id':'fact-'+section_id+'-'+key(kind,label,unit),'kind':kind,'label':label,'value':value,'unit':unit,'period':view['period'],'periodId':pid,'scope':view.get('scope',section.get('scope','')),'note':note,'source':list(dict.fromkeys(u for u in urls if u)),'anchor':anchor}
        if prior is not None and number(prior):f.update(previous=prior,previousPeriod=old['period'],absoluteDelta=value-prior,delta=(value-prior) if unit=='%' else (value-prior)/prior*100 if prior else value-prior,deltaUnit='п.п.' if unit=='%' else '%' if prior else unit)
        if share is not None:f['share']=share
        f['fingerprint']=digest(f);out.append(f)
    def kpi_urls(k):
        if k.get('sourceUrl'):return [k['sourceUrl']]
        idx=None
        if section_id=='audience':idx=0 if 'Устройства' in k['label'] else 1 if 'География' in k['label'] else None
        if section_id=='queries':idx=0 if 'Все поисковые' in k['label'] else 1
        if section_id=='webmaster':idx=1 if 'HTTP' in k['label'] else 0
        if idx is not None:
            ids=view.get('charts',[])[idx].get('sourceIds',[]);return [x['url'] for x in sources if x['id'] in ids]
        if section_id=='audience':
            ids=view['tables'][0].get('sourceIds',[]);return [x['url'] for x in sources if x['id'] in ids]
        return [x['url'] for x in view.get('sources',[])[:(len(view.get('sources',[])) if section_id=='direct' else 1)]]
    for k in view.get('kpis',[]):
        prior=next((v for v in (old or {}).get('kpis',[]) if all(v.get(x)==k.get(x) for x in ['label','unit','note'])),{})
        add('kpi',k['label'],k.get('value'),k.get('unit',''),'kpis',kpi_urls(k),k.get('note',''),prior.get('value') if k.get('note') else None)
    for i,c in enumerate(view.get('charts',[])):
        if c.get('type')!='bar':continue
        oc=next((x for x in (old or {}).get('charts',[]) if all(x.get(k)==c.get(k) for k in ['title','type','unit','note'])),{})
        urls=[s['url'] for s in sources if s.get('id') in c.get('sourceIds',[])]
        anchor='chart-'+str(i)
        if section_id!='traffic':
            vals=c.get('series',[{}])[0].get('values',[]);labels=c.get('labels',[])
            ti=next((j for j,t in enumerate(view.get('tables',[])) if labels and all(any(r[0]==l and vals[n] in r[1:] for r in t['rows']) for n,l in enumerate(labels))),None)
            if ti is not None:anchor='table-'+str(ti)
            if section_id in ['goals','operations'] and vals and all(any(k['value']==v for k in view['kpis']) for v in vals):anchor='kpis'
        for series in c.get('series',[]):
            os=next((s for s in oc.get('series',[]) if s.get('name')==series.get('name')),{});oldvals=dict(zip(oc.get('labels',[]),os.get('values',[])))
            vals=series.get('values',[])
            # Only complete partitions with a documented denominator receive shares.
            partition=(section_id=='traffic' and c['title']=='Источники трафика') or (section_id=='audience' and c['title']=='Устройства')
            total=sum(vals) if partition and vals and all(number(v) and v>=0 for v in vals) else None
            currentvals=dict(zip(c.get('labels',[]),vals));labels=list(currentvals)
            if partition and old:labels+= [label for label in oldvals if label not in currentvals]
            for label in labels:
                value=currentvals.get(label,0);prior=oldvals.get(label,0) if partition and old else oldvals.get(label)
                add('slice',c['title']+' · '+label+' · '+series.get('name',''),value,c.get('unit',''),anchor,urls,c.get('note',''),prior,value/total*100 if total and number(value) else None)
    for i,t in enumerate(view.get('tables',[])):
        ot=next((v for v in (old or {}).get('tables',[]) if v.get('title')==t.get('title') and v.get('columns')==t.get('columns')), {})
        urls=[s['url'] for s in sources if s.get('id') in t.get('sourceIds',[])]
        for row in t.get('rows',[]):
            identity=[x for x in row if isinstance(x,str)]
            orow=next((r for r in ot.get('rows',[]) if [x for x in r if isinstance(x,str)]==identity),[])
            for j,value in enumerate(row):
                if not number(value) or str(t['columns'][j]).casefold() in ['id','ид']:continue
                label=t['title']+' · '+' · '.join(identity[:2])+' · '+t['columns'][j]
                add('detail',label,value,t['columns'][j],'table-'+str(i),urls,t.get('note',''),orow[j] if len(orow)>j else None)
    if not old:gaps.append('Сравнения нет: отсутствует предыдущий период с той же выборкой')
    if not any(f.get('source') for f in out):gaps.append('Не указан источник показателей')
    if re.fullmatch(r'\d{4}-Q[1-4]',pid):gaps.append('Доступны только квартальные данные: эффект отдельной недели или даты внедрения не оценить')
    year_back=re.sub(r'^\d{4}',str(int(pid[:4])-1),pid) if re.match(r'^\d{4}',pid) else ''
    if not any(v.get('id')==year_back and v.get('scope')==view.get('scope') for v in section.get('snapshots',[])):gaps.append('Нет сопоставимого периода прошлого года: сезонность отдельно не проверена')
    if not snapshot.get('leadRegister'):gaps.append('Нет журнала заявок: действия на сайте нельзя считать подтверждёнными целевыми обращениями')
    gaps.extend(section.get('limitations',[]))
    deltas=[f for f in out if f['kind'] in ['slice','detail'] and 'absoluteDelta' in f]
    return {'section':section_id,'title':section['title'],'period':view['period'],'periodId':pid,'scope':view.get('scope',section.get('scope','')),'items':out,'gaps':list(dict.fromkeys(gaps)),'winners':[f['id'] for f in sorted(deltas,key=lambda f:-f['absoluteDelta']) if f['absoluteDelta']>0],'losers':[f['id'] for f in sorted(deltas,key=lambda f:f['absoluteDelta']) if f['absoluteDelta']<0]}

def store(ws):return ws.setting('analyticsFindings',{'items':[],'notifications':{}})
def latest_map(state):return {x['id']:x for x in state['items']}
def stale(item,fs):
    lookup={f['id']:f['fingerprint'] for f in fs['items']}
    return any(lookup.get(k)!=v for k,v in item['factBindings'].items())
def number_error(item,facts):
    allowed=[]
    for f in facts:
        for k in ['value','previous','absoluteDelta','delta','share']:
            if number(f.get(k)):allowed.extend([abs(f[k]),abs(round(f[k],1))])
    # References to numbered project goals are labels, not measured quantities.
    text=re.sub(r'(?i)(цель|цели|целью|целям|задача|задачи)\s+\d+', '', item['statement']+' '+item['importance'])
    tokens=re.findall(r'(?<![\w])[-−+]?\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,]\d+)?',text)
    for token in tokens:
        v=abs(float(re.sub(r'[ \u00a0\u202f]','',token).replace('−','-').replace(',','.')))
        if not any(math.isclose(v,a,abs_tol=1e-7) for a in allowed):return 'Число «'+token+'» не совпадает с фактами-основаниями. Вывод не используется.'
    return ''

def visible(ws,snapshot=None):
    state=deepcopy(store(ws));snap=snapshot or ws.snapshot;cache={}
    for item in state['items']:
        if item['section'] not in cache:cache[item['section']]=facts(snap,item['section'])
        fs=cache[item['section']]
        if item['status'] in ['Подтверждён','Черновик ИИ','Действует']:
            error=number_error(item,item.get('evidence',[]))
            if error:item.update(status='Требует пересмотра',validationError=error)
            else:item['status']='Закрыт' if item.get('proposedStatus')=='Закрыт' else 'Действует' 
        if item['status'] not in ['Отклонён','Закрыт','Требует пересмотра'] and stale(item,fs):
            item['history'].append({k:deepcopy(v) for k,v in item.items() if k!='history'});item.update(status='Требует пересмотра',version=item['version']+1,invalidatedFor=fs['period'])
    return state

def commit_snapshot(ws,snapshot,now):
    """Persist facts' source snapshot and invalidation as one SQLite commit."""
    with ws.lock:
        state=visible(ws,snapshot)
        for section in snapshot['analytics']['sections']:
            old=next((s for s in ws.snapshot['analytics']['sections'] if s['id']==section['id']),{})
            if old and digest(facts(snapshot,section['id']))!=digest(facts(ws.snapshot,section['id'])):state['notifications'][section['id']]={'period':section['period'],'at':now()}
        with ws.db() as c:
            for k,v in [('runtimeSnapshot',snapshot),('analyticsFindings',state)]:c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',(k,json.dumps(v,ensure_ascii=False)))
        ws.snapshot=snapshot

def enrich(ws,data):
    state=visible(ws);data['analyticsFindings']=state
    for section in data['analytics']['sections']:
        section['facts']=facts(ws.snapshot,section['id']);section['factPeriods']={v['id']:facts(ws.snapshot,section['id'],v['id']) for v in section.get('snapshots',[]) if v.get('id')!=section['defaultPeriod']}
    current=latest_map(state)
    for d in data['decisions']:
        bindings=d.get('findingBindings',{})
        d['findingsNeedReview']=any(id not in current or current[id]['version']!=version or current[id]['status']!='Действует' for id,version in bindings.items())

def confirmed(ws,section=None,ids=None):
    if ids is not None and (not isinstance(ids,list) or any(not isinstance(id,str) for id in ids)):raise ValueError('Выберите выводы по ID')
    items=visible(ws)['items'];selected=[x for x in items if x['status']=='Действует' and (section is None or x['section']==section) and (ids is None or x['id'] in ids)]
    if ids is not None and (not isinstance(ids,list) or len(set(ids))!=len(ids) or set(ids)!={x['id'] for x in selected}):raise ValueError('Выберите подтверждённые актуальные выводы')
    return selected

def assemble(ws,obj,now):
    section=obj.get('section');fs=facts(ws.snapshot,section);prior=[i for i in visible(ws)['items'] if i['section']==section and i['status'] not in ['Отклонён','Закрыт']]
    all_facts_digest=digest(fs)
    ids=obj.get('factIds')
    if ids is not None:
        if not isinstance(ids,list) or not ids or len(set(ids))!=len(ids) or not set(ids)<={f['id'] for f in fs['items']}:raise ValueError('Выберите факты из этого среза')
        fs['selection']={'selected':len(ids),'total':len(fs['items'])};fs['items']=[f for f in fs['items'] if f['id'] in ids]
        for group in ['winners','losers']:fs[group]=[id for id in fs[group] if id in ids]
    schema=json.loads((HERE/'analysis_response.schema.json').read_text());id='analysis-'+secrets.token_hex(8)
    context={'goals':project_features.account(ws),'passport':workflow.passport(ws)['data'],'resultModel':result_model.get(ws)}
    p={'id':id,'kind':'analysis','section':section,'created':now(),'facts':fs,'factsDigest':all_facts_digest,'context':context,'previous':prior,'schema':schema,'importedIds':[]}
    prompt_input={k:deepcopy(v) for k,v in p.items() if k not in ['schema','text','importedIds','factsDigest']}
    prompt_input['previous']=[{k:v for k,v in i.items() if k not in ['history','factBindings']} for i in prior]
    p['text']=(HERE/'analysis_prompt.md').read_text()+'\n\n```json\n'+json.dumps(prompt_input,ensure_ascii=False,indent=2)+'\n```\n\nСхема ответа:\n```json\n'+json.dumps(schema,ensure_ascii=False,indent=2)+'\n```'
    if len(p['text'])>bridge.MAX_CHARS:raise ValueError('Пакет превышает 60 000 знаков. Выберите меньше фактов; данные не обрезались.')
    p.update(characters=len(p['text']),bytes=len(p['text'].encode()))
    with ws.lock:
        packages=ws.setting('generationPackages',{})
        if len(packages)>=100:raise ValueError('Достигнут лимит пакетов')
        packages[id]=p;ws.set('generationPackages',packages)
    return p

def import_response(ws,obj,Conflict,now):
    raw=obj.get('response','');model=obj.get('model','').strip()
    if not isinstance(raw,str) or len(raw)>300000 or not model or len(model)>200:raise ValueError('Укажите модель и JSON до 300 000 знаков')
    try:value=json.loads(raw)
    except (ValueError,TypeError):raise ValueError('Неверный JSON') from None
    with ws.lock:
        packages=ws.setting('generationPackages',{});p=packages.get(obj.get('id'))
        if not p or p.get('kind')!='analysis':raise ValueError('Пакет анализа не найден')
        bridge.validate(p['schema'],value);response_digest=digest(value)
        if value['packageId']!=p['id']:raise ValueError('packageId не совпадает')
        if p.get('responseDigest'):
            if p.get('responseDigest')==response_digest:return {'ids':p['importedIds'],'existing':True,'rejected':p.get('rejected',[])}
            raise Conflict('Этот пакет уже импортирован')
        if digest(facts(ws.snapshot,p['section'],p['facts']['periodId']))!=p['factsDigest']:raise Conflict('Факты изменились. Соберите новый пакет анализа')
        state=visible(ws);current=latest_map(state);prior={i['id']:i for i in p['previous']};seen=set();created=[];rejected=[]
        for item in value['findings']:
            old_id=item['previousId'];action=item['change']
            if old_id:
                if old_id not in prior or old_id in seen:raise ValueError('Неизвестный или повторный previousId')
                if digest(current.get(old_id))!=digest(prior[old_id]):raise Conflict('Вывод уже изменён. Соберите новый пакет')
                if action=='new':raise ValueError('У старого вывода нужен итог: confirmed, changed или closed')
                seen.add(old_id)
            elif action!='new':raise ValueError('Для нового вывода используйте change=new')
            allowed={f['id']:f for f in p['facts']['items']};ids=item['factIds']
            if len(set(ids))!=len(ids) or not ids or any(id not in allowed for id in ids):raise ValueError('Основания вывода должны ссылаться на факты пакета')
            if not re.search(r'\d',item['statement']):raise ValueError('В выводе нужно число из фактов')
            error=number_error(item,[allowed[id] for id in ids])
            if error:
                rejected.append({'statement':item['statement'],'error':error});continue
            old=current.get(old_id);id=old_id or 'finding-'+secrets.token_hex(8)
            fields={k:item[k] for k in ['statement','importance','confidence','missing','check','factIds','change']}
            history=deepcopy(old.get('history',[])) if old else []
            if old:history.append({k:v for k,v in old.items() if k!='history'})
            fields.update(id=id,section=p['section'],version=(old['version'] if old else 0)+1,status='Закрыт' if action=='closed' else 'Действует',proposedStatus='Закрыт' if action=='closed' else 'Подтверждён',period=p['facts']['period'],periodId=p['facts']['periodId'],factBindings={fid:allowed[fid]['fingerprint'] for fid in ids},evidence=[deepcopy(allowed[fid]) for fid in ids],model=model,created=now(),packageId=p['id'],history=history)
            created.append(fields)
        if seen!=set(prior):raise ValueError('Нужен итог по каждому предыдущему выводу')
        if not 3<=sum(i['change']!='closed' for i in value['findings'])<=7:raise ValueError('Нужно от 3 до 7 активных выводов')
        replace={x['id'] for x in created};state['items']=[i for i in state['items'] if i['id'] not in replace]+created
        p.update(importedIds=[i['id'] for i in created],responseDigest=response_digest,rejected=rejected);packages[p['id']]=p
        with ws.db() as c:
            for k,v in [('generationPackages',packages),('analyticsFindings',state)]:c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',(k,json.dumps(v,ensure_ascii=False)))
        return {'ids':p['importedIds'],'existing':False,'rejected':rejected}

def review(ws,obj,Conflict,now):
    with ws.lock:
        state=visible(ws);item=latest_map(state).get(obj.get('id'))
        if not item:raise ValueError('Вывод не найден')
        if item['version']!=obj.get('version'):raise Conflict('Вывод уже изменён. Обновите страницу')
        if item['status'] not in ['Черновик ИИ','Действует']:raise ValueError('Вывод уже не действует')
        if obj.get('action')!='reject':raise ValueError('Выберите действие')
        reason=str(obj.get('reason','')).strip()
        item['history'].append({k:deepcopy(v) for k,v in item.items() if k!='history'});item.update(version=item['version']+1,status=item['proposedStatus'] if obj['action']=='confirm' else 'Отклонён',reviewed=now(),actor='Менеджер проекта',reason=reason)
        if not any(i['section']==item['section'] and i['status'] in ['Требует пересмотра','Черновик ИИ'] for i in state['items']):state['notifications'].pop(item['section'],None)
        ws.set('analyticsFindings',state);return item


def fragment(item):
    return {k:deepcopy(v) for k,v in item.items() if k in ['id','section','version','status','statement','importance','confidence','missing','check','period','evidence','packageId']}

def summary(ws,section,period=None):
    fs=facts(ws.snapshot,section,period);total=len(fs['items']);fs['items']=[f for f in fs['items'] if f['kind']=='kpi'];fs['winners']=[];fs['losers']=[];fs['selection']={'selected':len(fs['items']),'total':total,'rule':'KPI подраздела; подробные основания — в выбранных подтверждённых выводах'};return fs
