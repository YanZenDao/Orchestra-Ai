"""PA08. Local approval drafts; explicit version-checked cloud-master writes."""
import json,secrets,copy,datetime
import entity_details as ed,local_plan,native_plan,result_model
from drive import NotConnected

def make_draft(d,detail,version,now):
    if not d.get('lastApproval'):raise ValueError('Нет зафиксированного ответа согласующего')
    stamp=datetime.date.today();id='approval-'+d['id']+'-'+str(version)
    return {'id':id,'decisionId':d['id'],'decisionVersion':version,'detailVersion':detail['version'],'created':now(),'state':'pending','title':d['title'],'year':str(stamp.year),'month':stamp.month,'description':d.get('scope',''),'goal':d.get('goal',''),'tasks':d.get('tasks',''),'rationale':d.get('rationale',''),'forecastRange':copy.deepcopy(d.get('forecastRange',{})),'approval':copy.deepcopy(d['lastApproval']),'details':ed.stored(copy.deepcopy(detail))}

def records(ws):
    out=[]
    for draft in ws.setting('approvalDrafts',{}).values():
        item=copy.deepcopy(draft);d=ws.decision(item['decisionId']);item['stale']=item['state']!='written' and (not d or d['version']!=item['decisionVersion'] or d.get('lifecycleStage')!='Согласовано' or ed.get(ws,'decision',d['id'])['version']!=item['detailVersion']);out.append(item)
    return out

def current(ws,id):
    draft=next((x for x in records(ws) if x['id']==id),None)
    if not draft:raise ValueError('Черновик мероприятия не найден')
    d=ws.decision(draft['decisionId'])
    if d and d.get('kpiMetricIds') and d.get('kpiBinding',{}).get('fingerprint')!=result_model.signature(result_model.get(ws),d['kpiMetricIds']):raise ValueError('Модель результата изменилась. Обновите KPI и согласуйте новую версию.')
    if draft['stale']:raise ValueError('Согласованная версия изменилась. Требуется новое согласование; прежний черновик сохранён.')
    return draft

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
        if year not in {y['year'] for y in plan['years']} or not isinstance(month,int) or isinstance(month,bool) or not 1<=month<=12:raise ValueError('Выберите год и месяц мероприятия')
        sheet=next(y for y in plan['years'] if y['year']==year);row=max(x['row'] for x in sheet['rawRows'])+2
        values={'A'+str(row-1):plan['months'][month-1],'A'+str(row):1,'B'+str(row):draft['title'],'C'+str(row):'Запланировано','D'+str(row):'Оркестр · согласованное решение','E'+str(row):'','F'+str(row):draft['description']}
        updated=native_plan.patch(raw,year,values);id='approved-write-'+secrets.token_hex(12)
        task={'id':'plan-'+year+'-'+str(row),'row':row,'year':year,'month':plan['months'][month-1],'title':draft['title'],'description':draft['description'],'status':'Запланировано'}
        record={'kind':'approved-task','approvalDraftId':draft['id'],'base':base,'after':sha(updated),'sheet':year,'values':values,'task':task,'planMaster':ws.plan_master}
        ws.backup('approved-plan-preview',raw)
        with ws.db() as c:c.execute('INSERT INTO drafts VALUES(?,?,?,?)',(id,json.dumps(record,ensure_ascii=False),'preview',now()))
        return {'draftId':id,'task':task,'baseHash':base,'afterHash':record['after'],'planMaster':ws.plan_master,'message':'Новый блок месяца добавится в конец листа. Строки и ID существующих мероприятий сохранятся.'}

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
            local_plan.write(ws,path,obj['draftId'],r['state'],record['base'],record['after'],lambda raw:native_plan.patch(raw,record['sheet'],record['values']),Conflict)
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
    data.setdefault('lifecycleHistory',[]).append({'at':now(),'actor':'Менеджер проекта','from':'Согласовано','to':'В плане','reason':'Мероприятие записано после сверки версии и проверки файла','planHash':record['after']})
    detail=copy.deepcopy(draft['details'])
    detail['narrative']={k:draft.get(k,'') for k in ['goal','tasks','description','rationale']}
    detail.setdefault('testing',{}).setdefault('forecastRange',draft['forecastRange'])
    detail['testing'].setdefault('state','Не начато')
    drafts=ws.setting('approvalDrafts',{})
    drafts[draft['id']].update(state='written',taskId=task['id'],written=now())
    with ws.db() as c:
        c.execute('UPDATE decisions SET data=?,version=version+1,updated=? WHERE id=?',(json.dumps(data,ensure_ascii=False),now(),d['id']))
        c.execute('INSERT OR REPLACE INTO entity_details VALUES(?,?,?,?,?)',('task',task['id'],json.dumps(detail,ensure_ascii=False),1,now()))
        c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',('approvalDrafts',json.dumps(drafts,ensure_ascii=False)))
        c.execute("UPDATE drafts SET state='done' WHERE id=?",(id,))
        c.execute('INSERT INTO audit(kind,target,data,created) VALUES(?,?,?,?)',('approved-plan-verified',id,json.dumps({'hash':record['after'],'taskId':task['id'],'planMaster':ws.plan_master}),now()))
    return {'state':'done','taskId':task['id'],'verified':True}
