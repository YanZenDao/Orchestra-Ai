import unittest,base64,hashlib
from app import Conflict,now
import test_service,project_library,workflow,competitor_audit
from unittest.mock import patch

class LibraryTest(unittest.TestCase):
    setUp=test_service.WorkspaceTest.setUp
    tearDown=test_service.WorkspaceTest.tearDown
    def test_participants_shared_versioned_and_original_evidence_retained(self):
        old=project_library.participants(self.ws);rows=[p for p in old['items'] if not p.get('isGST')];first=rows[0];evidence=workflow.observations(self.ws)[0]
        current=project_library.save_participants(self.ws,{'version':0,'items':[{'id':first['id'],'name':'Новое имя','url':'https://example.org/'},{'name':'Добавленный','url':'https://example.net/'}]},Conflict,now)
        self.assertEqual(current['version'],1);self.assertEqual(len(current['items']),3);self.assertEqual(current['items'][0]['id'],'gst');self.assertEqual(workflow.observations(self.ws)[0]['cells'],evidence['cells'])
        data=self.ws.bootstrap()['project'];self.assertEqual(data['research']['competitors']['participants'],current['items']);self.assertEqual(data['research']['competitors']['matrices'][0]['columns'],current['items'])
        self.assertEqual(self.ws.setting('participantHistory')[first['id']]['url'],first['url'])
        with self.assertRaises(Conflict):project_library.save_participants(self.ws,{'version':0,'items':[]},Conflict,now)
        with self.assertRaises(ValueError):project_library.save_participants(self.ws,{'version':1,'items':[{'id':'gst','name':'bad','url':'https://example.org'}]},Conflict,now)
        with self.assertRaises(ValueError):project_library.website('javascript:alert(1)')
        with self.assertRaises(ValueError):project_library.website('https://secret:password@example.org')
    def test_audit_uses_current_participant_list(self):
        saved=project_library.save_participants(self.ws,{'version':0,'items':[{'name':'Новый','url':'https://example.org/'}]},Conflict,now);id=saved['items'][-1]['id']
        parser=competitor_audit.Page()
        with patch.object(competitor_audit,'page',return_value=({'url':'https://example.org/','status':200,'sha256':'a','title':'Test','dates':[]},parser)) as fetch:
            result=competitor_audit.run(self.ws,{'direction':'overview','participants':[id]},now)
        self.assertEqual(result['results'][0]['name'],'Новый');self.assertEqual(fetch.call_args[0][0],'https://example.org/')
    def test_structure_and_seo_preserve_ids_and_support_archival(self):
        rows=project_library.structure_observations(self.ws);self.assertTrue(rows);r=rows[0];self.assertTrue(r['evidenceFields']);self.assertEqual(r['id'],self.ws.snapshot['research']['competitors']['structure']['rows'][0]['id'])
        workflow.observation_update(self.ws,{'ids':[r['id']],'versions':{r['id']:0},'action':'archive'},Conflict,now)
        with self.assertRaises(ValueError):workflow.validate_observations(self.ws,[r['id']])
        workflow.observation_update(self.ws,{'ids':[r['id']],'versions':{r['id']:1},'action':'delete'},Conflict,now)
        edited=next(x for x in workflow.observations(self.ws) if x['id']==r['id']);self.assertTrue(edited['deleted']);self.assertFalse(edited['archived'])
        workflow.observation_update(self.ws,{'ids':[r['id']],'versions':{r['id']:2},'action':'restore'},Conflict,now);self.assertEqual(workflow.validate_observations(self.ws,[r['id']]),[r['id']])
        self.assertEqual((self.root/__import__('app').PLAN).read_bytes(),self.original)
    def test_bulk_conflict_is_atomic(self):
        ids=[r['id'] for r in workflow.observations(self.ws)[:2]]
        workflow.observation_update(self.ws,{'ids':ids,'versions':dict.fromkeys(ids,0),'action':'archive'},Conflict,now)
        with self.assertRaises(Conflict):workflow.observation_update(self.ws,{'ids':ids,'versions':{ids[0]:1,ids[1]:0},'action':'delete'},Conflict,now)
        self.assertTrue(all(self.ws.setting('competitorEdits')[id]['archived'] for id in ids));self.assertFalse(any(self.ws.setting('competitorEdits')[id].get('deleted') for id in ids))
    def test_document_upload_private_roundtrip_duplicate_and_tamper(self):
        raw=b'Isolated library verification';payload={'version':0,'name':'Тест.txt','content':base64.b64encode(raw).decode(),'category':'acts'}
        r=project_library.upload_document(self.ws,payload,Conflict,now);self.assertEqual(project_library.read_document(self.ws,r['id']),(raw,'Тест.txt'))
        self.assertEqual(self.ws.bootstrap()['project']['uploadedDocuments']['items'][0]['primaryType'],'acts')
        self.assertTrue(project_library.upload_document(self.ws,{**payload,'version':1},Conflict,now)['existing'])
        with self.assertRaises(Conflict):project_library.upload_document(self.ws,payload,Conflict,now)
        with self.assertRaises(ValueError):project_library.upload_document(self.ws,{**payload,'name':'../../bad.txt','version':1},Conflict,now)
        with self.assertRaises(ValueError):project_library.upload_document(self.ws,{**payload,'name':'bad.html','version':1},Conflict,now)
        path=self.state/'documents'/hashlib.sha256(raw).hexdigest();self.assertEqual(path.stat().st_mode&0o777,0o600);path.write_bytes(b'tampered')
        with self.assertRaises(ValueError):project_library.read_document(self.ws,r['id'])
    def test_company_url_validated_and_preserves_other_sections(self):
        workflow.save_passport(self.ws,{'version':0,'section':'audience','data':{'needs':'Нужды'}},Conflict,now)
        p=workflow.save_passport(self.ws,{'version':1,'section':'company','data':{'website':'https://example.org','description':'Компания'}},Conflict,now)
        self.assertEqual(p['data']['audience']['needs'],'Нужды');self.assertEqual(p['data']['company']['website'],'https://example.org')
        with self.assertRaises(ValueError):workflow.save_passport(self.ws,{'version':2,'section':'company','data':{'website':'file:///secret'}},Conflict,now)
