import unittest,json
import test_service,platform_catalog as pc
from app import Conflict,now,PLAN
class Stage1ATest(unittest.TestCase):
    setUp=test_service.WorkspaceTest.setUp
    tearDown=test_service.WorkspaceTest.tearDown
    def test_partition_and_group_identity(self):
        c=pc.catalog(self.ws)
        self.assertFalse(any(g['category']=='reports' for g in c['results']))
        for kind in c:
            ids=[g['id'] for g in c[kind]];self.assertEqual(len(ids),len(set(ids)))
            self.assertFalse(any('_' in g['title'] or g['title'].lower().endswith(('.docx','.pdf','.md')) for g in c[kind]))
        original=sum(len(g['variants']) for g in c['documents']);self.assertEqual(original,len(self.ws.snapshot['research']['commercialDocuments']))
    def test_bidirectional_link_version_and_plan_preservation(self):
        g=pc.catalog(self.ws)['results'][0];d=self.ws.decisions()[0];base=pc.links(self.ws,g['id']);pc.mutate(self.ws,{'id':g['id'],'version':base['version'],'kind':'decision','target':d['id']},Conflict,now)
        self.assertIn(d['id'],[r['id'] for r in pc.links(self.ws,g['id'])['decision']]);self.assertIn(d['id'],self.ws.setting('catalogLinks')[g['id']]['decision'])
        with self.assertRaises(Conflict):pc.mutate(self.ws,{'id':g['id'],'version':0,'kind':'decision','target':d['id']},Conflict,now)
        self.assertEqual((self.root/PLAN).read_bytes(),self.original)
    def test_reconcile_requires_explicit_confirmation(self):
        g=pc.catalog(self.ws)['results'][0];d=self.ws.decisions()[0]
        with self.ws.db() as c:
            data={**d,'planTasks':[{'id':'old-plan-id','title':'Прежняя задача'}],'planTaskIds':['old-plan-id']};c.execute('UPDATE decisions SET data=? WHERE id=?',(json.dumps(data,ensure_ascii=False),d['id']))
        pc.mutate(self.ws,{'id':g['id'],'version':0,'kind':'decision','target':d['id']},Conflict,now);self.assertEqual(len(pc.links(self.ws,g['id'])['stale']),1)
        with self.assertRaises(ValueError):pc.mutate(self.ws,{'id':g['id'],'version':1,'action':'reconcile','old':'old-plan-id','target':'missing'},Conflict,now)
        pc.mutate(self.ws,{'id':g['id'],'version':1,'action':'reconcile','old':'old-plan-id','target':'absent'},Conflict,now);self.assertFalse(pc.links(self.ws,g['id'])['stale']);self.assertEqual(self.ws.decision(d['id'])['planTaskIds'],['old-plan-id'])
