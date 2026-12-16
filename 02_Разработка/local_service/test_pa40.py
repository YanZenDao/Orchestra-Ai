import unittest,copy
import analytics_findings as af,test_service
class PA40Test(unittest.TestCase):
 setUp=test_service.WorkspaceTest.setUp
 tearDown=test_service.WorkspaceTest.tearDown
 def test_closed_partitions_reconcile_all_periods(self):
  for section in self.ws.snapshot['analytics']['sections']:
   for pid in {section['defaultPeriod'],*[v['id'] for v in section.get('snapshots',[])]}:
    fs=af.facts(self.ws.snapshot,section['id'],pid)
    if section['id']=='traffic':
     items=[f for f in fs['items'] if f['kind']=='slice' and f['label'].startswith('Источники трафика ·')];total=next(f for f in fs['items'] if f['label']=='Все визиты')
     if 'absoluteDelta' in total:self.assertEqual(sum(f.get('absoluteDelta',0) for f in items),total['absoluteDelta'],pid)
  fs=af.facts(self.ws.snapshot,'traffic');items=[f for f in fs['items'] if f['kind']=='slice' and f['label'].startswith('Источники трафика ·')];self.assertEqual(sum(f['absoluteDelta'] for f in items),-158);messenger=next(f for f in items if 'мессенджер' in f['label']);self.assertEqual((messenger['previous'],messenger['value']),(7,0));recommend=next(f for f in items if 'рекомендательных' in f['label']);self.assertEqual((recommend['previous'],recommend['value']),(0,1))
 def test_no_zero_for_partial_or_no_comparison(self):
  s=next(s for s in self.ws.snapshot['analytics']['sections'] if s['id']=='traffic');s['scope']='Несопоставимая выборка';self.assertFalse(any('absoluteDelta' in f for f in af.facts(self.ws.snapshot,'traffic')['items']))
 def test_gaps_before_import(self):
  for s in self.ws.snapshot['analytics']['sections']:
   gaps=' '.join(af.facts(self.ws.snapshot,s['id'])['gaps']);self.assertIn('журнала заявок',gaps);self.assertIn('прошлого года',gaps)
  self.assertIn('квартальные',' '.join(af.facts(self.ws.snapshot,'traffic')['gaps']))
