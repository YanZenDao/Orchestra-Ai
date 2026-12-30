"""Versioned local briefs, materials and hypothesis tests. No provider/network calls."""
import json,secrets
from urllib.parse import urlparse

TEST_STATES=['Не начато','Подготовка','Тестирование','Успешно закрыто','На доработку']
TEST_FIELDS={'hypothesis','method','baseline','target','forecast','period','actual','conclusion','evidence'}
DETAIL_KEYS=['materials','briefs','testing','estimate','narrative','testHistory','curation','implementation','planDraft','pilotDelivery']

def stored(details):
    return {k:details[k] for k in DETAIL_KEYS if k in details}

DATA_SCOPES={'analytics','competitors','website','results','plan','materials','goals'}


def resolve(ws,kind,id):
    if kind=='decision':
        d=ws.decision(id)
        if d:return d
    if kind=='batch':
        batch=next((b for b in ws.setting('solutionBatches',[]) if b['id']==id and b.get('sourceStudy')),None)
        if batch:return batch
    if kind=='task':
        from app import extract_plan
        t=next((t for y in extract_plan(ws.root)['years'] for t in y['tasks'] if t['id']==id),None)
        if t:return t
    raise ValueError('Сущность не найдена')


def get(ws,kind,id):
    entity=resolve(ws,kind,id)
    with ws.db() as c:r=c.execute('SELECT * FROM entity_details WHERE kind=? AND entity=?',(kind,id)).fetchone()
    if r:return {'kind':kind,'id':id,'version':r['version'],**json.loads(r['data'])}
    testing={'state':'Не начато'}
    if kind=='task':
        linked=next((d for d in ws.decisions() if id in d.get('planTaskIds',[])),None)
        if linked:
            details=get(ws,'decision',linked['id'])
            testing.update({k:v for k,v in details['testing'].items() if k in TEST_FIELDS-{'actual','conclusion','evidence'}})
            testing.setdefault('target',linked.get('kpi',''));testing.setdefault('forecast',linked.get('forecast',''))
            inherited=details.get('testing',{});testing['metrics']=[{**m,'actual':''} for m in inherited.get('metrics',[])]
    else:
        testing.update(target=entity.get('kpi',''),forecast=entity.get('forecast',''),hypothesis=entity.get('scope',''))
    result={'kind':kind,'id':id,'version':0,'materials':[],'briefs':[],'testing':testing}
    if kind=='task':
        linked_all=[d for d in ws.decisions() if id in d.get('planTaskIds',[])]
        result['narrative']={'goal':'\n'.join(d.get('goal','') for d in linked_all),'tasks':entity.get('description',''),'description':entity.get('description',''),'rationale':'\n\n'.join(d.get('rationale','') for d in linked_all)}
        if len(linked_all)==1:
            origin=get(ws,'decision',linked_all[0]['id']);result['estimate']=origin.get('estimate',{});result['materials']=origin['materials']
    return result


def text(obj,key,limit=14000,required=False):
    value=obj.get(key,'')
    if not isinstance(value,str) or len(value)>limit:raise ValueError('Недопустимое поле: '+key)
    value=value.strip()
    if required and not value:raise ValueError('Заполните поле: '+key)
    return value


def mutate(ws,obj,conflict,now):
    kind=obj.get('kind');id=obj.get('id')
    with ws.lock:
        details=get(ws,kind,id)
        if obj.get('version')!=details['version']:raise conflict('Данные уже изменены. Обновите страницу перед сохранением.')
        action=obj.get('action');payload=obj.get('data',{});reopen=[]
        if kind=='decision' and ws.setting('lifecycleMigration') and action in ('testing','testing-config','new-test') and payload.get('state',details['testing'].get('state'))!=details['testing'].get('state'):raise ValueError('Этап теста меняется через единый маршрут решения')
        if not isinstance(payload,dict):raise ValueError('Неверные данные')
        if action in ['testing','testing-config','testing-results']:
            import testing_plan
            testing_plan.guard(ws,kind,id,details,payload)
        if action=='new-test' and details.get('testing',{}).get('frozenPlan'):raise ValueError('Создайте новую версию плана с причиной')
        if action=='material':
            title=text(payload,'title',200,True);url=text(payload,'url',4000,True)
            parsed=urlparse(url)
            if parsed.scheme!='https' or not parsed.netloc or parsed.username or parsed.password:raise ValueError('Укажите ссылку https:// на материал')
            if any(m.get('url')==url for m in details['materials']):return details
            details['materials'].append({'id':'m-'+secrets.token_hex(6),'title':title,'url':url,'type':text(payload,'type',100),'created':now()})
        elif action=='brief':
            brief={k:text(payload,k,required=k in ('title','goal')) for k in ['title','direction','goal','kpi','method','forecast','format']}
            if 'basis' in payload:
                from project_features import validate_basis
                brief['basis']=validate_basis(ws,payload['basis'])
            brief['kind']='material'
            scopes=payload.get('scopes',['analytics'] if brief.get('basis') else [])
            if not isinstance(scopes,list) or not scopes or len(scopes)>7 or any(s not in DATA_SCOPES for s in scopes):raise ValueError('Выберите источники контекста')
            brief.update(id='b-'+secrets.token_hex(6),scopes=list(dict.fromkeys(scopes)),created=now(),state='Ожидает подключения ИИ',generated=False)
            details['briefs'].append(brief)
            if kind=='decision' and details['version']==0:
                details['testing']['method']=brief['method'];details['testing']['target']=brief['kpi']
        elif action=='estimate':
            from workflow import estimate
            details['estimate']=estimate(payload)
        elif action=='narrative':
            if kind!='task':raise ValueError('Описание решения редактируется в карточке решения')
            details['narrative']={k:text(payload,k) for k in ['goal','tasks','rationale','description']}
        elif action=='new-test':
            if kind=='decision' and ws.setting('lifecycleMigration'):raise ValueError('Новая проверка начинается через возврат решения на проработку')
            if details['testing'].get('state') not in ('Успешно закрыто','На доработку'):raise ValueError('Новая проверка начинается после завершения предыдущей')
            history=details.setdefault('testHistory',[])
            if len(history)>=100:raise ValueError('Достигнут лимит истории проверок')
            history.append({**details['testing'],'saved':now()})
            details['testing']={**details['testing'],'state':'Подготовка','actual':'','conclusion':'','evidence':'','startDate':'','endDate':''}
            details['testing']['metrics']=[{**m,'actual':''} for m in details['testing'].get('metrics',[])]
        elif action=='implementation':
            if kind!='task':raise ValueError('Реализация относится к мероприятию плана')
            implementation={k:text(payload,k) for k in ['result','evidence','notes']}
            implementation.update({k:text(payload,k,10) for k in ['startDate','endDate']})
            from datetime import date
            try:
                start=date.fromisoformat(implementation['startDate']) if implementation['startDate'] else None
                end=date.fromisoformat(implementation['endDate']) if implementation['endDate'] else None
                if start and end and start>end:raise ValueError()
            except ValueError:raise ValueError('Проверьте даты реализации') from None
            details['implementation']=implementation
        elif action in ('testing','testing-config','testing-results'):
            if action=='testing-results':payload={**details['testing'],**{k:payload.get(k,details['testing'].get(k,[] if k=='metrics' else '')) for k in ['actual','conclusion','evidence','metrics','target']}}
            if action=='testing-config':
                allowed={'varioqub','periods','ux','crm','acceptance','other'}
                if payload.get('methodKey') not in allowed:raise ValueError('Выберите метод проверки')
                changes={k:text(payload,k,1000) for k in ['method','startDate','endDate','state','experimentUrl']}
                changes['methodKey']=payload['methodKey']
                if not changes['method']:raise ValueError('Укажите метод проверки')
                if changes['experimentUrl']:
                    link=urlparse(changes['experimentUrl'])
                    if link.scheme!='https' or not link.netloc or link.username or link.password:raise ValueError('Укажите HTTPS-ссылку на проверку')
                if changes['state']=='Тестирование' and (not changes['startDate'] or not changes['endDate']):raise ValueError('Укажите начало и окончание тестирования')
                if changes['startDate'] and changes['endDate']:changes['period']=changes['startDate']+' — '+changes['endDate']
                if changes['method']!=details['testing'].get('method'):changes['protocol']=details['testing'].get('protocol') or details['testing'].get('method','')
                payload={**details['testing'],**changes}

            state=payload.get('state','Не начато')
            if state not in TEST_STATES:raise ValueError('Неизвестный статус проверки')
            if details['testing'].get('state') in ('Успешно закрыто','На доработку') and state not in ('Успешно закрыто','На доработку'):raise ValueError('Начните новую проверку отдельной кнопкой: предыдущие результаты сохранятся в истории')
            testing={k:text(payload,k) for k in TEST_FIELDS};testing['state']=state
            for k in ['frozenPlan','forecastRange','calculator','planVersion']:
                if k in details['testing']:testing[k]=details['testing'][k]
            if state in ('Тестирование','Успешно закрыто','На доработку') and any(not testing[k] for k in ['method','target','period']):raise ValueError('Для тестирования укажите метод, целевые показатели и период')
            if state in ('Успешно закрыто','На доработку') and any(not testing[k] for k in ['actual','conclusion','evidence']):raise ValueError('Для завершения проверки нужны факт, вывод и источник результата')
            metrics=payload.get('metrics',[])
            if not isinstance(metrics,list) or len(metrics)>20:raise ValueError('До 20 показателей проверки')
            testing['metrics']=[{k:text(m,k,1000,required=k=='name') for k in ['name','unit','baseline','plan','actual','source']} for m in metrics if isinstance(m,dict)]
            if len(testing['metrics'])!=len(metrics):raise ValueError('Неверный показатель')
            if state in ('Успешно закрыто','На доработку') and any(not m['actual'] for m in testing['metrics']):raise ValueError('Заполните факт по каждому показателю проверки')
            testing['startDate']=text(payload,'startDate',10);testing['endDate']=text(payload,'endDate',10)
            if testing['startDate'] or testing['endDate']:
                from datetime import date
                try:
                    start=date.fromisoformat(testing['startDate']);end=date.fromisoformat(testing['endDate'])
                    if start>end:raise ValueError()
                except ValueError:raise ValueError('Укажите корректный период начала и окончания проверки') from None
            if details['testing'].get('state') in ('Успешно закрыто','На доработку') and state not in ('Успешно закрыто','На доработку'):
                details.setdefault('testHistory',[]).append({**details['testing'],'saved':now()})
            for key in ['methodKey','experimentUrl','protocol']:
                if key in payload:testing[key]=text(payload,key,14000 if key=='protocol' else 1000)
                elif key in details['testing']:testing[key]=details['testing'][key]
            details['testing']=testing
            if kind=='task' and state=='На доработку':
                linked=[d for d in ws.decisions() if id in d.get('planTaskIds',[])]
                if not linked:raise ValueError('Сначала свяжите мероприятие с решением для возврата на проработку')
                reopen=linked
        else:raise ValueError('Неизвестное действие')
        if len(details['materials'])>100 or len(details['briefs'])>100:raise ValueError('В карточке достигнут лимит 100 записей')
        data=stored(details);version=details['version']+1
        with ws.db() as c:
            for d in reopen:
                previous={k:v for k,v in d.items() if k not in ('version','stage','updated')};previous['status']='Готовим решение';previous['reworkReason']=details['testing']['conclusion']
                c.execute("UPDATE decisions SET data=?,stage='Черновик',version=version+1,updated=? WHERE id=?",(json.dumps(previous,ensure_ascii=False),now(),d['id']))
            c.execute('INSERT INTO entity_details(kind,entity,data,version,updated) VALUES(?,?,?,?,?) ON CONFLICT(kind,entity) DO UPDATE SET data=excluded.data,version=excluded.version,updated=excluded.updated',(kind,id,json.dumps(data,ensure_ascii=False),version,now()))
        ws.audit('entity-'+action,id,{'kind':kind,'version':version,'testingState':details['testing']['state'],'generationCalls':0})
        return {**details,'version':version}
