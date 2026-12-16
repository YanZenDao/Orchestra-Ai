"""Project passport, resource estimates and batch briefs; no model calls."""
import json,secrets,math,hashlib
from copy import deepcopy
import entity_details as ed

PASSPORT={'company':['website','description','specialization','activities','solutions'],'audience':['segments','needs','criteria'],'philosophy':['mission','vision','principles','values']}

def passport(ws):
    return {'version':ws.setting('passportVersion',0),'data':ws.setting('passport',{})}

def save_passport(ws,obj,Conflict,now):
    with ws.lock:
        current=passport(ws)
        if obj.get('version')!=current['version']:raise Conflict('Паспорт уже изменён. Обновите страницу.')
        section=obj.get('section')
        if section not in PASSPORT:raise ValueError('Неизвестный подраздел паспорта')
        from project_library import website
        if section=='company':website(obj.get('data',{}).get('website',''))
        data=deepcopy(current['data']);data[section]={k:ed.text(obj.get('data',{}),k,20000) for k in PASSPORT[section]}
        with ws.db() as c:
            for key,value in [('passport',data),('passportVersion',current['version']+1)]:c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',(key,json.dumps(value,ensure_ascii=False)))
        ws.audit('passport',section,{'version':current['version']+1});return passport(ws)

def number(data,key,maximum=1000000):
    value=data.get(key)
    if value in (None,''):return None
    try:v=float(value)
    except (ValueError,TypeError):raise ValueError('Проверьте числовое поле: '+key) from None
    if isinstance(value,bool) or not math.isfinite(v) or not 0<=v<=maximum:raise ValueError('Недопустимая оценка: '+key)
    return v

def estimate(data):
    result={k:number(data,k) for k in ['hoursMin','hoursMax','durationDays']};result['rate']=number(data,'rate',1000000)
    if (result['hoursMin'] is None)!=(result['hoursMax'] is None):raise ValueError('Укажите обе границы оценки часов')
    if result['hoursMin'] is not None and result['hoursMin']>result['hoursMax']:raise ValueError('Минимум часов превышает максимум')
    result.update({k:ed.text(data,k,14000) for k in ['assumptions','basis','breakdown']})
    result['costMin']=round(result['hoursMin']*result['rate'],2) if result['hoursMin'] is not None and result['rate'] is not None else None
    result['costMax']=round(result['hoursMax']*result['rate'],2) if result['hoursMax'] is not None and result['rate'] is not None else None
    result['state']='Предварительная оценка';return result

def enrich(ws,data):
    import project_library
    project_library.enrich(ws,data)
    data['passport']=passport(ws);data['batches']=ws.setting('solutionBatches',[])
    data['competitorEdits']=ws.setting('competitorEdits',{});data['competitorObservations']=observations(ws)
    data['competitorAudits']=ws.setting('competitorAudits',[])[-30:]
    with ws.db() as c:details={(r['kind'],r['entity']):json.loads(r['data']) for r in c.execute('select kind,entity,data from entity_details')}
    data['taskDetails']={id:v for (kind,id),v in details.items() if kind=='task'}
    for d in data['decisions']:
        d['estimate']=details.get(('decision',d['id']),{}).get('estimate',{})
        d['testingSummary']=details.get(('decision',d['id']),{}).get('testing',{})
    return data

def batch_request(ws,obj,Conflict,now):
    import project_features as pf
    payload=obj.get('data',{})
    if payload.get('mode','single')=='single':return pf.solution_request_single(ws,obj,Conflict,now)
    if payload.get('mode')!='batch':raise ValueError('Выберите единичное решение или пакет')
    fields={k:ed.text(payload,k,required=k in ['title','goal','kpi','method']) for k in ['title','goal','kpi','method','forecast']}
    count=payload.get('count',3)
    try:count=int(count)
    except (ValueError,TypeError):raise ValueError('Укажите количество решений') from None
    if not 2<=count<=20:raise ValueError('В пакете от 2 до 20 решений')
    growth=payload.get('growth','traffic')
    if growth not in ['traffic','sales','brand']:raise ValueError('Выберите цель пакета')
    basis=pf.validate_basis(ws,payload.get('basis',[]));observations=validate_observations(ws,payload.get('observations',[]))
    if payload.get('priority','P2') not in pf.PRIORITIES:raise ValueError('Выберите приоритет')
    directions=payload.get('directions',[])
    if not isinstance(directions,list) or not 1<=len(directions)<=12 or any(not isinstance(v,str) or not 1<=len(v)<=150 for v in directions):raise ValueError('Выберите направления')
    batch={**fields,'id':'batch-'+secrets.token_hex(8),'count':count,'growth':growth,'basis':basis,'observations':observations,'directions':directions,'priority':payload.get('priority','P2'),'created':now(),'state':'Задание сохранено · ИИ выключен','generated':False,'decisionIds':[]}
    with ws.lock:
        batches=ws.setting('solutionBatches',[])
        if len(batches)>=200:raise ValueError('Достигнут лимит пакетов')
        ws.set('solutionBatches',batches+[batch])
    ws.audit('batch-request',batch['id'],{'count':count,'generationCalls':0});return {'batchId':batch['id'],'generated':False,'count':0}

def observations(ws):
    edits=ws.setting('competitorEdits',{});out=[]
    for matrix in ws.snapshot['research']['competitors']['matrices']:
        for row in matrix['rows']:out.append({**deepcopy(row),**edits.get(row['id'],{}),'matrix':matrix['id']})
    from project_library import structure_observations
    out.extend({**r,**edits.get(r['id'],{})} for r in structure_observations(ws))
    seen={r['id'] for r in out}
    for audit in reversed(ws.setting('competitorAudits',[])):
        if audit['direction']!='articles':continue
        for result in audit['results']:
            for article in result.get('articles',[]):
                id='article-'+hashlib.sha256(article['url'].encode()).hexdigest()[:16]
                if id in seen:continue
                seen.add(id);out.append({'id':id,'title':article['title'],'group':'Публикации','matrix':'articles','cells':[{'participantId':result['id'],'text':'Публикация обнаружена '+audit['created']+'. Содержание требует прочтения; дата публикации не подтверждена.','url':article['url']}],'gstApplication':'','forecast':'','kpi':'',**edits.get(id,{})})
    return out

def validate_observations(ws,ids):
    allowed={r['id'] for r in observations(ws) if not r.get('archived') and not r.get('deleted')}
    if not isinstance(ids,list) or len(ids)>100 or any(not isinstance(id,str) or id not in allowed for id in ids):raise ValueError('Наблюдение конкурентов недоступно')
    return list(dict.fromkeys(ids))

def observation_update(ws,obj,Conflict,now):
    ids=obj.get('ids',[]);action=obj.get('action')
    with ws.lock:
        rows={r['id']:r for r in observations(ws)}
        if not isinstance(ids,list) or not 1<=len(ids)<=100 or any(not isinstance(id,str) or id not in rows for id in ids):raise ValueError('Выберите доступные наблюдения')
        ids=list(dict.fromkeys(ids));edits=ws.setting('competitorEdits',{})
        for id in ids:
            old=edits.get(id,{});version=old.get('version',0)
            expected=obj.get('versions',{}).get(id) if isinstance(obj.get('versions'),dict) else obj.get('version') if len(ids)==1 else None
            if expected!=version:raise Conflict('Наблюдение изменено. Обновите страницу.')
            if action=='archive':changes={'archived':True,'deleted':False}
            elif action=='delete':changes={'deleted':True,'archived':False}
            elif action=='restore':changes={'archived':False,'deleted':False}
            elif action=='edit' and len(ids)==1 and not rows[id].get('deleted'):changes={k:ed.text(obj.get('data',{}),k,required=k=='title') for k in ['title','gstApplication','forecast','kpi','note']}
            else:raise ValueError('Недопустимое действие')
            edits[id]={**old,**changes,'version':version+1,'updated':now()}
        ws.set('competitorEdits',edits)
    ws.audit('competitor-observation',','.join(ids),{'action':action});return {'saved':len(ids)}


def save_batch(ws,obj,Conflict,now):
    with ws.lock:
        batches=ws.setting('solutionBatches',[]);batch=next((b for b in batches if b['id']==obj.get('id')),None)
        if not batch:raise ValueError('Комплекс не найден')
        if obj.get('version')!=batch.get('version',0):raise Conflict('Комплекс изменён. Обновите страницу.')
        payload=obj.get('data',{})
        for key in ['title','description','goal','rationale','influence','kpi']:
            batch[key]=ed.text(payload,key,required=key in ['title','goal'])
        batch['version']=batch.get('version',0)+1;batch['updated']=now();ws.set('solutionBatches',batches)
        ws.audit('batch-description',batch['id'],{'version':batch['version']});return batch
