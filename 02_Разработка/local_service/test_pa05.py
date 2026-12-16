import unittest,json,copy
import test_service,analytics_findings as af,generation_bridge as bridge
from app import now,Conflict,PLAN
class PA05Test(unittest.TestCase):
    setUp=test_service.WorkspaceTest.setUp
    tearDown=test_service.WorkspaceTest.tearDown
    def response(self,p):
        fs=p['facts']['items'];return {'packageId':p['id'],'findings':[{'previousId':'','change':'new','statement':f"{fs[i]['label']}: {fs[i]['value']}",'importance':'Влияние на достижение цели требует проверки','confidence':'low','missing':'Нет недельного ряда','check':'Проверить данные по неделям','factIds':[fs[i]['id']]} for i in range(3)]}
    def imported(self):
        p=af.assemble(self.ws,{'section':'traffic'},now);v=self.response(p);r=af.import_response(self.ws,{'id':p['id'],'model':'Синтетическая проверка','response':json.dumps(v)},Conflict,now);return p,v,r
    def test_facts_comparable_shares_no_false_cross_scope(self):
        f=af.facts(self.ws.snapshot,'traffic');allv=next(x for x in f['items'] if x['label']=='Все визиты');self.assertAlmostEqual(allv['delta'],-158/2342*100);shares=[x['share'] for x in f['items'] if 'share' in x];self.assertAlmostEqual(sum(shares),100)
        s=next(s for s in self.ws.snapshot['analytics']['sections'] if s['id']=='traffic');s['scope']='Другая выборка';f=af.facts(self.ws.snapshot,'traffic');self.assertFalse(any('delta' in x for x in f['items']))
        for sid in ['direct','positions','webmaster','operations']:self.assertFalse(any('delta' in x for x in af.facts(self.ws.snapshot,sid)['items']))
    def test_schema_atomicity_unknown_evidence_and_idempotency(self):
        p=af.assemble(self.ws,{'section':'traffic'},now);v=self.response(p);v['findings'][2]['factIds']=['unknown']
        with self.assertRaises(ValueError):af.import_response(self.ws,{'id':p['id'],'model':'test','response':json.dumps(v)},Conflict,now)
        self.assertFalse(af.store(self.ws)['items']);v=self.response(p);args={'id':p['id'],'model':'test','response':json.dumps(v)};r=af.import_response(self.ws,args,Conflict,now);self.assertTrue(af.import_response(self.ws,args,Conflict,now)['existing']);self.assertEqual(len(af.store(self.ws)['items']),3)
        with self.assertRaises(ValueError):bridge.import_response(self.ws,args,Conflict,now)
    def test_review_update_invalidation_one_commit_and_dependencies(self):
        p,v,r=self.imported();id=r['ids'][0];f=af.confirmed(self.ws,ids=[id])[0];self.assertEqual(f['status'],'Действует')
        packet=bridge.assemble(self.ws,{'data':{'title':'Тест решения','goal':'Тест','directions':['UX/UI'],'basis':['analytics/traffic'],'findings':[id]}},now);self.assertTrue(any(x['id']==id for x in packet['fragments']));self.assertFalse(any('insights' in x.get('data',{}) for x in packet['fragments'] if isinstance(x['data'],dict)))
        next_snapshot=copy.deepcopy(self.ws.snapshot);s=next(s for s in next_snapshot['analytics']['sections'] if s['id']=='traffic');s['kpis'][0]['value']+=20
        af.commit_snapshot(self.ws,next_snapshot,now);state=af.store(self.ws);self.assertEqual(next(i for i in state['items'] if i['id']==id)['status'],'Требует пересмотра');self.assertIn('traffic',state['notifications']);self.assertEqual(self.ws.setting('runtimeSnapshot'),next_snapshot)
        data={'analytics':next_snapshot['analytics'],'decisions':[{'findingBindings':{id:2}}]};af.enrich(self.ws,data);self.assertTrue(data['decisions'][0]['findingsNeedReview'])
        with self.assertRaises(ValueError):af.confirmed(self.ws,ids=[id])
        self.assertEqual((self.root/PLAN).read_bytes(),self.original)
    def test_unaffected_fact_stays_confirmed_and_refresh_keeps_history(self):
        p,v,r=self.imported();id=r['ids'][0];self.assertEqual(af.confirmed(self.ws,ids=[id])[0]['status'],'Действует')
        snap=copy.deepcopy(self.ws.snapshot);next(s for s in snap['analytics']['sections'] if s['id']=='pages')['kpis'][0]['value']+=1;af.commit_snapshot(self.ws,snap,now);self.assertEqual(af.confirmed(self.ws,ids=[id])[0]['status'],'Действует')
        p2=af.assemble(self.ws,{'section':'traffic'},now);v2=self.response(p2)
        for i,item in enumerate(p2['previous']):v2['findings'][i].update(previousId=item['id'],change='confirmed')
        af.import_response(self.ws,{'id':p2['id'],'model':'test2','response':json.dumps(v2)},Conflict,now);f=next(i for i in af.store(self.ws)['items'] if i['id']==id);self.assertEqual(f['version'],2);self.assertEqual(len(f['history']),1);self.assertEqual(f['status'],'Действует')
        with self.assertRaises(Conflict):af.review(self.ws,{'id':id,'version':1,'action':'reject'},Conflict,now)
    def test_stale_packet_rejected_and_disagreement_hides(self):
        p=af.assemble(self.ws,{'section':'traffic'},now);v=self.response(p);next(s for s in self.ws.snapshot['analytics']['sections'] if s['id']=='traffic')['kpis'][0]['value']+=1
        with self.assertRaises(Conflict):af.import_response(self.ws,{'id':p['id'],'model':'test','response':json.dumps(v)},Conflict,now)
        p,v,r=self.imported();id=r['ids'][0]
        af.review(self.ws,{'id':id,'version':1,'action':'reject','reason':'Недостаточно данных'},Conflict,now);self.assertFalse(af.confirmed(self.ws,ids=[]))
    def test_snapshot_invalidation_is_atomic_on_sql_failure(self):
        self.ws.set('runtimeSnapshot',self.ws.snapshot);before=copy.deepcopy(self.ws.snapshot)
        with self.ws.db() as c:c.execute("CREATE TRIGGER reject_findings BEFORE INSERT ON kv WHEN NEW.key='analyticsFindings' BEGIN SELECT RAISE(ABORT,'isolated rollback test'); END")
        snap=copy.deepcopy(before);snap['analytics']['sections'][0]['kpis'][0]['value']+=1
        import sqlite3
        with self.assertRaises(sqlite3.IntegrityError):af.commit_snapshot(self.ws,snap,now)
        self.assertEqual(self.ws.snapshot,before);self.assertEqual(self.ws.setting('runtimeSnapshot'),before)
    def test_selected_facts_all_sections_have_sources_and_size(self):
        for section in self.ws.snapshot['analytics']['sections']:
            fs=af.facts(self.ws.snapshot,section['id']);ids=[f['id'] for f in fs['items'] if f['kind']=='kpi']+[f['id'] for f in fs['items'] if f['kind']=='detail'][:4]+[f['id'] for f in fs['items'] if f['kind']=='slice'][:6]
            p=af.assemble(self.ws,{'section':section['id'],'factIds':ids},now);self.assertLessEqual(p['characters'],60000);self.assertTrue(all(f['source'] for f in p['facts']['items']))
            self.assertEqual(len(p['facts']['items']),len(ids));self.assertTrue(set(p['facts']['winners']+p['facts']['losers'])<=set(ids))
    def test_months_compare_only_same_sample(self):
        section=next(s for s in self.ws.snapshot['analytics']['sections'] if s['id']=='traffic');section['defaultPeriod']='2026-10'
        prior=copy.deepcopy(section);prior.update(id='2026-09',period='Сентябрь 2026');prior['kpis'][0]['value']=2000;prior.pop('snapshots',None);section['snapshots']=[prior]
        fs=af.facts(self.ws.snapshot,'traffic');self.assertEqual(next(f for f in fs['items'] if f['label']=='Все визиты')['previous'],2000)
        section['snapshots'][0]['id']='2026-Q3';self.assertFalse(any('previous' in f for f in af.facts(self.ws.snapshot,'traffic')['items']))
