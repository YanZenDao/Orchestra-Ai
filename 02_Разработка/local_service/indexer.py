"""Incremental lexical index. No embeddings and no model calls."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import hashlib,json,re,csv,html
from xml.etree import ElementTree as E
from urllib.parse import quote

EXT={'.pdf','.docx','.xlsx','.xlsm','.xls','.pptx','.md','.txt','.csv','.tsv','.html','.json'}
def sha(raw): return hashlib.sha256(raw).hexdigest()
def extract(path):
    ext=path.suffix.lower(); raw=path.read_bytes()
    if ext=='.pdf':
        from pypdf import PdfReader
        for i,p in enumerate(PdfReader(BytesIO(raw)).pages):
            yield 'Страница '+str(i+1),p.extract_text() or ''
    elif ext in ('.xlsx','.xlsm'):
        import openpyxl,warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore'); w=openpyxl.load_workbook(BytesIO(raw),read_only=True,data_only=True)
        for s in w:
            block=[];start=1
            for i,row in enumerate(s.values,1):
                block.append(' | '.join(str(v) if v is not None else '' for v in row))
                if len(block)==30:
                    yield s.title+' · строки '+str(start)+'–'+str(i),'\n'.join(block);block=[];start=i+1
            if block: yield s.title+' · строки '+str(start)+'–'+str(s.max_row),'\n'.join(block)
        w.close()
    elif ext=='.xls':
        import xlrd
        if not raw.startswith(bytes.fromhex('D0CF11E0A1B11AE1')):
            text=raw.decode('utf-8-sig',errors='replace')
            if '<table' in text.lower():
                yield 'Табличная выгрузка',html.unescape(re.sub('<[^>]+>',' ',text));return
        w=xlrd.open_workbook(file_contents=raw)
        for s in w.sheets():
            for i in range(0,s.nrows,30): yield s.name+' · строка '+str(i+1),'\n'.join(' | '.join(map(str,s.row_values(r))) for r in range(i,min(i+30,s.nrows)))
    elif ext in ('.docx','.pptx'):
        with ZipFile(BytesIO(raw)) as z:
            names=['word/document.xml'] if ext=='.docx' else sorted(n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',n))
            for i,n in enumerate(names,1):
                text='\n'.join(t.text or '' for t in E.fromstring(z.read(n)).iter() if t.tag.endswith('}t'))
                yield ('Документ' if ext=='.docx' else 'Слайд '+str(i)),text
    else:
        try: text=raw.decode('utf-8-sig')
        except UnicodeDecodeError: text=raw.decode('cp1251',errors='replace')
        if ext=='.html': text=html.unescape(re.sub('<[^>]+>',' ',re.sub(r'<(script|style)\b[^>]*>.*?</\1>','',text,flags=re.S|re.I)))
        yield 'Текст',text

def chunks(text,limit=2200):
    text=re.sub(r'[ \t]+',' ',text).strip()
    for i in range(0,min(len(text),1800000),limit): yield text[i:i+limit]

def expression(q):
    words=re.findall(r'[\w-]+',q,flags=re.UNICODE)[:12]
    return ' AND '.join('"'+w.replace('"','')+'"*' for w in words)


SEARCH_SCOPES = {
    'analytics':'05_Аналитика_и_исходники/',
    'competitors':'06_Конкуренты/',
    'materials':'02_Материалы_клиента/',
    'commercial':'01_Документы_и_договоры/',
    'results':'03_Сопровождение_и_развитие/',
}


def search(db, query, section, limit=50):
    terms = expression(query)
    if not terms:
        return []
    prefix = SEARCH_SCOPES.get(section, '')
    rows = db.execute(
        "SELECT chunks.path, location, snippet(chunks,2,'','', ' … ',40) fragment,"
        " files.title,files.url,files.hash FROM chunks JOIN files ON files.path=chunks.path"
        " WHERE chunks MATCH ? AND substr(chunks.path,1,length(?))=? ORDER BY rank LIMIT ?",
        (terms, prefix, prefix, limit),
    )
    return [{**dict(row), 'localUrl':'/api/file?path='+quote(row['path'])} for row in rows]
