"""Project participants and private document library. No network or model calls."""
import json,secrets,hashlib,base64,binascii,unicodedata,os,tempfile
from copy import deepcopy
from pathlib import Path
from urllib.parse import urlparse
import entity_details as ed
from material_files import MAX_BYTES,EXTENSIONS

def website(value):
    if not value:return ''
    if not isinstance(value,str) or len(value)>2000:raise ValueError('Проверьте адрес сайта')
    u=urlparse(value.strip())
    if u.scheme not in ('https','http') or not u.hostname or u.username or u.password or u.hostname in ('localhost','127.0.0.1','::1') or u.port not in (None,80,443):raise ValueError('Укажите полный публичный адрес сайта: https://example.ru')
    return value.strip()

def participants(ws):
    return {'version':ws.setting('participantsVersion',0),'items':deepcopy(ws.setting('projectParticipants',ws.snapshot['research']['competitors']['participants']))}

def save_participants(ws,obj,Conflict,now):
    with ws.lock:
        current=participants(ws)
        if obj.get('version')!=current['version']:raise Conflict('Список конкурентов уже изменён. Обновите страницу.')
        rows=obj.get('items')
        if not isinstance(rows,list) or len(rows)>100:raise ValueError('Допускается до 100 конкурентов')
        known={p['id']:p for p in current['items']};seen=set();out=[p for p in current['items'] if p.get('isGST')]
        for row in rows:
            if not isinstance(row,dict):raise ValueError('Проверьте данные конкурента')
            id=row.get('id') or 'participant-'+secrets.token_hex(8)
            if id in seen or (row.get('id') and (id not in known or known[id].get('isGST'))):raise ValueError('Неизвестный или повторяющийся участник')
            name=ed.text(row,'name',200,required=True);url=website(row.get('url'))
            if not url:raise ValueError('Укажите сайт конкурента')
            seen.add(id);out.append({'id':id,'name':name,'url':url,'isGST':False})
        if len({p['url'].rstrip('/').casefold() for p in out})!=len(out):raise ValueError('Этот сайт уже есть в списке')
        history=ws.setting('participantHistory',{})
        for p in current['items']:history[p['id']]=p
        with ws.db() as c:
            for k,v in [('projectParticipants',out),('participantsVersion',current['version']+1),('participantHistory',history)]:c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',(k,json.dumps(v,ensure_ascii=False)))
        ws.audit('participants','project',{'count':len(rows),'version':current['version']+1})
        return participants(ws)

def structure_observations(ws):
    out=[];c=ws.snapshot['research']['competitors']
    for key in ('structure','seo'):
        obj=c.get(key,{})
        for r in obj.get('rows',[]):
            cells=r['cells'];get=lambda i:cells[i].get('text','') if i<len(cells) else ''
            out.append({'id':r['id'],'matrix':'structure','researchKind':key,'title':get(0)+((' · '+get(1)) if key=='seo' else ''),'group':obj.get('title',key),'cells':[], 'evidenceFields':[{'label':h,**cell} for h,cell in zip(obj.get('headers',[]),cells)],'gstApplication':get(4 if key=='structure' else 8),'forecast':get(8 if key=='structure' else 10),'kpi':get(5) if key=='structure' else '', 'sourceUrl':obj.get('sourceUrl') or c.get('sourceUrl'),'proposalRow':r.get('proposalRow')})
    return out

def enrich(ws,data):
    current=participants(ws);data['participantsConfig']=current;data['participantHistory']=ws.setting('participantHistory',{})
    data['research']['competitors']['participants']=current['items']
    for m in data['research']['competitors']['matrices']:m['columns']=deepcopy(current['items'])
    data['uploadedDocuments']={'version':ws.setting('documentsVersion',0),'items':ws.setting('uploadedDocuments',[])}
    data['resultExcerpts']={}
    with ws.db() as c:
        for item in data['research'].get('results',[]):
            path=item.get('path','')
            rows=c.execute('SELECT location,body FROM chunks WHERE path=? LIMIT 2',(path,)).fetchall() if path else []
            if rows:data['resultExcerpts'][item['id']]=[{'location':r['location'],'text':r['body'][:1800]} for r in rows]

def upload_document(ws,obj,Conflict,now):
    name=obj.get('name','');encoded=obj.get('content','')
    if not isinstance(name,str) or not 1<=len(name)<=200 or '/' in name or '\\' in name or any(ord(c)<32 for c in name):raise ValueError('Недопустимое имя файла')
    name=unicodedata.normalize('NFC',name)
    if Path(name).suffix.lower() not in EXTENSIONS:raise ValueError('Формат документа не поддерживается')
    if not isinstance(encoded,str) or len(encoded)>4*((MAX_BYTES+2)//3):raise ValueError('Файл должен быть не больше 10 МБ')
    try:raw=base64.b64decode(encoded,validate=True)
    except (ValueError,binascii.Error):raise ValueError('Не удалось прочитать файл') from None
    if not 1<=len(raw)<=MAX_BYTES:raise ValueError('Нужен непустой файл до 10 МБ')
    category=obj.get('category','other')
    if category not in ['proposals','quotes','estimates','contracts','annexes','acts','invoices','other']:raise ValueError('Выберите категорию документа')
    digest=hashlib.sha256(raw).hexdigest()
    with ws.lock:
        version=ws.setting('documentsVersion',0)
        if obj.get('version')!=version:raise Conflict('Библиотека документов изменилась. Обновите страницу.')
        records=ws.setting('uploadedDocuments',[])
        existing=next((r for r in records if r['fileHash']==digest),None)
        if existing:return {'id':existing['id'],'existing':True}
        if len(records)>=1000:raise ValueError('Достигнут лимит библиотеки документов')
        folder=ws.state/'documents'
        if folder.is_symlink():raise ValueError('Недопустимое хранилище')
        folder.mkdir(mode=0o700,exist_ok=True);folder.chmod(0o700);dest=folder/digest
        if dest.is_symlink():raise ValueError('Недопустимый путь файла')
        if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest()!=digest:raise ValueError('Файл требует проверки целостности')
        if not dest.exists():
            fd,temp=tempfile.mkstemp(dir=folder,prefix='.upload-')
            try:
                with os.fdopen(fd,'wb') as stream:stream.write(raw)
                Path(temp).chmod(0o600);os.replace(temp,dest)
            finally:
                if Path(temp).exists():Path(temp).unlink()
        record={'id':'document-'+secrets.token_hex(8),'title':ed.text(obj,'title',300) or name,'fileName':name,'fileHash':digest,'bytes':len(raw),'extension':Path(name).suffix[1:].upper(),'primaryType':category,'documentTypes':[category],'category':'client-contracts','source':'Загружен в ЛК','archive':False,'created':now()}
        record['url']='/api/document-file?id='+record['id']
        with ws.db() as c:
            for k,v in [('uploadedDocuments',records+[record]),('documentsVersion',version+1)]:c.execute('INSERT OR REPLACE INTO kv VALUES(?,?)',(k,json.dumps(v,ensure_ascii=False)))
        ws.audit('document-upload',record['id'],{'bytes':len(raw),'sha256':digest});return {'id':record['id'],'existing':False}

def read_document(ws,id):
    record=next((r for r in ws.setting('uploadedDocuments',[]) if r['id']==id),None)
    if not record:raise ValueError('Документ не найден')
    folder=ws.state/'documents';path=folder/record['fileHash']
    if folder.is_symlink() or path.is_symlink() or not path.is_file():raise ValueError('Файл недоступен')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=record['fileHash']:raise ValueError('Контрольная сумма не совпала')
    return raw,record['fileName']
