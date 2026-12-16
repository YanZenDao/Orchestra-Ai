"""Canonical document groups and explicit bidirectional links. Originals stay in place."""
import json,re,hashlib,unicodedata,difflib
from copy import deepcopy
from pathlib import PurePosixPath
import workflow

def urlkey(value):
    value=str(value or '')
    m=re.search(r'/(?:file/d|document/d|spreadsheets/d|presentation/d)/([^/?#]+)',value)
    return 'drive:'+m[1] if m else value.split('?')[0].split('#')[0].rstrip('/')

def human(value):
    value=re.sub(r'\.(?:docx?|xlsx?|xlsm|pptx?|pdf|md|txt|csv|png|jpe?g|webp|svg)$','',value or '',flags=re.I)
    value=re.sub(r'^\d+[_ .-]+','',value).replace('_',' ')
    value=re.sub(r'\bГСТ\b\s*','',value).strip(' ·.-')
    value=re.sub(r'\bQ([1-4])\s+(20\d\d)\b',r'· Q\1 \2',value)
    value=' '.join(value.split());return value[:1].upper()+value[1:]

def _groups(items,kind):
    groups={}
    for x in items:
        path=x.get('path') or x.get('localPath') or ''
        stem=human(PurePosixPath(path or x['title']).name).casefold()
        key=(str(PurePosixPath(path).parent),stem,x.get('category','')) if path else ('id',x.get('groupId') or x['id'])
        if x.get('groupId'):key=('report',x['groupId'])
        if key not in groups:
            groups[key]={**deepcopy(x),'id':'doc-'+hashlib.sha256(json.dumps(key,ensure_ascii=False).encode()).hexdigest()[:16],'kind':kind,'title':human(x.get('displayTitle') or x['title']),'variants':[],'aliases':[],'contents':[]}
        g=groups[key];g['aliases'].extend([x['id']]);g['variants'].append(deepcopy(x))
    return list(groups.values())

def catalog(ws):
    p=ws.snapshot;r=p['research'];concepts=p['concepts']
    report_items=deepcopy(r.get('reportItems',[]));seen={urlkey(x.get('url')) for x in report_items}
    for x in r['results']:
        if x['category']=='reports' and urlkey(x.get('url')) not in seen:report_items.append(deepcopy(x))
    reports=_groups(report_items,'reports')
    for g in reports:
        x=g['variants'][0]
        if x.get('kindLabel'):g['title']=x['kindLabel']+' · '+x.get('periodLabel','')
    result_items=[deepcopy(x) for x in r['results'] if x['category']!='reports'];results=_groups(result_items,'results')
    byurl={urlkey(v.get('url')):g for g in results for v in g['variants']}
    for c in concepts:
        g=byurl.get(urlkey(c['url']))
        if not g:
            g={'id':'concept-'+c['id'],'kind':'results','category':'concepts','title':c['title'],'variants':[{'id':c['driveId'],'title':PurePosixPath(c.get('localPath','')).name,'path':c.get('localPath'),'url':c['url'],'extension':'PDF'}],'aliases':[c['driveId']],'contents':[]};results.append(g)
        g.update(concept=deepcopy(c),category='concepts',title=c['title'],description=c['description'])
    for content in r.get('resultContent',[]):
        key=urlkey(content.get('sourceUrl') or content.get('url') or p.get('structuresUrl'))
        g=next((g for g in results if any(urlkey(v.get('url'))==key for v in g['variants'])),None)
        if not g:
            g={'id':'content-'+content['id'],'kind':'results','category':content['category'],'title':human(content['title']),'variants':[],'aliases':[],'contents':[]};results.append(g)
        g['contents'].append(deepcopy(content));g['aliases'].append('content-'+content['id'])
    docs=deepcopy(r.get('commercialDocuments',[]))+deepcopy(ws.setting('personal',{}).get(p['id'],{}).get('_documents',[]))+deepcopy(ws.setting('uploadedDocuments',[]))
    documents=_groups(docs,'documents')
    for g in documents:
        primary=g.get('primaryType') or g.get('category','other')
        g['category']='quotes' if primary in ['quotes','proposals','estimates'] else 'contracts' if primary in ['contracts','annexes','agreements','disagreements','requisites','client-contracts'] else primary if primary in ['acts','invoices'] else 'other'
    edits=ws.setting('catalogEdits',{})
    for g in results+reports+documents:
        g['aliases']=list(dict.fromkeys([g['id']]+g['aliases']));g['formats']=list(dict.fromkeys(v.get('extension','Ссылка') for v in g['variants'])) or ['Текст'];g['extension']=' · '.join(g['formats']);g['url']=next((v.get('url') for v in g['variants'] if v.get('url')),'');g['archive']=all(v.get('archive',False) for v in g['variants']) if g['variants'] else False
        g['title']=edits.get(g['id'],{}).get('title') or g['title'];g['titleVersion']=edits.get(g['id'],{}).get('version',0)
    return {'results':results,'reports':reports,'documents':documents}

def item(ws,id):
    return next((g for rows in catalog(ws).values() for g in rows if id in g['aliases']),None)

def links(ws,id):
    g=item(ws,id)
    if not g:raise ValueError('Материал не найден')
    saved=ws.setting('catalogLinks',{}).get(g['id'],{});keys={urlkey(v.get('url')) for v in g['variants']}|{urlkey(v.get('path')) for v in g['variants']};keys.discard('')
    match=lambda value:urlkey(value) in keys
    decisions=[d for d in ws.decisions() if d['id'] in saved.get('decision',[]) or any(match(v) for v in [d.get('materialUrl')]+[m.get('url') for m in _materials(ws,d['id'])])]
    from app import extract_plan
    tasks=extract_plan(ws.root)['years'];tasks=[t for y in tasks for t in y['tasks']];taskids={t['id'] for t in tasks}
    reconciled=saved.get('reconciled',{});old={t['id']:t for d in decisions for t in d.get('planTasks',[]) if t['id'] not in taskids}
    tasklinks=set(saved.get('task',[]))|{t for d in decisions for t in d.get('planTaskIds',[]) if t in taskids}|{v for v in reconciled.values() if v in taskids}
    observed=[o for o in workflow.observations(ws) if o['id'] in saved.get('observation',[]) or any(o['id'] in d.get('observationIds',[]) or o.get('proposalRow') and o['proposalRow']==d.get('row') for d in decisions) or any(match(v) for v in [o.get('sourceUrl')]+[c.get('url') for c in o.get('cells',[])]+[c.get('url') for c in o.get('evidenceFields',[])])]
    return {'id':g['id'],'version':saved.get('version',0),'decision':[{'id':d['id'],'title':d['title']} for d in decisions],'task':[{'id':t['id'],'title':t['title']} for t in tasks if t['id'] in tasklinks],'observation':[{'id':o['id'],'title':o['title']} for o in observed],'stale':[t for id,t in old.items() if id not in reconciled]}

def _materials(ws,id):
    with ws.db() as c:r=c.execute("SELECT data FROM entity_details WHERE kind='decision' AND entity=?",(id,)).fetchone()
    return json.loads(r[0]).get('materials',[]) if r else []

def mutate(ws,obj,Conflict,now):
    with ws.lock:
        current=links(ws,obj.get('id'));alllinks=ws.setting('catalogLinks',{});saved=deepcopy(alllinks.get(current['id'],{}))
        if obj.get('version')!=current['version']:raise Conflict('Связи уже изменены. Обновите карточку.')
        kind=obj.get('kind');target=obj.get('target')
        if obj.get('action')=='reconcile':
            old=obj.get('old');stale=next((t for t in current['stale'] if t['id']==old),None)
            if not stale:raise ValueError('Связь уже сверена или отсутствует')
            from app import extract_plan
            allowed={t['id'] for y in extract_plan(ws.root)['years'] for t in y['tasks']}
            if target not in allowed and target!='absent':raise ValueError('Выберите мероприятие или подтвердите отсутствие')
            saved.setdefault('reconciled',{})[old]=target
        else:
            if kind=='decision':allowed={d['id'] for d in ws.decisions()}
            elif kind=='task':
                from app import extract_plan
                allowed={t['id'] for y in extract_plan(ws.root)['years'] for t in y['tasks']}
            elif kind=='observation':allowed={o['id'] for o in workflow.observations(ws)}
            else:raise ValueError('Неизвестный тип связи')
            if target not in allowed:raise ValueError('Объект связи недоступен')
            saved[kind]=list(dict.fromkeys(saved.get(kind,[])+[target]))
        saved['version']=current['version']+1;alllinks[current['id']]=saved;ws.set('catalogLinks',alllinks);ws.audit('catalog-link',current['id'],{'kind':kind,'target':target,'action':obj.get('action','link'),'actor':'Менеджер проекта','at':now()});return links(ws,current['id'])

def enrich(ws,data):
    data['catalog']=catalog(ws);data['catalogLinks']=ws.setting('catalogLinks',{})
    from app import PROFILE
    data['clientLabel']=ws.setting('projectProfile',{}).get('shortName') or PROFILE.get('shortName') or PROFILE.get('name') or data['name']


def rename(ws,obj,Conflict,now):
    with ws.lock:
        g=item(ws,obj.get('id'))
        if not g:raise ValueError('Материал не найден')
        edits=ws.setting('catalogEdits',{});old=edits.get(g['id'],{})
        if obj.get('version')!=old.get('version',0):raise Conflict('Название уже изменено. Обновите карточку.')
        from entity_details import text
        value=text(obj,'title',300,True);edits[g['id']]={'title':value,'version':old.get('version',0)+1};ws.set('catalogEdits',edits);ws.audit('catalog-title',g['id'],{'title':value});return edits[g['id']]
