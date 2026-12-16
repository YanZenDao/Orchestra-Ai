import unittest,json,tempfile,copy
from pathlib import Path
import test_service,result_model as rm,rule_engine as rules
from app import now,Conflict
class PA45Test(unittest.TestCase):
 setUp=test_service.WorkspaceTest.setUp
 tearDown=test_service.WorkspaceTest.tearDown
 def test_curated_grouped_catalog_and_latest_top(self):
  catalog=rm.catalog(self.ws);names=[x['name'] for x in catalog]
  for bad in ['Страниц входа в выгрузке','Файлов прогноза','Строк фраз прочитано','Задач в выгрузке','Завершено в выборке','HTTP404 в обходе']:self.assertNotIn(bad,names)
  self.assertFalse(any('на 24.' in n or 'на 13.' in n or 'Без числовой' in n for n in names));top=[c for c in catalog if c['name']=='Запросов в ТОП-10'];self.assertEqual(len(top),1);self.assertEqual(top[0]['value'],165);self.assertEqual(top[0]['section'],'positions')
 def test_legacy_metric_binding_and_unknowns_retained(self):
  c=next(c for c in rm.catalog(self.ws,True) if c['name']=='Файлов прогноза');m=rm.save(self.ws,{'version':0,'data':{'metrics':[{'id':'metric-old-counter','analyticsKey':c['key'],'target':5,'targetPeriod':'IV квартал','simpleEditor':True}]}},Conflict,now);baseline=copy.deepcopy(m['data']);sig=rm.signature(m,['metric-old-counter']);self.assertEqual(rm.get(self.ws)['data'],baseline);self.assertEqual(rm.signature(rm.get(self.ws),['metric-old-counter']),sig)
 def test_external_file_read_each_time_and_missing(self):
  fixture,_=rules.load()
  with tempfile.TemporaryDirectory() as directory:
   p=Path(directory)/'rules.json';p.write_text(json.dumps(fixture));original=rules.RULES
   try:
    rules.RULES=p;before=rules.find(self.ws,'traffic');fixture['version']=2;fixture['rules'][2]['why']='Это гипотеза: {before} → {after}, {delta}, {percent}';p.write_text(json.dumps(fixture));after=rules.find(self.ws,'traffic');self.assertEqual(after['rulesVersion'],2);self.assertTrue(any(c['why'].startswith('Это гипотеза') for c in after['candidates']));p.unlink()
    with self.assertRaisesRegex(ValueError,'Проверьте файл'):rules.find(self.ws,'traffic')
   finally:rules.RULES=original
