"""PA08. Local approval drafts; explicit version-checked cloud-master writes."""
import json,secrets,copy,datetime
import entity_details as ed,local_plan,native_plan,result_model
from drive import NotConnected

def make_draft(d,detail,version,now):
    if not d.get('lastApproval'):raise ValueError('Нет зафиксированного ответа согласующего')
    stamp=datetime.date.today();id='approval-'+d['id']+'-'+str(version)
    return {'id':id,'decisionId':d['id'],'decisionVersion':version,'detailVersion':detail['version'],'created':now(),'state':'pending','title':d['title'],'year':str(stamp.year),'month':stamp.month,'description':d.get('scope',''),'goal':d.get('goal',''),'tasks':d.get('tasks',''),'rationale':d.get('rationale',''),'kpi':d.get('kpi',''),'forecast':d.get('forecast',''),'forecastRange':copy.deepcopy(d.get('forecastRange') or {}),'approval':copy.deepcopy(d['lastApproval']),'details':ed.stored(copy.deepcopy(detail))}

def additional_materials_only(approved, current):
    # The approved documents and all other agreed fields must still be present.
    before={k:v for k,v in approved.items() if k!='materials'}
    after={k:v for k,v in current.items() if k!='materials'}
    return before==after and all(material in current.get('materials',[]) for material in approved.get('materials',[]))


def records(ws):
    out=[]
    for draft in ws.setting('approvalDrafts',{}).values():
        item=copy.deepcopy(draft)
        item['stale']=False
        if item['state']!='written':
            d=ws.decision(item['decisionId'])
            if not d or d['version']!=item['decisionVersion'] or d.get('lifecycleStage')!='Согласовано':
                item['stale']=True
            else:
                detail=ed.get(ws,'decision',d['id'])
                if detail['version']!=item['detailVersion']:
                    current_details=ed.stored(detail)
                    if additional_materials_only(item['details'],current_details):
                        # Include supplementary documents in the task without replacing the historical approval snapshot.
                        item['details']=current_details
                        item['detailVersion']=detail['version']
                    else:item['stale']=True
        out.append(item)
    return out

def current(ws,id):
    draft=next((x for x in records(ws) if x['id']==id),None)
    if not draft:raise ValueError('Черновик мероприятия не найден')
    d=ws.decision(draft['decisionId'])
    if d and d.get('kpiMetricIds') and d.get('kpiBinding',{}).get('fingerprint')!=result_model.signature(result_model.get(ws),d['kpiMetricIds']):raise ValueError('Модель результата изменилась. Обновите KPI и согласуйте новую версию.')
    if draft['stale']:raise ValueError('Согласованная версия изменилась. Требуется новое согласование; прежний черновик сохранён.')
    return draft

def schedule(obj):
    value=obj.get('date')
    try:
        day=datetime.date.fromisoformat(value)
    except (TypeError,ValueError):
        raise ValueError('Укажите крайний срок.') from None
    assignee=ed.text(obj,'assignee',160,True)
    return {'date':day.isoformat(),'assignee':assignee,'note':ed.text(obj,'note',1000),'year':str(day.year),'month':day.month}


def year_available(ws, plan, year):
    from app import PROFILE
    if year in {y['year'] for y in plan['years']}:return True
    today=datetime.date.today().year
    return bool(PROFILE.get('vectorLive') and ws.plan_master=='local' and str(year) in {str(today),str(today+1)})


def write_patch(raw,record):
    if record.get('newYear'):
        raw=native_plan.add_year(raw,record['sheet'])
    return native_plan.patch(raw,record['sheet'],record['values'])


def manager_approve(ws,d,Conflict,now):
    """Record the manager's own decision for a small delegated improvement."""
    import lifecycle
    if lifecycle.stage(d) not in ('На проработке','Готово к согласованию'):
        raise ValueError('Самостоятельное утверждение доступно для доработки из исследования до согласования.')
    detail=ed.get(ws,'decision',d['id'])
    d={**d,'growthWorkflow':True}
    missing=lifecycle.conditions(d,detail,'Готово к согласованию',result_model.get(ws))
    if missing:
        raise ValueError('Для включения в план требуется: '+', '.join(missing))
    data={k:v for k,v in d.items() if k not in ('version','stage','updated')}
    reason='Небольшая доработка утверждена менеджером в рамках его полномочий'
    data.update(lifecycleStage='Согласовано',lastApproval={'at':now(),'actor':'Менеджер проекта','recordedBy':'Менеджер проекта',
        'answer':'Согласовано','reason':reason,'version':d['version'],'kind':'manager'})
    data.setdefault('lifecycleHistory',[]).append({'at':now(),'actor':'Менеджер проекта','from':lifecycle.stage(d),'to':'Согласовано','reason':reason})
    drafts=ws.setting('approvalDrafts',{})
    draft=make_draft(data,detail,d['version']+1,now)
    drafts[draft['id']]=draft;data['approvalDraftId']=draft['id']
    with ws.db() as conn:
        updated=conn.execute('UPDATE decisions SET data=?,version=version+1,updated=? WHERE id=? AND version=?',
                            (json.dumps(data,ensure_ascii=False),now(),d['id'],d['version']))
        if not updated.rowcount:
            raise Conflict('Решение изменилось. Обновите карточку.')
        conn.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',('approvalDrafts',json.dumps(drafts,ensure_ascii=False)))
    return ws.decision(d['id'])


def quick(ws,d,obj,Conflict,now):
    """Use the same preview/verified write as the normal approved-plan route."""
    from app import PLAN,extract_plan,sha
    fields=schedule(obj)
    with ws.lock:
        d=ws.decision(d['id'])
        if d.get('planTaskIds'):
            return {'state':'done','taskId':d['planTaskIds'][0],'idempotent':True}
        if not year_available(ws,extract_plan(ws.root),fields['year']):
            raise ValueError('Выберите дату в доступном году плана.')
        if obj.get('planHash')!=sha(ws.permitted(PLAN).read_bytes()):
            # An interrupted write for this decision can resume using its journal.
            pending=local_plan.pending(ws)
            if not pending or json.loads(pending['data']).get('approvalDraftId')!=d.get('approvalDraftId'):
                raise Conflict('План изменился. Обновите страницу и повторите.')
            return commit(ws,{'draftId':pending['id']},Conflict,now)
        import lifecycle
        if lifecycle.stage(d)!='Согласовано':
            if obj.get('managerApproval') is not True:
                raise ValueError('Подтвердите самостоятельное утверждение доработки.')
            d=manager_approve(ws,d,Conflict,now)
        draft_id=d.get('approvalDraftId')
        if not draft_id:
            raise ValueError('Не найден согласованный черновик мероприятия.')
        prepared=preview(ws,{**obj,**fields,'id':draft_id},Conflict,now)
        if prepared.get('existing'):
            return {'state':'done','taskId':prepared['taskId'],'idempotent':True}
        return commit(ws,{'draftId':prepared['draftId']},Conflict,now)


def preview(ws,obj,Conflict,now):
    from app import PLAN,extract_plan,sha
    with ws.lock:
        draft=current(ws,obj.get('id'))
        if draft['state']=='written':return {'existing':True,'taskId':draft['taskId']}
        d=ws.decision(draft['decisionId'])
        if d.get('planTaskIds'):raise ValueError('У решения уже есть связи с планом. Откройте или сверьте существующее мероприятие, чтобы не создать дубль.')
        raw=ws.permitted(PLAN).read_bytes();base=sha(raw)
        if obj.get('planHash')!=base:raise Conflict('Локальный план изменился. Обновите страницу перед подготовкой записи.')
        if ws.plan_master=='local':
            pending=local_plan.pending(ws)
            if pending:
                saved=json.loads(pending['data'])
                if saved.get('approvalDraftId')==draft['id']:
                    return {'draftId':pending['id'],'task':saved['task'],'planMaster':'local','message':'Завершите ранее начатое сохранение.'}
                raise Conflict('В плане есть незавершённое сохранение. Сначала откройте и повторите его.')
        plan=extract_plan(ws.root);year=str(obj.get('year',''));month=obj.get('month')
        if not year_available(ws,plan,year) or not isinstance(month,int) or isinstance(month,bool) or not 1<=month<=12:raise ValueError('Выберите доступный год и месяц мероприятия')
        planning=schedule(obj) if obj.get('date') else {}
        if planning and (planning['year']!=year or planning['month']!=month):raise ValueError('Дата не совпадает с периодом плана.')
        sheet=next((y for y in plan['years'] if y['year']==year),None)
        new_year=sheet is None
        prefix='plan-'+year+'-'
        reserved={task for linked in ws.decisions() for task in linked.get('planTaskIds',[])}
        with ws.db() as conn:
            reserved.update(item[0] for item in conn.execute(
                "SELECT entity FROM entity_details WHERE kind='task' AND entity LIKE ?",(prefix+'%',)))
        used=[int(task[len(prefix):]) for task in reserved
              if task.startswith(prefix) and task[len(prefix):].isdigit()]
        existing_rows=[item['row'] for item in sheet['rawRows']] if sheet else []
        row=max(existing_rows+used+[2])+2
        description=draft['description']
        if planning:
            description+='\nКрайний срок – '+planning['date']+'\nОтветственный – '+planning['assignee']
            if planning['note']:description+='\nКомментарий – '+planning['note']
        values={'A'+str(row-1):plan['months'][month-1],'A'+str(row):1,'B'+str(row):draft['title'],'C'+str(row):'Запланировано','D'+str(row):'Оркестр · согласованное решение','E'+str(row):'','F'+str(row):description}
        updated=write_patch(raw,{'sheet':year,'values':values,'newYear':new_year});id='approved-write-'+secrets.token_hex(12)
        task={'id':'plan-'+year+'-'+str(row),'row':row,'year':year,'month':plan['months'][month-1],'title':draft['title'],'description':description,'status':'Запланировано',**{k:planning[k] for k in ('date','assignee','note') if k in planning}}
        record={'kind':'approved-task','approvalDraftId':draft['id'],'base':base,'after':sha(updated),'sheet':year,'newYear':new_year,'values':values,'task':task,'planMaster':ws.plan_master}
        ws.backup('approved-plan-preview',raw)
        with ws.db() as c:c.execute('INSERT INTO drafts VALUES(?,?,?,?)',(id,json.dumps(record,ensure_ascii=False),'preview',now()))
        message='При сохранении будет создан лист '+year+' с первым мероприятием.' if new_year else 'Новый блок месяца добавится в конец листа.'
        return {'draftId':id,'task':task,'baseHash':base,'afterHash':record['after'],'planMaster':ws.plan_master,'forecast':{'summary':draft.get('forecast',d.get('forecast','')),'kpi':draft.get('kpi',d.get('kpi','')),'range':draft.get('forecastRange') or {}},'message':message+' Строки и ID существующих мероприятий сохранятся.'}

def commit(ws,obj,Conflict,now):
    from app import PLAN,PLAN_ID,sha,atomic
    with ws.lock:
        with ws.db() as c:r=c.execute('SELECT * FROM drafts WHERE id=?',(obj.get('draftId'),)).fetchone()
        if not r:raise ValueError('Предпросмотр записи не найден')
        record=json.loads(r['data'])
        if record.get('kind')!='approved-task':raise ValueError('Не тот черновик записи')
        if r['state']=='done':return {'state':'done','taskId':record['task']['id'],'idempotent':True}
        if record.get('planMaster','cloud')!=ws.plan_master:raise Conflict('Источник плана изменился. Подготовьте предпросмотр заново.')
        draft=current(ws,record['approvalDraftId']);d=ws.decision(draft['decisionId']);path=ws.permitted(PLAN);local=path.read_bytes()
        if sha(local) not in [record['base'],record['after']]:raise Conflict('Локальный план изменился после предпросмотра. Запись остановлена.')
        if ws.plan_master=='local':
            local_plan.write(ws,path,obj['draftId'],r['state'],record['base'],record['after'],lambda raw:write_patch(raw,record),Conflict)
            return finish(ws,obj['draftId'],record,draft,d,now)
        def status(value):
            with ws.db() as c:c.execute('UPDATE drafts SET state=? WHERE id=?',(value,obj['draftId']))
        try:
            if not ws.drive.configured():raise NotConnected('Google не подключён')
            meta,etag=ws.drive.metadata(PLAN_ID);remote=ws.drive.download(PLAN_ID);fresh,fresh_etag=ws.drive.metadata(PLAN_ID)
        except NotConnected:
            if r['state'] not in ['writing','uploaded']:status('waiting_drive')
            return {'state':'waiting_drive','message':'Черновик сохранён. Подключение Google недоступно; локальный и облачный план не изменены.'}
        if meta['version']!=fresh['version'] or etag!=fresh_etag:raise Conflict('Облачная версия изменилась во время сверки. Повторите предпросмотр.')
        recovered=sha(remote)==record['after'] and r['state'] in ['writing','uploaded']
        if not recovered and sha(remote)!=record['base']:
            ws.backup('approved-plan-conflict-cloud',remote);ws.backup('approved-plan-conflict-local',local);raise Conflict('Облачный план отличается от предпросмотра. Обе версии сохранены; замена остановлена.')
        updated=remote if recovered else native_plan.patch(remote,record['sheet'],record['values'])
        if sha(updated)!=record['after']:raise Conflict('Состав предпросмотра изменился. Подготовьте запись заново.')
        if not recovered:
            ws.backup('approved-plan-before-save',remote);status('writing')
            ws.audit('approved-plan-write-intent',obj['draftId'],{'base':record['base'],'after':record['after']})
            try:ws.drive.update(PLAN_ID,updated,etag)
            except NotConnected:
                # Keep the write intent: an upload may have reached Drive before the reply was lost.
                return {'state':'waiting_drive','message':'Ответ Google не получен. Черновик сохранён; повтор проверит результат, не создавая вторую строку.'}
        actual=ws.drive.download(PLAN_ID)
        if sha(actual)!=record['after']:raise Conflict('Обратная проверка облачной записи не совпала. Локальный план не заменён.')
        status('uploaded')
        if sha(path.read_bytes()) not in [record['base'],record['after']]:raise Conflict('Облако обновлено, но локальный план изменился во время записи. Обе версии сохранены для сверки.')
        atomic(path,updated);meta,_=ws.drive.metadata(PLAN_ID)
        pair=next(p for p in ws.registry()['pairs'] if p['driveId']==PLAN_ID);ws.verified(pair,updated,meta);ws.flush_registry()
        return finish(ws,obj['draftId'],record,draft,d,now)


def finish(ws,id,record,draft,d,now):
    data={k:v for k,v in d.items() if k not in ['version','stage','updated']}
    task=record['task']
    data.update(lifecycleStage='В плане',planTaskIds=[task['id']],planTasks=[task])
    planned={'at':now(),'decisionVersion':draft['decisionVersion'],'summary':draft.get('forecast',d.get('forecast','')),'kpi':draft.get('kpi',d.get('kpi','')),'range':copy.deepcopy(draft.get('forecastRange') or {})}
    data['plannedForecast']=planned
    data.setdefault('lifecycleHistory',[]).append({'at':now(),'actor':'Менеджер проекта','from':'Согласовано','to':'В плане','reason':'Мероприятие записано после сверки версии и проверки файла','planHash':record['after']})
    detail=copy.deepcopy(draft['details'])
    detail['narrative']={k:draft.get(k,'') for k in ['goal','tasks','description','rationale']}
    detail.setdefault('testing',{})['forecastRange']=planned['range']
    if planned['summary']:detail['testing']['forecast']=planned['summary']
    if planned['range'].get('baseline') and not detail['testing'].get('baseline'):detail['testing']['baseline']=planned['range']['baseline']
    if planned['range'].get('base'):detail['testing']['target']=planned['range']['base']
    detail['testing'].setdefault('state','Не начато')
    if task.get('date'):
        detail['planDraft']={**detail.get('planDraft',{}),'date':task['date'],'assignee':task['assignee'],'note':task.get('note','')}
    drafts=ws.setting('approvalDrafts',{})
    drafts[draft['id']].update(state='written',taskId=task['id'],written=now())
    with ws.db() as c:
        c.execute('UPDATE decisions SET data=?,version=version+1,updated=? WHERE id=?',(json.dumps(data,ensure_ascii=False),now(),d['id']))
        c.execute('INSERT OR REPLACE INTO entity_details VALUES(?,?,?,?,?)',('task',task['id'],json.dumps(detail,ensure_ascii=False),1,now()))
        c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',('approvalDrafts',json.dumps(drafts,ensure_ascii=False)))
        c.execute("UPDATE drafts SET state='done' WHERE id=?",(id,))
        c.execute('INSERT INTO audit(kind,target,data,created) VALUES(?,?,?,?)',('approved-plan-verified',id,json.dumps({'hash':record['after'],'taskId':task['id'],'planMaster':ws.plan_master}),now()))
    return {'state':'done','taskId':task['id'],'verified':True}
