"""PA47-5: selected context, lossless export and an atomic size rejection."""
import json
import unittest
import generation_bridge as bridge
import test_service
import workflow
from app import now


class PackageScopeTest(unittest.TestCase):
    setUp = test_service.WorkspaceTest.setUp
    tearDown = test_service.WorkspaceTest.tearDown

    def request(self):
        return {'data': {'title': 'Экспертность и доверие', 'goal': 'Найти точки роста конверсии',
                         'directions': ['Конверсия и обращения'], 'basis': ['account/company']}}

    def test_unselected_project_data_stays_out(self):
        self.ws.set('passport', {'company': {'description': 'Выбранная компания'},
                                 'audience': {'segments': 'Не выбранная аудитория'}})
        p = bridge.assemble(self.ws, self.request(), now)
        self.assertEqual([f['id'] for f in p['fragments']], ['account/company'])
        self.assertEqual(p['fragments'][0]['data'], {'description': 'Выбранная компания'})
        self.assertNotIn('Не выбранная аудитория', p['text'])

    def test_compact_export_keeps_complete_evidence(self):
        obj = self.request()
        observation = workflow.observations(self.ws)[0]
        obj['data']['observations'] = [observation['id']]
        p = bridge.assemble(self.ws, obj, now)
        exported = json.loads(p['text'].split('```json\n', 1)[1].split('\n```', 1)[0])
        self.assertEqual(exported['task'], p['task'])
        self.assertEqual(exported['fragments'], p['fragments'])
        self.assertEqual(next(f['data'] for f in exported['fragments']
                              if f['id'] == observation['id']), observation)

    def test_oversized_request_has_no_partial_save(self):
        before = self.ws.setting('generationPackages', {})
        decisions = self.ws.decisions()
        obj = self.request()
        for field in ['title', 'goal', 'kpi', 'method', 'forecast']:
            obj['data'][field] = 'Я' * 13999
        with self.assertRaisesRegex(ValueError, 'данные не обрезались'):
            bridge.assemble(self.ws, obj, now)
        self.assertEqual(self.ws.setting('generationPackages', {}), before)
        self.assertEqual(self.ws.decisions(), decisions)
        self.assertEqual((self.root / test_service.PLAN).read_bytes(), self.original)
