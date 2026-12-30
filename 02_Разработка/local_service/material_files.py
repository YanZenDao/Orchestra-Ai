"""Session-protected attachments in the existing private runtime; never public assets."""
import base64,binascii,hashlib,json,secrets,re,os,tempfile,unicodedata
from pathlib import Path
import entity_details

MAX_BYTES=10*1024*1024
EXTENSIONS={'.pdf','.doc','.docx','.xls','.xlsx','.xlsm','.ppt','.pptx','.txt','.md','.csv','.tsv','.png','.jpg','.jpeg','.webp','.gif','.svg'}

def add(ws,obj,Conflict,now,*,generated_html=False):
    name=obj.get('name','');encoded=obj.get('content','')
    if not isinstance(name,str) or not 1<=len(name)<=200 or '/' in name or '\\' in name or any(ord(c)<32 for c in name):raise ValueError('Недопустимое имя файла')
    name=unicodedata.normalize('NFC',name)
    if Path(name).suffix.lower() not in EXTENSIONS and not (generated_html and Path(name).suffix.lower()=='.html'):raise ValueError('Поддерживаются документы, таблицы, презентации, изображения и текстовые файлы')
    if not isinstance(encoded,str) or len(encoded)>4*((MAX_BYTES+2)//3):raise ValueError('Файл должен быть не больше 10 МБ')
    try:raw=base64.b64decode(encoded,validate=True)
    except (ValueError,binascii.Error):raise ValueError('Не удалось прочитать содержимое файла') from None
    if not 1<=len(raw)<=MAX_BYTES:raise ValueError('Нужен непустой файл размером до 10 МБ')
    with ws.lock:
        details=entity_details.get(ws,obj.get('kind'),obj.get('id'))
        if obj.get('version')!=details['version']:raise Conflict('Материалы уже изменены. Обновите карточку перед загрузкой.')
        digest=hashlib.sha256(raw).hexdigest()
        if any(m.get('fileHash')==digest for m in details['materials']):return {**details,'existing':True}
        if len(details['materials'])>=100:raise ValueError('Достигнут лимит материалов карточки')
        folder=ws.state/'materials'
        if folder.is_symlink():raise ValueError('Недопустимое хранилище материалов')
        folder.mkdir(mode=0o700,exist_ok=True);folder.chmod(0o700);path=folder/digest
        if path.is_symlink():raise ValueError('Недопустимый файл хранилища')
        if path.exists():
            if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:raise ValueError('Сохранённый материал требует проверки целостности')
        else:
            fd,temp=tempfile.mkstemp(dir=folder,prefix='.upload-')
            try:
                with os.fdopen(fd,'wb') as stream:stream.write(raw)
                Path(temp).chmod(0o600);os.replace(temp,path)
            finally:
                if Path(temp).exists():Path(temp).unlink()
        record={'id':'m-'+secrets.token_hex(8),'title':name,'type':Path(name).suffix[1:].upper(),'fileName':name,'fileSize':len(raw),'fileHash':digest,'created':now()}
        details['materials'].append(record);details['version']+=1
        data=entity_details.stored(details)
        with ws.db() as c:c.execute('INSERT INTO entity_details(kind,entity,data,version,updated) VALUES(?,?,?,?,?) ON CONFLICT(kind,entity) DO UPDATE SET data=excluded.data,version=excluded.version,updated=excluded.updated',(details['kind'],details['id'],json.dumps(data,ensure_ascii=False),details['version'],now()))
        ws.audit('material-upload',details['id'],{'kind':details['kind'],'material':record['id'],'bytes':len(raw),'sha256':digest})
        return {**details,'existing':False}

def read(ws,kind,id,material):
    details=entity_details.get(ws,kind,id);record=next((m for m in details['materials'] if m['id']==material and m.get('fileHash')),None)
    if not record or not re.fullmatch(r'[a-f0-9]{64}',record['fileHash']):raise ValueError('Материал не найден')
    folder=ws.state/'materials';path=folder/record['fileHash']
    if folder.is_symlink() or path.is_symlink() or not path.is_file():raise ValueError('Файл материала недоступен')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=record['fileHash']:raise ValueError('Контрольная сумма материала не совпала')
    return raw,record['fileName']
