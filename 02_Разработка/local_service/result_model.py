"""PA03. Explicit project success model and stable decision KPI bindings."""
import json,hashlib,re,math
from datetime import datetime
from copy import deepcopy
import entity_details as ed
BUSINESS=['b2b','services','commerce','hospitality','media','other']
TEXT=['name','unit','baselinePeriod','targetPeriod','actualPeriod','source','actualSource','note','targetOrigin','analyticsKey','analyticsScope']
def stored(ws):return ws.setting('resultModel',{'version':0,'data':{'businessType':'','resultDefinition':'','metrics':[]}})
def catalog(ws,include_legacy=False):
    import analytics_findings as af
    out=[]
    channels={'Детализация источников · Переходы из поисковых систем · Яндекс · Визиты':'Переходы из Яндекса','Детализация источников · Переходы из поисковых систем · Google · Визиты':'Переходы из Google','Источники трафика · Прямые заходы · Визиты':'Прямые заходы'}
    for section in ws.snapshot['analytics']['sections']:
        fs=af.facts(ws.snapshot,section['id'])
        for fact in fs['items']:
            if fact['kind']!='kpi' and fact['label'] not in channels:continue
            out.append({'key':fact['id'],'name':channels.get(fact['label'],fact['label']),'value':fact['value'],'unit':fact['unit'],'period':fs['period'],'scope':fs['scope'],'source':'\n'.join(fact['source']),'section':section['id'],'sectionTitle':section['title'],'note':fact['note'] or 'Показатель «'+fact['label']+'». Выборка: '+fs['scope']})
        # Unknown values still belong to the catalogue, without becoming zero.
        for k in section.get('kpis',[]):
            if not af.number(k.get('value')):out.append({'key':'fact-'+section['id']+'-'+af.key('kpi',k['label'],k.get('unit','')),'name':k['label'],'value':None,'unit':k.get('unit',''),'period':fs['period'],'scope':fs['scope'],'source':'\n'.join(x['url'] for x in section.get('sources',[])),'section':section['id'],'sectionTitle':section['title'],'note':k.get('note','')})
    out.append({'key':'lead-register','name':'Целевые заявки','value':None,'unit':'обращения','period':'Нет журнала заявок','scope':'Квалифицированные обращения','source':'Журнал заявок — не подключён','section':'goals','sectionTitle':'Обращения и действия','note':'','requiresDefinition':True,'kind':'result'})
    positions=[c for c in out if c['section']=='positions' and re.fullmatch(r'ТОП 10 на \d{2}\.\d{2}\.\d{4}',c['name'])]
    if positions:
        latest=max(positions,key=lambda c:datetime.strptime(c['name'].split(' на ')[1],'%d.%m.%Y'))
        out.append({**latest,'key':'metric-catalog-positions-top10','name':'Запросов в ТОП-10'})
    if include_legacy:return out
    allowed={'traffic':{'Все визиты','Поисковые визиты','Доля поиска','Глубина просмотра','Прямые заходы','Переходы из Яндекса','Переходы из Google'},'pages':{'Визиты среза'},'goals':{'Отправки контактных данных','Клики по телефону','Клики по email','Переходы в мессенджер','Скачивания файлов','Целевые заявки'},'queries':{'Все поисковые визиты','Раскрытые поисковые фразы'},'webmaster':{'Показы запросов','Клики из Яндекса','CTR по выгрузке'},'positions':{'Запросов в ТОП-10'}}
    return [c for c in out if c['name'] in allowed.get(c['section'],set())]

def get(ws,with_catalog=False):
    model=deepcopy(stored(ws));choices=catalog(ws);lookup={c['key']:c for c in catalog(ws,True)}
    if with_catalog:model['catalog']=choices
    for m in model['data']['metrics']:
        key=m.get('analyticsKey')
        if not key:continue
        c=lookup.get(key);compatible=c and c['scope']==m.get('analyticsScope') and c['unit'].casefold()==m.get('unit','').casefold()
        m.update(actual=c['value'] if compatible else None,actualPeriod=c['period'] if c else 'Нет данных',actualSource=c['source'] if c else '',currentWarning='' if compatible else 'Выборка или единица изменились; проверьте связь с аналитикой')
    return model
def numeric(v):
    if v in (None,''):return None
    try:n=float(str(v).replace(',','.'))
    except (TypeError,ValueError):raise ValueError('Показатель должен быть числом или пустым') from None
    if isinstance(v,bool) or not math.isfinite(n) or abs(n)>1e12:raise ValueError('Недопустимое значение показателя')
    return n

def save(ws,obj,Conflict,now):
    with ws.lock:
        old=stored(ws);choices={c['key']:c for c in catalog(ws,True)};oldrows={m['id']:m for m in old['data']['metrics']}
        if obj.get('version')!=old['version']:raise Conflict('Модель результата уже изменена. Сравните версии.')
        p=obj.get('data',{});business=ed.text(p,'businessType',40)
        if business and business not in BUSINESS:raise ValueError('Выберите тип бизнеса')
        rows=p.get('metrics',[])
        if not isinstance(rows,list) or len(rows)>20:raise ValueError('До 20 показателей модели')
        metrics=[];seen=set()
        for row in rows:
            if not isinstance(row,dict):raise ValueError('Проверьте показатель')
            id=ed.text(row,'id',100,True)
            if not re.fullmatch(r'metric-[A-Za-z0-9-]+',id) or id in seen:raise ValueError('Повторяющийся или неверный ID показателя')
            seen.add(id);prior=oldrows.get(id,{});item={**deepcopy(prior),'id':id,**{k:ed.text(row,k,3000) for k in TEXT},**{k:numeric(row.get(k)) for k in ['baseline','target','actual']}}
            key=item.get('analyticsKey');choice=choices.get(key)
            if key:
                if not choice and key!=prior.get('analyticsKey'):raise ValueError('Показатель больше не доступен в аналитике')
                if choice:
                    item.update(name=choice['name'],unit=choice['unit'],source=choice['source'],analyticsScope=choice['scope'])
                    if not prior or key!=prior.get('analyticsKey'):
                        if item['baseline'] is None:item['baseline']=choice['value']
                        if not item['baselinePeriod']:item['baselinePeriod']=choice['period']
                    if not item['note']:item['note']=choice['note']
            if row.get('simpleEditor'):
                if not item['name'] or item['target'] is None or not item['targetPeriod']:raise ValueError('Выберите показатель, цель и срок')
                if (not key or (choice or {}).get('requiresDefinition')) and not item['note']:raise ValueError('Укажите «Как считаем» в «Подробнее»')
                if not key and not item['unit']:raise ValueError('Укажите единицу своего показателя в «Подробнее»')
            item['kind']=row.get('kind',prior.get('kind','intermediate'))
            if item['kind'] not in ['result','intermediate']:raise ValueError('Выберите роль показателя')
            metrics.append(item)
        record={'version':old['version']+1,'data':{'businessType':business,'resultDefinition':ed.text(p,'resultDefinition',14000),'metrics':metrics},'updated':now(),'actor':'Менеджер проекта'}
        history=ws.setting('resultModelHistory',[])
        with ws.db() as c:
            c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',('resultModel',json.dumps(record,ensure_ascii=False)))
            if old['version']:c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',('resultModelHistory',json.dumps(history+[old],ensure_ascii=False)))
        ws.audit('result-model','gst',{'version':record['version'],'metricIds':list(seen)});return get(ws,True)

def selected(model,ids):return [m for m in model['data']['metrics'] if m['id'] in ids]
def signature(model,ids):
    data={'businessType':model['data']['businessType'],'resultDefinition':model['data']['resultDefinition'],'metrics':[{k:v for k,v in m.items() if k not in ['actual','actualSource','actualPeriod','currentWarning']} for m in selected(model,ids)]}
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def bind(model,decision,ids,refresh=False):
    if not isinstance(ids,list) or len(ids)>20 or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids) or any(not isinstance(i,str) or i not in {m['id'] for m in model['data']['metrics']} for i in ids):raise ValueError('Выберите KPI из текущей модели результата')
    if not ids:return None
    if not refresh and decision.get('kpiMetricIds')==ids and decision.get('kpiBinding'):return decision['kpiBinding']
    return {'modelVersion':model['version'],'fingerprint':signature(model,ids),'metrics':deepcopy(selected(model,ids))}
def missing(model,d):
    data=model['data'];ids=d.get('kpiMetricIds',[])
    if not data.get('businessType') or not data.get('resultDefinition'):return ['не заполнена модель результата']
    if not ids:return ['не выбраны KPI из модели результата']
    metrics=selected(model,ids)
    if len(metrics)!=len(ids):return ['KPI удалён из модели результата; выберите действующий']
    if d.get('kpiBinding',{}).get('fingerprint')!=signature(model,ids):return ['модель изменилась; обновите KPI решения']
    out=[]
    for m in metrics:
        if not m['name'] or not m['unit'] or m['baseline'] is None or m['target'] is None or not m['source'] or not m['baselinePeriod'] or not m['targetPeriod']:out.append('не заполнены исходная точка, цель, периоды или источник KPI «'+(m['name'] or 'Без названия')+'»')
    return out

def enrich(ws,data):
    data['resultModel']=get(ws,True)
    for d in data['decisions']:
        ids=d.get('kpiMetricIds',[]);d['kpiNeedsReview']=bool(ids and (len(selected(data['resultModel'],ids))!=len(ids) or d.get('kpiBinding',{}).get('fingerprint')!=signature(data['resultModel'],ids)))
