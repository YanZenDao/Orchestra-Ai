"""Meaningful isolated checks. Never changes the working plan or calls a provider."""
import unittest,tempfile,shutil,json,sys,sqlite3
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import openpyxl
from app import Workspace,Conflict,ROOT,PLAN,PLAN_ID,sha
import native_plan

class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'project';self.state=Path(self.tmp.name)/'state'
        for rel in [PLAN,'Контекст проекта/sync_registry.json','00_Управление/Дашборд_проекта/Данные_дашборда.json','00_Управление/Реестр_синхронизации.csv']:
            p=self.root/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/rel,p)
        self.ws=Workspace(self.root,self.state,'http://127.0.0.1:8766');self.original=(self.root/PLAN).read_bytes()
    def tearDown(self):self.tmp.cleanup()
    def test_native_patch_preserves_every_other_part(self):
        out=native_plan.patch(self.original,'2026',{'F93':'Проверка редактора'})
        with ZipFile(BytesIO(self.original)) as a,ZipFile(BytesIO(out)) as b:
            paths=native_plan.sheet_paths({n:a.read(n)for n in a.namelist()});changed=[n for n in a.namelist()if a.read(n)!=b.read(n)]
        self.assertEqual(changed,[paths['2026']]);w=openpyxl.load_workbook(BytesIO(out));self.assertEqual(w['2026']['F93'].value,'Проверка редактора')
    def test_append_keeps_footer_outside_table(self):
        fixture=native_plan.patch(self.original,'Доработки',{'A34':'Правило работы'})
        out=native_plan.patch(fixture,'Доработки',{'A32':'P2','B32':'UX','C32':'Новое изолированное предложение'},append=True)
        w=openpyxl.load_workbook(BytesIO(out));s=w['Доработки'];self.assertEqual(next(iter(s.tables.values())).ref,'A1:N32');self.assertEqual(s['A35'].value,'Правило работы');self.assertEqual(s['C32'].value,'Новое изолированное предложение')
    def test_decision_revision_and_persistence(self):
        d=self.ws.decisions()[0];self.ws.save_decision(d['id'],{'version':d['version'],'scope':'Новая проработка'})
        with self.assertRaises(Conflict):self.ws.save_decision(d['id'],{'version':d['version'],'scope':'Перезапись'})
        ws2=Workspace(self.root,self.state,'http://127.0.0.1:8766');self.assertEqual(ws2.decision(d['id'])['scope'],'Новая проработка')
    def test_queue_link_idempotent_no_plan_change(self):
        d=self.ws.decisions()[0];self.ws.save_decision(d['id'],{'version':d['version'],'stage':'Одобрено менеджером'})
        p=self.ws.plan_preview({'kind':'decision','decisionId':d['id']});self.assertIsNotNone(p['existing'])
        self.assertEqual(self.ws.plan_commit(p['draftId'])['state'],'linked');self.assertTrue(self.ws.plan_commit(p['draftId'])['idempotent']);self.assertEqual((self.root/PLAN).read_bytes(),self.original)
    def test_offline_plan_save_stays_pending(self):
        t=self.ws.bootstrap()['project']['plan']['years'][0]['tasks'][0]
        p=self.ws.plan_preview({'kind':'edit','taskId':t['id'],'fields':{'description':'Изолированный тест'}})
        self.assertEqual(self.ws.plan_commit(p['draftId'])['state'],'waiting_drive');self.assertEqual((self.root/PLAN).read_bytes(),self.original)
    def test_remote_conflict_does_not_overwrite(self):
        t=self.ws.bootstrap()['project']['plan']['years'][0]['tasks'][0];p=self.ws.plan_preview({'kind':'edit','taskId':t['id'],'fields':{'description':'Изолированный тест'}})
        class FakeDrive:
            configured=lambda s:True
            metadata=lambda s,id:({'version':'new'},'etag')
            download=lambda s,id:b'remote changed'
            update=lambda *a: (_ for _ in ()).throw(AssertionError('Must never upload'))
        self.ws.drive=FakeDrive()
        with self.assertRaises(Conflict):self.ws.plan_commit(p['draftId'])
        self.assertEqual((self.root/PLAN).read_bytes(),self.original)
    def test_verified_cloud_write_native_and_local(self):
        t=self.ws.bootstrap()['project']['plan']['years'][0]['tasks'][0];p=self.ws.plan_preview({'kind':'edit','taskId':t['id'],'fields':{'description':'Изолированный тест'}});raw=self.original
        class FakeDrive:
            configured=lambda s:True
            metadata=lambda s,id:({'version':'1'},'etag')
            download=lambda s,id:raw
            def update(s,id,data,etag):s.updated=data;return {'version':'2','modifiedTime':'now'}
        self.ws.drive=FakeDrive();result=self.ws.plan_commit(p['draftId']);self.assertTrue(result['verified']);self.assertEqual((self.root/PLAN).read_bytes(),self.ws.drive.updated)
    def test_incremental_fts_and_chat_scope(self):
        p=self.root/'02_Материалы_клиента/Тест.txt';p.parent.mkdir(exist_ok=True);p.write_text('Технический параметр: подземная эксплуатация и диспетчеризация.')
        self.ws.refresh_local('materials');self.assertEqual(len(self.ws.search('диспетчеризац')),1);self.assertEqual(self.ws.refresh_local('materials')['unchanged'],1)
        r=self.ws.save_message({'section':'work','text':'Проверка обсуждения'});self.assertEqual(self.ws.chat('work',r['thread'])['messages'][0]['text'],'Проверка обсуждения')
        with self.assertRaises(ValueError):self.ws.chat('analytics',r['thread'])
        self.assertFalse(self.ws.chat('work')['generationEnabled'])
    def test_path_boundaries(self):
        for p in ['../.env.local','Контекст проекта/sync_registry.json','04_Медиа_и_исходники/test.mp4']:
            with self.assertRaises(ValueError):self.ws.permitted(p)
    def test_client_approval_and_execution_chain(self):
        d=self.ws.decisions()[0];self.ws.save_decision(d['id'],{'version':d['version'],'stage':'Одобрено менеджером'})
        p=self.ws.plan_preview({'kind':'decision','decisionId':d['id']});self.ws.plan_commit(p['draftId'])
        with self.assertRaises(ValueError):self.ws.plan_preview({'kind':'execution','decisionId':d['id']})
        with self.assertRaises(ValueError):self.ws.plan_preview({'kind':'client_approval','decisionId':d['id'],'confirmation':''})
        class FakeDrive:
            def __init__(s,raw):s.raw=raw
            configured=lambda s:True
            metadata=lambda s,id:({'version':sha(s.raw)},'etag')
            download=lambda s,id:s.raw
            def update(s,id,data,etag):s.raw=data;return {'version':sha(data)}
        self.ws.drive=FakeDrive(self.original)
        p=self.ws.plan_preview({'kind':'client_approval','decisionId':d['id'],'confirmation':'Изолированный тест. Письмо клиента от 25.10.2026.'});self.ws.plan_commit(p['draftId']);self.assertEqual(self.ws.decision(d['id'])['stage'],'Согласовано клиентом')
        p=self.ws.plan_preview({'kind':'execution','decisionId':d['id']});self.ws.plan_commit(p['draftId']);self.assertEqual(self.ws.decision(d['id'])['stage'],'В плане реализации')
    def test_new_proposal_append_and_stale_preview(self):
        d=self.ws.create_decision({'title':'Новая отдельная тестовая страница','scope':'Изолированный тест','kpi':'Тест','forecast':'Тестовый прогноз с условиями'})['decision'];self.ws.save_decision(d['id'],{'version':d['version'],'stage':'Одобрено менеджером'})
        p=self.ws.plan_preview({'kind':'decision','decisionId':d['id']});self.assertIsNone(p['existing'])
        d=self.ws.decision(d['id']);self.ws.save_decision(d['id'],{'version':d['version'],'scope':'Изменено после просмотра'})
        with self.assertRaises(Conflict):self.ws.plan_commit(p['draftId'])
    def test_source_update_merges_without_losing_manager_edit(self):
        d=self.ws.decisions()[0];self.ws.save_decision(d['id'],{'version':d['version'],'scope':'Редакция менеджера'})
        raw=native_plan.patch(self.original,'Доработки',{'E2':'Новый прогноз из облачного мастера'})
        (self.root/PLAN).write_bytes(raw);self.ws.merge_plan_sources();updated=self.ws.decision(d['id']);self.assertEqual(updated['scope'],'Редакция менеджера');self.assertEqual(updated['forecast'],'Новый прогноз из облачного мастера')
    def test_macos_unicode_name_is_not_an_incoming_duplicate(self):
        import unicodedata
        rel='02_Материалы_клиента/Тестовый.txt';physical=self.root/unicodedata.normalize('NFD',rel);physical.parent.mkdir(exist_ok=True);physical.write_text('Проверка названия')
        reg=self.ws.registry();reg['pairs'].append({'localPath':rel,'driveId':'unicode-test','driveUrl':'https://example.org/test','master':'local'});(self.root/'Контекст проекта/sync_registry.json').write_text(json.dumps(reg,ensure_ascii=False))
        self.ws.refresh_local('materials')
        with self.ws.db() as c:rows=c.execute('SELECT path,state,drive_id FROM files WHERE path=?',(rel,)).fetchall()
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['state'],'registered');self.assertEqual(rows[0]['drive_id'],'unicode-test')
    def test_v2_validator_fallback_is_consistent_with_v3_version(self):
        from drive import Drive
        d=Drive(self.state,'http://127.0.0.1:8766')
        d.request=lambda path,**kw: (json.dumps({'id':'test','version':'2','etag':'validator'} if kw.get('version')=='v2' else {'id':'test','version':'2'}).encode(),{})
        meta,etag=d.metadata('test');self.assertEqual(etag,'validator')
        d.request=lambda path,**kw: (json.dumps({'id':'test','version':'3','etag':'validator'} if kw.get('version')=='v2' else {'id':'test','version':'2'}).encode(),{})
        with self.assertRaises(ValueError):d.metadata('test')
    def test_new_cloud_document_remains_available_for_registration(self):
        with self.ws.db() as c:c.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?,?)',('02_Материалы_клиента/Новый.docx','Новый.docx','','new-cloud-id','https://example.org/new','cloud_inbox','2026-10-25',''))
        self.ws.refresh_local('materials')
        with self.ws.db() as c:r=c.execute("SELECT state FROM files WHERE drive_id='new-cloud-id'").fetchone()
        self.assertEqual(r['state'],'cloud_inbox')
if __name__=='__main__':unittest.main(verbosity=2)


def current_task_link(case,d):
    """Explicit fixture relation to the current workbook; never reconcile real IDs."""
    from app import extract_plan
    used={id for row in case.ws.decisions() for id in row.get('planTaskIds',[])}
    task=next(t for y in extract_plan(case.root)['years'] for t in y['tasks'] if t['id'] not in used)
    data={**d,'planTaskIds':[task['id']],'planTasks':[task]}
    with case.ws.db() as c:c.execute('UPDATE decisions SET data=? WHERE id=?',(json.dumps(data,ensure_ascii=False),d['id']))
    return case.ws.decision(d['id'])
