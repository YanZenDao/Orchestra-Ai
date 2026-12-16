import unittest,copy
from decimal import Decimal
import test_service,project_registry as pr,generation_bridge as bridge
from app import now
class PA38Test(unittest.TestCase):
    setUp=test_service.WorkspaceTest.setUp
    tearDown=test_service.WorkspaceTest.tearDown
    def test_all_comparisons_match_unrounded_decimal_reference(self):
        count=0
        for s in copy.deepcopy(self.ws.snapshot['analytics']['sections']):
            pr.comparisons(s)
            for view in [s]+s.get('snapshots',[]):
                for k in view['kpis']:
                    c=k['comparison']
                    if not c['available']:continue
                    current,old=Decimal(str(k['value'])),Decimal(str(c['previous']));expected=current-old
                    if c['deltaUnit']=='%':expected=expected/old*100
                    self.assertAlmostEqual(c['delta'],float(expected),10);count+=1
            if s['id']=='traffic':
                visits=next(k for k in s['kpis'] if k['label']=='Все визиты');self.assertEqual(f"{visits['comparison']['delta']:.1f}",'-6.7')
                search=next(k for k in s['kpis'] if k['label']=='Поисковые визиты');self.assertEqual(f"{search['comparison']['delta']:.1f}",'-5.4')
        self.assertGreater(count,40)
    def test_passport_fragments_in_package_match_selected_basis(self):
        basis=['account/company','account/audience','account/philosophy','account/strategy','account/goals']
        p=bridge.assemble(self.ws,{'data':{'title':'PA38','goal':'Проверить основу','basis':basis,'directions':['UX/UI']}},now)
        self.assertTrue(set(basis)<={f['id'] for f in p['fragments']});self.assertTrue(set(basis)<=set(p['basis']))
