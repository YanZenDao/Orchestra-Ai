import unittest,json,copy
import test_service,result_model as rm,autosave,lifecycle,generation_bridge
from app import now,Conflict,PLAN
class PA03Test(unittest.TestCase):
    setUp=test_service.WorkspaceTest.setUp
    tearDown=test_service.WorkspaceTest.tearDown
    def payload(self):return {'businessType':'b2b','resultDefinition':'Квалифицированное обращение после проверки менеджером','metrics':[{'id':'metric-leads','name':'Квалифицированные обращения','kind':'result','unit':'обращения','baseline':0,'target':10,'actual':0,'baselinePeriod':'III квартал','targetPeriod':'IV квартал','actualPeriod':'IV квартал','source':'Реестр обращений, исходный период','actualSource':'Реестр обращений, текущий период'}]}
    def test_model_unknowns_zero_and_version_guard(self):
        self.assertEqual(rm.get(self.ws)['version'],0);self.assertFalse(rm.get(self.ws)['data']['metrics']);p=self.payload();r=rm.save(self.ws,{'version':0,'data':p},Conflict,now);self.assertEqual(r['data']['metrics'][0]['actual'],0)
        with self.assertRaises(Conflict):rm.save(self.ws,{'version':0,'data':p},Conflict,now)
        p['metrics'][0]['actual']='';r=rm.save(self.ws,{'version':1,'data':p},Conflict,now);self.assertIsNone(r['data']['metrics'][0]['actual']);self.assertEqual(len(self.ws.setting('resultModelHistory')),1)
        self.assertEqual((self.root/PLAN).read_bytes(),self.original)
    def test_binding_unknown_id_and_changed_target(self):
        m=rm.save(self.ws,{'version':0,'data':self.payload()},Conflict,now);d=self.ws.decisions()[0]
        for ids in [['missing'],[{}],['metric-leads','metric-leads']]:
            with self.assertRaises(ValueError):rm.bind(m,d,ids)
        d.update(kpiMetricIds=['metric-leads'],kpiBinding=rm.bind(m,d,['metric-leads']));self.assertFalse(rm.missing(m,d))
        p=self.payload();p['metrics'][0]['actual']=7;m2=rm.save(self.ws,{'version':1,'data':p},Conflict,now);self.assertFalse(rm.missing(m2,d))
        p['metrics'][0]['target']=15;m3=rm.save(self.ws,{'version':2,'data':p},Conflict,now);self.assertTrue(rm.missing(m3,d));self.assertEqual(rm.bind(m3,d,d['kpiMetricIds']),d['kpiBinding']);d['kpiBinding']=rm.bind(m3,d,d['kpiMetricIds'],True);self.assertFalse(rm.missing(m3,d))
        p['metrics'][0]['note']='Изменён критерий качества обращения';m4=rm.save(self.ws,{'version':3,'data':p},Conflict,now);self.assertTrue(rm.missing(m4,d))
    def test_autosave_receipt_and_decision_kpi_without_data_loss(self):
        p=self.payload();obj={'kind':'result-model','id':'gst','version':0,'data':p,'mutationId':'model-save'};r=autosave.save(self.ws,obj,Conflict,now);self.assertEqual(autosave.save(self.ws,obj,Conflict,now),r)
        d=self.ws.decisions()[0];saved=autosave.save(self.ws,{'kind':'decision','id':d['id'],'version':d['version'],'detailVersion':0,'mutationId':'bind-kpi','data':{'core':{'kpiMetricIds':['metric-leads']}}},Conflict,now)
        updated=self.ws.decision(d['id']);self.assertEqual(updated['kpi'],d['kpi']);self.assertEqual(updated['kpiBinding']['metrics'][0]['target'],10)
        model=rm.get(self.ws);packet=generation_bridge.assemble(self.ws,{'data':{'title':'Задание','goal':'Цель','directions':['UX/UI'],'basis':['account/model']}},now);fragment=next(f for f in packet['fragments'] if f['id']=='account/model');self.assertEqual(fragment['data'],model)
    def test_readiness_requires_model_binding_and_invalid_values_reject(self):
        d=self.ws.decisions()[0];missing=lifecycle.conditions(d,{},'Готово к согласованию',rm.get(self.ws));self.assertIn('не заполнена модель результата',missing)
        for bad in ['nan',True,1e20]:
            p=self.payload();p['metrics'][0]['actual']=bad
            with self.assertRaises(ValueError):rm.save(self.ws,{'version':0,'data':p},Conflict,now)
        self.assertEqual(rm.get(self.ws)['version'],0)
