"""Scoped external review snapshots. Client plan transitions remain explicit and versioned."""
import json,secrets,hashlib,time,subprocess,threading,copy
import lifecycle,result_model,approval_plan
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
import entity_details

def digest(value):return hashlib.sha256(value.encode()).hexdigest()
def config(ws):
    p=ws.state/'review-service.json'
    if not p.is_file():raise ValueError('Внешний сервис согласования ещё не подключён')
    result=json.loads(p.read_text())
    if result.get('url')!='https://orchestr-review.yanzendao.chatgpt.site':raise ValueError('Неизвестный адрес сервиса согласования')
    return result

def remote(ws,data):
    cfg=config(ws);q=lambda v:json.dumps(v,ensure_ascii=False)
    settings='\n'.join(['url = '+q(cfg['url']+'/api/admin'),'request = "POST"','header = '+q('Content-Type: application/json'),'header = '+q('Authorization: Bearer '+cfg['secret']),'data-binary = '+q(json.dumps(data,ensure_ascii=False)),'write-out = "\\n%{http_code}"','connect-timeout = 10','max-time = 25'])
    try:
        for attempt in range(3):
            r=subprocess.run(['/usr/bin/curl','--silent','--show-error','--config','-'],input=settings,text=True,capture_output=True,timeout=30)
            if r.returncode not in (6,7,35):break
    except subprocess.TimeoutExpired:raise ValueError('Сервис согласования не ответил. Проверьте состояние сохранённой ссылки.') from None
    raw,separator,status=r.stdout.rpartition('\n')
    if r.returncode or not separator or not status.isdigit():raise ValueError('Сеть недоступна. Состояние ссылки сохранено; проверьте подключение.')
    if int(status)>=400:raise ValueError('Сервис согласования отклонил запрос ('+status+'). Проверьте состояние ссылки.')
    try:return json.loads(raw)
    except ValueError:raise ValueError('Некорректный ответ сервиса согласования') from None

def snapshot(ws,ids,full=False):
    out=[]
    for id in ids:
        d=ws.decision(id)
        if not d:raise ValueError('Решение не найдено')
        detail=entity_details.get(ws,'decision',id)
        core={k:d.get(k,'') for k in ['id','title','goal','tasks','rationale','scope','forecast','kpi']}
        core.update(estimate=detail.get('estimate',{}),testing={k:detail.get('testing',{}).get(k,'') for k in ['method','period','target']})
        if full and d.get('growthApprovalConcept'):
            with ws.db() as conn:
                existing=conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='vector_ai_drafts'").fetchone()
                concept=conn.execute("SELECT result FROM vector_ai_drafts WHERE id=? AND target=? AND kind='material'",(d['growthApprovalConcept'],id)).fetchone() if existing else None
            if concept:
                material=json.loads(concept['result'])
                core['scope']=str(core.get('scope') or '')+'\n\nКонцепт · '+material['title']+'\n'+material['body']
        materials=detail['materials'][:]
        if d.get('materialUrl'):materials.append({'title':d.get('materialTitle','Материал'),'url':d['materialUrl']})
        if full and d.get('forecastRange'):
            labels={'pessimistic':'Пессимистичный','base':'Базовый','optimistic':'Оптимистичный','assumptions':'Допущения','horizon':'Срок'};core['forecast']=str(core.get('forecast') or '')+'\n'+'\n'.join(label+': '+str(d['forecastRange'].get(key,'')) for key,label in labels.items())
        core['materials']=list({m['url']:{'title':m['title'],'url':m['url']} for m in materials if m.get('url','').startswith('https://')}.values())
        core['revision']={'decision':d['version'],'details':detail['version']};out.append(core)
    return out

def records(ws):
    reviews=ws.setting('externalReviews',[])
    for review in reviews:
        review['stale']=(review.get('postContentFingerprint')!=content_fingerprint(ws,review) if review.get('postContentFingerprint') else review.get('postFingerprint',review.get('fingerprint'))!=fingerprint(ws,review))
        if review.get('revoked'):review['state']='Ссылка отозвана'
        elif review['expires']<int(time.time()*1000):review['state']='Срок истёк'
        elif review['stale']:review['state']='Решения изменены · нужно новое согласование'
        elif review.get('response'):review['state']=('Согласовано' if review['response']['action']=='approve' else 'На доработку')+' · '+review['response']['name']
        elif review.get('published'):review['state']='Ожидает ответа'
        else:review['state']='Не отправлено · повторите подключение'
    return reviews

def create(ws,obj,now):
    ids=obj.get('ids',[]);recipient=entity_details.text(obj,'recipient',150,True);role=obj.get('role')
    if role not in ['manager','client']:raise ValueError('Выберите получателя согласования')
    if not isinstance(ids,list) or not 1<=len(ids)<=30 or any(not isinstance(id,str) for id in ids):raise ValueError('Выберите от 1 до 30 решений')
    ids=list(dict.fromkeys(ids));title=entity_details.text(obj,'title',200,True)
    with ws.lock:
        cfg=config(ws);decisions=snapshot(ws,ids,True);changes=[]
        for core in decisions:
            d=ws.decision(core['id']);stage=lifecycle.stage(d);detail=entity_details.get(ws,'decision',d['id'])
            if stage not in ['Готово к согласованию','На согласовании','Согласовано']:raise ValueError('Сначала подготовьте решение к согласованию')
            missing=lifecycle.conditions(d,detail,'Готово к согласованию',result_model.get(ws))
            if missing:raise ValueError('Перед согласованием: '+', '.join(missing))
            if stage!='На согласовании':
                data={k:v for k,v in d.items() if k not in ['stage','version','updated']};data['lifecycleStage']='На согласовании';data.setdefault('lifecycleHistory',[]).append({'at':now(),'actor':'Менеджер проекта','from':stage,'to':'На согласовании','reason':'Создана ссылка на согласование'});changes.append((data,d['id']));core['revision']['decision']+=1
        fingerprint=digest(json.dumps(decisions,ensure_ascii=False,sort_keys=True))
        reviews=ws.setting('externalReviews',[])
        if len(reviews)>=500:raise ValueError('Достигнут лимит ссылок')
        id=secrets.token_hex(16);token=secrets.token_hex(32);salt=secrets.token_hex(16);pin=str(secrets.randbelow(1000000)).zfill(6)
        review={'snapshotFormat':2,'id':id,'decisionIds':ids,'title':title,'recipient':recipient,'role':role,'fingerprint':fingerprint,'snapshot':{'title':title,'recipient':recipient,'role':role,'decisions':decisions},'url':cfg['url']+'/#'+id+'.'+token,'pin':pin,'tokenHash':digest(token),'pinHash':digest(salt+pin),'salt':salt,'expires':int(time.time()*1000)+7*86400000,'created':now(),'published':False}
        with ws.db() as c:
            for data,decision_id in changes:c.execute('UPDATE decisions SET data=?,version=version+1,updated=? WHERE id=?',(json.dumps(data,ensure_ascii=False),now(),decision_id))
            c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',('externalReviews',json.dumps(reviews+[review],ensure_ascii=False)))
        return publish(ws,id,now)

def publish(ws,id,now):
    reviews=ws.setting('externalReviews',[]);review=next((r for r in reviews if r['id']==id),None)
    if not review:raise ValueError('Согласование не найдено')
    remote(ws,{'action':'create',**{k:review[k] for k in ['id','tokenHash','pinHash','salt','snapshot','expires']}})
    review['published']=True;ws.set('externalReviews',reviews);ws.audit('external-review-created',id,{'recipientRole':review['role'],'decisions':review['decisionIds'],'expires':review['expires']});return {k:review[k] for k in ['id','url','pin','expires']}

def update(ws,obj,now):
    with ws.lock:
        id=obj.get('id');reviews=ws.setting('externalReviews',[]);review=next((r for r in reviews if r['id']==id),None)
        if not review:raise ValueError('Согласование не найдено')
        if obj.get('action')=='publish':return publish(ws,id,now)
        if obj.get('action')=='revoke':remote(ws,{'action':'revoke','id':id});review['revoked']=True
        elif obj.get('action')=='poll':
            raise ValueError('Ответы поступают автоматически; ручная проверка больше не нужна')
        else:raise ValueError('Неизвестное действие согласования')
        ws.set('externalReviews',reviews);ws.audit('external-review-'+obj.get('action'),id,{'hasResponse':bool(review.get('response'))});return {'saved':True}

def enrich(ws,data):
    all_records=records(ws);data['reviewSyncMessage']=getattr(ws,'_review_error','Ответы проверяются автоматически');data['externalReviews']=[{k:v for k,v in r.items() if k not in ['tokenHash','pinHash','salt','snapshot']} for r in all_records]
    data['reviewServiceConnected']=(ws.state/'review-service.json').is_file()
    for d in data['decisions']:
        d['reviewStates']=[{'role':r['role'],'state':r['state'],'stale':r['stale'],'response':r.get('response')} for r in all_records if d['id'] in r['decisionIds']]


def fingerprint(ws,review):return digest(json.dumps(snapshot(ws,review['decisionIds'],review.get('snapshotFormat')==2),ensure_ascii=False,sort_keys=True))

def apply_response(ws,id,response,now):
    with ws.lock:
        reviews=ws.setting('externalReviews',[]);r=next((r for r in reviews if r['id']==id),None)
        if not r or r.get('applied') or r.get('revoked') or not r.get('published') or r['expires']<int(time.time()*1000):return False
        if r.get('fingerprint')!=fingerprint(ws,r):return False
        if response.get('action') not in ['approve','rework'] or not str(response.get('name','')).strip() or response['action']=='rework' and not str(response.get('comment','')).strip():raise ValueError('Для доработки нужен комментарий согласующего')
        decisions=[ws.decision(i) for i in r['decisionIds']]
        if any(lifecycle.stage(d)!='На согласовании' for d in decisions):return False
        drafts=ws.setting('approvalDrafts',{});changes=[];post=snapshot(ws,r['decisionIds'],r.get('snapshotFormat')==2)
        for d,core in zip(decisions,post):
            data={k:v for k,v in d.items() if k not in ['stage','version','updated']};approve=response['action']=='approve';target='Согласовано' if approve else 'На проработке';data['lifecycleStage']=target
            data.setdefault('lifecycleHistory',[]).append({'at':now(),'actor':response['name'],'role':r['role'],'from':'На согласовании','to':target,'reason':response.get('comment') or 'Согласовано по ссылке','reviewId':id})
            if approve:
                record={'at':response.get('at') or now(),'actor':response['name'],'role':r['role'],'answer':'Согласовано','reason':response.get('comment') or 'Ответ по ссылке','version':d['version'],'reviewId':id}
                if d.get('growthApprovalConcept'):
                    if r['role'] in data.get('growthApprovals',{}):return False
                    target=lifecycle.record_role_approval(data,r['role'],record);data['lifecycleHistory'][-1]['to']=target
                else:data['lastApproval']=record
                if target=='Согласовано':
                    draft=approval_plan.make_draft(data,entity_details.get(ws,'decision',d['id']),d['version']+1,now);drafts[draft['id']]=draft;data['approvalDraftId']=draft['id']
            else:
                if data.get('lastApproval'):data.setdefault('approvalHistory',[]).append(data.pop('lastApproval'))
                data['reworkReason']=response['comment'];data.pop('growthApprovals',None);data.pop('growthApprovalConcept',None)
            changes.append((data,d['id']));core['revision']['decision']+=1
        r.update(response=response,applied=now(),postFingerprint=digest(json.dumps(post,ensure_ascii=False,sort_keys=True)),postContentFingerprint=digest(json.dumps([{k:v for k,v in core.items() if k!='revision'} for core in post],ensure_ascii=False,sort_keys=True)))
        with ws.db() as c:
            for data,decision_id in changes:c.execute('UPDATE decisions SET data=?,version=version+1,updated=? WHERE id=?',(json.dumps(data,ensure_ascii=False),now(),decision_id))
            for key,value in [('externalReviews',reviews),('approvalDrafts',drafts)]:c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',(key,json.dumps(value,ensure_ascii=False)))
        return True

def refresh(ws,now):
    if not (ws.state/'review-service.json').is_file():return 0
    count=0
    for item in records(ws):
        if item.get('applied') or item.get('stale') or item.get('revoked') or not item.get('published') or item['expires']<int(time.time()*1000):continue
        try:
            response=item.get('response')
            if not response:
                remote_result=remote(ws,{'action':'poll','id':item['id']})
                if remote_result.get('revoked'):continue
                response=json.loads(remote_result['response']) if isinstance(remote_result.get('response'),str) else remote_result.get('response')
            if response:count+=int(apply_response(ws,item['id'],response,now))
        except Exception as error:
            # Read failure changes neither approval nor client plan; retry next cycle.
            ws._review_error='Нет связи с сервисом согласования' if not isinstance(error,ValueError) else str(error)
    return count

def start_polling(ws,now,interval=30):
    def run():
        while True:
            try:refresh(ws,now)
            except Exception:ws._review_error='Не удалось получить ответы; повторим автоматически'
            time.sleep(interval)
    threading.Thread(target=run,name='approval-responses',daemon=True).start()


def content_fingerprint(ws,review):return digest(json.dumps([{k:v for k,v in core.items() if k!='revision'} for core in snapshot(ws,review['decisionIds'],review.get('snapshotFormat')==2)],ensure_ascii=False,sort_keys=True))
