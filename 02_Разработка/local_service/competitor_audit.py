"""Bounded public-page checks. Stored observations are never rewritten as AI analysis."""
import json,hashlib,ipaddress,socket,concurrent.futures
from html.parser import HTMLParser
from urllib.parse import urlparse,urljoin
from urllib.request import Request,build_opener,HTTPRedirectHandler

class Page(HTMLParser):
    def __init__(self):super().__init__();self.title='';self.in_title=False;self.href=None;self.anchor='';self.links=[];self.dates=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='title':self.in_title=True
        if tag=='a':self.href=a.get('href');self.anchor=''
        if tag=='time' and a.get('datetime'):self.dates.append(a['datetime'][:50])
    def handle_data(self,data):
        if self.in_title:self.title+=data
        if self.href:self.anchor+=data
    def handle_endtag(self,tag):
        if tag=='title':self.in_title=False
        if tag=='a' and self.href:self.links.append((self.href,' '.join(self.anchor.split())[:250]));self.href=None

def check_url(url,hosts):
    u=urlparse(url)
    if u.scheme not in ['https','http'] or u.hostname not in hosts or u.username or u.password or u.port not in (None,80,443):raise ValueError('Адрес вне известных сайтов участников')
    for item in socket.getaddrinfo(u.hostname,u.port or (443 if u.scheme=='https' else 80)):
        ip=ipaddress.ip_address(item[4][0])
        if not ip.is_global:raise ValueError('Непубличный адрес не проверяется')
    return url
class Redirects(HTTPRedirectHandler):
    def __init__(self,hosts):super().__init__();self.hosts=hosts
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        check_url(newurl,self.hosts);return super().redirect_request(req,fp,code,msg,headers,newurl)

def page(url,hosts):
    check_url(url,hosts)
    with build_opener(Redirects(hosts)).open(Request(url,headers={'User-Agent':'OrchestrProjectAudit/1.0','Accept':'text/html'}),timeout=8) as response:
        if 'text/html' not in response.headers.get('Content-Type',''):raise ValueError('Ответ не HTML')
        raw=response.read(800001)
        if len(raw)>800000:raise ValueError('Страница превышает лимит 800 КБ')
        text=raw.decode(response.headers.get_content_charset() or 'utf-8',errors='replace');p=Page();p.feed(text)
        return {'url':response.url,'status':response.status,'sha256':hashlib.sha256(raw).hexdigest(),'title':' '.join(p.title.split())[:500],'dates':p.dates[:20]},p

def run(ws,obj,now):
    direction=obj.get('direction');allowed={m['id'] for m in ws.snapshot['research']['competitors']['matrices']}|{'articles','structure','overview'}
    if direction not in allowed:raise ValueError('Неизвестное направление проверки')
    selected=obj.get('participants',[]);participants={p['id']:p for p in __import__('project_library').participants(ws)['items'] if not p.get('isGST')}
    if not isinstance(selected,list) or not 1<=len(selected)<=5 or any(not isinstance(id,str) or id not in participants for id in selected):raise ValueError('Выберите от 1 до 5 участников за одну проверку')
    def visit(id):
        p=participants[id];host=urlparse(p['url']).hostname;hosts={host,host[4:] if host.startswith('www.') else 'www.'+host};result={'id':id,'name':p['name'],'url':p['url'],'articles':[],'pages':[]}
        try:
            main,parsed=page(p['url'],hosts);result.update(main);result['pages'].append(main)
            candidates=[]
            if direction=='articles':
                candidates=[urljoin(p['url'],href) for href,title in parsed.links if any(w in (href+' '+title).lower() for w in ['стать','блог','публикац','news','article','blog'])]
            else:
                for matrix in ws.snapshot['research']['competitors']['matrices']:
                    if matrix['id']!=direction and direction not in ['overview','structure']:continue
                    for row in matrix['rows']:
                        candidates.extend(cell['url'] for cell in row['cells'] if cell.get('participantId')==id and cell.get('url'))
            for url in list(dict.fromkeys(candidates))[:2]:
                try:
                    detail,parsed_page=page(url,hosts);result['pages'].append(detail)
                    if direction=='articles':
                        for href,title in parsed_page.links:
                            absolute=urljoin(url,href)
                            if len(title)>=8 and urlparse(absolute).hostname in hosts and any(w in (href+' '+title).lower() for w in ['стать','новост','news','article','blog']):
                                result['articles'].append({'url':absolute,'title':title,'discoveredAt':now(),'publicationDate':None})
                except Exception as e:result['pages'].append({'url':url,'error':str(e)[:250]})
            result['articles']=list({a['url']:a for a in result['articles']}.values())[:30]
        except Exception as e:result['error']=str(e)[:250]
        return result
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(visit,list(dict.fromkeys(selected))))
    with ws.lock:
        previous=ws.setting('competitorAudits',[])
        for r in results:
            old=next((v for a in reversed(previous) if a['direction']==direction for v in a['results'] if v['id']==r['id']),None)
            r['changed']=None if not old or not old.get('sha256') or not r.get('sha256') else old['sha256']!=r['sha256']
        record={'id':'audit-'+__import__('secrets').token_hex(6),'direction':direction,'created':now(),'results':results,'semanticAnalysis':False,'generationCalls':0}
        ws.set('competitorAudits',(previous+[record])[-100:])
    ws.audit('competitor-public-check',record['id'],{'direction':direction,'participants':len(results),'generationCalls':0});return record
