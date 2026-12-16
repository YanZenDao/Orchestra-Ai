import unittest,copy,json
import test_service,result_model as rm,analytics_findings as af
from app import now,Conflict
class PA39Test(unittest.TestCase):
 setUp=test_service.WorkspaceTest.setUp
 tearDown=test_service.WorkspaceTest.tearDown
 def metric(self):
  c=next(c for c in rm.catalog(self.ws) if c['name']=='Поисковые визиты' and c['section']=='traffic');return {'id':'metric-search','analyticsKey':c['key'],'target':1500,'targetPeriod':'IV квартал 2026','simpleEditor':True}
 def test_three_fields_freeze_baseline_live_current_no_false_rebinding(self):
  row=self.metric();m=rm.save(self.ws,{'version':0,'data':{'metrics':[row]}},Conflict,now);x=m['data']['metrics'][0];self.assertEqual(x['baseline'],1227);self.assertEqual(x['actual'],1227);self.assertTrue(x['source']);self.assertTrue(x['unit']);self.assertTrue(x['note']);signature=rm.signature(m,[x['id']]);raw=copy.deepcopy(rm.stored(self.ws))
  s=next(s for s in self.ws.snapshot['analytics']['sections'] if s['id']=='traffic');next(k for k in s['kpis'] if k['label']=='Поисковые визиты')['value']=1300;s['period']='IV квартал 2026';s['defaultPeriod']='2026-Q4'
  live=rm.get(self.ws);self.assertEqual(live['data']['metrics'][0]['actual'],1300);self.assertEqual(live['data']['metrics'][0]['baseline'],1227);self.assertEqual(live['data']['metrics'][0]['actualPeriod'],'IV квартал 2026');self.assertEqual(raw,rm.stored(self.ws));self.assertEqual(signature,rm.signature(live,[x['id']]))
 def test_unknown_is_not_zero_and_stable_key(self):
  c=next(c for c in rm.catalog(self.ws,True) if c['name']=='Фактические расходы');m=rm.save(self.ws,{'version':0,'data':{'metrics':[{'id':'metric-money','analyticsKey':c['key'],'target':1000,'targetPeriod':'IV квартал','simpleEditor':True}]}},Conflict,now);self.assertIsNone(m['data']['metrics'][0]['actual']);self.assertIsNone(m['data']['metrics'][0]['baseline'])
  s=next(s for s in self.ws.snapshot['analytics']['sections'] if s['id']=='direct');next(k for k in s['kpis'] if k['label']=='Фактические расходы')['value']=0;live=rm.get(self.ws)['data']['metrics'][0];self.assertEqual(live['actual'],0);self.assertIsNone(live['baseline'])
 def test_legacy_no_automatic_mapping_no_loss(self):
  m={'version':20,'data':{'businessType':'b2b','resultDefinition':'Рост','metrics':[{'id':'metric-old','name':'Трафик','unit':'Визиты','baseline':368,'target':500,'actual':None,'baselinePeriod':'30.07.26-29.10.2026','targetPeriod':'31.10.26-31.12.2026','actualPeriod':'','source':'Ручной период','actualSource':'Метрика','note':'Только поисковые визиты','kind':'result','legacyExtra':'сохранить'}]}};self.ws.set('resultModel',m);self.assertEqual(rm.get(self.ws)['data'],m['data']);res=rm.save(self.ws,{'version':20,'data':m['data']},Conflict,now)
  for k,v in m['data']['metrics'][0].items():self.assertEqual(res['data']['metrics'][0][k],v)
  self.assertEqual(self.ws.setting('resultModelHistory')[-1],m)
 def test_definition_and_date_required_custom_and_leads(self):
  row={'id':'metric-custom','name':'Маржа','target':10,'targetPeriod':'','unit':'%','simpleEditor':True}
  for key in ['','lead-register']:
   row['analyticsKey']=key
   with self.assertRaises(ValueError):rm.save(self.ws,{'version':0,'data':{'metrics':[row]}},Conflict,now)
   row['targetPeriod']='IV квартал'
   with self.assertRaisesRegex(ValueError,'Как считаем'):rm.save(self.ws,{'version':0,'data':{'metrics':[row]}},Conflict,now)
   row['targetPeriod']=''
 def test_scope_change_yields_unknown_current_not_zero(self):
  m=rm.save(self.ws,{'version':0,'data':{'metrics':[self.metric()]}},Conflict,now);s=next(s for s in self.ws.snapshot['analytics']['sections'] if s['id']=='traffic');s['scope']='Иная выборка';current=rm.get(self.ws)['data']['metrics'][0];self.assertIsNone(current['actual']);self.assertEqual(current['baseline'],1227);self.assertTrue(current['currentWarning'])
