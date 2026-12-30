"""PA09. Approximate fixed-horizon A/B sizing and immutable test plans, no AI."""
import math,copy,json
from statistics import NormalDist
import entity_details as ed
SOURCE='https://www.statsmodels.org/stable/generated/statsmodels.stats.proportion.power_proportions_2indep.html'
PROTECTED={'method','methodKey','baseline','target','period','startDate','endDate','releaseDate','forecast','forecastRange','calculator','experimentUrl'}

def number(v,label):
    try:x=float(str(v).replace(',','.'))
    except (ValueError,TypeError):raise ValueError('Укажите число: '+label) from None
    if isinstance(v,bool) or not math.isfinite(x):raise ValueError('Проверьте число: '+label)
    return x

def calculate(data):
    conversion=number(data.get('conversion'),'базовая конверсия');effect=number(data.get('effect'),'минимальный эффект');traffic=number(data.get('traffic'),'трафик в неделю')
    p=conversion/100;q=p*(1+effect/100)
    if not 0<p<1 or not 0<effect<=10000 or not p<q<1 or not 0<traffic<=1e12:raise ValueError('Конверсия — от 0 до 100%, эффект — положительный относительный рост, итоговая конверсия — ниже 100%, трафик — больше нуля.')
    pooled=(p+q)/2;normal=NormalDist();n=math.ceil(((normal.inv_cdf(.975)*math.sqrt(2*pooled*(1-pooled))+normal.inv_cdf(.8)*math.sqrt(p*(1-p)+q*(1-q)))/(q-p))**2)
    weeks=math.ceil(2*n/traffic)
    return {'perGroup':n,'total':2*n,'weeks':weeks,'over12':weeks>12,'targetConversion':q*100,'confidence':95,'power':80,'split':'50/50','source':SOURCE,'alternatives':[{'id':'ux','name':'UX-тест на 5–7 целевых пользователях','period':'1–2 недели'},{'id':'control','name':'До/после с контрольной группой страниц','period':'4–8 недель'},{'id':'crm','name':'Промежуточные действия + журнал заявок','period':'6–12 недель'},{'id':'seo','name':'До/после по набору запросов','period':'6–12 недель'}] if weeks>12 else []}

def guard(ws,kind,id,detail,testing=None,core=None):
    testing=testing or {};core=core or {};old=detail.get('testing',{})
    if kind=='task' and any(id in d.get('planTaskIds',[]) and d.get('lifecycleStage') for d in ws.decisions()) and testing:raise ValueError('Проверка связанного мероприятия редактируется в исходном решении: откройте его карточку теста.')
    frozen=old.get('frozenPlan')
    if not frozen and old.get('state') not in ['Тестирование','Успешно закрыто','На доработку'] and not (kind=='decision' and ws.decision(id).get('lifecycleStage') in ['Тест','Подтверждено']):return
    if 'forecastRange' in core:
        d=ws.decision(id)
        if core['forecastRange']!=d.get('forecastRange',{}):raise ValueError('Прогноз зафиксирован при старте. Создайте новую версию плана с причиной.')
    if any(k in testing and testing[k]!=old.get(k) for k in PROTECTED):raise ValueError('План проверки зафиксирован. Создайте новую версию с причиной.')
    if 'metrics' in testing:
        before=old.get('metrics',[]);after=testing['metrics']
        if len(before)!=len(after) or any(any(a.get(k,'')!=b.get(k,'') for k in ['name','unit','baseline','plan','source']) for a,b in zip(before,after)):raise ValueError('KPI и план проверки зафиксированы; можно вносить только фактический результат.')

def freeze(d,t,now):
    rng=d['plannedForecast'].get('range',{}) if d.get('plannedForecast') else d.get('forecastRange') or t.get('forecastRange',{})
    if (not d.get('growthOrigin') or d.get('kpiMetricIds')) and not all(str(rng.get(k,'')).strip() for k in ['pessimistic','base','optimistic','assumptions','horizon']):raise ValueError('Перед стартом заполните три сценария, допущения и срок прогноза')
    if any(t.get(k) in (None,'') for k in ['method','baseline','target','period','releaseDate']):raise ValueError('Перед стартом укажите метод, исходную точку, цель, период и дату релиза')
    calc=t.get('calculator') or {};estimate=calculate(calc) if all(calc.get(k) not in (None,'') for k in ['conversion','effect','traffic']) else None
    if t.get('methodKey')=='varioqub' and estimate is None:raise ValueError('Для A/B-теста заполните калькулятор срока')
    return {'at':now(),'decisionVersion':d.get('version'),'planVersion':t.get('planVersion',1),'forecastRange':copy.deepcopy(rng),**{k:copy.deepcopy(t.get(k)) for k in PROTECTED if k not in ['forecastRange']},'metrics':copy.deepcopy(t.get('metrics',[])),'sampleEstimate':estimate}

def act(ws,obj,Conflict,now):
    import lifecycle
    kind=obj.get('kind');id=obj.get('id')
    if kind not in ['decision','task']:raise ValueError('Неизвестная карточка теста')
    with ws.lock:
        detail=ed.get(ws,kind,id);d=ws.decision(id) if kind=='decision' else None
        if obj.get('detailVersion')!=detail['version'] or d and obj.get('version')!=d['version']:raise Conflict('Карточка изменилась. Обновите данные перед действием.')
        if kind=='task' and any(id in x.get('planTaskIds',[]) and x.get('lifecycleStage') for x in ws.decisions()):raise ValueError('Действие выполняется в исходном решении связанного мероприятия')
        if obj.get('action')=='start':
            if d:return lifecycle.advance(ws,{'id':id,'version':d['version'],'target':'Тест'},Conflict,now)
            if detail['testing'].get('frozenPlan'):raise ValueError('Тест уже начат')
            detail['testing']['frozenPlan']=freeze({},detail['testing'],now);detail['testing']['state']='Тестирование'
        elif obj.get('action')=='new-version':
            reason=ed.text(obj,'reason',4000,True)
            if not detail['testing'].get('frozenPlan') and detail['testing'].get('state') not in ['Тестирование','Успешно закрыто','На доработку'] and not (d and d.get('lifecycleStage') in ['Тест','Подтверждено']):raise ValueError('Зафиксированного плана пока нет')
            detail.setdefault('testHistory',[]).append({**copy.deepcopy(detail['testing']),'forecastRange':copy.deepcopy((d or {}).get('forecastRange') or detail['testing'].get('forecastRange',{})),'reason':reason,'saved':now()})
            t=detail['testing'];t.pop('frozenPlan',None);t.update(state='Подготовка',planVersion=t.get('planVersion',1)+1,actual='',conclusion='',evidence='');t['metrics']=[{**m,'actual':''} for m in t.get('metrics',[])]
            if d:
                data={k:v for k,v in d.items() if k not in ['stage','version','updated']}
                if data.get('lastApproval'):data.setdefault('approvalHistory',[]).append(data.pop('lastApproval'))
                data['lifecycleStage']='На проработке';data.setdefault('lifecycleHistory',[]).append({'at':now(),'actor':'Менеджер проекта','from':lifecycle.stage(d),'to':'На проработке','reason':reason,'newTestVersion':t['planVersion']})
        else:raise ValueError('Неизвестное действие проверки')
        with ws.db() as c:
            if d:c.execute('UPDATE decisions SET data=?,version=version+1,updated=? WHERE id=?',(json.dumps(data,ensure_ascii=False),now(),id))
            c.execute('INSERT INTO entity_details VALUES(?,?,?,?,?) ON CONFLICT(kind,entity) DO UPDATE SET data=excluded.data,version=excluded.version,updated=excluded.updated',(kind,id,json.dumps(ed.stored(detail),ensure_ascii=False),detail['version']+1,now()))
        return {'saved':True}

def enrich(data):
    """One current test per linked decision; keep the approved task snapshot available."""
    actual={t['id'] for year in data['plan']['years'] for t in year['tasks']};owners={}
    for d in data['decisions']:
        if d.get('lifecycleStage'):
            for id in d.get('planTaskIds',[]):
                if id in actual:owners.setdefault(id,[]).append(d)
    for id,items in owners.items():
        if len(items)!=1:continue
        d=items[0];slot=data.setdefault('taskDetails',{}).setdefault(id,{})
        slot['testingSnapshot']=copy.deepcopy(slot.get('testing',{}));slot['testingOwnerDecisionId']=d['id'];slot['testing']={**copy.deepcopy(d.get('testingSummary',{})),'forecastRange':copy.deepcopy(d.get('forecastRange',{}))};data.setdefault('taskTesting',{})[id]=slot['testing']
