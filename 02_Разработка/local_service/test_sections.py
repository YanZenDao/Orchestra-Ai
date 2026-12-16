"""Meaningful section regression tests; every mutation uses disposable fixtures."""
import unittest,json,base64,hashlib
from io import BytesIO
from datetime import datetime
from pathlib import Path
import openpyxl
from app import Conflict,now,PLAN
import test_service,project_features,material_files,entity_details,native_plan

class SectionTest(unittest.TestCase):
    setUp=test_service.WorkspaceTest.setUp
    tearDown=test_service.WorkspaceTest.tearDown

    def test_account_preserves_legacy_and_contributes_to_context(self):
        self.ws.set('personal',{'gst':{'_account':{'goal':'Прежняя цель','qualification':'Прежние критерии','owner':'Прежний ответственный'},'old-mark':{'star':True}}})
        cfg=project_features.account(self.ws);self.assertEqual(cfg['tasks'],'Прежние критерии')
        cfg=project_features.save_account(self.ws,{'version':0,'data':{'goal':'Новая цель','tasks':'Новые задачи'}},Conflict,now)
        self.assertEqual(cfg['version'],1);self.assertEqual(self.ws.setting('personal')['gst']['_account']['owner'],'Прежний ответственный')
        facts=self.ws.context('account','тест')['facts'];self.assertEqual(facts['goal'],'Новая цель');self.assertEqual(facts['tasks'],'Новые задачи');self.assertTrue(facts['strategy'])
        with self.assertRaises(Conflict):project_features.save_account(self.ws,{'version':0,'data':{'goal':'Старая запись'}},Conflict,now)

    def test_strategy_selects_and_adds_custom_without_rewriting_client_data(self):
        cfg=project_features.account(self.ws);id=cfg['options'][0]['id'];result=project_features.save_account(self.ws,{'version':0,'data':{'selected':[id],'customTitle':'Сервисный пилот','customText':'Проверка сервиса'}},Conflict,now)
        self.assertEqual(len(result['selected']),2);self.assertIn('Сервисный пилот',[d['title'] for d in result['selectedDirections']])
        with self.assertRaises(ValueError):project_features.save_account(self.ws,{'version':1,'data':{'selected':['not-allowed']}},Conflict,now)
        self.assertEqual((self.root/PLAN).read_bytes(),self.original)

    def test_average_positions_excludes_unknown_and_requires_source_version(self):
        p=self.root/'05_Аналитика_и_исходники/test-positions.xlsx';p.parent.mkdir(exist_ok=True);w=openpyxl.Workbook();s=w.active;s.append(['Запросы',datetime(2026,9,24)]);s.append(['a',10]);s.append(['b',20]);s.append(['c','--']);w.save(p);w.close()
        section=next(s for s in self.ws.snapshot['analytics']['sections'] if s['id']=='positions');section['sources']=[{'path':str(p.relative_to(self.root)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'url':'https://example.org/source'}]
        result=project_features.positions(self.ws);self.assertEqual(result['average'],15);self.assertEqual(result['numeric'],2);self.assertEqual(result['total'],3);self.assertEqual(result['coverage'],33.3)
        p.write_bytes(p.read_bytes()+b'changed');self.assertIsNone(project_features.positions(self.ws)['average'])

    def test_shared_status_and_approval_require_proposed_work_and_forecast(self):
        d=self.ws.create_decision({'title':'Тест статуса'})['decision'];self.assertEqual(project_features.workflow_status(d),'На проработке')
        with self.assertRaises(ValueError):self.ws.save_decision(d['id'],{'version':d['version'],'status':'В работе'})
        with self.assertRaises(ValueError):self.ws.save_decision(d['id'],{'version':d['version'],'stage':'Одобрено менеджером'})
        d=self.ws.save_decision(d['id'],{'version':d['version'],'scope':'Изменение','forecast':'Прогноз при условии внедрения','kpi':'Проверяемый KPI','stage':'Одобрено менеджером'})
        self.assertEqual(project_features.workflow_status(d),'Готово к согласованию')
        with self.assertRaises(ValueError):self.ws.save_decision(d['id'],{'version':d['version'],'priority':'Произвольный'})

    def test_solution_request_is_linked_and_deduplicated_without_model(self):
        payload={'title':'Задание из лаборатории','goal':'Проверить выбор','kpi':'Целевые переходы','method':'Сопоставимые периоды','basis':['account/goals','account/strategy','analytics/pages','competitors/ux'],'directions':['UX/UI','SEO'],'priority':'P1'}
        before=len(self.ws.decisions());result=project_features.solution_request(self.ws,{'data':payload},Conflict,now);again=project_features.solution_request(self.ws,{'data':payload},Conflict,now)
        self.assertFalse(result['generated']);self.assertEqual(result['id'],again['id']);self.assertEqual(len(self.ws.decisions()),before+1)
        d=self.ws.decision(result['id']);self.assertEqual(d['analyticsSections'],['pages']);details=entity_details.get(self.ws,'decision',d['id']);self.assertEqual(details['briefs'][0]['basis'],payload['basis'])
        with self.assertRaises(ValueError):project_features.solution_request(self.ws,{'data':{**payload,'title':'Невалидное','basis':['private/runtime']}},Conflict,now)
        self.assertEqual(len(self.ws.decisions()),before+1)

    def test_upload_roundtrip_deduplication_and_link_coexist(self):
        d=self.ws.decisions()[0];raw='Материал изолированной проверки'.encode();obj={'kind':'decision','id':d['id'],'version':0,'name':'Материал.txt','content':base64.b64encode(raw).decode()}
        result=material_files.add(self.ws,obj,Conflict,now);record=result['materials'][0];self.assertEqual(material_files.read(self.ws,'decision',d['id'],record['id'])[0],raw)
        duplicate=material_files.add(self.ws,{**obj,'version':1},Conflict,now);self.assertTrue(duplicate['existing']);self.assertEqual(len(duplicate['materials']),1)
        result=entity_details.mutate(self.ws,{'kind':'decision','id':d['id'],'version':1,'action':'material','data':{'title':'Ссылка','url':'https://example.org/reference'}},Conflict,now);self.assertEqual(len(result['materials']),2)
        with self.assertRaises(Conflict):material_files.add(self.ws,obj,Conflict,now)
        with self.assertRaises(ValueError):material_files.read(self.ws,'decision',self.ws.decisions()[1]['id'],record['id'])

    def test_upload_boundaries_and_integrity(self):
        d=self.ws.decisions()[0];obj={'kind':'decision','id':d['id'],'version':0,'name':'test.txt','content':base64.b64encode(b'test').decode()}
        for name in ['../escape.txt','folder\\escape.txt','bad\nname.txt','run.py']:
            with self.assertRaises(ValueError):material_files.add(self.ws,{**obj,'name':name},Conflict,now)
        with self.assertRaises(ValueError):material_files.add(self.ws,{**obj,'content':'A'*(4*((material_files.MAX_BYTES+2)//3)+4)},Conflict,now)
        result=material_files.add(self.ws,obj,Conflict,now);record=result['materials'][0];(self.state/'materials'/record['fileHash']).write_bytes(b'corrupted')
        with self.assertRaises(ValueError):material_files.read(self.ws,'decision',d['id'],record['id'])

    def test_plan_editor_rejects_stale_open_card(self):
        task=self.ws.bootstrap()['project']['plan']['years'][0]['tasks'][0];expected=hashlib.sha256(self.original).hexdigest();(self.root/PLAN).write_bytes(native_plan.patch(self.original,'2026',{'F4':'Изменилось после открытия'}))
        with self.assertRaises(Conflict):self.ws.plan_preview({'kind':'edit','taskId':task['id'],'expectedPlanHash':expected,'fields':{'description':'Старая правка'}})
