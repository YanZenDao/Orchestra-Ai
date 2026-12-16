"""PA30/31. Comparable numeric facts and confirmed document metadata; no file inference."""
import json,re,math
from copy import deepcopy
from datetime import date
from decimal import Decimal,InvalidOperation
import platform_catalog as catalog,entity_details as ed


def comparisons(section):
    views=section.get('snapshots',[])
    def quarter(v):
        m=re.fullmatch(r'(\d{4})-Q([1-4])',v.get('id',''))
        return int(m[1])*4+int(m[2]) if m else None
    for view in [section]+views:
        q=quarter(view) if view is not section else quarter({'id':section.get('defaultPeriod')})
        previous=next((v for v in views if q is not None and quarter(v)==q-1 and view.get('scope') and view.get('scope')==v.get('scope')),None)
        for k in view.get('kpis',[]):
            k['comparison']={'period':view.get('period'),'available':False,'reason':'Сравнения нет: нет сопоставимого предыдущего периода'}
            old=next((v for v in (previous or {}).get('kpis',[]) if all(v.get(f)==k.get(f) for f in ['label','unit','note'])),None)
            if not old or not k.get('note') or any(not isinstance(x,(int,float)) or isinstance(x,bool) or not math.isfinite(x) for x in [k.get('value'),old.get('value')]):continue
            delta=k['value']-old['value'];percent=k.get('unit')=='%'
            k['comparison'].update(available=True,previous=old['value'],previousPeriod=previous['period'],delta=delta if percent or old['value']==0 else delta/old['value']*100,deltaUnit='п.п.' if percent else k.get('unit','') if old['value']==0 else '%',absoluteDelta=delta,sources=[s.get('url') for s in previous.get('sources',[])])
    return section


def records(ws):
    saved=ws.setting('documentRegistry',{})
    return [{**g,'registry':deepcopy(saved.get(g['id'],{'version':0,'number':'','date':'','amount':None,'currency':'','signed':'unknown','paid':'unknown','contractId':'','confirmed':False}))} for g in catalog.catalog(ws)['documents']]


def totals(items):
    out={}
    for d in items:
        r=d['registry']
        if d['category']!='invoices' or r.get('amount') is None or not r.get('currency') or not r.get('confirmed'):continue
        amount=Decimal(str(r['amount']));cur=r['currency'];row=out.setdefault(cur,{'issued':Decimal(0),'paid':Decimal(0),'waiting':Decimal(0),'unknown':Decimal(0),'count':0});row['issued']+=amount;row['count']+=1;row[{'yes':'paid','no':'waiting'}.get(r.get('paid'),'unknown')]+=amount
    return {cur:{k:str(v) if isinstance(v,Decimal) else v for k,v in row.items()} for cur,row in out.items()}


def save(ws,obj,Conflict,now):
    with ws.lock:
        item=next((d for d in records(ws) if d['id']==obj.get('id')),None)
        if not item:raise ValueError('Документ не найден')
        old=item['registry'];data=obj.get('data',{})
        if obj.get('version')!=old['version']:raise Conflict('Документ уже изменён. Сравните значения перед повторным сохранением.')
        out={k:ed.text(data,k,300) for k in ['number','date','currency','contractId']}
        if out['date']:
            try:date.fromisoformat(out['date'])
            except ValueError:raise ValueError('Дата должна быть в формате ГГГГ-ММ-ДД') from None
        amount=data.get('amount');out['amount']=None
        if amount not in (None,''):
            try:
                if isinstance(amount,bool):raise InvalidOperation()
                amount=Decimal(str(amount).replace(',','.'))
                if not amount.is_finite() or amount<0 or amount>Decimal('999999999999') or amount.as_tuple().exponent<-2:raise InvalidOperation()
            except (InvalidOperation,ValueError):raise ValueError('Сумма — неотрицательное число, не более двух знаков после запятой') from None
            if not re.fullmatch('[A-Z]{3}',out['currency']):raise ValueError('Укажите валюту суммы, например RUB')
            if data.get('confirmed') is not True:raise ValueError('Подтвердите сумму и валюту документа')
            out['amount']=str(amount)
        for k in ['signed','paid']:
            out[k]=data.get(k,'unknown')
            if out[k] not in ['yes','no','unknown']:raise ValueError('Выберите да, нет или не указано')
        if out['contractId'] and not any(d['id']==out['contractId'] and d['category']=='contracts' and d['id']!=item['id'] for d in records(ws)):raise ValueError('Выберите связанный договор')
        out.update(confirmed=data.get('confirmed') is True,version=old['version']+1,updated=now(),actor='Менеджер проекта');saved=ws.setting('documentRegistry',{});saved[item['id']]=out;ws.set('documentRegistry',saved);ws.audit('document-registry',item['id'],{'version':out['version'],'actor':out['actor']});return out


def enrich(ws,data):
    for s in data['analytics']['sections']:comparisons(s)
    data['documentRegistry']=records(ws);data['documentTotals']=totals(data['documentRegistry'])
