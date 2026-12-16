import unittest,json,tempfile,copy
from pathlib import Path
import test_service,rule_engine as r,analytics_findings as af,entity_details as ed
from app import now,Conflict,extract_plan
class RuleTest(unittest.TestCase):
 setUp=test_service.WorkspaceTest.setUp
 tearDown=test_service.WorkspaceTest.tearDown
 def feed(self):return r.find(self.ws,'traffic')
 def test_actual_facts(self):
  feed=self.feed();self.assertEqual(feed['generationCalls'],0)
  for id,delta in [('R01',-53),('R03',-63)]:
   found=[c for c in feed['candidates'] if c['ruleId']==id];self.assertEqual(len(found),2);self.assertEqual(found[0]['fact']['absoluteDelta'],delta);self.assertIn(str(abs(delta)),found[0]['why'])
 def test_take_atomic_idempotent_detail_and_duplicate(self):
  c=self.feed()['candidates'][0];args={'section':'traffic','id':c['id'],'fingerprint':c['fingerprint'],'action':'take'};before=extract_plan(self.ws.root);res=r.act(self.ws,args,Conflict,now);d=self.ws.decision(res['decisionId']);detail=ed.get(self.ws,'decision',d['id'])
  self.assertEqual(d['lifecycleStage'],'На проработке');self.assertEqual(d['rationale'],c['why']);self.assertEqual(detail['testing']['method'],c['method']);self.assertEqual(detail['estimate']['hoursMin'],c['hours'][0]);self.assertEqual(detail['estimate']['rate'],2500);self.assertTrue(r.act(self.ws,args,Conflict,now)['existing']);self.assertNotIn(c['id'],[x['id'] for x in self.feed()['candidates']]);self.assertEqual(before,extract_plan(self.ws.root))
 def test_title_duplicate_filtered(self):
  c=self.feed()['candidates'][0];self.ws.create_decision({'title':c['title']});self.assertNotIn(c['id'],[x['id'] for x in self.feed()['candidates']])
 def test_dismiss_and_stale(self):
  c=self.feed()['candidates'][0];args={'section':'traffic','id':c['id'],'fingerprint':c['fingerprint'],'action':'dismiss','reason':'Не подходит'};r.act(self.ws,args,Conflict,now);self.assertNotIn(c['id'],[x['id'] for x in self.feed()['candidates']]);s=next(s for s in self.ws.snapshot['analytics']['sections'] if s['id']=='traffic');s['tables'][0]['rows'][0][2]-=1
  with self.assertRaises(Conflict):r.act(self.ws,{**args,'fingerprint':'stale'},Conflict,now)
 def test_file_hot_reload_and_malformed(self):
  doc,_=r.load()
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'rules.json';p.write_text(json.dumps(doc));before=r.find(self.ws,'traffic',p);doc['rules'][0]['condition']['min_percent']=99;p.write_text(json.dumps(doc));after=r.find(self.ws,'traffic',p);self.assertGreater(len(before['candidates']),len(after['candidates']));p.write_text('{broken')
   with self.assertRaisesRegex(ValueError,'Проверьте файл'):r.find(self.ws,'traffic',p)
 def test_no_comparable_and_all_sections(self):
  for s in self.ws.snapshot['analytics']['sections']:r.find(self.ws,s['id'])
  s=next(s for s in self.ws.snapshot['analytics']['sections'] if s['id']=='traffic');s['snapshots']=[];self.assertFalse(self.feed()['candidates'])
 def test_model_bound_not_invented(self):
  m={'version':1,'data':{'businessType':'b2b','resultDefinition':'Рост','metrics':[{'id':'metric-yandex','name':'Переходы из Яндекса','unit':'визиты','baseline':802,'target':1000,'baselinePeriod':'III квартал','targetPeriod':'IV квартал','source':'Метрика','kind':'intermediate'}]}};self.ws.set('resultModel',m);c=self.feed()['candidates'][0];self.assertEqual(c['kpiMetricIds'],['metric-yandex']);res=r.act(self.ws,{'section':'traffic','id':c['id'],'fingerprint':c['fingerprint'],'action':'take'},Conflict,now);self.assertEqual(self.ws.decision(res['decisionId'])['kpiBinding']['modelVersion'],1)
 def test_number_validation(self):
  fs=af.facts(self.ws.snapshot,'traffic');f=next(f for f in fs['items'] if f['label']=='Все визиты');self.assertEqual(af.number_error({'statement':'Визиты 2 184, снижение на 6,7%.','importance':'Цель 1 — рост'},[f]),'');self.assertTrue(af.number_error({'statement':'Визиты 99999','importance':'Рост'},[f]))

 def test_partial_import_rejects_bad_numbers_without_confirmation(self):
  import test_pa05
  p=af.assemble(self.ws,{'section':'traffic'},now);v=test_pa05.PA05Test.response(self,p);v['findings'][0]['statement']='Визиты: 987654';args={'id':p['id'],'model':'test','response':json.dumps(v)};res=af.import_response(self.ws,args,Conflict,now);self.assertEqual(len(res['ids']),2);self.assertEqual(len(res['rejected']),1);self.assertTrue(all(f['status']=='Действует' for f in af.visible(self.ws)['items']));self.assertTrue(af.import_response(self.ws,args,Conflict,now)['existing'])
