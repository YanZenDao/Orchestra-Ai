"""One local, immutable Word revision per page. The Word file is the editor's source."""
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.shared import Pt, RGBColor

import vector_seo as seo
import vector_seo_workspace as workspace
from gst_seo_sources import DECEMBER, SITE

FOLDER = DECEMBER/'Вектор · SEO-тексты Вектора'
FIELDS = {'goal':'Цель', 'scenarios':'Целевые сценарии', 'title':'Title', 'description':'Description',
          'h1':'H1', 'placement':'Размещение', 'body':'Тексты блоков', 'schema':'Микроразметка',
          'before':'Перед публикацией', 'test':'На тестовом сайте', 'after':'После публикации'}

def directory(root, url):
    if not root or not Path(root).is_dir():
        raise ValueError('Локальная папка проекта недоступна.')
    slug = re.sub('[^a-z0-9-]+','-',urlsplit(url).path.lower()).strip('-')[:72] or 'glavnaya'
    return Path(root)/FOLDER/(slug+'-'+sha256(url.encode()).hexdigest()[:10])

def versions(root, url):
    path = directory(root,url)
    return sorted(path.glob('*.docx'),reverse=True)

def revision(path):
    return dict(id=path.stem,number=int(path.name[:4]),date=path.name[5:15],file=path.name)

def load_version(root,url,version=''):
    paths=versions(root,url)
    path=next((p for p in paths if not version or p.stem==version),None)
    if not path:
        raise ValueError('Редакция документа не найдена.')
    return path

def download(root,url,version):
    path=load_version(root,url,version)
    content=path.read_bytes()
    if Document(BytesIO(content)).core_properties.identifier!=url:
        raise ValueError('Проверьте адрес документа.')
    return path.name,content

def read_fields(doc):
    paragraphs=doc.paragraphs
    def text_after(title):
        index=next(i for i,p in enumerate(paragraphs) if p.text==title)
        return paragraphs[index+1].text
    def rows(index):
        return [tuple(c.text for c in r.cells) for r in doc.tables[index].rows[1:]]
    fields=dict(goal=paragraphs[2].text.removeprefix('Цель. '),
                scenarios='\n'.join(' → '.join(r) for r in rows(0)),
                placement=text_after('Блоки страницы'),
                body='\n'.join(' → '.join(r) for r in rows(3)),
                schema=text_after('Микроразметка'))
    fields.update({key.lower():value for key,value in rows(2)})
    for key in ('before','test','after'):
        fields[key]=text_after('Условия публикации и проверка') if key=='before' else next(
            p.text for p in paragraphs if p.text.startswith(FIELDS[key]+'. '))
        fields[key]=fields[key].removeprefix(FIELDS[key]+'. ')
    return fields

def query_rows(page):
    return [[r['query'],'Основной' if r['key']==page['primary'] else 'Дополнительный',
             *[r['frequencies'].get(region+' · '+measure) for region in ('Москва','Россия')
               for measure in ('широкая','в кавычках')]] for r in page['queries']]

def initial_fields(page):
    meta=page.get('sourceSnippet') or page['actual']
    return dict(goal='',scenarios='',title=meta.get('title') or '',description=meta.get('description') or '',
                h1=meta.get('h1') or '',placement='',body='',schema='',before='',test='',after='')

def attach(root, result, view, url, version):
    if not root or not Path(root).is_dir():
        result['documentError']='Локальная папка проекта недоступна.'
        return
    if view=='texts':
        result['documents']=[]
        for page in result['pages']:
            paths=versions(root,page['url'])
            if paths or page['queryCount']:
                result['documents'].append(dict(**page,revision=revision(paths[0]) if paths else None))
        return
    page=result['pageRows'][0]
    result['documentLabels']=FIELDS
    paths=versions(root,url)
    if not paths and not page['queries']:
        return
    data=dict(history=[revision(p) for p in paths],fields=initial_fields(page),current='',stale=False)
    if paths:
        path=load_version(root,url,version)
        raw=path.read_bytes()
        doc=Document(BytesIO(raw))
        if doc.core_properties.identifier!=url:
            raise ValueError('Адрес в документе отличается от адреса страницы.')
        data.update(fields=read_fields(doc),current=path.stem,hash=sha256(raw).hexdigest())
        saved=[r.cells[0].text for r in doc.tables[1].rows[1:] if r.cells[1].text]
        data['stale']=saved!=[r['query'] for r in page['queries']]
    result['document']=data

def pairs(raw):
    result=[]
    for line in raw.splitlines():
        if line.strip():
            parts=[s.strip() for s in line.split('→',1)]
            if len(parts)!=2 or not all(parts):
                raise ValueError('Разделите название и текст знаком →. Каждый пункт начните с новой строки.')
            result.append(parts)
    return result

def publication_markup(idea):
    """Use the same heading structure in the preview and the Word assignment."""
    import json
    blocks=[]
    h1=idea['title']
    for line in idea['draft'].splitlines():
        line=line.strip()
        if not line or line in ('---','***'):
            continue
        heading=re.match(r'^(#{1,6})\s+(.+)$',line)
        if heading:
            level=len(heading[1])
            text=heading[2].strip('# ').replace('**','')
            if level==1 and not blocks:
                h1=text
                continue
            kind='H'+str(max(2,level))
        elif re.match(r'^[-*+]\s+',line):
            kind='Список'
            text=line[2:].strip()
        else:
            kind='Текст'
            text=line
        if text:
            blocks.append({'kind':kind,'text':text})
    clean=lambda value:re.sub(r'\[([^\]]+)\]\([^)]+\)',r'\1',value).replace('**','').strip()
    title=idea.get('metaTitle') or h1
    if len(title)>70:
        short=title.split(':',1)[0]
        title=short if 20<=len(short)<=70 else title[:69].rsplit(' ',1)[0].rstrip(' :,.')+'…'
    paragraphs=[clean(b['text']) for b in blocks if b['kind']=='Текст']
    description=idea.get('metaDescription')
    if not description:
        # Older drafts have no separate snippet. Prefer the article's subject and section names.
        description=h1.rstrip('.!?')+'.'
        for block in blocks:
            if block['kind']!='H2':
                continue
            section=clean(block['text']).rstrip('.!?')
            if len(description)+len(section)+2>165:
                break
            description+=' '+section+('?' if section.lower().startswith(('зачем ','как ','почему ','что ')) else '.')
        if len(description)<65 and paragraphs:
            description=paragraphs[0]
    if len(description)>165:
        description=description[:164].rsplit(' ',1)[0].rstrip(' :,.')+'…'
    schema={'@context':'https://schema.org','@type':'NewsArticle' if idea.get('format')=='Новость' else 'Article',
            'headline':h1,'description':description,'inLanguage':'ru'}
    return {'h1':h1,'title':title,'description':description,'blocks':blocks,
            'schema':json.dumps(schema,ensure_ascii=False,indent=2).replace('<',r'\u003c')}


def publication_queries(study,idea):
    from json import loads
    phrases={}
    for source in study['sources']:
        if source['label']=='Запросы, спрос и назначения':
            for row in loads(source['content']).get('фразы',[]):
                phrases[row['запрос']]=row.get('частотность',{})
    chosen=study['brief'].get('targets') or [s['label'].split(' · ',1)[1] for s in study['sources']
        if s['id'] in idea['basis'] and s['label'].startswith('Выдача · ')]
    return [dict(query=term,key=seo.keyword(term),frequencies=phrases.get(term,{})) for term in dict.fromkeys(chosen)]


def publication_download(ws, root, study_id, index):
    import vector_growth
    study=vector_growth.read(ws,study_id)['item']
    ideas=study['result'].get('hypotheses',[])
    if study['development']!='publication' or study['state']!='ready' or not 0<=index<len(ideas):
        raise ValueError('Выберите готовую публикацию.')
    idea=ideas[index]
    article=idea.get('article')
    if not article or not article['blocks']:
        raise ValueError('В публикации нет текста для выгрузки.')
    template=next(iter(versions(root,SITE.rstrip('/')+'/')),None)
    if not template:
        template=next((Path(root)/FOLDER).glob('*/*.docx'),None)
    page={'title':article['h1'],'url':'','queries':publication_queries(study,idea),'primary':None,'publication':True}
    lines=[]
    for block in article['blocks']:
        text=re.sub(r'\[([^\]]+)\]\(([^)]+)\)',r'\1 (\2)',block['text']).replace('**','')
        lines.append(block['kind']+' → '+text)
    scenario=study['brief'].get('audience') or 'Изучить материал по теме «'+article['h1']+'»'
    fields=dict(goal=idea['effect'],scenarios=scenario+' → '+(study['brief'].get('goal') or 'Перейти к подходящему разделу сайта'),
        title=article['title'],description=article['description'],h1=article['h1'],
        placement='Публикация в разделе материалов сайта. Уточнить адрес и внутренние ссылки перед размещением.',
        body='\n'.join(lines),schema=article['schema'],
        before='Проверить факты и ссылки. Согласовать адрес, автора и дату. Заполнить пропуски в тексте.',
        test='Сверить Title, Description, единственный H1, порядок подзаголовков, ссылки и JSON-LD. Добавить подтверждённые сведения об авторе и дате.',
        after=idea['measure'])
    date=datetime.fromisoformat(study['created']).replace(tzinfo=None)
    content=render(template,page,fields,1,date)
    filename='Вектор · SEO-ТЗ · '+re.sub(r'[\\/:*?"<>|]','-',article['h1'])[:90]+'.docx'
    return filename,content


def default_template():
    """Standalone layout for installations without a customer Word template."""
    doc = Document()
    for index in range(21):
        style = 'Title' if index == 1 else 'Heading 1' if index in (4, 6, 9, 11, 15, 17) else 'Normal'
        doc.add_paragraph(style=style).add_run()
    for columns in (2, 6, 2, 2):
        table = doc.add_table(rows=2, cols=columns)
        table.style = 'Table Grid'
        for cell in table.rows[0].cells:
            cell.paragraphs[0].add_run().bold = True
    doc.sections[0].footer.paragraphs[0].add_run()
    return doc


def render(template, page, fields, number, date):
    doc=Document(template) if template else default_template()
    paragraphs=doc.paragraphs
    original=len(doc.tables)>4
    indices=[0,1,2,3,4,5,6,8,9,11,14,13,28,29,30,31,32,33] if original else [0,1,2,3,4,5,6,8,9,11,12,13,15,16,17,18,19,20]
    examples=[deepcopy(paragraphs[i]._p) for i in indices]
    tables=[deepcopy(t._tbl) for t in doc.tables[:4]]
    body=doc._element.body
    for node in list(body):
        if node.tag!=qn('w:sectPr'):
            body.remove(node)
    for rel in list(doc.part.rels.values()):
        if rel.reltype in (RT.HYPERLINK,RT.CUSTOM_XML):
            doc.part.drop_rel(rel.rId)
    if original:
        header=doc.sections[0].header
        cell=header.tables[0].rows[0].cells[-1]
        images=cell._tc.xpath('.//a:blip')
        cell.text=''
        for image in images:
            header.part.drop_rel(image.get(qn('r:embed')))
        p=cell.paragraphs[0]
        p.alignment=2
        run=p.add_run('Вектор')
        run.bold=True
        run.font.name='Open Sans'
        run.font.size=Pt(17)
        run.font.color.rgb=RGBColor.from_string('232323')

    def paragraph(index,*values):
        node=deepcopy(examples[index])
        body.insert(len(body)-1,node)
        p=Paragraph(node,doc._body)
        for link in node.xpath('./w:hyperlink'):
            node.remove(link)
        for i,run in enumerate(p.runs):
            run.text=values[i] if i<len(values) else ''
        for value in values[len(p.runs):]:
            p.add_run(value)
        return p

    def table(index,labels,values):
        node=deepcopy(tables[index])
        body.insert(len(body)-1,node)
        tab=Table(node,doc._body)
        proto=deepcopy(tab.rows[1]._tr)
        for row in list(tab.rows)[1:]:
            node.remove(row._tr)
        for _ in values:
            node.append(deepcopy(proto))
        if index==1:
            from docx.shared import Cm
            for col,width in zip(tab.columns,(6.4,3.8,1.55,1.55,1.55,1.55)):
                col.width=Cm(width)
                for cell in col.cells:
                    cell.width=Cm(width)
        for i,(row,values) in enumerate(zip(tab.rows,[labels,*values])):
            props=row._tr.get_or_add_trPr()
            name='tblHeader' if not i else 'cantSplit'
            if props.find(qn('w:'+name)) is None:
                props.append(OxmlElement('w:'+name))
            for cell,text in zip(row.cells,values):
                p=cell.paragraphs[0]
                for link in p._p.xpath('./w:hyperlink'):
                    p._p.remove(link)
                for run in p.runs[1:]:
                    run.text=''
                run=p.runs[0] if p.runs else p.add_run()
                run.text='н/д' if text is None else str(text)
                p.paragraph_format.keep_with_next=not i
        paragraph(5,'\u00a0')

    url=page['url']
    version=f'{date:%d.%m.%Y}   /   Редакция {number}   /   На внутреннюю проверку'
    paragraph(0,'Вектор   /   ТЕХНИЧЕСКОЕ ЗАДАНИЕ')
    paragraph(1,page['title'])
    paragraph(2,'Цель. ',fields['goal'])
    p=paragraph(3,'   /   '+version)
    if page.get('publication'):
        p.runs[0].text='Новая публикация · адрес уточнить   /   '+version
    elif url.startswith('https://'):
        link=OxmlElement('w:hyperlink')
        link.set(qn('r:id'),doc.part.relate_to(url,RT.HYPERLINK,is_external=True))
        run=p.add_run('Текущая страница')
        run.underline=True
        run.font.color.rgb=RGBColor.from_string('232323')
        link.append(run._r)
        p.runs[0]._r.addprevious(link)
    else:
        p.runs[0].text='Проектный адрес '+url+'   /   '+version
    paragraph(4,'Целевые сценарии')
    table(0,['Что хочет сделать покупатель','Ожидаемое действие'],pairs(fields['scenarios']))
    paragraph(6,'Запросы страницы')
    queries=query_rows(page)
    if page.get('publication'):
        for row in queries:
            row[1]='Целевой'
    table(1,['Запрос','Роль','МСК\nбаз.','МСК\nфраз.','РФ\nбаз.','РФ\nфраз.'],queries or
          [['Отдельной группы оптимизации нет','','','','','']])
    paragraph(7,'Частоты Яндекса из рабочего СЯ проекта. «н/д» — нет замера. Ноль — измеренное значение.' if queries
              else 'Уточнить целевые запросы перед публикацией.' if page.get('publication')
              else 'Справочная страница. Сверьте условия внедрения с техническим заданием.')
    paragraph(8,'Метатеги').paragraph_format.page_break_before=True
    table(2,['Поле','Текст для публикации после проверки'],[[FIELDS[key],fields[key]] for key in ('title','description','h1')])
    paragraph(9,'Блоки страницы')
    paragraph(10,fields['placement'])
    paragraph(11,'Блок 01. '+('Текст публикации' if page.get('publication') else page['title']))
    table(3,['Элемент','Готовый текст'],pairs(fields['body']))
    paragraph(12,'Микроразметка')
    paragraph(13,fields['schema'])
    paragraph(14,'Условия публикации и проверка')
    for index,key in enumerate(('before','test','after'),15):
        p=paragraph(index,FIELDS[key]+'. ',fields[key])
        p.paragraph_format.keep_together=True
        if key=='before':
            p.paragraph_format.keep_with_next=True
    doc.sections[0].footer.paragraphs[0].runs[0].text='Вектор   /   SEO-ТЗ   /   '+version
    props=doc.core_properties
    props.author='Уралмедиас'
    props.last_modified_by='Вектор'
    props.title=page['title']
    props.subject='SEO-тексты проекта'
    props.identifier=url
    props.keywords=props.comments=props.category=''
    props.revision=number
    props.created=props.modified=date
    output=BytesIO()
    doc.save(output)
    content=output.getvalue()
    if read_fields(Document(BytesIO(content)))!=fields:
        raise ValueError('Проверка полей DOCX не пройдена.')
    return content

def publish(root,page,fields,stamp,template):
    path=directory(root,page['url'])
    history=versions(root,page['url'])
    number=revision(history[0])['number']+1 if history else 1
    date=datetime.fromisoformat(stamp).astimezone().replace(tzinfo=None)
    content=render(template,page,fields,number,date)
    title=re.sub(r'[^\w ()—-]','',page['title'])[:65]
    target=path/f'{number:04d}-{date:%Y-%m-%d}-Вектор-{title}.docx'
    path.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path,delete=False) as pending:
        pending.write(content)
        pending.flush()
        tmp=Path(pending.name)
    try:
        target.hardlink_to(tmp)
    finally:
        tmp.unlink()
    return revision(target)

def action(ws,obj,profile,now):
    root=profile.get('clientSource')
    url=seo.value(obj.get('url'))
    with ws.lock,ws.db() as conn:
        pages=workspace.page_rows(conn,workspace.core_rows(conn))
        page=next((p for p in pages if p['url']==url),None)
        if not page or not page['queries']:
            raise ValueError('Сначала назначьте странице запросы.')
        if obj['action']=='workspace-save-document':
            paths=versions(root,url)
            if paths and (paths[0].stem!=obj.get('version') or
                          sha256(paths[0].read_bytes()).hexdigest()!=obj.get('hash')):
                raise ValueError('Документ изменился. Скопируйте свои правки и откройте последнюю редакцию.')
            if obj.get('queries')!=[r['key'] for r in page['queries']]:
                raise ValueError('Состав запросов изменился. Сверьте его перед сохранением.')
            fields=obj.get('fields')
            if not isinstance(fields,dict) or set(fields)!=set(FIELDS) or any(
                    not isinstance(v,str) or len(v)>12000 for v in fields.values()):
                raise ValueError('Проверьте поля и длину текста.')
            fields={k:v.strip() for k,v in fields.items()}
            if not fields['goal'] or not pairs(fields['body']) or not pairs(fields['scenarios']):
                raise ValueError('Заполните цель, сценарии и текст блока.')
            template=paths[0] if paths else next((Path(root)/FOLDER).glob('*/*.docx'),None)
            return publish(root,page,fields,now(),template)
    import vector_ai
    key=obj.get('field')
    task=seo.value(obj.get('task'))[:1500]
    value=seo.value(obj.get('value'))[:12000]
    if key not in FIELDS or not task:
        raise ValueError('Укажите блок и задачу.')
    context=dict(page=page['title'],url=url,queries=[r['query'] for r in page['queries']],
                 field=FIELDS[key],current=value,task=task)
    prompt='Перепиши только указанный фрагмент на русском. Верни только текст поля. Сохрани факты, ограничения и структуру. Не придумывай характеристики, цены, ссылки и условия. Для списков оставь формат «Название → текст» по одному пункту на строку.'
    result,_,_=vector_ai.complete(ws,profile.get('vectorAI',{}),
        [{'role':'system','content':prompt},{'role':'user','content':seo.dump(context)}],2800,thinking=False)
    if not result.strip() or len(result)>12000:
        raise ValueError('Проверьте длину ответа Qwen.')
    if key in ('body','scenarios'):
        pairs(result)
    return dict(value=result.strip())
