import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import test_service
from drive import Drive, NotConnected


class PA46Test(unittest.TestCase):
    def setUp(self):
        test_service.WorkspaceTest.setUp(self)
        self.ws.plan_master = 'local'

    def tearDown(self):
        test_service.WorkspaceTest.tearDown(self)

    def test_open_only_configured_workbook_without_modifying_it(self):
        with patch('app.subprocess.run', return_value=subprocess.CompletedProcess([], 0)) as run:
            result = self.ws.open_plan()
        path = self.root/test_service.PLAN
        self.assertEqual(run.call_args.args[0], ['/usr/bin/open', '-a', 'Microsoft Excel', str(path.resolve())])
        self.assertTrue(result['opened'])
        self.assertEqual(path.read_bytes(), self.original)
        self.ws.plan_master = 'cloud'
        with self.assertRaises(ValueError):
            self.ws.open_plan()

    def test_unavailable_excel_is_reported(self):
        with patch('app.subprocess.run', return_value=subprocess.CompletedProcess([], 1)):
            with self.assertRaisesRegex(ValueError, 'Excel'):
                self.ws.open_plan()

    def test_historical_links_are_reported_and_preserved(self):
        decision = self.ws.decisions()[0]
        missing = 'plan-2026-99999'
        with self.ws.db() as db:
            raw = json.loads(db.execute('SELECT data FROM decisions WHERE id=?', (decision['id'],)).fetchone()[0])
            raw.update(planTaskIds=[missing], planTasks=[{'id':missing,'title':'Старое мероприятие'}])
            db.execute('UPDATE decisions SET data=? WHERE id=?', (json.dumps(raw), decision['id']))
        project = self.ws.bootstrap()['project']
        self.assertEqual(project['historicalPlanTasks'][missing]['title'], 'Старое мероприятие')
        self.assertEqual(self.ws.decision(decision['id'])['planTaskIds'], [missing])
        self.assertEqual((self.root/test_service.PLAN).read_bytes(), self.original)


class DriveStatusTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.drive = Drive(Path(self.tmp.name), 'http://127.0.0.1:8787')
        self.drive.save('drive-client.json', {'client_id':'test','client_secret':'test'})
        self.drive.save('drive-token.json', {'refresh_token':'test','access_token':'expired'})

    def tearDown(self):
        self.tmp.cleanup()

    def test_invalid_grant_is_cached_and_not_claimed_connected(self):
        error = HTTPError('https://oauth2.googleapis.com/token', 400, 'Bad Request', {}, io.BytesIO(b'{"error":"invalid_grant"}'))
        with patch('drive.urlopen', side_effect=error):
            with self.assertRaises(NotConnected):
                self.drive.token_request({'grant_type':'refresh_token'})
        with patch('drive.urlopen', side_effect=AssertionError('Repeated network request')):
            self.assertEqual(self.drive.connection_status()['state'], 'reauth_required')
            restored = Drive(self.drive.state, self.drive.origin)
            self.assertEqual(restored.connection_status()['state'], 'reauth_required')
        self.assertTrue(self.drive.configured())
        self.assertNotIn('refresh_token', (self.drive.state/'drive-status.json').read_text())

    def test_successful_refresh_clears_previous_failure(self):
        self.drive.record_status('reauth_required')
        response = io.BytesIO(b'{"access_token":"new","expires_in":3600}')
        with patch('drive.urlopen', return_value=response):
            self.drive.token_request({'grant_type':'refresh_token'})
        self.assertEqual(self.drive.connection_status()['state'], 'connected')
        self.assertEqual(self.drive.load('drive-token.json')['refresh_token'], 'test')

    def test_new_unverified_token_never_inherits_old_connected_state(self):
        self.drive.record_status('connected')
        self.drive.save('drive-token.json', {'refresh_token':'different'})
        with patch('drive.threading.Thread') as thread:
            self.assertEqual(self.drive.connection_status()['state'], 'checking')
            thread.return_value.start.assert_called_once()
