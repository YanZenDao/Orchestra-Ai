"""PA02. Idempotent version-checked local patches, no cloud-plan writes."""
import json,hashlib
from copy import deepcopy
from datetime import date,datetime
from urllib.parse import urlparse
import entity_details as ed,workflow,project_features,project_library,result_model,testing_plan

def mutation_digest(obj):
    return hashlib.sha256(json.dumps({k:v for k,v in obj.items() if k!='mutationId'},ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def _matches(current, pending):
    """Only acknowledge values that are already present on the server."""
    if isinstance(pending,dict):
        return isinstance(current,dict) and all(k in current and _matches(current[k],v) for k,v in pending.items())
    if isinstance(pending,list):
        return isinstance(current,list) and len(current)==len(pending) and all(_matches(a,b) for a,b in zip(current,pending))
    if isinstance(pending,str):
        return isinstance(current,str) and current==pending.strip()
    return type(current) is type(pending) and current==pending


def _superseded_revision(current,entry,core):
    # Accepting an AI refinement records the old decision in its version history.
    # A legacy editor could leave an entire snapshot of that old form in the journal.
    # Recognize it only when every submitted value is already represented by the
    # recorded previous version or by a field unchanged in the current version.
    if entry.get('data',{}).get('detail') or type(entry.get('version')) is not int or entry['version']>=current['version']:
        return False
    for revision in current.get('growthRevisions',[]):
        before=revision.get('before',{})
        if not before or not _matches({**current,**before},core):
            continue
        try:
            saved_at=datetime.fromisoformat(revision['at']).timestamp()*1000
            if entry['at']<=saved_at:
                return True
        except (KeyError,TypeError,ValueError):
            pass
        # A stale full-form snapshot can also be queued after accepting the new
        # version. The complete historical content must match, even in this case.
        fields={'title','goal','scope','problem','rationale','kpi','tasks'}
        if fields<=set(before) and fields<=set(core) and sum(not _matches(current.get(k),core[k]) for k in fields)>=2:
            return True
    return False


def check(ws,entry):
    """Read-only recovery check for journal entries left by interrupted requests."""
    mutation=ed.text(entry,'mutationId',150,True)
    with ws.lock:
        receipt=ws.setting('autosaveReceipts',{}).get(mutation)
        sent={k:v for k,v in entry.items() if k!='conflict'}
        if receipt and receipt['digest'] in (mutation_digest(entry),mutation_digest(sent),mutation_digest({**sent,'conflict':False})):
            return {'saved':True}
        payload=entry.get('data',{});kind=entry.get('kind');id=entry.get('id')
        if not isinstance(payload,dict) or not payload:
            return {'saved':False}
        if kind in ('decision','task') and set(payload)<= {'core','detail'}:
            core=payload.get('core',{});detail=payload.get('detail',{})
            if not isinstance(core,dict) or not isinstance(detail,dict) or not (core or detail):
                return {'saved':False}
            if kind=='decision':
                current=ws.decision(id)
                if not current or core.get('kpiRefresh'):
                    return {'saved':False}
                # Legacy decisions may omit optional fields which the editor renders as empty.
                for field in ('problem','goal','tasks','rationale','scope','forecast','kpi','note'):
                    current.setdefault(field,'')
                current={**current,'directions':current.get('directions',[current.get('direction')]),
                         'analyticsSections':current.get('analyticsSections',[]),
                         'kpiMetricIds':current.get('kpiMetricIds',[]),'kpiRefresh':False}
                if not _matches(current,core):
                    return {'saved':_superseded_revision(current,entry,core)}
            elif core:
                return {'saved':False}
            return {'saved':_matches(ed.get(ws,kind,id),detail)}
        if kind=='passport' and set(payload)=={'section','data'} and payload['section']==id and id in workflow.PASSPORT and isinstance(payload['data'],dict) and set(payload['data'])==set(workflow.PASSPORT[id]):
            return {'saved':_matches(workflow.passport(ws)['data'].get(id),payload['data'])}
        if kind=='account' and set(payload)<= {'goal','tasks','selected','customTitle','customText'}:
            if payload.get('customTitle') or payload.get('customText'):
                return {'saved':False}
            values={k:v for k,v in payload.items() if k not in ('customTitle','customText')}
            return {'saved':bool(values) and _matches(project_features.account(ws),values)}
        return {'saved':False}


def _save(ws,obj,Conflict,now):
    mutation=ed.text(obj,'mutationId',150,True);digest=mutation_digest(obj)
    with ws.lock:
        receipts=ws.setting('autosaveReceipts',{})
        if mutation in receipts:
            if receipts[mutation]['digest']!=digest:raise Conflict('Идентификатор сохранения уже использован для других правок')
            return receipts[mutation]['response']
        kind=obj.get('kind');payload=obj.get('data',{})
        if not isinstance(payload,dict):raise ValueError('Неверные поля автосохранения')
        if kind=='result-model':
            result=result_model.save(ws,{'version':obj.get('version'),'data':payload},Conflict,now);response={'version':result['version'],'model':result}
        elif kind in ('passport','account','participants'):
            if kind=='passport':result=workflow.save_passport(ws,{**payload,'version':obj.get('version')},Conflict,now);response={'version':result['version']}
            elif kind=='account':result=project_features.save_account(ws,{'version':obj.get('version'),'data':payload},Conflict,now);response={'version':result['version']}
            else:result=project_library.save_participants(ws,{'version':obj.get('version'),'items':payload.get('items')},Conflict,now);response={'version':result['version'],'items':result['items']}
        elif kind in ('decision','task'):
            id=obj.get('id');details=ed.get(ws,kind,id);d=ws.decision(id) if kind=='decision' else None
            if obj.get('detailVersion')!=details['version']:raise Conflict('Карточка уже изменена. Правки сохранены в журнале браузера; сравните версии.')
            if d and obj.get('version')!=d['version']:raise Conflict('Решение уже изменено. Правки сохранены в журнале браузера; сравните версии.')
            data={k:v for k,v in (d or {}).items() if k not in ('stage','version','updated')};patch=payload.get('core',{})
            if patch and not d:raise ValueError('Поля решения не относятся к мероприятию')
            testing_plan.guard(ws,kind,id,details,payload.get('detail',{}).get('testing'),patch)
            allowed={'title','priority','problem','goal','tasks','rationale','scope','forecast','kpi','note','directions','analyticsSections','forecastRange','kpiMetricIds','kpiRefresh'}
            if set(patch)-allowed:raise ValueError('Неизвестные поля решения')
            for k,v in patch.items():
                if k in ['kpiMetricIds','kpiRefresh']:continue
                if k=='directions':
                    if not isinstance(v,list) or not 1<=len(v)<=12 or any(not isinstance(s,str) or not s or len(s)>150 for s in v):raise ValueError('Выберите направления')
                    data[k]=list(dict.fromkeys(v));data['direction']=' · '.join(data[k])
                elif k=='analyticsSections':data[k]=ws.validate_analytics(v)
                elif k=='forecastRange':
                    if not isinstance(v,dict):raise ValueError('Проверьте прогноз')
                    data[k]={**(d.get(k) or {}),**{f:ed.text(v,f) for f in ['pessimistic','base','optimistic','assumptions','horizon','metric','baseline'] if f in v}}
                else:data[k]=ed.text(patch,k,required=k=='title')
            if 'kpiMetricIds' in patch or patch.get('kpiRefresh'):
                ids=patch.get('kpiMetricIds',d.get('kpiMetricIds',[]));binding=result_model.bind(result_model.get(ws),d,ids,patch.get('kpiRefresh') is True);data['kpiMetricIds']=ids;data['kpiBinding']=binding
                if binding and not data.get('kpi'):data['kpi']='; '.join(m['name'] for m in binding['metrics'])
            if 'priority' in patch and patch['priority'] not in project_features.PRIORITIES:raise ValueError('Выберите приоритет')
            for section,p in payload.get('detail',{}).items():
                if section not in ['testing','estimate','narrative','implementation','planDraft'] or not isinstance(p,dict):raise ValueError('Неизвестный блок карточки')
                old=deepcopy(details.get(section,{}))
                if section=='estimate':details[section]=workflow.estimate({**old,**p});continue
                if section=='testing':
                    allowed=ed.TEST_FIELDS|{'methodKey','startDate','endDate','experimentUrl','metrics','releaseDate','forecastRange','calculator'}
                    if set(p)-allowed:raise ValueError('Статус теста меняется только действием маршрута')
                    for k,v in p.items():
                        if k=='forecastRange':
                            if not isinstance(v,dict):raise ValueError('Проверьте прогноз')
                            old[k]={**(old.get(k) or {}),**{f:ed.text(v,f) for f in ['pessimistic','base','optimistic','assumptions','horizon','metric','baseline'] if f in v}}
                        elif k=='calculator':
                            if not isinstance(v,dict):raise ValueError('Проверьте калькулятор')
                            old[k]={f:ed.text(v,f,100) for f in ['conversion','effect','traffic']}
                            if all(old[k][f] for f in old[k]):testing_plan.calculate(old[k])
                        elif k=='metrics':
                            if not isinstance(v,list) or len(v)>20:raise ValueError('До 20 KPI')
                            old[k]=[{f:ed.text(m,f,1000) for f in ['name','unit','baseline','plan','actual','source']} for m in v]
                        else:old[k]=ed.text(p,k)
                    if old.get('experimentUrl'):
                        u=urlparse(old['experimentUrl'])
                        if u.scheme!='https' or not u.netloc or u.username or u.password:raise ValueError('Ссылка на тест должна начинаться с https://')
                    if old.get('startDate') and old.get('endDate'):
                        try:
                            if date.fromisoformat(old['startDate'])>date.fromisoformat(old['endDate']):raise ValueError()
                        except ValueError:raise ValueError('Начало тестирования позже окончания') from None
                        old['period']=old['startDate']+' — '+old['endDate']
                    old.setdefault('state','Не начато');details[section]=old
                else:
                    if section in ['implementation','narrative','planDraft'] and kind!='task':raise ValueError('Блок относится к мероприятию')
                    for k in p:
                        if not isinstance(p[k],str):raise ValueError('Нужен текст поля '+k)
                        old[k]=ed.text(p,k)
                    details[section]=old
            # A substantive edit invalidates approval; never silently reuse an approved version.
            approval_sections=['estimate'] if d and d.get('growthOrigin') and d.get('lifecycleStage') in ('В плане','Внедрение') else ['testing','estimate']
            invalidated=bool(d and d.get('lifecycleStage') in ['Согласовано','В плане','Внедрение','Тест','Подтверждено'] and ((any(data.get(k)!=d.get(k) for k in patch if k not in ['note','kpiRefresh']) or data.get('kpiBinding')!=d.get('kpiBinding')) or any(section in payload.get('detail',{}) and any((details.get(section,{}).get(k) or '')!=(ed.get(ws,kind,id).get(section,{}).get(k) or '') for k in payload['detail'][section] if section!='testing' or k not in ['actual','conclusion','evidence','metrics','calculator','methodKey']) for section in approval_sections)))
            if d and d.get('growthApprovalConcept') and d.get('lifecycleStage') in ('Готово к согласованию','На согласовании') and (any(data.get(k)!=d.get(k) for k in patch if k not in ('note','kpiRefresh')) or any(section in payload.get('detail',{}) for section in ('estimate','testing'))):
                invalidated=True
            if invalidated:
                data.pop('growthApprovals',None);data.pop('growthApprovalConcept',None)
                data.setdefault('approvalHistory',[]).append(data.get('lastApproval') or {'legacyStage':d.get('lifecycleStage')});data.pop('lastApproval',None);data['lifecycleStage']='На проработке';data.setdefault('lifecycleHistory',[]).append({'at':now(),'actor':'Менеджер проекта','from':d.get('lifecycleStage'),'to':'На проработке','reason':'Изменена согласованная версия; требуется повторное согласование'})
                if details.get('testing',{}).get('frozenPlan'):
                    details.setdefault('testHistory',[]).append({**details['testing'],'saved':now(),'outcome':'Новая версия решения'});details['testing'].pop('frozenPlan',None)
            with ws.db() as c:
                if d and (patch or invalidated):c.execute('UPDATE decisions SET data=?,version=version+1,updated=? WHERE id=?',(json.dumps(data,ensure_ascii=False),now(),id))
                if payload.get('detail'):c.execute('INSERT INTO entity_details VALUES(?,?,?,?,?) ON CONFLICT(kind,entity) DO UPDATE SET data=excluded.data,version=excluded.version,updated=excluded.updated',(kind,id,json.dumps(ed.stored(details),ensure_ascii=False),details['version']+1,now()))
            response={'version':d['version']+int(bool(patch or invalidated)) if d else None,'detailVersion':details['version']+int(bool(payload.get('detail')))}
        else:raise ValueError('Неизвестная сущность автосохранения')
        response['savedAt']=now();receipts[mutation]={'digest':digest,'response':response};ws.set('autosaveReceipts',dict(list(receipts.items())[-500:]));ws.audit('autosave',obj.get('id') or kind,{'mutationId':mutation,'kind':kind});return response


# Nested helpers share one transaction: entity write and acknowledgement are atomic.
class _Transaction:
    def __init__(self,ws,c):self._ws=ws;self._c=c;self.events=[]
    def __getattr__(self,k):return getattr(self._ws,k)
    def db(self):
        from contextlib import nullcontext
        return nullcontext(self._c)
    def setting(self,k,default=None):
        r=self._c.execute('SELECT value FROM kv WHERE key=?',(k,)).fetchone()
        return json.loads(r[0]) if r else default
    def set(self,k,v):self._c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',(k,json.dumps(v,ensure_ascii=False)))
    def audit(self,*args):self.events.append(args)

def save(ws,obj,Conflict,now):
    with ws.lock:
        with ws.db() as c:
            proxy=_Transaction(ws,c);response=_save(proxy,obj,Conflict,now)
        for args in proxy.events:ws.audit(*args)
        return response
