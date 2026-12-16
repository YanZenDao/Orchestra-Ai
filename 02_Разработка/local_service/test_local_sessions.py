"""Regression: a staging port must not replace the production browser session."""
import unittest,threading,http.cookiejar,urllib.request,json
from http.server import ThreadingHTTPServer
import test_service
from app import Handler
class LocalSessionTest(unittest.TestCase):
 setUp=test_service.WorkspaceTest.setUp
 tearDown=test_service.WorkspaceTest.tearDown
 def test_interleaved_ports_keep_both_sessions(self):
  servers=[]
  try:
   for i in range(2):
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.workspace=self.ws;server.origin='http://127.0.0.1:'+str(server.server_port);server.csrf='isolated-csrf-'+str(i);server.session='isolated-session-'+str(i);threading.Thread(target=server.serve_forever,daemon=True).start();servers.append(server)
   op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
   for server in servers:op.open(server.origin+'/',timeout=10).read()
   for server in servers:
    response=json.load(op.open(server.origin+'/api/bootstrap',timeout=10));self.assertEqual(response['project']['name'],'АО НПЦ ГСТ')
  finally:
   for server in servers:server.shutdown();server.server_close()
