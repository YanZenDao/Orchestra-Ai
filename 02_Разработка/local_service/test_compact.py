import unittest,json
from app import Conflict,now
import test_service,entity_details,workflow,project_features

class CompactTest(unittest.TestCase):
    setUp=test_service.WorkspaceTest.setUp
    tearDown=test_service.WorkspaceTest.tearDown
    def test_simple_test_config_preserves_protocol_metrics_and_materials(self):
        d=self.ws.decisions()[0];base={'kind':'decision','id':d['id']}
        old={'state':'Подготовка','method':'Подробный протокол существующей гипотезы','target':'5 обращений','period':'4 недели','metrics':[{'name':'Обращения','baseline':'1','plan':'5','actual':'','source':'Метрика'}]}
        entity_details.mutate(self.ws,{**base,'version':0,'action':'testing','data':old},Conflict,now)
        result=entity_details.mutate(self.ws,{**base,'version':1,'action':'testing-config','data':{'methodKey':'varioqub','method':'Вариокуб · A/B-тест в Метрике','startDate':'2026-11-01','endDate':'2026-11-30','state':'Тестирование','experimentUrl':'https://metrika.yandex.ru/'}},Conflict,now)
        self.assertEqual(result['testing']['protocol'],old['method']);self.assertEqual(result['testing']['metrics'][0]['plan'],'5');self.assertEqual(result['testing']['target'],'5 обращений')
        self.assertEqual(result['testing']['period'],'2026-11-01 — 2026-11-30')
        with self.assertRaises(ValueError):entity_details.mutate(self.ws,{**base,'version':2,'action':'testing-config','data':{'methodKey':'varioqub','method':'Метод','state':'Тестирование','startDate':'2026-12-01','endDate':'2026-11-01'}},Conflict,now)
        with self.assertRaises(ValueError):entity_details.mutate(self.ws,{**base,'version':2,'action':'testing-config','data':{'methodKey':'arbitrary','method':'Метод','state':'Подготовка'}},Conflict,now)
    def test_results_then_close_retain_method_and_plan(self):
        d=self.ws.decisions()[0];base={'kind':'decision','id':d['id']}
        entity_details.mutate(self.ws,{**base,'version':0,'action':'testing','data':{'state':'Подготовка','method':'Метод','target':'5','period':'4 недели','metrics':[{'name':'KPI','plan':'5','actual':''}]}},Conflict,now)
        result=entity_details.mutate(self.ws,{**base,'version':1,'action':'testing-results','data':{'actual':'6','conclusion':'Подтверждено','evidence':'Протокол','metrics':[{'name':'KPI','plan':'5','actual':'6'}]}},Conflict,now)
        self.assertEqual(result['testing']['method'],'Метод');self.assertEqual(result['testing']['target'],'5')
        result=entity_details.mutate(self.ws,{**base,'version':2,'action':'testing-config','data':{'methodKey':'acceptance','method':'Приёмка реализации','state':'Успешно закрыто','startDate':'2026-11-01','endDate':'2026-11-30'}},Conflict,now)
        self.assertEqual(result['testing']['actual'],'6');self.assertEqual(result['testing']['metrics'][0]['actual'],'6')
    def test_implementation_data_does_not_silently_change_cloud_plan(self):
        task=__import__('app').extract_plan(self.root)['years'][0]['tasks'][0]['id'];base={'kind':'task','id':task}
        result=entity_details.mutate(self.ws,{**base,'version':0,'action':'implementation','data':{'result':'Выполнена приёмка','startDate':'2026-11-01','endDate':'2026-11-05','notes':'Согласовано'}},Conflict,now)
        self.assertEqual(result['implementation']['result'],'Выполнена приёмка');self.assertEqual((self.root/__import__('app').PLAN).read_bytes(),self.original)
        result=entity_details.mutate(self.ws,{**base,'version':1,'action':'material','data':{'title':'Акт','url':'https://example.org/act'}},Conflict,now);self.assertEqual(result['implementation']['notes'],'Согласовано')
        with self.assertRaises(ValueError):entity_details.mutate(self.ws,{**base,'version':2,'action':'implementation','data':{'startDate':'2026-11-06','endDate':'2026-11-05'}},Conflict,now)
    def test_batch_description_version_preserves_members_and_origin(self):
        payload={'mode':'batch','count':3,'growth':'sales','title':'Исходный комплекс','goal':'Рост продаж','kpi':'Целевые обращения','method':'Сопоставить','basis':['account/goals'],'directions':['UX/UI']}
        r=project_features.solution_request(self.ws,{'data':payload},Conflict,now);before=self.ws.setting('solutionBatches')[0]
        result=workflow.save_batch(self.ws,{'id':r['batchId'],'version':0,'data':{'title':'Комплекс 2','goal':'Рост качественных обращений','kpi':'Обращения','description':'Описание','rationale':'Основания','influence':'Продажи'}},Conflict,now)
        self.assertEqual(result['decisionIds'],before['decisionIds']);self.assertEqual(result['basis'],before['basis']);self.assertEqual(result['version'],1)
        with self.assertRaises(Conflict):workflow.save_batch(self.ws,{'id':r['batchId'],'version':0,'data':{}},Conflict,now)
