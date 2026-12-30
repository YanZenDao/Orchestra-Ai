import unittest,json,copy,time
from pathlib import Path
from unittest.mock import patch
from io import BytesIO
from zipfile import ZipFile
import test_service,approval_plan as ap,external_reviews as er,lifecycle,result_model as rm,entity_details as ed,native_plan
from app import now,Conflict,PLAN,sha,extract_plan
from drive import NotConnected

def ready(ws,title='[Тест] Согласованное мероприятие'):
 model=rm.get(ws)
 if not model['data']['metrics']:
  model=rm.save(ws,{'version':model['version'],'data':{'businessType':'b2b','resultDefinition':'Проверенные обращения','metrics':[{'id':'metric-test','name':'Визиты','unit':'визиты','baseline':100,'target':120,'baselinePeriod':'III квартал','targetPeriod':'IV квартал','source':'Изолированный пример','kind':'intermediate'}]}},Conflict,now)
 ids=[model['data']['metrics'][0]['id']];d=ws.create_decision({'title':title,'goal':'Проверить результат','scope':'Изолированная задача, не для рабочего клиентского плана','kpi':'Визиты','forecast':'Тестовый прогноз','priority':'P2','analyticsSections':['traffic']})['decision'];data={k:v for k,v in d.items() if k not in ['stage','version','updated']};data.update(lifecycleStage='На проработке',rationale='Основание изолированного примера',tasks='Проверить изменения',kpiMetricIds=ids,kpiBinding=rm.bind(model,d,ids),forecastRange={'pessimistic':'105','base':'115','optimistic':'120','assumptions':'Экспертная оценка тестового примера','horizon':'8 недель'})
 detail={'materials':[],'briefs':[],'estimate':{'hoursMin':2,'hoursMax':4,'rate':2500},'testing':{'state':'Подготовка','method':'До/после','baseline':'100','target':'120','period':'2026-11-01 — 2026-12-27','releaseDate':'2026-11-01'}}
 with ws.db() as c:c.execute('UPDATE decisions SET data=? WHERE id=?',(json.dumps(data,ensure_ascii=False),d['id']));c.execute('INSERT INTO entity_details VALUES(?,?,?,?,?)',('decision',d['id'],json.dumps(detail,ensure_ascii=False),1,now()))
 return lifecycle.advance(ws,{'id':d['id'],'version':d['version'],'target':'Готово к согласованию'},Conflict,now)

class FakeDrive:
 def __init__(self,raw):self.raw=raw;self.uploads=0
 def configured(self):return True
 def metadata(self,id):return {'version':sha(self.raw),'modifiedTime':'test'},sha(self.raw)
 def download(self,id):return self.raw
 def update(self,id,raw,etag):
  assert etag==sha(self.raw);self.raw=raw;self.uploads+=1;return self.metadata(id)[0]

class PA08Test(unittest.TestCase):
 def setUp(self):
  test_service.WorkspaceTest.setUp(self);self.response=None;self.ws.state.mkdir(exist_ok=True);(self.ws.state/'review-service.json').write_text(json.dumps({'url':'https://orchestr-review.yanzendao.chatgpt.site','secret':'isolated-not-a-real-secret'}));self.remote=patch.object(er,'remote',lambda ws,obj:{'response':json.dumps(self.response) if self.response else None,'revoked':False});self.remote.start()
 def tearDown(self):self.remote.stop();test_service.WorkspaceTest.tearDown(self)
 def sent(self):
  d=ready(self.ws);link=er.create(self.ws,{'ids':[d['id']],'recipient':'Тестовый согласующий','role':'client','title':'Изолированный пример'},now);return self.ws.decision(d['id']),link
 def approved(self):
  d,link=self.sent();self.response={'action':'approve','name':'Тестовый согласующий','comment':'Проверено','at':now()};self.assertEqual(er.refresh(self.ws,now),1);d=self.ws.decision(d['id']);return d,ap.records(self.ws)[0]
 def preview(self,draft):return ap.preview(self.ws,{'id':draft['id'],'year':'2026','month':11,'planHash':sha((self.root/PLAN).read_bytes())},Conflict,now)
 def test_auto_response_draft_idempotent_and_snapshot(self):
  d,draft=self.approved();self.assertEqual(d['lifecycleStage'],'Согласовано');self.assertEqual(draft['title'],d['title']);self.assertEqual(draft['details']['testing']['baseline'],'100');self.assertEqual((self.root/PLAN).read_bytes(),self.original);self.assertFalse(er.records(self.ws)[0]['stale']);self.assertEqual(er.refresh(self.ws,now),0);self.assertEqual(len(ap.records(self.ws)),1)
 def test_rework_requires_reason_and_returns_work(self):
  d,link=self.sent()
  with self.assertRaisesRegex(ValueError,'комментарий'):er.apply_response(self.ws,link['id'],{'action':'rework','name':'Тест'},now)
  er.apply_response(self.ws,link['id'],{'action':'rework','name':'Тест','comment':'Уточнить KPI'},now);d=self.ws.decision(d['id']);self.assertEqual(d['lifecycleStage'],'На проработке');self.assertEqual(d['reworkReason'],'Уточнить KPI');self.assertFalse(ap.records(self.ws))
 def test_changed_version_cannot_be_approved(self):
  d,link=self.sent();self.ws.save_decision(d['id'],{'version':d['version'],'scope':'Новая версия'});self.assertFalse(er.apply_response(self.ws,link['id'],{'action':'approve','name':'Тест'},now));self.assertFalse(ap.records(self.ws))
 def test_offline_commit_preserves_plan(self):
  d,draft=self.approved();p=self.preview(draft);self.assertEqual(ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now)['state'],'waiting_drive');self.assertEqual((self.root/PLAN).read_bytes(),self.original);self.assertEqual(self.ws.decision(d['id'])['lifecycleStage'],'Согласовано')
 def test_local_master_append_recovers_after_restart_without_duplicate(self):
  self.ws.plan_master='local'
  d,draft=self.approved();p=self.preview(draft)
  self.assertEqual(p['planMaster'],'local')
  with self.ws.db() as c:c.execute("CREATE TRIGGER fail_task BEFORE INSERT ON entity_details WHEN NEW.kind='task' BEGIN SELECT RAISE(ABORT,'test rollback'); END")
  with self.assertRaisesRegex(Exception,'test rollback'):
   ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now)
  raw=(self.root/PLAN).read_bytes()
  self.assertEqual(sha(raw),p['afterHash'])
  self.ws=test_service.Workspace(self.root,self.state,self.ws.origin)
  self.ws.plan_master='local'
  with self.ws.db() as c:c.execute('DROP TRIGGER fail_task')
  resumed=self.preview(draft);self.assertEqual(resumed['draftId'],p['draftId'])
  res=ap.commit(self.ws,{'draftId':resumed['draftId']},Conflict,now)
  self.assertEqual(self.ws.decision(d['id'])['lifecycleStage'],'В плане')
  self.assertEqual(res['taskId'],p['task']['id'])
  self.assertTrue(ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now)['idempotent'])
  tasks=[t for y in extract_plan(self.root)['years'] for t in y['tasks']]
  self.assertEqual([t['id'] for t in tasks if t['title']==d['title']],[res['taskId']])
  self.assertEqual((self.root/PLAN).read_bytes(),raw)
  with ZipFile(BytesIO(self.original)) as before,ZipFile(BytesIO(raw)) as after:
   path=native_plan.sheet_paths({n:before.read(n) for n in before.namelist()})['2026']
   self.assertEqual([n for n in before.namelist() if before.read(n)!=after.read(n)],[path])
 def test_local_edit_rejects_stale_preview_and_saves_without_drive(self):
  self.ws.plan_master='local'
  task=extract_plan(self.root)['years'][0]['tasks'][0]
  args={'kind':'edit','taskId':task['id'],'fields':{'description':'Проверка локальной записи'}}
  p=self.ws.plan_preview(args)
  file=self.root/PLAN
  file.write_bytes(native_plan.patch(self.original,'Доработки',{'E2':'Стороннее изменение'}))
  with self.assertRaises(Conflict):self.ws.plan_commit(p['draftId'])
  fresh=self.ws.plan_preview(args)
  with patch.object(self.ws.drive,'configured',side_effect=AssertionError('Cloud called')):
   self.assertTrue(self.ws.plan_commit(fresh['draftId'])['verified'])
   self.assertTrue(self.ws.plan_commit(fresh['draftId'])['idempotent'])
  saved=extract_plan(self.root)['years'][0]['tasks'][0]
  self.assertEqual(saved['description'],args['fields']['description'])
  self.assertEqual(saved['id'],task['id'])
 def test_local_vector_creates_next_year_only_on_confirmation(self):
  import app,datetime
  self.ws.plan_master='local';d,draft=self.approved()
  year=str(datetime.date.today().year+1);date=year+'-01-29'
  with patch.dict(app.PROFILE,{'vectorLive':True}):
   p=ap.preview(self.ws,{'id':draft['id'],'year':year,'month':1,'date':date,'assignee':'Разработчик','planHash':sha(self.original)},Conflict,now)
   self.assertEqual((self.root/PLAN).read_bytes(),self.original)
   self.assertIn('будет создан лист',p['message'])
   result=ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now)
   self.assertTrue(ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now)['idempotent'])
  plan=extract_plan(self.root);tasks=next(y['tasks'] for y in plan['years'] if y['year']==year)
  self.assertEqual([task['id'] for task in tasks],[result['taskId']]);self.assertEqual(ed.get(self.ws,'task',result['taskId'])['planDraft']['date'],date)
  linked=self.ws.decision(d['id']);self.assertEqual(linked['plannedForecast']['range'],d['forecastRange'])
  self.assertEqual(ed.get(self.ws,'task',result['taskId'])['testing']['forecastRange'],d['forecastRange'])
  with ZipFile(BytesIO(self.original)) as before,ZipFile(self.root/PLAN) as after:
   self.assertEqual({name for name in before.namelist() if before.read(name)!=after.read(name)},{'xl/workbook.xml','xl/_rels/workbook.xml.rels','[Content_Types].xml'})
 def test_combined_growth_approval_preserves_role_receipts(self):
  d=ready(self.ws);data={k:v for k,v in d.items() if k not in ('version','stage','updated')};data.update(growthApprovalConcept='test-concept',growthApprovals={})
  with self.ws.db() as c:c.execute('UPDATE decisions SET data=? WHERE id=?',(json.dumps(data,ensure_ascii=False),d['id']))
  result=lifecycle.advance(self.ws,{'id':d['id'],'version':d['version'],'target':'Согласовано','approvalRoles':['manager','client']},Conflict,now)
  self.assertEqual(result['lifecycleStage'],'Согласовано');self.assertEqual(set(result['growthApprovals']),{'manager','client'})
  self.assertEqual(len([draft for draft in ap.records(self.ws) if draft['decisionId']==d['id']]),1)
 def test_additional_visual_material_after_approval_preserves_agreement(self):
  import vector_growth as growth
  d,_=self.approved()
  self.assertEqual(d['lifecycleStage'],'Согласовано')
  approval={'draft':'approved-spec','kind':'spec','reviewed':True,'version':d['version']}
  self.ws.set('growthConcept:'+d['id'],approval)
  request={'action':'decision-concept','decision':d['id'],'version':d['version']}
  with patch.object(growth,'bank_visual',return_value={'generated':True}) as generate:
   self.assertTrue(growth.decision_action(self.ws,{'vectorLive':True},request,now,Conflict)['generated'])
   generate.assert_called_once()
  self.assertTrue(growth.decision_work(self.ws,d['id'])['canGenerateMaterials'])
  self.ws.set('growthVisual:'+d['id'],{'draft':'visual-test','version':d['version'],'reviewed':False,'kind':'visual','data':{'title':'Тестовый макет'}})
  reviewed=growth.decision_action(self.ws,{'vectorLive':True},{**request,'action':'decision-review','materialKind':'visual','draft':'visual-test'},now,Conflict)
  self.assertTrue(reviewed['concept']['reviewed'])
  self.assertEqual(self.ws.setting('growthConcept:'+d['id']),approval)
  self.assertEqual(self.ws.decision(d['id']),d)

 def test_competitor_reference_uses_actual_evidence_url(self):
  import vector_growth as growth
  refs=growth.competitor_references([
   {'id':'S1','label':'HTML конкурента · Пример · Страница предложения','link':'https://example.org/offer','content':'незавершённый JSON'},
   {'id':'S2','label':'Посадочные конкурентов','content':json.dumps([{'company':'Другой','url':'https://example.net/page'},{'company':'Недопустимый','url':'javascript:alert(1)'}])}])
  self.assertEqual([(r['source'],r['name'],r['url']) for r in refs],[('S1','Пример','https://example.org/offer'),('S2','Другой','https://example.net/page')])

 def test_approved_plan_inherits_additional_material_and_retains_version_checks(self):
  import base64,material_files
  self.ws.plan_master='local'
  d,draft=self.approved();id=d['id'];detail=ed.get(self.ws,'decision',id)
  attached=material_files.add(self.ws,{'kind':'decision','id':id,'version':detail['version'],'name':'Дополнение.txt','content':base64.b64encode(b'Additional approved implementation material').decode()},Conflict,now)
  refreshed=ap.current(self.ws,draft['id'])
  self.assertFalse(refreshed['stale']);self.assertEqual(refreshed['detailVersion'],attached['version'])
  self.assertEqual(refreshed['details']['materials'],attached['materials'])
  changed=copy.deepcopy(ed.stored(attached));changed['testing']['target']='Изменённая цель проверки'
  with self.ws.db() as c:c.execute('UPDATE entity_details SET data=?,version=version+1 WHERE kind=? AND entity=?',(json.dumps(changed,ensure_ascii=False),'decision',id))
  self.assertTrue(ap.records(self.ws)[0]['stale'])
  with self.assertRaisesRegex(ValueError,'согласование'):self.preview(draft)
  with self.ws.db() as c:c.execute('UPDATE entity_details SET data=?,version=version+1 WHERE kind=? AND entity=?',(json.dumps(ed.stored(attached),ensure_ascii=False),'decision',id))
  result=self.preview(draft)
  committed=ap.commit(self.ws,{'draftId':result['draftId']},Conflict,now)
  self.assertEqual(ed.get(self.ws,'task',committed['taskId'])['materials'],attached['materials'])
  self.assertEqual(self.ws.decision(id)['lifecycleStage'],'В плане')
  self.assertEqual(self.ws.setting('approvalDrafts')[draft['id']]['details'],draft['details'])

 def test_verified_write_transfer_and_idempotency(self):
  d,draft=self.approved();p=self.preview(draft);drive=FakeDrive(self.original);self.ws.drive=drive;res=ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now);self.assertTrue(res['verified']);self.assertEqual(drive.uploads,1);self.assertEqual((self.root/PLAN).read_bytes(),drive.raw);self.assertTrue(ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now)['idempotent']);self.assertEqual(drive.uploads,1)
  tasks=[t for y in extract_plan(self.root)['years'] for t in y['tasks']];self.assertTrue(any(t['id']==res['taskId'] for t in tasks));detail=ed.get(self.ws,'task',res['taskId']);self.assertEqual(detail['narrative']['goal'],d['goal']);self.assertEqual(detail['testing']['forecastRange'],d['forecastRange']);self.assertEqual(self.ws.decision(d['id'])['lifecycleStage'],'В плане');self.assertFalse(er.records(self.ws)[0]['stale'])
  with ZipFile(BytesIO(self.original)) as before,ZipFile(BytesIO(drive.raw)) as after:
   path=native_plan.sheet_paths({n:before.read(n) for n in before.namelist()})['2026'];self.assertEqual([n for n in before.namelist() if before.read(n)!=after.read(n)],[path])
 def test_conflicts_no_upload(self):
  d,draft=self.approved();p=self.preview(draft);drive=FakeDrive(b'new cloud version');self.ws.drive=drive
  with self.assertRaises(Conflict):ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now)
  self.assertEqual(drive.uploads,0);self.assertEqual((self.root/PLAN).read_bytes(),self.original)
 def test_lost_upload_reply_recovery_no_duplicate(self):
  d,draft=self.approved();p=self.preview(draft)
  class LostReply(FakeDrive):
   def update(s,*args):super().update(*args);raise NotConnected('reply lost')
  drive=LostReply(self.original);self.ws.drive=drive;self.assertEqual(ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now)['state'],'waiting_drive');self.assertEqual((self.root/PLAN).read_bytes(),self.original);self.assertTrue(ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now)['verified']);self.assertEqual(drive.uploads,1)
 def test_changed_draft_and_sql_rollback_recovery(self):
  d,draft=self.approved();p=self.preview(draft);drive=FakeDrive(self.original);self.ws.drive=drive
  with self.ws.db() as c:c.execute("CREATE TRIGGER no_test_task BEFORE INSERT ON entity_details WHEN NEW.kind='task' BEGIN SELECT RAISE(ABORT,'test rollback'); END")
  with self.assertRaises(Exception):ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now)
  self.assertEqual(self.ws.decision(d['id'])['lifecycleStage'],'Согласовано')
  with self.ws.db() as c:c.execute('DROP TRIGGER no_test_task')
  self.assertTrue(ap.commit(self.ws,{'draftId':p['draftId']},Conflict,now)['verified']);self.assertEqual(drive.uploads,1)
