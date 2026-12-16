"""PA04: local context package and validated manual AI-response import, zero provider calls."""
import json,secrets,hashlib,math
from pathlib import Path
import workflow,project_features,entity_details as ed
HERE=Path(__file__).parent;MAX_CHARS=60000

def validate(schema,value,path='$'):
    typ=schema.get('type');ok={'object':isinstance(value,dict),'array':isinstance(value,list),'string':isinstance(value,str),'number':isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value) if isinstance(value,(int,float)) else False}
    if typ and not ok.get(typ,False):raise ValueError(path+': ожидается '+typ)
    if 'enum' in schema and value not in schema['enum']:raise ValueError(path+': значение вне списка')
    if typ=='object':
        missing=set(schema.get('required',[]))-set(value)
        if missing:raise ValueError(path+': отсутствуют '+', '.join(sorted(missing)))
        props=schema.get('properties',{})
        if schema.get('additionalProperties') is False and set(value)-set(props):raise ValueError(path+': неизвестные поля '+', '.join(sorted(set(value)-set(props))))
        for k,v in value.items():
            if k in props:validate(props[k],v,path+'.'+k)
    if typ=='array':
        if not schema.get('minItems',0)<=len(value)<=schema.get('maxItems',100):raise ValueError(path+': недопустимое количество элементов')
        for i,v in enumerate(value):validate(schema.get('items',{}),v,path+'['+str(i)+']')
    if typ=='string' and ((not value.strip() and not schema.get('allowEmpty')) or len(value)>14000):raise ValueError(path+': нужен непустой текст до 14000 знаков')
    if typ=='number' and value<schema.get('minimum',-math.inf):raise ValueError(path+': число меньше допустимого')

def assemble(ws,obj,now):
    data=obj.get('data',{});basis=project_features.validate_basis(ws,data.get('basis',[]));selected=workflow.validate_observations(ws,data.get('observations',[]));fragments=[]
    fields={k:ed.text(data,k,required=k in ['title','goal']) for k in ['title','goal','kpi','method','forecast']}
    mode=data.get('mode','single')
    try:count=1 if mode=='single' else int(data.get('count',3))
    except (TypeError,ValueError):raise ValueError('Укажите число решений') from None
    if mode not in ['single','batch'] or (mode=='batch' and not 2<=count<=20):raise ValueError('Комплекс содержит от 2 до 20 решений')
    priority=data.get('priority','P2')
    if priority not in project_features.PRIORITIES:raise ValueError('Выберите приоритет')
    fields.update(mode=mode,count=count,growth=data.get('growth','') if mode=='batch' else '',priority=priority)
    directions=data.get('directions',[])
    if not isinstance(directions,list) or not directions or any(not isinstance(x,str) or len(x)>150 for x in directions):raise ValueError('Выберите направления')
    def add(id,title,content,source):fragments.append({'id':id,'title':title,'source':source,'data':content})
    observations={r['id']:r for r in workflow.observations(ws)}
    for id in selected:add(id,observations[id]['title'],observations[id],'#competitors/observation?id='+id)
    passport=workflow.passport(ws)['data']
    for section,title in [('company','Компания'),('audience','Портрет ЦА'),('philosophy','Философия')]:
        if 'account/'+section in basis:add('account/'+section,title,passport.get(section,{}) or {'status':'Нет заполненных данных'},'#account/'+section)
    import result_model
    if 'account/model' in basis:add('account/model','Модель результата',result_model.get(ws),'#account/model')
    acc=project_features.account(ws)
    if 'account/goals' in basis:add('account/goals','Цели и задачи',{'goal':acc['goal'],'tasks':acc['tasks']},'#account/goals')
    if 'account/strategy' in basis:add('account/strategy','Стратегия',acc['selectedDirections'],'#account/strategy')
    for section in ws.snapshot['analytics']['sections']:
        if 'analytics/'+section['id'] not in basis:continue
        period=obj.get('periods',{}).get(section['id']);view=next((v for v in section.get('snapshots',[]) if v['id']==period),section)
        import analytics_findings as af
        add('analytics/'+section['id'],section['title'],af.summary(ws,section['id'],period),'#analytics/'+section['id']+'?tab=data')
        for finding in af.confirmed(ws,section['id'],ids=data.get('findings') or None):add(finding['id'],finding['statement'],af.fragment(finding),'#analytics/'+section['id']+'?tab=analysis&finding='+finding['id'])
    import analytics_findings as af
    for finding in af.confirmed(ws,ids=data.get('findings',[])):
        if finding['id'] not in {f['id'] for f in fragments}:add(finding['id'],finding['statement'],af.fragment(finding),'#analytics/'+finding['section']+'?tab=analysis&finding='+finding['id'])
    for matrix in ws.snapshot['research']['competitors']['matrices']:
        if 'competitors/'+matrix['id'] in basis and not selected:
            ids={r['id'] for r in fragments}
            for r in workflow.observations(ws):
                if r['matrix']==matrix['id'] and r['id'] not in ids and not r.get('archived') and not r.get('deleted'):add(r['id'],r['title'],r,'#competitors/observation?id='+r['id'])
    if 'work/decisions' in basis:add('work/decisions','Текущие решения',[{k:d.get(k) for k in ['id','title','goal','lifecycleStage','planTaskIds']} for d in ws.decisions()],'#work/decisions')
    from app import extract_plan
    if 'work/plan' in basis:add('work/plan','План проекта',[{k:t.get(k) for k in ['id','title','month','year','status']} for y in extract_plan(ws.root)['years'] for t in y['tasks']],'#work/plan')
    if 'materials/all' in basis:add('materials/all','Материалы клиента',[{k:m.get(k) for k in ['id','title','url','category']} for m in ws.snapshot['research'].get('clientMaterials',[])],'#materials/all')
    id='pkg-'+secrets.token_hex(8);schema=json.loads((HERE/'bridge_response.schema.json').read_text());record={'id':id,'created':now(),'task':fields,'basis':basis,'directions':directions,'observations':selected,'findingIds':data.get('findings',[]),'fragments':fragments,'schema':schema,'importedIds':[]}
    text=(HERE/'bridge_prompt.md').read_text()+'\n\n## Задание и факты\n\n```json\n'+json.dumps({k:v for k,v in record.items() if k not in ['schema','importedIds']},ensure_ascii=False,separators=(',',':'))+'\n```\n\n## Формат ответа\n\n```json\n'+json.dumps(schema,ensure_ascii=False,indent=2)+'\n```\n'
    if len(text)>MAX_CHARS:raise ValueError('Пакет: '+str(len(text))+' знаков, предел 60 000. Уберите часть оснований и соберите заново; данные не обрезались.')
    record.update(text=text,characters=len(text),bytes=len(text.encode()))
    with ws.lock:
        packages=ws.setting('generationPackages',{})
        if len(packages)>=100:raise ValueError('Достигнут лимит сохранённых пакетов')
        packages[id]=record;ws.set('generationPackages',packages)
    ws.audit('bridge-package',id,{'characters':len(text),'generationCalls':0});return record

def import_response(ws,obj,Conflict,now):
    raw=ed.text(obj,'response',300000,True);model=ed.text(obj,'model',200,True)
    try:value=json.loads(raw)
    except (json.JSONDecodeError,ValueError) as e:raise ValueError('Неверный JSON: '+str(e)[:200]) from None
    with ws.lock:
        packages=ws.setting('generationPackages',{});p=packages.get(obj.get('id'))
        if not p:raise ValueError('Пакет не найден')
        if p.get('kind')=='analysis':raise ValueError('Используйте импорт анализа')
        import analytics_findings as af
        finding_fragments=[f for f in p['fragments'] if f['id'].startswith('finding-')]
        current={i['id']:i for i in af.confirmed(ws)}
        for f in finding_fragments:
            if f['id'] not in current or current[f['id']]['version']!=f['data']['version']:raise Conflict('Вывод-основание изменён. Соберите новый пакет')
        validate(p.get('schema') or json.loads((HERE/'bridge_response.schema.json').read_text()),value)
        if value['packageId']!=p['id']:raise ValueError('packageId не совпадает с выбранным пакетом')
        digest=hashlib.sha256(raw.encode()).hexdigest()
        if p.get('importedIds'):
            if p.get('responseDigest')==digest:return {'ids':p['importedIds'],'existing':True}
            raise ValueError('Ответ для этого пакета уже импортирован. Соберите новый пакет для другой версии.')
        allowed={f['id'] for f in p['fragments']};titles={d['title'].strip().casefold() for d in ws.decisions()};created=[]
        for i,item in enumerate(value['decisions']):
            prefix='decisions['+str(i)+']'
            if item['priority'] not in project_features.PRIORITIES:raise ValueError(prefix+': неизвестный приоритет')
            if not 1<=len(item['directions'])<=12:raise ValueError(prefix+': выберите 1–12 направлений')
            if p.get('findingIds') and not set(p['findingIds']).intersection(item['basis']):raise ValueError(prefix+': укажите выбранный подтверждённый вывод в основаниях')
            if not item['basis'] or any(id not in allowed for id in item['basis']):raise ValueError(prefix+': основание отсутствует в пакете')
            if item['hours']['min']>item['hours']['max']:raise ValueError(prefix+': минимум часов больше максимума')
            title=item['title'].strip()
            if title.casefold() in titles:raise ValueError(prefix+': название уже используется. Уточните отличие решения.')
            titles.add(title.casefold());id='d-'+secrets.token_hex(8);rng=item['forecast'];forecast='Пессимистичный: '+rng['pessimistic']+'\nБазовый: '+rng['base']+'\nОптимистичный: '+rng['optimistic']+'\nДопущения: '+rng['assumptions']+'\nСрок: '+rng['horizon']
            d={k:item[k] for k in ['title','directions','priority','problem','goal','tasks','rationale','scope','kpi','unknown','risks']};d.update(alternatives=item.get('alternatives',[]),materialPlan=item.get('materials',[]),id=id,direction=' · '.join(item['directions']),forecast=forecast,forecastRange=rng,generationBasis=p['basis'],evidenceIds=item['basis'],observationIds=list(dict.fromkeys([x for x in item['basis'] if x in p['observations']]+p['observations'])),lifecycleStage='На проработке',lifecycleHistory=[{'at':now(),'actor':'Менеджер проекта · импорт','from':None,'to':'На проработке','reason':'Импорт ответа '+model}],aiDraft=True,generationMetadata={'model':model,'date':now(),'packageId':p['id'],'responseDigest':digest},planTaskIds=[],planTasks=[],clientDecision='Не направлено',readiness='Черновик ИИ')
            d['analyticsSections']=list(dict.fromkeys([b.split('/',1)[1] for b in p['basis'] if b.startswith('analytics/')]+[f['data']['section'] for f in finding_fragments if f['id'] in item['basis']]))
            d['findingBindings']={f['id']:f['data']['version'] for f in finding_fragments if f['id'] in item['basis']}
            estimate=workflow.estimate({'hoursMin':item['hours']['min'],'hoursMax':item['hours']['max'],'rate':2500,'breakdown':item['tasks'],'assumptions':rng['assumptions'],'basis':'Предварительная оценка из ответа '+model})
            detail={'materials':[],'briefs':[],'estimate':estimate,'testing':{'state':'Не начато','method':item['method'],'target':item['kpi'],'forecast':forecast,'hypothesis':item['scope']}}
            created.append((d,detail))
        batch=None
        if len(created)>1:
            bid='batch-'+secrets.token_hex(8);batch={'id':bid,'title':p['task']['title'],'goal':p['task']['goal'],'count':len(created),'decisionIds':[d['id'] for d,_ in created],'basis':p['basis'],'observations':p['observations'],'kpi':p['task']['kpi'],'created':now(),'generated':True,'packageId':p['id'],'state':'Черновики ИИ'}
            for d,_ in created:d['batchId']=bid
        p.update(importedIds=[d['id'] for d,_ in created],responseDigest=digest,importedAt=now());packages[p['id']]=p
        with ws.db() as c:
            for d,detail in created:
                c.execute('INSERT INTO decisions(id,data,stage,updated) VALUES(?,?,?,?)',(d['id'],json.dumps(d,ensure_ascii=False),'Черновик',now()));c.execute('INSERT INTO entity_details VALUES(?,?,?,?,?)',('decision',d['id'],json.dumps(detail,ensure_ascii=False),1,now()))
            c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',('generationPackages',json.dumps(packages,ensure_ascii=False)))
            if batch:c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',('solutionBatches',json.dumps(ws.setting('solutionBatches',[])+[batch],ensure_ascii=False)))
        ws.audit('bridge-import',p['id'],{'ids':p['importedIds'],'model':model,'generationCalls':0});return {'ids':p['importedIds'],'existing':False,'batchId':batch['id'] if batch else None}
