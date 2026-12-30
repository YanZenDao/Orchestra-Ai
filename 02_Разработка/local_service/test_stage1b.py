import unittest,json,copy
from unittest.mock import patch
import test_service,lifecycle as lc,generation_bridge as bridge,autosave,entity_details as ed
from app import now,Conflict,PLAN,sha,extract_plan
class Stage1BTest(unittest.TestCase):
    setUp=test_service.WorkspaceTest.setUp
    tearDown=test_service.WorkspaceTest.tearDown
    def migration(self):return lc.migrate(self.ws,now)
    def advance(self,id,target,**extra):return lc.advance(self.ws,{'id':id,'version':self.ws.decision(id)['version'],'target':target,**extra},Conflict,now)
    def patch(self,id,core=None,detail=None,**extra):
        import secrets
        return autosave.save(self.ws,{'kind':'decision','id':id,'version':self.ws.decision(id)['version'],'detailVersion':ed.get(self.ws,'decision',id)['version'],'data':{'core':core or {},'detail':detail or {}},'mutationId':secrets.token_hex(8),**extra},Conflict,now)
    def test_migration_preserves_data_and_plan(self):
        before=self.ws.decisions();m=self.migration();self.assertEqual(len(m['mapping']),31)
        for old in before:
            new=self.ws.decision(old['id'])
            for k,v in old.items():
                if k!='version':self.assertEqual(new[k],v)
            self.assertEqual(new['version'],old['version']+1);self.assertIn(new['lifecycleStage'],lc.STAGES+lc.STOPPED)
        self.assertEqual(self.migration(),m);self.assertEqual((self.root/PLAN).read_bytes(),self.original)
    def test_route_requires_all_steps_and_evidence(self):
        self.migration();id=self.ws.decisions()[0]['id'];self.assertEqual(lc.stage(self.ws.decision(id)),'На проработке')
        with self.assertRaises(ValueError):self.advance(id,'В плане')
        with self.assertRaises(ValueError):self.advance(id,'Готово к согласованию')
        self.ws.set('resultModel',{'version':1,'data':{'businessType':'b2b','resultDefinition':'Целевое обращение','metrics':[{'id':'metric-test','name':'Обращения','kind':'result','unit':'обращения','baseline':0,'target':1,'source':'Метрика','baselinePeriod':'Октябрь','targetPeriod':'Ноябрь'}]}})
        self.patch(id,{'kpiMetricIds':['metric-test'],'goal':'Рост','scope':'Изменение','rationale':'Обоснование','kpi':'1','forecastRange':dict.fromkeys(['pessimistic','base','optimistic','assumptions','horizon'],'Оценка')},{'estimate':{'hoursMin':2,'hoursMax':4,'rate':2500},'testing':{'method':'Сравнение','target':'1','period':'Ноябрь','baseline':'0','releaseDate':'2026-11-01'}})
        for target in lc.STAGES[1:4]:self.advance(id,target,reason='Письмо клиента',participant='Тестовый согласующий')
        with self.assertRaises(ValueError):self.advance(id,'В плане',planHash=sha(self.original),taskId='нет')
        t=extract_plan(self.root)['years'][0]['tasks'][0];self.advance(id,'В плане',planHash=sha(self.original),taskId=t['id']);self.advance(id,'Внедрение');self.advance(id,'Тест')
        with self.assertRaises(ValueError):self.advance(id,'Подтверждено')
        self.patch(id,detail={'testing':{'actual':'2','conclusion':'Достигнуто','evidence':'Отчёт'}});self.advance(id,'Не подтверждено',reason='Контрольная группа не сопоставима')
        self.assertEqual(lc.stage(self.ws.decision(id)),'На проработке');self.assertTrue(ed.get(self.ws,'decision',id)['testHistory']);self.assertEqual((self.root/PLAN).read_bytes(),self.original)
    def test_stop_and_legacy_bypass_guard(self):
        self.migration();d=self.ws.decisions()[0]
        with self.assertRaises(ValueError):self.advance(d['id'],'Отложено')
        self.advance(d['id'],'Отложено',reason='Нет ресурса');self.advance(d['id'],'На проработке',reason='Ресурс найден')
        with self.assertRaises(ValueError):self.ws.save_decision(d['id'],{'version':self.ws.decision(d['id'])['version'],'stage':'Согласовано клиентом'})
    def package(self):
        ids=[r['id'] for r in __import__('workflow').observations(self.ws)[:3]]
        return bridge.assemble(self.ws,{'data':{'title':'Проверка пакета','goal':'Цель','basis':['account/company','analytics/traffic'],'directions':['UX/UI'],'observations':ids}},now)
    def response(self,p):
        d={'title':'Тестовое новое решение','directions':['UX/UI'],'priority':'P1','problem':'Проблема','goal':'Цель','tasks':'Действия','rationale':'Причина','scope':'Изменение','forecast':dict.fromkeys(['pessimistic','base','optimistic','assumptions','horizon'],'Оценка'),'kpi':'1','method':'Сравнение','hours':{'min':2,'max':4},'basis':p['observations'],'unknown':['Данных недостаточно'],'risks':['Малая выборка']}
        return {'packageId':p['id'],'decisions':[d]}
    def test_package_contains_full_context_and_limits(self):
        p=self.package();self.assertLessEqual(p['characters'],60000);self.assertEqual(p['task']['count'],1);self.assertEqual(p['task']['priority'],'P2')
        for id in p['observations']:self.assertTrue(next(f for f in p['fragments'] if f['id']==id)['data'])
        ids={f['id'] for f in p['fragments']}
        self.assertTrue({'account/company','analytics/traffic'}<=ids)
        self.assertFalse({'account/audience','account/goals','account/model','work/plan','work/decisions'}&ids)
        with patch.object(bridge,'MAX_CHARS',100):
            with self.assertRaises(ValueError):self.package()
    def test_bad_import_is_atomic_and_good_import_idempotent(self):
        self.migration();p=self.package();v=self.response(p);v['decisions'].append({**copy.deepcopy(v['decisions'][0]),'title':'Второе решение','basis':['invented']});n=len(self.ws.decisions())
        with self.assertRaises(ValueError):bridge.import_response(self.ws,{'id':p['id'],'model':'Codex · изолированный тест','response':json.dumps(v)},Conflict,now)
        self.assertEqual(n,len(self.ws.decisions()));v['decisions'][1]['basis']=p['observations'];obj={'id':p['id'],'model':'Codex · изолированный тест','response':json.dumps(v)}
        with patch.object(bridge,'HERE',self.root/'schema-no-longer-current'):r=bridge.import_response(self.ws,obj,Conflict,now)
        self.assertEqual(len(r['ids']),2);self.assertTrue(r['batchId']);self.assertEqual(bridge.import_response(self.ws,obj,Conflict,now)['ids'],r['ids']);self.assertEqual(n+2,len(self.ws.decisions()))
        for id in r['ids']:
            d=self.ws.decision(id);self.assertTrue(d['aiDraft']);self.assertEqual(d['observationIds'],p['observations']);self.assertEqual(ed.get(self.ws,'decision',id)['estimate']['costMax'],10000)
    def test_autosave_atomic_receipt_conflict_and_no_hidden_plan_write(self):
        self.migration();d=self.ws.decisions()[0];obj={'kind':'decision','id':d['id'],'version':d['version'],'detailVersion':0,'mutationId':'same','data':{'core':{'note':'Правка'},'detail':{'testing':{'method':'Метод'}}}}
        r=autosave.save(self.ws,obj,Conflict,now);self.assertEqual(autosave.save(self.ws,obj,Conflict,now),r)
        with self.assertRaises(Conflict):autosave.save(self.ws,{**obj,'mutationId':'stale'},Conflict,now)
        with self.assertRaises(ValueError):self.patch(d['id'],{'note':'Не записать'},{'testing':{'state':'Успешно закрыто'}})
        self.assertEqual(self.ws.decision(d['id'])['note'],'Правка')
        t=extract_plan(self.root)['years'][0]['tasks'][0];autosave.save(self.ws,{'kind':'task','id':t['id'],'detailVersion':ed.get(self.ws,'task',t['id'])['version'],'mutationId':'task','data':{'detail':{'planDraft':{'title':'Локальная правка'}}}},Conflict,now)
        self.assertEqual((self.root/PLAN).read_bytes(),self.original);self.assertEqual(ed.get(self.ws,'task',t['id'])['planDraft']['title'],'Локальная правка')
    def test_passport_and_competitors_versioned_autosave(self):
        r=autosave.save(self.ws,{'kind':'passport','id':'company','version':0,'mutationId':'p','data':{'section':'company','data':{'website':'https://example.org','description':'Описание'}}},Conflict,now);self.assertEqual(r['version'],1)
        from project_library import participants
        items=[p for p in participants(self.ws)['items'] if not p.get('isGST')];items[0]['name']='Уточнённое название';r=autosave.save(self.ws,{'kind':'participants','id':'gst','version':0,'mutationId':'c','data':{'items':items}},Conflict,now);self.assertEqual(r['version'],1)

    def test_autosave_recovery_recognizes_confirmed_and_equal_edits_only(self):
        self.migration();d=self.ws.decisions()[0];identifier=d['id']
        entry={'key':'decision:'+identifier,'kind':'decision','id':identifier,'version':d['version'],'detailVersion':0,'mutationId':'recovery','data':{'core':{'note':'Правка'}}}
        self.assertFalse(autosave.check(self.ws,entry)['saved'])
        autosave.save(self.ws,entry,Conflict,now)
        self.assertTrue(autosave.check(self.ws,{**entry,'conflict':True})['saved'])
        self.assertTrue(autosave.check(self.ws,{**entry,'mutationId':'different','conflict':True})['saved'])
        changed={**entry,'mutationId':'unsaved','data':{'core':{'note':'Другая правка'}}}
        self.assertFalse(autosave.check(self.ws,changed)['saved'])
        self.patch(identifier,{'note':'Более новая правка'})
        version=self.ws.decision(identifier)['version']
        self.assertTrue(autosave.check(self.ws,entry)['saved'])
        self.assertFalse(autosave.check(self.ws,{**entry,'mutationId':'different'})['saved'])
        self.assertEqual(self.ws.decision(identifier)['version'],version)
        self.assertEqual(self.ws.decision(identifier)['note'],'Более новая правка')

    def test_autosave_recovery_preserves_accepted_refinement(self):
        self.migration();d=self.ws.decisions()[0];identifier=d['id']
        fields=('title','goal','scope','problem','rationale','kpi','tasks')
        old={k:d.get(k,'') for k in fields}
        current={**d,'title':'Новое название','scope':'Доработанная версия','growthRevisions':[{'at':'2026-12-22T10:00:00+00:00','before':old}]}
        with self.ws.db() as c:
            data={k:v for k,v in current.items() if k not in ('version','stage','updated')}
            c.execute('UPDATE decisions SET data=?,version=version+1 WHERE id=?',(json.dumps(data,ensure_ascii=False),identifier))
        entry={'kind':'decision','id':identifier,'version':d['version'],'mutationId':'legacy-snapshot','data':{'core':old},'at':1797937200000}
        self.assertTrue(autosave.check(self.ws,entry)['saved'])
        self.assertFalse(autosave.check(self.ws,{**entry,'data':{'core':{**old,'note':'Новая заметка'}}})['saved'])
        self.assertFalse(autosave.check(self.ws,{**entry,'data':{'core':{'title':old['title']}}})['saved'])
        self.assertFalse(autosave.check(self.ws,{**entry,'version':d['version']+1})['saved'])
        self.assertEqual(self.ws.decision(identifier)['title'],'Новое название')

    def test_approval_invalidated_by_substantive_edit(self):
        self.migration();d=self.ws.decisions()[0]
        with self.ws.db() as c:
            data={**d,'lifecycleStage':'Согласовано','lastApproval':{'version':d['version'],'answer':'Согласовано'}};c.execute('UPDATE decisions SET data=? WHERE id=?',(json.dumps(data),d['id']))
        self.patch(d['id'],{'scope':'Новая согласуемая версия'})
        d=self.ws.decision(d['id']);self.assertEqual(d['lifecycleStage'],'На проработке');self.assertNotIn('lastApproval',d);self.assertTrue(d['approvalHistory'])
