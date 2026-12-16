import io
import json
import os
import unittest
import urllib.error
from unittest.mock import patch
import test_service
import generation_bridge as bridge
import openai_generation as ai
from app import now


class OpenAITest(unittest.TestCase):
    setUpBase = test_service.WorkspaceTest.setUp
    tearDown = test_service.WorkspaceTest.tearDown

    def setUp(self):
        self.setUpBase()
        self.credential = 'sk-test-not-a-real-credential-1234567890'
        self.env = self.state / 'openai.env'
        self.env.write_text('OPENAI_API_KEY=' + self.credential + '\n')
        self.env.chmod(0o600)
        self.config = {'openai': {'enabled': True, 'envPath': str(self.env)}}
        self.package = bridge.assemble(self.ws, {'data': {'title': 'Тест', 'goal': 'Проверить интеграцию',
            'directions': ['Конверсия и обращения'], 'basis': ['account/company']}}, now)
        self.obj = {'id': self.package['id']}

    def provider(self, decisions=None, status='completed'):
        item = {'title': 'Синтетическое решение', 'directions': ['Конверсия и обращения'], 'priority': 'P2',
                **dict.fromkeys(['problem', 'goal', 'tasks', 'rationale', 'scope', 'kpi', 'method'], 'Тест'),
                'forecast': dict.fromkeys(['pessimistic', 'base', 'optimistic', 'assumptions', 'horizon'], 'Тест'),
                'hours': {'min': 1, 'max': 2}, 'basis': ['account/company'], 'unknown': [], 'risks': [],
                'alternatives': [], 'materials': []}
        value = {'packageId': self.package['id'], 'decisions': [item] if decisions is None else decisions,
                 'diagnostic': 'Синтетическая проверка'}
        return {'status': status, 'output': [{'type': 'message', 'content': [
            {'type': 'output_text', 'text': json.dumps(value, ensure_ascii=False)}]}],
            'usage': {'input_tokens': 100, 'output_tokens': 200}}

    def test_secret_permissions_and_status(self):
        self.assertEqual(ai.key(self.config), self.credential)
        self.assertNotIn(self.credential, json.dumps(ai.status(self.ws, self.config, now)))
        self.env.chmod(0o644)
        self.assertIsNone(ai.key(self.config))
        self.env.chmod(0o600)
        linked = self.state / 'linked.env'
        linked.symlink_to(self.env)
        self.assertIsNone(ai.key({'openai': {'enabled': True, 'envPath': str(linked)}}))
        self.assertIsNone(ai.key({}))

    def test_generation_is_cached_without_import_or_plan_write(self):
        before = self.ws.decisions()
        with patch.object(ai, 'call_provider', return_value=self.provider()) as provider:
            result = ai.generate(self.ws, self.obj, self.config, now)
            cached = ai.generate(self.ws, self.obj, self.config, now)
        self.assertEqual(provider.call_count, 1)
        self.assertTrue(cached['cached'])
        self.assertEqual(result['count'], 1)
        bridge.validate(self.package['schema'], json.loads(result['response']))
        self.assertEqual(self.ws.decisions(), before)
        self.assertEqual((self.root / test_service.PLAN).read_bytes(), self.original)
        stats = ai.status(self.ws, self.config, now)
        self.assertEqual((stats['calls'], stats['tokens']), (1, 300))
        self.assertGreater(stats['estimatedUsd'], 0)

    def test_no_solution_is_an_honest_outcome(self):
        with patch.object(ai, 'call_provider', return_value=self.provider(decisions=[])):
            result = ai.generate(self.ws, self.obj, self.config, now)
        self.assertEqual(result['count'], 0)
        self.assertEqual(self.ws.setting('openaiUsage')[-1]['state'], 'no_solution')
        self.assertEqual(self.ws.setting('generationPackages')[self.package['id']]['importedIds'], [])

    def test_incomplete_response_records_usage_and_does_not_retry(self):
        with patch.object(ai, 'call_provider', return_value=self.provider(status='incomplete')) as provider:
            with self.assertRaisesRegex(ValueError, 'не завершён'):
                ai.generate(self.ws, self.obj, self.config, now)
            with self.assertRaisesRegex(ValueError, 'уже был запуск'):
                ai.generate(self.ws, self.obj, self.config, now)
        self.assertEqual(provider.call_count, 1)
        self.assertEqual(self.ws.setting('openaiUsage')[-1]['state'], 'failed')
        self.assertEqual(ai.status(self.ws, self.config, now)['tokens'], 300)

    def test_unavailable_key_budget_and_concurrency_do_not_call_provider(self):
        with patch.object(ai, 'call_provider') as provider:
            with self.assertRaisesRegex(ValueError, 'выключена'):
                ai.generate(self.ws, self.obj, {}, now)
            self.ws.set('openaiUsage', [{'at': now(), 'reservedUsd': 1, 'estimatedUsd': 1,
                                        'inputTokens': 0, 'outputTokens': 0, 'state': 'complete'}])
            with self.assertRaisesRegex(ValueError, 'дневной лимит'):
                ai.generate(self.ws, self.obj, self.config, now)
            self.ws.ai_lock.acquire()
            try:
                with self.assertRaisesRegex(ValueError, 'уже выполняется'):
                    ai.generate(self.ws, self.obj, self.config, now)
            finally:
                self.ws.ai_lock.release()
            provider.assert_not_called()

    def test_unknown_evidence_is_not_presented_as_ready(self):
        data = self.provider()
        value = json.loads(data['output'][0]['content'][0]['text'])
        value['decisions'][0]['basis'] = ['invented']
        data['output'][0]['content'][0]['text'] = json.dumps(value)
        with patch.object(ai, 'call_provider', return_value=data):
            with self.assertRaisesRegex(ValueError, 'неподтверждённое основание'):
                ai.generate(self.ws, self.obj, self.config, now)

    def test_request_has_bounded_output_and_no_api_secret(self):
        payload, reserve = ai.request_payload(self.package)
        self.assertFalse(payload['store'])
        self.assertEqual(payload['max_output_tokens'], 6000)
        self.assertLessEqual(reserve, ai.MAX_REQUEST_USD)
        self.assertNotIn(self.credential, json.dumps(payload))
        self.assertEqual(payload['text']['format']['schema']['properties']['decisions']['minItems'], 0)

    def test_provider_error_does_not_expose_credential(self):
        error = urllib.error.HTTPError('https://api.openai.com/v1/responses', 401, 'Unauthorized', {},
            io.BytesIO(json.dumps({'error': {'message': self.credential}}).encode()))
        with patch.object(ai.urllib.request, 'urlopen', side_effect=error):
            with self.assertRaises(ValueError) as raised:
                ai.call_provider({}, self.credential)
        self.assertNotIn(self.credential, str(raised.exception))

    def test_saved_key_does_not_enable_paid_generation(self):
        config = {'openai': {**self.config['openai'], 'enabled': False}}
        info = ai.status(self.ws, config, now)
        self.assertTrue(info['configured'])
        self.assertFalse(info['available'])
        self.assertFalse(info['enabled'])
        with patch.object(ai, 'call_provider') as provider:
            with self.assertRaisesRegex(ValueError, 'выключена'):
                ai.generate(self.ws, self.obj, config, now)
            provider.assert_not_called()

    def test_credit_exhaustion_is_not_reported_as_rate_limit(self):
        error = urllib.error.HTTPError('https://api.openai.com/v1/responses', 429, 'Quota', {},
            io.BytesIO(json.dumps({'error': {'code': 'credit_balance_exhausted', 'type': 'insufficient_quota'}}).encode()))
        with patch.object(ai.urllib.request, 'urlopen', side_effect=error):
            with self.assertRaisesRegex(ValueError, 'баланса'):
                ai.call_provider({}, self.credential)

    def test_codex_generation_uses_its_own_quota_and_requires_separate_import(self):
        config = {'codexCli': {'enabled': True, 'executable': '/usr/bin/true'},
                  'openai': {'enabled': False}}
        before = self.ws.decisions()
        with patch.object(ai.codex_cli, 'run', return_value=self.provider()) as cli, \
                patch.object(ai, 'call_provider') as api:
            preview = ai.generate(self.ws, self.obj, config, now, provider='codex-cli')
            self.assertTrue(ai.generate(self.ws, self.obj, config, now, provider='codex-cli')['cached'])
            cli.assert_called_once()
            api.assert_not_called()
        self.assertEqual(preview['model'], ai.codex_cli.NAME)
        self.assertEqual(ai.codex_status(self.ws, config)['tokens'], 300)
        self.assertEqual(self.ws.setting('openaiUsage', []), [])
        self.assertEqual(self.ws.decisions(), before)
        imported = bridge.import_response(self.ws, {'id': self.obj['id'], 'response': preview['response'],
                                                     'model': preview['model']}, test_service.Conflict, now)
        self.assertEqual(len(imported['ids']), 1)
        self.assertEqual((self.root / test_service.PLAN).read_bytes(), self.original)

    def test_disabled_codex_does_not_fall_back_to_openai(self):
        with patch.object(ai.codex_cli, 'run') as cli, patch.object(ai, 'call_provider') as api:
            with self.assertRaisesRegex(ValueError, 'Codex CLI выключена'):
                ai.generate(self.ws, self.obj, self.config, now, provider='codex-cli')
            cli.assert_not_called()
            api.assert_not_called()
