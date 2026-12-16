"""Project goals, selected strategy and shared decision vocabulary. No model calls."""
import json,hashlib,math,secrets
from pathlib import Path
from datetime import datetime
from io import BytesIO

GOAL='Формируем решения для развития компании на основе аналитики данных.'
PRIORITIES=['P0','P1','P2','P3']
PUBLIC_STATUSES=['На проработке','Готово к согласованию','На согласовании','Согласовано','В плане','Тестирование','Успешно закрыто','На доработку','Отложено']
EXTRA_DIRECTIONS=[('Контент и экспертность','Развиваем полезные материалы для аудитории проекта.','Вовлечённость, поисковые входы, подтверждённые обращения.'),('Конверсия и обращения','Улучшаем маршрут от знакомства до предметного обращения.','Доставленные и квалифицированные обращения.'),('Техническое развитие','Повышаем доступность, работоспособность и качество внедрений.','Ошибки, доступность, приёмка релизов.')]

def option(title,text='',kpi='',custom=False):
    return {'id':('custom-' if custom else 'strategy-')+hashlib.sha256(title.encode()).hexdigest()[:12],'title':title,'text':text,'kpi':kpi,'custom':custom}

def account(ws):
    saved=ws.setting('personal',{}).get('gst',{}).get('_account',{})
    defaults=[option(d['title'],d.get('text',''),d.get('kpi','')) for d in ws.snapshot['strategy']['directions']]
    options=defaults+[option(*d) for d in EXTRA_DIRECTIONS]+saved.get('customDirections',[])
    selected=saved.get('strategySelection',[d['id'] for d in defaults])
    return {'version':ws.setting('accountVersion',0),'goal':saved.get('goal') or GOAL,'tasks':saved.get('tasks',saved.get('qualification','')),'options':options,'selected':selected,'selectedDirections':[d for d in options if d['id'] in selected]}

def save_account(ws,obj,Conflict,now):
    with ws.lock:
        current=account(ws)
        if obj.get('version')!=current['version']:raise Conflict('Цели или стратегия уже изменены. Обновите страницу перед сохранением.')
        payload=obj.get('data',{})
        if not isinstance(payload,dict):raise ValueError('Неверные данные проекта')
        personal=ws.setting('personal',{});old=personal.setdefault('gst',{}).get('_account',{});next_value=dict(old)
        for key in ['goal','tasks']:
            if key in payload:
                value=payload[key]
                if not isinstance(value,str) or len(value)>14000:raise ValueError('Слишком длинный текст: '+key)
                next_value[key]=value.strip()
        custom=list(old.get('customDirections',[]))
        if payload.get('customTitle'):
            title=payload['customTitle'];text=payload.get('customText','')
            if not isinstance(title,str) or not 1<=len(title.strip())<=120 or not isinstance(text,str) or len(text)>2000:raise ValueError('Проверьте название и описание направления')
            title=title.strip()
            existing=next((d for d in current['options'] if d['title'].casefold()==title.casefold()),None)
            added=existing or option(title,text.strip(),'',True)
            if not existing:
                if len(custom)>=20:raise ValueError('Можно добавить до 20 собственных направлений')
                custom.append(added)
            next_value['customDirections']=custom
        if 'selected' in payload:
            chosen=payload['selected'];allowed={d['id'] for d in current['options']}|{d['id'] for d in custom}
            if not isinstance(chosen,list) or len(chosen)>50 or any(not isinstance(v,str) or v not in allowed for v in chosen):raise ValueError('Выберите направления из списка')
            next_value['strategySelection']=list(dict.fromkeys(chosen))
        if payload.get('customTitle'):
            chosen=next_value.get('strategySelection',current['selected']);next_value['strategySelection']=list(dict.fromkeys(chosen+[added['id']]))
        personal['gst']['_account']=next_value;version=current['version']+1
        with ws.db() as c:
            for key,value in [('personal',personal),('accountVersion',version)]:c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',(key,json.dumps(value,ensure_ascii=False)))
        ws.audit('project-orientations','gst',{'version':version,'fields':list(payload),'selected':next_value.get('strategySelection',current['selected'])})
        return account(ws)

def workflow_status(d,testing=None):
    from lifecycle import stage
    return stage(d,testing)


def context_catalog(ws):
    entries=[('account/model','Модель результата','Паспорт проекта'),('account/goals','Цели и задачи проекта','Цели и задачи'),('account/strategy','Выбранная стратегия','Цели и задачи'),('account/company','Компания','Паспорт проекта'),('account/audience','Портрет ЦА','Паспорт проекта'),('account/philosophy','Философия','Паспорт проекта')]
    entries += [('analytics/'+s['id'],s['title'],'Аналитика') for s in ws.snapshot['analytics']['sections']]
    entries += [('competitors/'+m['id'],m['title'],'Конкуренты') for m in ws.snapshot['research']['competitors']['matrices']]
    entries += [('competitors/structure','Структура и SEO','Конкуренты'),('competitors/articles','Статьи конкурентов','Конкуренты'),('work/decisions','Решения и гипотезы','Работа проекта'),('work/plan','План мероприятий','Работа проекта'),('website','Сайт и структура страниц','Работа проекта'),('results/overview','Готовые результаты','Работа проекта'),('materials/all','Документы и сведения клиента','Материалы клиента')]
    return [{'id':id,'title':title,'group':group} for id,title,group in entries]

def validate_basis(ws,value):
    allowed={e['id'] for e in context_catalog(ws)}
    if not isinstance(value,list) or not value or len(value)>len(allowed) or any(not isinstance(v,str) or v not in allowed for v in value):raise ValueError('Выберите разделы и подразделы для проработки')
    return list(dict.fromkeys(value))

def positions(ws):
    section=next((s for s in ws.snapshot['analytics']['sections'] if s['id']=='positions'),None)
    if not section or not section.get('sources'):return {'average':None,'reason':'Нет источника позиций'}
    src=section['sources'][0]
    try:
        file=ws.permitted(src['path']);raw=file.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        if src.get('sha256') and src['sha256']!=digest:return {'average':None,'reason':'Выгрузка изменилась: обновите аналитику перед расчётом'}
        cache=getattr(ws,'_positions_metric_cache',None)
        if cache and cache[0]==digest:return cache[1]
        import openpyxl
        book=openpyxl.load_workbook(BytesIO(raw),read_only=True,data_only=True)
        try:
            rows=book.active.iter_rows(values_only=True);header=next(rows);dates=[(value,i) for i,value in enumerate(header) if isinstance(value,datetime)]
            if not dates:raise ValueError('В источнике нет дат позиций')
            date,index=max(dates);query_col=header.index('Запросы');data=[r for r in rows if len(r)>query_col and r[query_col]]
            if len({str(r[query_col]) for r in data})!=len(data):raise ValueError('Запросы в источнике повторяются')
            values=[float(r[index]) for r in data if len(r)>index and isinstance(r[index],(int,float)) and not isinstance(r[index],bool) and math.isfinite(r[index]) and r[index]>=1]
            result={'average':round(sum(values)/len(values),2) if values else None,'numeric':len(values),'total':len(data),'missing':len(data)-len(values),'top10':sum(1 for v in values if v<=10),'coverage':round(100*sum(1 for v in values if v<=10)/len(data),1) if data else None,'date':date.strftime('%d.%m.%Y'),'sourceUrl':src['url'],'sourceSha256':digest,'reason':''}
        finally:book.close()
        ws._positions_metric_cache=(digest,result);return result
    except (OSError,ValueError,KeyError,StopIteration) as error:return {'average':None,'reason':str(error)}

def solution_request_single(ws,obj,Conflict,now):
    import entity_details
    payload=obj.get('data',{})
    if not isinstance(payload,dict):raise ValueError('Неверное задание')
    brief={k:entity_details.text(payload,k,required=k in ('title','goal','kpi','method')) for k in ['title','goal','kpi','method','forecast','format','direction']}
    from workflow import validate_observations
    observation_ids=validate_observations(ws,payload.get('observations',[]))
    basis=validate_basis(ws,payload.get('basis',[]));directions=payload.get('directions',[]);priority=payload.get('priority','P2')
    if not isinstance(directions,list) or not 1<=len(directions)<=12 or any(not isinstance(d,str) or not 1<=len(d)<=150 for d in directions):raise ValueError('Выберите направления решения')
    if priority not in PRIORITIES:raise ValueError('Выберите приоритет')
    directions=list(dict.fromkeys(directions));brief.update(observations=observation_ids,kind='solution',id='b-'+secrets.token_hex(8),basis=basis,directions=directions,direction=' · '.join(directions),priority=priority,scopes=[],created=now(),state='Задание сохранено · ИИ выключен',generated=False)
    with ws.lock:
        existing=next((d for d in ws.decisions() if d['title'].strip().casefold()==brief['title'].casefold()),None)
        id=existing['id'] if existing else 'd-'+secrets.token_hex(6)
        if existing:detail=entity_details.get(ws,'decision',id)
        else:detail={'version':0,'materials':[],'briefs':[],'testing':{'state':'Не начато','hypothesis':brief['goal'],'method':brief['method'],'target':brief['kpi']}}
        if len(detail['briefs'])>=100:raise ValueError('Достигнут лимит заданий карточки')
        detail['briefs'].append(brief);data=entity_details.stored(detail)
        decision={'id':id,'title':brief['title'],'direction':brief['direction'],'directions':directions,'priority':priority,'problem':'','goal':brief['goal'],'scope':'Задание на проработку: '+brief['goal'],'forecast':'','kpi':brief['kpi'],'generationBasis':basis,'observationIds':observation_ids,'analyticsSections':[v.split('/')[1] for v in basis if v.startswith('analytics/')],'clientDecision':'Не направлено','readiness':'Задание для проработки','planTasks':[],'planTaskIds':[]}
        with ws.db() as c:
            if not existing:c.execute('INSERT INTO decisions(id,data,updated) VALUES(?,?,?)',(id,json.dumps(decision,ensure_ascii=False),now()))
            c.execute('INSERT INTO entity_details(kind,entity,data,version,updated) VALUES(?,?,?,?,?) ON CONFLICT(kind,entity) DO UPDATE SET data=excluded.data,version=excluded.version,updated=excluded.updated',('decision',id,json.dumps(data,ensure_ascii=False),detail['version']+1,now()))
        ws.audit('solution-request',id,{'existing':bool(existing),'basis':basis,'generationCalls':0})
        return {'id':id,'existing':bool(existing),'generated':False}


def solution_request(ws,obj,Conflict,now):
    from workflow import batch_request
    return batch_request(ws,obj,Conflict,now)
