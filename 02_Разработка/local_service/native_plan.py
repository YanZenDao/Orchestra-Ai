"""Surgical OOXML edits. Never re-save XLSM with an Office abstraction library."""
from io import BytesIO
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from copy import deepcopy
import posixpath
from lxml import etree as E

S='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
NS={'s':S}; tag=lambda n:'{'+S+'}'+n

def sheet_paths(parts):
    rel=E.fromstring(parts['xl/_rels/workbook.xml.rels'])
    targets={r.get('Id'):posixpath.normpath(posixpath.join('xl',r.get('Target').lstrip('/'))) if not r.get('Target').startswith('/') else r.get('Target').lstrip('/') for r in rel}
    return {s.get('name'):targets[s.get('{'+R+'}id')] for s in E.fromstring(parts['xl/workbook.xml']).find(tag('sheets'))}

def add_year(raw, year):
    """Append a blank annual worksheet, preserving all existing worksheet parts."""
    year=str(year)
    if not year.isdigit() or len(year)!=4:raise ValueError('Некорректный год плана')
    with ZipFile(BytesIO(raw)) as z:
        parts={n:z.read(n) for n in z.namelist()};infos=z.infolist()
    paths=sheet_paths(parts)
    if year in paths:return raw
    previous=max((name for name in paths if name.isdigit()),default=None)
    if not previous:raise ValueError('Нет годового листа для структуры плана.')
    template=E.fromstring(parts[paths[previous]])
    worksheet=E.Element(tag('worksheet'),nsmap={None:S})
    for name in ('sheetFormatPr','cols'):
        element=template.find(tag(name))
        if element is not None:worksheet.append(deepcopy(element))
    data=E.SubElement(worksheet,tag('sheetData'))
    for row in template.find(tag('sheetData')):
        if int(row.get('r'))>2:break
        header=deepcopy(row)
        for cell in list(header):
            if ''.join(c for c in cell.get('r','') if c.isalpha()) not in ('A','B','C','D','E','F'):header.remove(cell)
            elif cell.find(tag('f')) is not None:raise ValueError('Годовой заголовок содержит формулы.')
        data.append(header)
    merges=template.find(tag('mergeCells'))
    if merges is not None:
        refs=[m.get('ref') for m in merges if m.get('ref') in ('A1:B1','C1:D1')]
        if refs:
            block=E.SubElement(worksheet,tag('mergeCells'),count=str(len(refs)))
            for ref in refs:E.SubElement(block,tag('mergeCell'),ref=ref)
    book=E.fromstring(parts['xl/workbook.xml']);sheets=book.find(tag('sheets'))
    rel_path='xl/_rels/workbook.xml.rels';rels=E.fromstring(parts[rel_path]);rel_ns=E.QName(rels).namespace
    used={r.get('Id') for r in rels};number=1
    while 'rId'+str(number) in used:number+=1
    rel_id='rId'+str(number);number=1
    while 'xl/worksheets/sheet'+str(number)+'.xml' in parts:number+=1
    path='xl/worksheets/sheet'+str(number)+'.xml'
    E.SubElement(rels,'{'+rel_ns+'}Relationship',Id=rel_id,Type=R+'/worksheet',Target=path[3:])
    E.SubElement(sheets,tag('sheet'),name=year,sheetId=str(max(int(s.get('sheetId')) for s in sheets)+1),attrib={'{'+R+'}id':rel_id})
    content_path='[Content_Types].xml';content=E.fromstring(parts[content_path]);content_ns=E.QName(content).namespace
    E.SubElement(content,'{'+content_ns+'}Override',PartName='/'+path,ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml')
    for name,element in [('xl/workbook.xml',book),(rel_path,rels),(content_path,content),(path,worksheet)]:
        parts[name]=E.tostring(element,xml_declaration=True,encoding='UTF-8',standalone=True)
    out=BytesIO()
    with ZipFile(out,'w') as z:
        for info in infos:z.writestr(info,parts[info.filename])
        info=ZipInfo(path);info.compress_type=ZIP_DEFLATED;z.writestr(info,parts[path])
    return out.getvalue()

def patch(raw, sheet_name, values, append=False):
    """Only literal text cells; reject formulas, preserve every unrelated ZIP part."""
    with ZipFile(BytesIO(raw)) as z:
        parts={n:z.read(n) for n in z.namelist()}; infos=z.infolist()
    path=sheet_paths(parts)[sheet_name]; xml=E.fromstring(parts[path]); data=xml.find(tag('sheetData'))
    if append and sheet_name=='Доработки':
        # Insert before the footer, rather than silently growing a table over instructions.
        boundary=min(int(''.join(c for c in ref if c.isdigit())) for ref in values)
        for row in reversed(list(data)):
            old=int(row.get('r'))
            if old>=boundary:
                row.set('r',str(old+1))
                for c in row:
                    ref=c.get('r')
                    if ref:c.set('r',''.join(x for x in ref if x.isalpha())+str(old+1))
        for parent_name,child_name in [('mergeCells','mergeCell'),('hyperlinks','hyperlink')]:
            parent=xml.find(tag(parent_name))
            if parent is not None:
                import re
                for child in parent:
                    child.set('ref',re.sub(r'(\$?[A-Z]+\$?)(\d+)',lambda m:m[1]+str(int(m[2])+1 if int(m[2])>=boundary else int(m[2])),child.get('ref')))
    for ref,value in values.items():
        if not isinstance(value,(str,int,float)) or (isinstance(value,str) and len(value)>32767): raise ValueError('Недопустимое значение ячейки')
        rownum=int(''.join(c for c in ref if c.isdigit())); col=''.join(c for c in ref if c.isalpha())
        if not col or col!=col.upper() or rownum<1: raise ValueError('Неверный адрес ячейки')
        row=data.find("s:row[@r='%s']"%rownum,NS)
        if row is None:
            row=E.Element(tag('row'),r=str(rownum)); data.append(row)
        cell=row.find("s:c[@r='%s']"%ref,NS)
        if cell is None:
            cell=E.Element(tag('c'),r=ref)
            if append:
                prior=data.find("s:row[@r='%s']/s:c[@r='%s%s']"%(rownum-1,col,rownum-1),NS)
                if prior is not None and prior.get('s'): cell.set('s',prior.get('s'))
            row.append(cell)
        if cell.find(tag('f')) is not None: raise ValueError('Формулы через редактор не заменяются')
        for child in list(cell): cell.remove(child)
        if isinstance(value,(int,float)) and not isinstance(value,bool):
            cell.set('t','n');E.SubElement(cell,tag('v')).text=str(value);continue
        cell.set('t','inlineStr'); text=E.SubElement(E.SubElement(cell,tag('is')),tag('t')); text.text=str(value)
        text.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    # Keep cells and rows in Office's required ascending order.
    def colnum(ref):
        n=0
        for c in ref:
            if c.isalpha(): n=n*26+ord(c)-64
        return n
    for row in data:
        row[:]=sorted(row,key=lambda c:colnum(c.get('r','A1')))
    data[:]=sorted(data,key=lambda r:int(r.get('r')))
    last=max(int(r.get('r')) for r in data);dim=xml.find(tag('dimension'))
    if dim is not None:
        endcol=max((colnum(c.get('r','A1')) for r in data for c in r),default=1)
        letters='';n=endcol
        while n:n,m=divmod(n-1,26);letters=chr(65+m)+letters
        dim.set('ref','A1:'+letters+str(last))
    if append:
        relpath=posixpath.dirname(path)+'/_rels/'+posixpath.basename(path)+'.rels'
        if relpath in parts:
            for rel in E.fromstring(parts[relpath]):
                if rel.get('Type','').endswith('/table'):
                    target=rel.get('Target'); tp=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(path),target))
                    table=E.fromstring(parts[tp]); end=max(int(''.join(c for c in ref if c.isdigit())) for ref in values);table.set('ref','A1:N'+str(end))
                    for af in table.findall(tag('autoFilter')): af.set('ref','A1:N'+str(end))
                    parts[tp]=E.tostring(table,xml_declaration=True,encoding='UTF-8',standalone=True)
    parts[path]=E.tostring(xml,xml_declaration=True,encoding='UTF-8',standalone=True)
    out=BytesIO()
    with ZipFile(out,'w') as z:
        for info in infos: z.writestr(info,parts[info.filename])
    result=out.getvalue()
    with ZipFile(BytesIO(raw)) as a, ZipFile(BytesIO(result)) as b:
        allowed={path}
        if append: allowed|={n for n in parts if n.startswith('xl/tables/')}
        assert a.namelist()==b.namelist()
        assert all(a.read(n)==b.read(n) for n in a.namelist() if n not in allowed)
    return result
