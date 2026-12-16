"""Isolated regression checks of linked decision briefs/materials and plan/fact tests."""
import json,unittest
from app import Conflict,now
import entity_details
import test_service

class IterationTest(unittest.TestCase):
    setUp=test_service.WorkspaceTest.setUp
    tearDown=test_service.WorkspaceTest.tearDown
    def test_linked_analytics_persists(self):
        d=self.ws.create_decision({'title':'Тест связей','analyticsSections':['traffic','goals']})['decision']
        self.assertEqual(d['analyticsSections'],['traffic','goals'])
        d=self.ws.save_decision(d['id'],{'version':d['version'],'analyticsSections':['pages']})
        self.assertEqual(d['analyticsSections'],['pages'])
        with self.assertRaises(ValueError):self.ws.save_decision(d['id'],{'version':d['version'],'analyticsSections':['unknown']})
    def test_brief_and_material_are_versioned_and_local(self):
        d=self.ws.decisions()[0];base={'kind':'decision','id':d['id'],'version':0}
        result=entity_details.mutate(self.ws,{**base,'action':'brief','data':{'title':'Задание','goal':'Уточнить решение','scopes':['analytics','competitors']}},Conflict,now)
        self.assertFalse(result['briefs'][0]['generated']);self.assertEqual(result['version'],1)
        with self.assertRaises(Conflict):entity_details.mutate(self.ws,{**base,'action':'material','data':{'title':'Текст','url':'https://example.org/doc'}},Conflict,now)
        result=entity_details.mutate(self.ws,{**base,'version':1,'action':'material','data':{'title':'Текст','url':'https://example.org/doc'}},Conflict,now)
        self.assertEqual(len(result['materials']),1)
        with self.assertRaises(ValueError):entity_details.mutate(self.ws,{**base,'version':2,'action':'material','data':{'title':'Недопустимая ссылка','url':'javascript:alert(1)'}},Conflict,now)
        self.assertFalse(self.ws.bootstrap()['status']['aiEnabled'])
    def test_task_inherits_plan_and_reopens_linked_decision(self):
        d=next(d for d in self.ws.decisions() if d.get('planTaskIds'));d=test_service.current_task_link(self,d);task=d['planTaskIds'][0]
        testing={'state':'Подготовка','method':'Сравнить сопоставимые периоды','target':'10 обращений','period':'4 недели','forecast':'Прогноз при внедрении'}
        entity_details.mutate(self.ws,{'kind':'decision','id':d['id'],'version':0,'action':'testing','data':testing},Conflict,now)
        details=entity_details.get(self.ws,'task',task);self.assertEqual(details['testing']['target'],'10 обращений');self.assertEqual(details['testing']['state'],'Не начато')
        with self.assertRaises(ValueError):entity_details.mutate(self.ws,{'kind':'task','id':task,'version':0,'action':'testing','data':{'state':'Успешно закрыто'}},Conflict,now)
        result=entity_details.mutate(self.ws,{'kind':'task','id':task,'version':0,'action':'testing','data':{**testing,'state':'На доработку','actual':'4 обращения','conclusion':'Нужно пересмотреть решение','evidence':'https://example.org/report'}},Conflict,now)
        self.assertEqual(result['testing']['state'],'На доработку');self.assertEqual(self.ws.decision(d['id'])['stage'],'Черновик');self.assertEqual(self.ws.decision(d['id'])['status'],'Готовим решение')
        self.assertEqual(self.ws.bootstrap()['project']['taskTesting'][task]['state'],'На доработку')
        self.assertEqual((self.root/__import__('app').PLAN).read_bytes(),self.original)
    def test_entity_boundary_and_generation_scopes(self):
        with self.assertRaises(ValueError):entity_details.get(self.ws,'task','not-a-task')
        d=self.ws.decisions()[0]
        with self.assertRaises(ValueError):entity_details.mutate(self.ws,{'kind':'decision','id':d['id'],'version':0,'action':'brief','data':{'title':'Тест','goal':'Тест','scopes':['private'] }},Conflict,now)

    def test_first_render_uses_product_copy_without_mutating_snapshot(self):
        from app import render_shell
        original=json.dumps(self.ws.snapshot,ensure_ascii=False)
        html=render_shell(self.ws.snapshot)
        self.assertIn('АО НПЦ ГСТ',html)
        self.assertIn('Формируем решения для развития компании на основе аналитики данных.',html)
        self.assertEqual(json.dumps(self.ws.snapshot,ensure_ascii=False),original)
