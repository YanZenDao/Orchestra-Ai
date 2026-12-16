"""PA01. One versioned route with guarded transitions; never writes XLSM."""
import json
import entity_details as ed
import result_model
STAGES=['На проработке','Готово к согласованию','На согласовании','Согласовано','В плане','Внедрение','Тест','Подтверждено']
STOPPED=['Отложено','Отклонено','Отменено']
LEGACY={'Черновик':'На проработке','Одобрено менеджером':'Готово к согласованию','В доработках':'На согласовании','Согласовано клиентом':'Согласовано','В плане реализации':'В плане','Замер результата':'Тест','Отложено':'Отложено'}

def stage(d,testing=None):
    if d.get('lifecycleStage'):return d['lifecycleStage']
    if d.get('stage')=='Отложено':return 'Отложено'
    state=(testing or {}).get('state')
    if state=='Успешно закрыто':return 'Подтверждено'
    if state=='Тестирование':return 'Тест'
    if state=='На доработку':return 'На проработке'
    return LEGACY.get(d.get('stage'),'На проработке')

def migrate(ws,now):
    with ws.lock:
        if ws.setting('lifecycleMigration'):return ws.setting('lifecycleMigration')
        rows=[]
        with ws.db() as c:
            for r in c.execute('SELECT * FROM decisions').fetchall():
                d=json.loads(r['data']);detail=c.execute("SELECT data FROM entity_details WHERE kind='decision' AND entity=?",(r['id'],)).fetchone();test=json.loads(detail[0]).get('testing',{}) if detail else {};old=r['stage'];target=stage({**d,'stage':old},test)
                d.setdefault('legacyLifecycle',{'stage':old,'testingState':test.get('state','Не начато'),'version':r['version']});d['lifecycleStage']=target
                d.setdefault('lifecycleHistory',[]).append({'at':now(),'actor':'Система · перенос статусов','from':old,'to':target,'reason':'Миграция представления; исторические согласования не добавляются','migration':True})
                c.execute('UPDATE decisions SET data=?,version=version+1 WHERE id=?',(json.dumps(d,ensure_ascii=False),r['id']));rows.append({'id':r['id'],'from':old,'testing':test.get('state'),'to':target})
            record={'at':now(),'version':1,'mapping':rows};c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',('lifecycleMigration',json.dumps(record,ensure_ascii=False)))
        return record

def conditions(d,detail,target,model=None):
    missing=[];t=detail.get('testing',{});rng=d.get('forecastRange',{})
    if model is not None and target in ['Готово к согласованию','На согласовании']:missing.extend(result_model.missing(model,d))
    elif model is not None and d.get('kpiMetricIds') and d.get('kpiBinding',{}).get('fingerprint')!=result_model.signature(model,d['kpiMetricIds']) and target in STAGES:missing.append('модель изменилась; обновите KPI решения')
    if target=='Готово к согласованию':
        for key,label in [('goal','нет цели'),('scope','не описано изменение'),('rationale','нет обоснования'),('kpi','нет KPI')]:
            if not d.get(key):missing.append(label)
        if not all(rng.get(k) for k in ['pessimistic','base','optimistic','assumptions','horizon']):missing.append('нет прогноза-диапазона, срока или допущений')
        if not t.get('method'):missing.append('нет способа проверки')
        estimate=detail.get('estimate',{})
        if estimate.get('hoursMin') is None or estimate.get('hoursMax') is None:missing.append('нет диапазона часов')
    if target=='Тест':
        for key,label in [('method','нет метода теста'),('target','нет цели теста'),('period','нет периода теста'),('releaseDate','нет даты релиза'),('baseline','нет исходной точки')]:
            if not t.get(key):missing.append(label)
    if target=='Тест' and not all(rng.get(k) for k in ['pessimistic','base','optimistic','assumptions','horizon']):missing.append('нет прогноза для фиксации')
    if target in ('Подтверждено','Не подтверждено'):
        for key,label in [('actual','нет факта'),('conclusion','нет вывода'),('evidence','нет источника результата')]:
            if not t.get(key):missing.append(label)
        if any(not m.get('actual') for m in t.get('metrics',[])):missing.append('нет факта по всем KPI')
    return missing

def advance(ws,obj,Conflict,now,allow_local_rework=False,*,pilot_details=None):
    with ws.lock:
        d=ws.decision(obj.get('id'));target=obj.get('target')
        if not d:raise ValueError('Решение не найдено')
        if obj.get('version')!=d['version']:raise Conflict('Решение уже изменено. Сравните версии.')
        detail=ed.get(ws,'decision',d['id']);current=stage(d,detail.get('testing'));reason=ed.text(obj,'reason',4000);actor='Менеджер проекта'
        if pilot_details:
            detail.update(pilot_details)
        if target in STOPPED:
            if current not in STAGES[:5]:raise ValueError('Остановка доступна до внедрения')
            if not reason:raise ValueError('Укажите причину остановки')
        elif target=='На проработке' and current in STOPPED:
            if not reason:raise ValueError('Укажите причину возобновления')
        elif allow_local_rework and target=='На проработке' and current=='На согласовании':
            if not reason:raise ValueError('Укажите, что нужно доработать')
        elif target=='Не подтверждено':
            if current!='Тест':raise ValueError('Исход теста доступен на этапе «Тест»')
            if not reason:raise ValueError('Укажите причину возврата')
        else:
            if current not in STAGES or STAGES.index(current)+1>=len(STAGES) or STAGES[STAGES.index(current)+1]!=target:raise ValueError('Этап нельзя пропустить')
        linked_task=None
        if target=='В плане':
            from app import extract_plan,sha,PLAN
            if obj.get('planHash')!=sha(ws.permitted(PLAN).read_bytes()):raise Conflict('План изменился, обновите список мероприятий')
            linked_task=next((t for y in extract_plan(ws.root)['years'] for t in y['tasks'] if t['id']==obj.get('taskId')),None)
            if not linked_task:raise ValueError('Выберите мероприятие текущего плана')
        missing=conditions(d,detail,target,result_model.get(ws))
        if missing:raise ValueError('Не выполнены условия: '+', '.join(missing))
        participant=ed.text(obj,'participant',200)
        if target=='Согласовано' and (not reason or not participant):raise ValueError('Зафиксируйте ответ согласующего и основание')
        data={k:v for k,v in d.items() if k not in ['version','stage','updated']};data['lifecycleStage']='На проработке' if target=='Не подтверждено' else target
        if linked_task:
            data['planTaskIds']=list(dict.fromkeys(data.get('planTaskIds',[])+[linked_task['id']]))
            data['planTasks']=[t for t in data.get('planTasks',[]) if t['id']!=linked_task['id']]+[linked_task]
        data.setdefault('lifecycleHistory',[]).append({'at':now(),'actor':actor,'from':current,'to':data['lifecycleStage'],'outcome':target,'reason':reason or 'Следующий этап'})
        if target=='Согласовано':data['lastApproval']={'at':now(),'actor':participant,'recordedBy':actor,'answer':'Согласовано','reason':reason,'version':d['version']}
        if target=='На проработке' and current=='На согласовании':data['reworkReason']=reason
        if target=='Не подтверждено':data['reworkReason']=reason;detail.setdefault('testHistory',[]).append({**detail.get('testing',{}),'outcome':target,'saved':now()});detail['testing']={**detail.get('testing',{}),'state':'Подготовка'}
        if target=='Тест':
            detail['testing']['state']='Тестирование';import testing_plan
            detail['testing']['frozenPlan']=testing_plan.freeze(d,detail['testing'],now)
        if target=='Подтверждено':detail['testing']['state']='Успешно закрыто'
        if target=='Согласовано':
            import approval_plan
            drafts=ws.setting('approvalDrafts',{});draft=approval_plan.make_draft(data,detail,d['version']+1,now);drafts[draft['id']]=draft;data['approvalDraftId']=draft['id']
        with ws.db() as c:
            if target=='Согласовано':c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',('approvalDrafts',json.dumps(drafts,ensure_ascii=False)))
            c.execute('UPDATE decisions SET data=?,version=version+1,updated=? WHERE id=?',(json.dumps(data,ensure_ascii=False),now(),d['id']))
            if pilot_details or target in ['Тест','Подтверждено','Не подтверждено']:c.execute('INSERT INTO entity_details VALUES(?,?,?,?,?) ON CONFLICT(kind,entity) DO UPDATE SET data=excluded.data,version=excluded.version,updated=excluded.updated',('decision',d['id'],json.dumps(ed.stored(detail),ensure_ascii=False),detail['version']+1,now()))
        ws.audit('lifecycle',d['id'],{'from':current,'to':target,'reason':reason,'actor':actor});return ws.decision(d['id'])

def enrich(ws,data):
    data['lifecycleStages']=STAGES;data['lifecycleStopped']=STOPPED
    for d in data['decisions']:
        d['workflowStatus']=stage(d,d.get('testingSummary'));detail={'testing':d.get('testingSummary',{}),'estimate':d.get('estimate',{})};current=d['workflowStatus'];target=STAGES[STAGES.index(current)+1] if current in STAGES[:-1] else None
        d['nextStep']={'target':target,'missing':conditions(d,detail,target,result_model.get(ws)) if target else []}
