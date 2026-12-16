import unittest,json,copy
import test_service,testing_plan as tp,entity_details as ed,lifecycle,autosave
from test_pa08 import ready
from app import now,Conflict,PLAN
class PA09Test(unittest.TestCase):
 setUp=test_service.WorkspaceTest.setUp
 tearDown=test_service.WorkspaceTest.tearDown
 def prepare_decision(self):
  d=ready(self.ws);data={**d,'lifecycleStage':'Внедрение'}
  with self.ws.db() as c:c.execute('UPDATE decisions SET data=? WHERE id=?',(json.dumps(data,ensure_ascii=False),d['id']))
  return self.ws.decision(d['id'])
 def save(self,d,payload,token):
  detail=ed.get(self.ws,'decision',d['id']);return autosave.save(self.ws,{'kind':'decision','id':d['id'],'version':self.ws.decision(d['id'])['version'],'detailVersion':detail['version'],'mutationId':token,'data':payload},Conflict,now)
 def start(self,d):
  detail=ed.get(self.ws,'decision',d['id']);return tp.act(self.ws,{'kind':'decision','id':d['id'],'version':d['version'],'detailVersion':detail['version'],'action':'start'},Conflict,now)
 def test_size_low_and_high_traffic(self):
  r=tp.calculate({'conversion':'1,9','effect':'30','traffic':'168'});self.assertTrue(20000<r['total']<22000);self.assertGreater(r['weeks'],100);self.assertTrue(r['over12']);self.assertEqual(len(r['alternatives']),4);fast=tp.calculate({'conversion':1.9,'effect':30,'traffic':10000});self.assertLessEqual(fast['weeks'],3);self.assertFalse(fast['alternatives'])
 def test_invalid_and_relative_effect(self):
  for field,value in [('conversion',0),('conversion',100),('conversion','nan'),('conversion',True),('effect',0),('effect',1e20),('traffic',-1),('traffic',False)]:
   p={'conversion':1.9,'effect':30,'traffic':168};p[field]=value
   with self.assertRaises(ValueError):tp.calculate(p)
  self.assertAlmostEqual(tp.calculate({'conversion':1.9,'effect':30,'traffic':168})['targetConversion'],2.47)
 def test_freeze_blocks_config_core_and_direct_route_allows_results(self):
  d=self.prepare_decision();self.start(d);detail=ed.get(self.ws,'decision',d['id']);frozen=copy.deepcopy(detail['testing']['frozenPlan'])
  with self.assertRaisesRegex(ValueError,'Прогноз зафиксирован'):self.save(d,{'core':{'forecastRange':{**d['forecastRange'],'base':'999'}}},'change-forecast')
  with self.assertRaisesRegex(ValueError,'зафиксирован'):self.save(d,{'detail':{'testing':{'baseline':'999'}}},'change-baseline')
  with self.assertRaises(ValueError):ed.mutate(self.ws,{'kind':'decision','id':d['id'],'version':detail['version'],'action':'testing-config','data':{'method':'Другой'}},Conflict,now)
  self.save(d,{'detail':{'testing':{'actual':'0','conclusion':'Результат не достигнут','evidence':'Изолированный источник'}}},'actual');self.assertEqual(ed.get(self.ws,'decision',d['id'])['testing']['frozenPlan'],frozen)
 def test_new_version_reason_history_and_reapproval(self):
  d=self.prepare_decision();self.start(d);d=self.ws.decision(d['id']);detail=ed.get(self.ws,'decision',d['id']);obj={'kind':'decision','id':d['id'],'version':d['version'],'detailVersion':detail['version'],'action':'new-version'}
  with self.assertRaises(ValueError):tp.act(self.ws,obj,Conflict,now)
  tp.act(self.ws,{**obj,'reason':'Изменились условия эксперимента'},Conflict,now);d=self.ws.decision(d['id']);detail=ed.get(self.ws,'decision',d['id']);self.assertEqual(d['lifecycleStage'],'На проработке');self.assertNotIn('frozenPlan',detail['testing']);self.assertEqual(detail['testHistory'][-1]['frozenPlan']['forecastRange']['base'],'115');self.save(d,{'core':{'forecastRange':{**d['forecastRange'],'base':'110'}}},'new-range');self.assertEqual(detail['testHistory'][-1]['frozenPlan']['forecastRange']['base'],'115')
 def test_ab_requires_calculator_but_long_duration_is_advice(self):
  d=self.prepare_decision();self.save(d,{'detail':{'testing':{'methodKey':'varioqub','method':'A/B через Вариокуб'}}},'ab-method');d=self.ws.decision(d['id'])
  with self.ws.db() as c:
   data={**d,'lifecycleStage':'Внедрение'};c.execute('UPDATE decisions SET data=? WHERE id=?',(json.dumps(data,ensure_ascii=False),d['id']))
  d=self.ws.decision(d['id'])
  with self.assertRaisesRegex(ValueError,'калькулятор'):self.start(d)
  self.save(d,{'detail':{'testing':{'calculator':{'conversion':'1.9','effect':'30','traffic':'168'}}}},'calculator');d=self.ws.decision(d['id']);self.assertEqual(d['lifecycleStage'],'Внедрение');self.start(d);self.assertTrue(ed.get(self.ws,'decision',d['id'])['testing']['frozenPlan']['sampleEstimate']['over12'])
 def test_standalone_task_and_shared_source_guard(self):
  task=self.ws.bootstrap()['project']['plan']['years'][0]['tasks'][0];detail=ed.get(self.ws,'task',task['id']);rng={'pessimistic':'10','base':'15','optimistic':'20','assumptions':'Изолированная оценка','horizon':'8 недель'};detail['testing'].update(method='До/после',baseline='10',target='15',period='8 недель',releaseDate='2026-11-01',forecastRange=rng)
  with self.ws.db() as c:c.execute('INSERT INTO entity_details VALUES(?,?,?,?,?)',('task',task['id'],json.dumps(ed.stored(detail),ensure_ascii=False),1,now()))
  tp.act(self.ws,{'kind':'task','id':task['id'],'detailVersion':1,'action':'start'},Conflict,now);self.assertEqual(ed.get(self.ws,'task',task['id'])['testing']['frozenPlan']['forecastRange'],rng)
  d=self.prepare_decision();data={**d,'planTaskIds':[task['id']]}
  with self.ws.db() as c:c.execute('UPDATE decisions SET data=? WHERE id=?',(json.dumps(data,ensure_ascii=False),d['id']))
  with self.assertRaisesRegex(ValueError,'исходном решении'):tp.guard(self.ws,'task',task['id'],ed.get(self.ws,'task',task['id']),{'baseline':'20'})

 def test_legacy_running_plan_is_not_fabricated(self):
  d=self.prepare_decision();detail=ed.get(self.ws,'decision',d['id']);detail['testing']['state']='Тестирование';data={**d,'lifecycleStage':'Тест'}
  with self.ws.db() as c:c.execute('UPDATE decisions SET data=? WHERE id=?',(json.dumps(data),d['id']));c.execute('UPDATE entity_details SET data=? WHERE kind=? AND entity=?',(json.dumps(ed.stored(detail)),'decision',d['id']))
  with self.assertRaises(ValueError):self.save(d,{'core':{'forecastRange':{**d['forecastRange'],'base':'999'}}},'legacy-edit')
  tp.act(self.ws,{'kind':'decision','id':d['id'],'version':d['version'],'detailVersion':detail['version'],'action':'new-version','reason':'Уточнить историческую проверку'},Conflict,now);history=ed.get(self.ws,'decision',d['id'])['testHistory'][-1];self.assertNotIn('frozenPlan',history);self.assertEqual(history['forecastRange'],d['forecastRange'])

 def test_bootstrap_projects_single_test_without_rewriting_task_snapshot(self):
  d=self.prepare_decision();task=self.ws.bootstrap()['project']['plan']['years'][0]['tasks'][0];data={**d,'planTaskIds':[task['id']]}
  with self.ws.db() as c:c.execute('UPDATE decisions SET data=? WHERE id=?',(json.dumps(data),d['id']))
  before=ed.get(self.ws,'task',task['id']);self.start(self.ws.decision(d['id']));project=self.ws.bootstrap()['project'];self.assertEqual(project['taskTesting'][task['id']]['state'],'Тестирование');self.assertEqual(project['taskDetails'][task['id']]['testingOwnerDecisionId'],d['id']);self.assertEqual(ed.get(self.ws,'task',task['id'])['version'],before['version'])
