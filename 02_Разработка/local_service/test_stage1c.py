import unittest,copy
import test_service,project_registry as pr
from app import Conflict,now,PLAN
class Stage1CTest(unittest.TestCase):
    setUp=test_service.WorkspaceTest.setUp
    tearDown=test_service.WorkspaceTest.tearDown
    def test_comparable_quarters_and_no_mixed_samples(self):
        s=copy.deepcopy(self.ws.snapshot['analytics']['sections'][0]);pr.comparisons(s);k=next(k for k in s['kpis'] if k['label']=='Поисковые визиты');self.assertAlmostEqual(k['comparison']['delta'],-5.4,1);self.assertEqual(k['comparison']['previous'],1297);self.assertEqual(k['comparison']['previousPeriod'],'II квартал 2026')
        s=copy.deepcopy(self.ws.snapshot['analytics']['sections'][0]);s['snapshots'][-2]['scope']='Другой фильтр';pr.comparisons(s);self.assertFalse(s['kpis'][0]['comparison']['available'])
        for section in copy.deepcopy(self.ws.snapshot['analytics']['sections']):
            pr.comparisons(section)
            for view in [section]+section.get('snapshots',[]):
                for k in view['kpis']:self.assertTrue(k['comparison']['period']);self.assertIn('available',k['comparison'])
        s=copy.deepcopy(self.ws.snapshot['analytics']['sections'][0]);s['snapshots'][-2]['kpis'][0]['unit']='посетители';pr.comparisons(s);self.assertFalse(s['kpis'][0]['comparison']['available'])
    def test_document_unknowns_not_inferred_and_version_guard(self):
        d=pr.records(self.ws)[0];self.assertEqual(d['registry']['paid'],'unknown');self.assertIsNone(d['registry']['amount'])
        r=pr.save(self.ws,{'id':d['id'],'version':0,'data':{'number':'42','date':'2026-10-29','amount':'100.50','currency':'RUB','confirmed':True,'signed':'yes','paid':'no'}},Conflict,now);self.assertEqual(r['amount'],'100.50');self.assertEqual(r['signed'],'yes')
        with self.assertRaises(Conflict):pr.save(self.ws,{'id':d['id'],'version':0,'data':{}},Conflict,now)
        self.assertEqual((self.root/PLAN).read_bytes(),self.original)
    def test_finance_totals_only_confirmed_invoices_per_currency(self):
        def item(category,amount,currency='RUB',paid='unknown',confirmed=True):return {'category':category,'registry':dict(amount=amount,currency=currency,paid=paid,confirmed=confirmed)}
        totals=pr.totals([item('invoices','100','RUB','yes'),item('invoices','20','RUB','no'),item('invoices','30'),item('contracts','1000'),item('acts','1000'),item('invoices','2','USD'),item('invoices','500',confirmed=False),item('invoices',None)])
        self.assertEqual(totals['RUB']['issued'],'150');self.assertEqual(totals['RUB']['paid'],'100');self.assertEqual(totals['RUB']['waiting'],'20');self.assertEqual(totals['RUB']['unknown'],'30');self.assertEqual(totals['USD']['issued'],'2')
    def test_unconfirmed_invalid_amount_and_contract_reference_rejected(self):
        d=pr.records(self.ws)[0]
        for data in [{'amount':'10','currency':'RUB'},{'amount':'nan','currency':'RUB','confirmed':True},{'amount':'1.001','currency':'RUB','confirmed':True},{'contractId':'missing'}]:
            with self.assertRaises(ValueError):pr.save(self.ws,{'id':d['id'],'version':0,'data':data},Conflict,now)
        self.assertEqual(pr.records(self.ws)[0]['registry']['version'],0)
