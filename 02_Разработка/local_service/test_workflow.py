import unittest,json
from unittest.mock import patch
from app import Conflict,now
import test_service,workflow,project_features,entity_details,material_files,external_reviews

class WorkflowTest(unittest.TestCase):
    setUp=test_service.WorkspaceTest.setUp
    tearDown=test_service.WorkspaceTest.tearDown
    def test_passport_separate_version_and_context(self):
        before=project_features.account(self.ws)
        saved=workflow.save_passport(self.ws,{'version':0,'section':'company','data':{'description':'Предприятие','specialization':'Защита техники'}},Conflict,now)
        self.assertEqual(saved['version'],1);self.assertEqual(project_features.account(self.ws),before)
        with self.assertRaises(Conflict):workflow.save_passport(self.ws,{'version':0,'section':'company','data':{}},Conflict,now)
        ids={e['id'] for e in project_features.context_catalog(self.ws)}
        self.assertTrue({'account/company','account/audience','account/philosophy','competitors/articles'}<=ids)
        self.assertEqual(self.ws.context('account','нет')['facts']['passport']['company']['description'],'Предприятие')
    def test_estimate_is_calculated_and_rejects_bad_ranges(self):
        e=workflow.estimate({'hoursMin':4,'hoursMax':8,'rate':2500,'durationDays':2});self.assertEqual((e['costMin'],e['costMax']),(10000,20000))
        for bad in [{'hoursMin':8,'hoursMax':4},{'hoursMin':'nan','hoursMax':9},{'hoursMin':4},{'rate':-1}]:
            with self.assertRaises(ValueError):workflow.estimate(bad)
    def test_batch_brief_does_not_create_fake_generated_solutions(self):
        n=len(self.ws.decisions());result=project_features.solution_request(self.ws,{'data':{'mode':'batch','count':'4','growth':'sales','title':'Пакет','goal':'Цель','kpi':'KPI','method':'Проверка','basis':['account/company','analytics/goals'],'directions':['UX/UI']}},Conflict,now)
        self.assertFalse(result['generated']);self.assertEqual(len(self.ws.decisions()),n);self.assertEqual(self.ws.setting('solutionBatches')[0]['decisionIds'],[])
    def test_observation_edits_are_separate_and_reversible(self):
        row=workflow.observations(self.ws)[0];original=json.dumps(self.ws.snapshot,ensure_ascii=False)
        workflow.observation_update(self.ws,{'ids':[row['id']],'version':0,'action':'edit','data':{'title':'Уточнение'}},Conflict,now)
        workflow.observation_update(self.ws,{'ids':[row['id']],'version':1,'action':'archive'},Conflict,now)
        with self.assertRaises(ValueError):workflow.validate_observations(self.ws,[row['id']])
        workflow.observation_update(self.ws,{'ids':[row['id']],'version':2,'action':'restore'},Conflict,now)
        self.assertEqual(workflow.validate_observations(self.ws,[row['id']]),[row['id']]);self.assertEqual(json.dumps(self.ws.snapshot,ensure_ascii=False),original)
    def test_testing_estimate_and_narrative_survive_other_mutations(self):
        all_decisions=self.ws.decisions();d=next(d for d in all_decisions if d.get('planTaskIds') and sum(d['planTaskIds'][0] in other.get('planTaskIds',[]) for other in all_decisions)==1);d=test_service.current_task_link(self,d);id=d['id'];base={'kind':'decision','id':id}
        detail=entity_details.mutate(self.ws,{**base,'version':0,'action':'estimate','data':{'hoursMin':2,'hoursMax':4,'rate':2500}},Conflict,now)
        detail=entity_details.mutate(self.ws,{**base,'version':1,'action':'material','data':{'title':'Источник','url':'https://example.org/doc'}},Conflict,now)
        self.assertEqual(detail['estimate']['costMax'],10000)
        task=entity_details.get(self.ws,'task',d['planTaskIds'][0]);self.assertEqual(task['estimate']['costMax'],10000)
        testing={'state':'Успешно закрыто','method':'Метод','target':'План','period':'4 недели','actual':'6','conclusion':'Подтверждено','evidence':'Протокол','metrics':[{'name':'Показатель','plan':'5','actual':'6'}],'startDate':'2026-11-01','endDate':'2026-11-30'}
        detail=entity_details.mutate(self.ws,{**base,'version':2,'action':'testing','data':testing},Conflict,now)
        self.assertEqual(detail['testing']['metrics'][0]['actual'],'6')
        testing.update(state='Подготовка',actual='',conclusion='',evidence='');detail=entity_details.mutate(self.ws,{**base,'version':3,'action':'new-test','data':{}},Conflict,now)
        self.assertEqual(detail['testing']['metrics'][0]['actual'],'');self.assertEqual(detail['testHistory'][0]['conclusion'],'Подтверждено');self.assertEqual(detail['estimate']['costMax'],10000)
        testing.update(startDate='2026-12-01',endDate='2026-11-01')
        with self.assertRaises(ValueError):entity_details.mutate(self.ws,{**base,'version':4,'action':'testing','data':testing},Conflict,now)
    def test_external_snapshot_is_scoped_and_stale_after_edit(self):
        d=self.ws.decisions()[0];items=external_reviews.snapshot(self.ws,[d['id']]);self.assertEqual(len(items),1);self.assertNotIn('note',items[0]);self.assertNotIn('fileHash',json.dumps(items))
        fingerprint=external_reviews.digest(json.dumps(items,ensure_ascii=False,sort_keys=True));self.ws.set('externalReviews',[{'id':'test','decisionIds':[d['id']],'fingerprint':fingerprint,'expires':9999999999999,'published':True}]);self.assertFalse(external_reviews.records(self.ws)[0]['stale'])
        self.ws.save_decision(d['id'],{'version':d['version'],'goal':'Другая цель'});self.assertTrue(external_reviews.records(self.ws)[0]['stale'])
    def test_public_crawler_refuses_local_network(self):
        import competitor_audit
        with self.assertRaises(ValueError):competitor_audit.check_url('http://127.0.0.1/',{'127.0.0.1'})
        with self.assertRaises(ValueError):competitor_audit.check_url('http://localhost/',{'other.com'})
