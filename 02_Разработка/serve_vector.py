"""Loopback preview of the Orchestra UI with an invented project and local-only actions."""
import argparse
import base64
import csv
from io import StringIO
import json
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import urlparse

from openpyxl import Workbook
from openpyxl.worksheet.table import Table

HERE = Path(__file__).resolve().parent
ORCHESTRA = HERE.parent
RUNTIME = ORCHESTRA / '.runtime/vector'
CLIENT = RUNTIME / 'project'
PLAN = '00_Управление/ГСТ. План мероприятий.xlsm'
FRONTEND = ORCHESTRA / '02_Разработка/frontend'
sys.path.insert(0, str(ORCHESTRA / '02_Разработка/local_service'))
import research_pilot as research
import vector_data


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False))


def prepare():
    plan_path = CLIENT / PLAN
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    if not plan_path.exists():
        book = Workbook()
        plan = book.active
        plan.title = '2026'
        plan.append(['Декабрь', '', '', '', '', ''])
        plan.append(['№', 'Мероприятие', 'Статус', 'Основание', 'Ссылка', 'Описание'])
        plan.append([1, 'Проверить структуру контактных страниц', 'В проработке', 'План развития', '', 'Проверка ключевых маршрутов'])
        ideas = book.create_sheet('Доработки')
        ideas.append(['Приоритет', 'Направление', 'Предложение', 'Изменение', 'Прогноз', 'KPI', 'Связь', 'Вид работ',
                      'Источник', 'Решение клиента', 'Комментарий', 'Следующее действие', 'Готовность', 'Материалы'])
        ideas.append(['', '', '', '', '', '', '', '', '', '', '', '', '', ''])
        ideas.add_table(Table(displayName='DemoIdeas', ref='A1:N2'))
        book.save(plan_path)
    snapshot_path = CLIENT / '00_Управление/Дашборд_проекта/Данные_дашборда.json'
    views = []
    for key, title in [('pages', 'Страницы и поведение'), ('goals', 'Целевые визиты'), ('traffic', 'Визиты из поиска')]:
        totals = research.rows('search')
        view = {'id': key, 'title': title, 'scope': research.SEGMENTS['search'], 'defaultPeriod': '2026-11',
                'period': research.PERIOD, 'periodOptions': [], 'snapshots': [],
                'kpis': [{'label':'Визиты', 'value':sum(r['visits'] for r in totals)},
                         {'label':'Целевые визиты', 'value':sum(r['inquiries'] for r in totals)}],
                'charts': [], 'tables': [], 'sources': [], 'insights': [], 'limitations': []}
        views.append(view)
    catalog = vector_data.reports()
    for key, report in catalog['periods'][0]['sections'].items():
        if not any(item['id'] == key for item in views):
            views.append({'id':key, 'title':report['title'], 'scope':'', 'period':research.PERIOD, 'defaultPeriod':'2026-11', 'periodOptions':[], 'kpis':[],
                          'charts':[], 'tables':[], 'sources':[], 'insights':[], 'limitations':[]})
    snapshot = {
        'vectorCatalog': catalog, 'vectorLive': True, 'vectorDemo': True,
        'id': 'gst', 'name': 'Вектор', 'schemaVersion': 1, 'updatedAt': '2026-12-06T09:00:00Z',
        'rootUrl': '', 'navigationUrl': '', 'planUrl': '', 'conceptFolderUrl': '', 'structuresUrl': '',
        'strategy': {'goal': 'Упростить обращения по подбору оборудования и сервису',
                     'summary': 'Аналитика, исследования и план развития сайта.',
                     'directions': [{'title':'Конверсия и обращения','text':'Упростить выбор отдела','kpi':'Целевые визиты'}],
                     'routes':[], 'roadmap':[], 'next':[]},
        'stats': {'comparative': 5, 'structures': 0}, 'shortcuts': [], 'decisions': [], 'calendar': [],
        'concepts': [], 'files': [], 'provenance': {}, 'plan': {},
        'analytics': {'generatedAt': '2026-12-06T09:00:00Z', 'overview': {'period': research.PERIOD,
                        'kpis':views[0]['kpis'], 'quarterSeries':[], 'insights':[], 'sourceIds':[]},
                      'sections': views, 'sources':[], 'dataQuality':[], 'discovery':{}, 'scopeNotes':[]},
        'research': {'competitors': {'participants':[{'id':'vector', 'name':'Вектор','url':'','isGST':True}],
                                  'matrices':[], 'structure':{}, 'seo':{}, 'conclusions':[], 'sources':[], 'findings':[], 'files':[], 'limits':[]},
                     'results':[], 'resultContent':[], 'reportItems':[], 'reportSummary':{}, 'clientMaterials':[],
                     'clientMedia':[], 'contracts':[], 'commercialDocuments':[], 'commercialSummary':{}, 'sourceInventory':[],
                     'coverage':{}, 'sourceFingerprints':{}, 'clientMaterialLimits':[], 'cloudMediaFolder':{}},
    }
    write_json(snapshot_path,snapshot)
    write_json(CLIENT/'Контекст проекта/sync_registry.json',{'pairs':[]})
    (CLIENT/'00_Управление/Реестр_синхронизации.csv').write_text('path\n')
    profile = {'name': snapshot['name'], 'shortName': 'Вектор', 'localRoot': str(CLIENT),
               'runtimeState': str(RUNTIME/'state'), 'frontendAssets': str(FRONTEND), 'frontendSource': str(FRONTEND),
               'planRelativePath': PLAN, 'planDriveId': '', 'planMaster': 'local', 'researchPilot': True,
               'vectorLive': True, 'clientSource': str(CLIENT),
               'openai': {'enabled': False}, 'codexCli': {'enabled': False},
               'rulesPath': str(ORCHESTRA / '02_Разработка/local_service/Правила_v1.json'),
               'vectorAI': {'base': os.getenv('ORCHESTRA_QWEN_URL', ''),
                            'backup': os.getenv('ORCHESTRA_QWEN_BACKUP_URL', ''),
                            'model': os.getenv('ORCHESTRA_QWEN_MODEL', '')}}
    write_json(RUNTIME/'profile.json',profile)
    os.environ['OSR_PROJECT_CONFIG'] = str(RUNTIME/'profile.json')
    return profile


def prepare_seo(workspace, now):
    import vector_seo as seo
    import vector_seo_workspace as pages
    from gst_seo_sources import SITE

    def load(kind, rows, **context):
        data = StringIO()
        csv.writer(data).writerows(rows)
        seo.ingest(conn, dict(kind=kind, name=kind+'.csv',
                   content=base64.b64encode(data.getvalue().encode()).decode(), **context), now)

    with workspace.db() as conn:
        seo.init(conn)
        if conn.execute("SELECT 1 FROM vector_seo_imports LIMIT 1").fetchone():
            return
        core = [['query', 'group_name', 'баз. РФ', 'target_url']]
        positions = [['query', 'date', 'position']]
        for phrase, group, before, after, demand, url in vector_data.SEMANTICS:
            core.append([phrase, group, demand, SITE+url])
            positions.extend([[phrase, '2026-10-31', before], [phrase, '2026-11-30', after]])
        load('core', core)
        load('positions', positions, engine='Яндекс', region='Москва', device='Десктоп', owner='vector.example')
        for phrase, _, _, _, _, url in vector_data.SEMANTICS:
            pages.assign(conn, seo.keyword(phrase), SITE+url)
        for url, h1, title, description, _ in vector_data.SEO_MAP:
            value = dict(url=SITE+url, h1=h1, title=title, description=description)
            conn.execute('INSERT INTO vector_seo_rows VALUES (?,?,?,?,?,?,?)',
                         ('snippet', SITE+url, '', '2026-11-30', '', seo.dump(value), 'demo'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8793)
    parser.add_argument('--fixture', choices=['plan-qa', 'summary-qa', 'qna-qa'])
    args = parser.parse_args()
    if args.fixture:
        RUNTIME = ORCHESTRA / '.runtime' / args.fixture
        CLIENT = RUNTIME / 'project'
    profile = prepare()
    import app
    import result_model

    class PreviewHandler(app.Handler):
        def send(self, obj, *args, **kwargs):
            payload = obj if urlparse(self.path).path in ('/api/vector/seo','/api/vector/ai','/api/chat','/api/bridge/generate-qwen','/api/bridge/package') else research.display_copy(obj)
            return super().send(payload, *args, **kwargs)

        def do_GET(self):
            if urlparse(self.path).path == '/oauth/callback':
                return self.send({'error':'Подключения выключены.'},403)
            return super().do_GET()

        def do_POST(self):
            path = urlparse(self.path).path
            if path not in ('/api/research', '/api/vector/growth', '/api/vector/seo', '/api/vector/ai', '/api/chat/message', '/api/bridge/build', '/api/bridge/generate-qwen', '/api/bridge/import', '/api/analysis/build', '/api/analysis/import', '/api/analysis/review', '/api/decision', '/api/decision/create', '/api/personal', '/api/lifecycle', '/api/autosave',
                            '/api/approval-plan/preview', '/api/approval-plan/commit'):
                return self.send({'error':'Действие недоступно в текущей конфигурации.'},403)
            return super().do_POST()

    class PreviewServer(app.ThreadingHTTPServer):
        request_queue_size = 64

    origin = f'http://127.0.0.1:{args.port}'
    with PreviewServer(('127.0.0.1',args.port),PreviewHandler) as server:
        server.workspace = app.Workspace(CLIENT,profile['runtimeState'],origin)
        if not result_model.stored(server.workspace)['version']:
            metrics = [
                {'id':'metric-demo-inquiries','name':'Визиты с обращением','baseline':2,'target':3},
                {'id':'metric-demo-materials','name':'Визиты со скачиванием','baseline':1,'target':2},
            ]
            for metric in metrics:
                metric.update(unit='визиты', baselinePeriod='Исходный срез контактов · 16–29 ноября 2026',
                              targetPeriod='Сопоставимое 14-дневное окно после изменений',
                              source='Выгрузка страниц входа', kind='result')
            result_model.save(server.workspace,{'version':0,'data':{
                'businessType':'b2b','resultDefinition':'Понятный маршрут к обращению или материалу',
                'metrics':metrics}},app.Conflict,app.now)
        vector_data.provision(server.workspace, CLIENT / PLAN, app.extract_plan, app.now)
        prepare_seo(server.workspace, app.now)
        server.origin, server.csrf, server.session = origin,secrets.token_urlsafe(32),secrets.token_urlsafe(32)
        print(origin,flush=True)
        server.serve_forever()
