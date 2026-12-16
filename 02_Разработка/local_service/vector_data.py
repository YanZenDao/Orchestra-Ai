"""Coherent, invented data for the Vector profile. No external sources are read."""
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path

import native_plan
import research_pilot

PERIODS = (
    ('16–29 ноября 2026', '2026-11-16', 37, 25, 144, 3180,
     [9, 11, 12, 10, 14, 9, 10, 12, 14, 12, 13, 16, 11, 13],
     [[1, 4, 6, 8, 10, 11, 13], [0, 3, 5, 6, 8, 9, 10, 12, 13],
      [0, 1, 2, 4, 5, 6, 7, 8, 9, 11, 12, 13]]),
    ('30 ноября — 12 декабря 2026', '2026-11-30', 48, 34, 178, 3520,
     [12, 15, 13, 16, 16, 18, 14, 13, 17, 14, 19, 15, 18],
     [[0, 1, 3, 4, 5, 6, 8, 10, 11, 12], [0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12],
      [0, 0, 1, 2, 3, 4, 5, 5, 6, 8, 8, 9, 10, 11, 12]]),
)

CONTACT_GOALS = ('Заявка', 'Клик по телефону', 'Переход в мессенджер', 'Клик по почте')
OTHER_GOALS = ('Скачивание', 'Поиск по сайту')
GOALS = (*CONTACT_GOALS, *OTHER_GOALS)

# Indexes of the existing contact visits. A visit can have several contact events.
CONTACT_VISITS = (
    ((0, 2, 4, 6), (1, 2, 5), (3, 4), (6,)),
    ((0, 3, 5, 7, 9), (1, 3, 4, 8), (2, 5, 9), (6, 7)),
)
LANDING_PAGES = [
    ('/service', 9, 11, '19%', 3.2, '2:14'),
    ('/guides/selection', 7, 9, '17%', 2.8, '2:47'),
    ('/catalog/controllers', 5, 6, '20%', 3.5, '2:19'),
    ('/catalog/sensors', 4, 5, '25%', 2.9, '2:06'),
    ('/projects', 3, 4, '14%', 3.4, '2:24'),
    ('/documents', 3, 3, '18%', 2.3, '1:37'),
]

SEO_MAP = [
    ['/catalog', 'Системы контроля оборудования', 'Системы контроля оборудования | Вектор',
     'Подбор систем контроля под условия работы. Сравнение моделей, характеристики и консультация.',
     'Добавить таблицу подбора по условиям работы и связать категории с руководством.'],
    ['/service', 'Диагностика и сервис оборудования', 'Диагностика оборудования и сервис | Вектор',
     'Условия диагностики, этапы сервиса и форма обращения к инженеру.',
     'Описать этапы диагностики, документы для обращения и варианты обслуживания.'],
    ['/guides/selection', 'Как подобрать систему контроля', 'Как подобрать систему контроля для оборудования',
     'Практическое руководство по условиям эксплуатации, параметрам систем и подготовке запроса.',
     'Раскрыть три сценария выбора и дать ссылки на подходящие категории.'],
]

SEMANTICS = [
    ['системы контроля оборудования', 'Каталог', 11, 8, 460, '/catalog'],
    ['диагностика оборудования сервис', 'Сервис', 9, 7, 280, '/service'],
    ['как подобрать систему контроля', 'Информационный', 21, 14, 170, '/guides/selection'],
    ['система контроля для спецтехники', 'Каталог', 17, 15, 220, '/catalog'],
    ['техническое обслуживание систем контроля', 'Сервис', 13, 11, 130, '/service'],
    ['характеристики систем контроля', 'Информационный', 27, 24, 80, '/guides/selection'],
    ['подбор систем контроля', 'Каталог', 5, 4, 310, '/catalog'],
    ['ремонт систем контроля оборудования', 'Сервис', 8, 6, 210, '/service'],
    ['проверка систем контроля', 'Сервис', 7, 5, 195, '/service'],
    ['контроллеры для спецтехники', 'Каталог', 6, 3, 240, '/catalog/controllers'],
    ['датчики для систем контроля', 'Каталог', 10, 9, 180, '/catalog/sensors'],
    ['подключение датчиков контроля', 'Информационный', 12, 10, 95, '/guides/selection'],
    ['обслуживание контроллеров', 'Сервис', 14, 8, 120, '/service'],
    ['диагностика датчиков оборудования', 'Сервис', 9, 10, 155, '/service'],
]

def percent(part, total):
    return f'{part/total*100:.2f}'.rstrip('0').rstrip('.').replace('.', ',')+'%'

def reports():
    periods = []
    for index, (period, start, direct, external, clicks, impressions, daily_visits, events) in enumerate(PERIODS):
        search = sum(daily_visits)
        total = search + direct + external
        dates = [(date.fromisoformat(start)+timedelta(days=i)).isoformat() for i in range(len(daily_visits))]
        contact_days, *other_events = events
        goal_events = [[contact_days[visit] for visit in indexes] for indexes in CONTACT_VISITS[index]] + other_events
        daily_goals = [Counter(event) for event in goal_events]
        goal_rates = [[label, round(100*len(event)/search,2)] for label,event in zip(GOALS,goal_events)]
        rates = [[label, [[day, round(100*counts[i]/visits, 2)] for i, (day, visits) in enumerate(zip(dates, daily_visits))]]
                 for label, counts in zip(GOALS, daily_goals)]
        visit_series = list(zip(dates, daily_visits))
        catalog_rows = research_pilot.rows('search')
        pages = [[item['url'], item['visits'] + [10, 8, 6, 3][rank] * index,
                  item['inquiries'] + [1, 1, 1, 0][rank] * index,
                  '%s%%' % (item['bounce']-index), item['depth'], item['time']]
                 for rank, item in enumerate(catalog_rows)]
        pages.extend([url, (before,after)[index], 0, bounce, depth, time]
                     for url,before,after,bounce,depth,time in LANDING_PAGES)
        pages.sort(key=lambda row: (-row[1], row[0]))
        positions = sorted([[item[0], item[2+index], item[5]] for item in SEMANTICS],
                           key=lambda row: (row[1], row[0]))
        top10 = sum(row[1] <= 10 for row in positions)
        sections = {}

        def add(key, title, labels, rows, unit='', note=''):
            sections[key] = dict(title=title, labels=labels, rows=rows, unit=unit,
                                 note=note)

        add('traffic', 'Трафик и источники', ['Источник', 'Визиты'],
            [['Поиск', search], ['Прямые визиты', direct], ['Сайты, соцсети и мессенджеры', external]],
            'визитов',
            f'Всего {total} визитов.')
        add('pages', 'Страницы и поведение', ['Страница входа', 'Поисковые визиты', 'Визиты с обращением', 'Отказы', 'Глубина', 'Время'],
            pages, 'визитов', note='Сегмент — переходы из поисковых систем. Визит с любым контактным действием учитывается один раз.')
        add('audience', 'Аудитория', ['Сегмент', 'Визиты'],
            [['Мобильные', 94+26*index], ['Компьютеры', total-101-26*index], ['Планшеты', 7]],
            'визитов', note='Визиты по типу устройства, все источники.')
        add('goals', 'Обращения и действия', ['Цель', 'Целевые визиты', 'Доля поиска'],
            [[label,len(event),percent(len(event),search)] for label,event in zip(GOALS,goal_events)],
            'визитов', note='Заявка — отправка формы. Клики по телефону и почте и переход в мессенджер фиксируют действия на сайте. Один визит может соответствовать нескольким целям. Доли рассчитаны от поисковых визитов.')
        sections['traffic']['daily'] = dict(labels=['Дата','Поисковые визиты'],rows=visit_series)
        sections['goals']['daily'] = dict(labels=['Дата','Поисковые визиты',*GOALS],
            rows=[[day,visits,*[percent(counts[i],visits) for counts in daily_goals]]
                  for i,(day,visits) in enumerate(zip(dates,daily_visits))])
        add('queries', 'Поисковые запросы', ['Запрос', 'Клики'],
            [[item[0], count+index*growth] for item,count,growth in
             zip(SEMANTICS[:3], (44,32,15), (10,9,6))]+[['Остальные запросы', clicks-91-25*index]],
            'кликов', note='Клики из поисковой выдачи и визиты на сайт — разные показатели.')
        add('webmaster', 'Яндекс Вебмастер', ['Группа страниц', 'Показы', 'Клики'],
            [['Каталог', 1620+170*index, 84+18*index], ['Сервис', 980+110*index, 42+10*index],
             ['Материалы', impressions-2600-280*index, clicks-126-28*index]],
            'показов', note=f'Всего {impressions} показов и {clicks} кликов за выбранный период.')
        add('positions', 'Позиции и семантика', ['Запрос', 'Позиция', 'Целевая страница'],
            positions,
            'место', note=f'В ТОП-10 {top10} из {len(positions)} целевых запросов. Для позиции меньшее значение лучше.')
        add('direct', 'Прогноз Яндекс Директа', ['Группа', 'Прогноз кликов', 'Бюджет, ₽'],
            [['Системы контроля', 110+15*index, 24500+3000*index], ['Диагностика', 67+9*index, 13400+1800*index]],
            'кликов', note='Модель потенциального запуска. Показаны плановые клики и бюджет.')
        add('exports', 'Все выгрузки', ['Отчёт', 'Источник', 'Период'],
            [[name, source, period] for name,source in (
                ('Источники и страницы входа', 'Яндекс Метрика'),
                ('Целевые визиты по событиям', 'Яндекс Метрика'),
                ('Запросы и клики', 'Яндекс Вебмастер'),
                ('Позиции по семантике', 'Топвизор'))],
            note='Реестр срезов, на которых основаны отчёты кабинета.')
        add('quality', 'Качество данных', ['Набор', 'Готовность', 'Условие'],
            [['Источники, страницы и устройства', 'Доступен', 'Сходятся итоги посещаемости'],
             ['Целевые визиты по каталогу', 'Нужна детализация', 'Для оценки фильтра нужен разрез по действиям'],
             ['Органические позиции', 'Доступен', 'Одинаковые регион и поисковая система'],
             ['Маршруты после входа', 'Нужен отдельный отчёт', 'Срез страниц входа без цепочек переходов']],
            note='Проверяйте применимость данных перед сравнением и замером.')
        summary = [
            dict(id='traffic', title='Трафик по источникам', href='analytics/traffic', view='bars',
                 value=total, unit='визитов', rows=sections['traffic']['rows']),
            dict(id='search', title='Динамика поисковых визитов', href='analytics/traffic?view=trend', view='line',
                 value=search, unit='поисковых визитов', rows=visit_series),
            dict(id='conversion', title='Целевые конверсии', href='analytics/goals', view='bars',
                 unit='%', groups=[['Обращения',goal_rates[:len(CONTACT_GOALS)]],
                                   ['Другие действия',goal_rates[len(CONTACT_GOALS):]]],
                 note=f'Доля от {search} поисковых визитов за период.'),
            dict(id='conversion-trend', title='Динамика конверсий', href='analytics/goals?view=trend', view='lines',
                 unit='%', rows=rates[:len(CONTACT_GOALS)], note='Доля поисковых визитов за день.'),
            dict(id='behavior', title='Страницы входа', href='analytics/pages', view='bars',
                 unit='визитов', rows=pages[:10], note='Топ-10 страниц по поисковым визитам.'),
            dict(id='positions', title='Топ позиций по целевым запросам', href='analytics/positions', view='table',
                 rows=[row[:2] for row in positions[:10]], headers=['Запрос','Позиция'],
                 note=f'{top10} из {len(positions)} запросов в топ-10 выдачи. Показаны 10 лучших позиций.'),
        ]
        periods.append(dict(label=period, summary=summary, sections=sections))
    return dict(periods=periods, semantics=SEMANTICS, seoMap=SEO_MAP)

CASES = (
    dict(key='seo-titles', title='Уточнить заголовки каталога', direction='SEO', section='positions',
         url='/catalog', segment='yandex_moscow', scope='Обновили Title и H1 страниц каталога по целевым кластерам.',
         goal='Увеличить видимость приоритетных запросов.', rationale='Приоритетные кластеры занимали позиции 11–20 и вели на подходящие страницы.',
         brief='Сопоставить кластер и URL. Изменить уникальные Title и H1. Проверить индексацию и сверить позиции по тому же списку запросов и региону.',
         metric='Запросы в ТОП-10', kind='count', baseline=5, target=10, visits=0,
         released='2026-11-24', start='2026-11-25', end='2026-12-08', due='2026-12-09',
         basePeriod='11–24 ноября 2026', fact=8, source='Позиции каталога · Яндекс, Москва'),
    dict(key='content-guide', title='Добавить руководство по подбору оборудования', direction='Контент', section='goals',
         url='/guides/selection', segment='search', scope='Добавили инструкцию по выбору с карточками оборудования и ссылками в каталог.',
         goal='Увеличить переходы из руководства в каталог.', rationale='Читатели ищут сравнение вариантов и переходят к моделям из контента.',
         brief='Разместить сравнение трёх сценариев выбора. Добавить ссылки на подходящие категории. Настроить цель на переход к каталогу и проверить её на мобильном.',
         metric='Визиты с переходом в каталог', kind='ratio', baseline=6, target=11, visits=61,
         released='2026-11-25', start='2026-11-26', end='2026-12-09', due='2026-12-10',
         basePeriod='12–25 ноября 2026', observedVisits=73, source='Страницы входа · Руководство по подбору'),
    dict(key='ux-filter', title='Упростить фильтр каталога на мобильных', direction='UX', section='audience',
         url='/catalog', segment='mobile', scope='Закрепили кнопку фильтра, добавили число результатов и сброс выбранных параметров.',
         goal='Помочь посетителю открыть подходящую карточку с мобильного.', rationale='Мобильные визиты дают основной объём, а фильтр был доступен после прокрутки.',
         brief='Открывать фильтр с сохранёнными значениями. Обновлять число результатов после выбора. Проверить клавиатурное управление и фиксацию перехода к карточке.',
         metric='Визиты с открытием карточки', kind='ratio', baseline=12, target=18, visits=66,
         released='2026-12-05', start='2026-12-06', end='2026-12-19', due='2026-12-20',
         basePeriod='22 ноября — 5 декабря 2026', source='Мобильные визиты · Каталог'),
)

def provision(ws, plan, extract, now):
    """Populate only this Vector instance. A completed provision never overrides user edits."""
    if ws.setting('vectorOverviewCasesV1'):
        return
    year = next(item for item in extract(ws.root)['years'] if str(item['year']) == '2026')
    rows = {task['title']: task for task in year['tasks']}
    seq = max(int(task['sequence']) for task in rows.values())
    row = max(task['row'] for task in rows.values())
    values = {}
    for case in CASES:
        if case['title'] in rows:
            continue
        row += 1
        seq += 1
        for col, value in zip('ABCDF', (seq, case['title'], 'Реализовано', case['direction'], case['scope'])):
            values[f'{col}{row}'] = value
    if values:
        pending = Path(str(plan)+'.pending')
        pending.write_bytes(native_plan.patch(plan.read_bytes(), '2026', values))
        pending.replace(plan)
    rows = {task['title']: task for item in extract(ws.root)['years'] for task in item['tasks']}
    stamp = now()
    with ws.db() as conn:
        for case in CASES:
            deliver(conn, case, rows[case['title']], stamp)
        bank = {'id':'d-vector-bank-journey','title':'Сравнить сценарии перехода из статьи',
                'direction':'Контент','scope':'Сравнить переходы в каталог из трёх материалов о подборе.',
                'problem':'Известен общий объём переходов, вклад отдельных материалов не оценён.',
                'goal':'Найти материалы, которые поддерживают переход к выбору модели.',
                'priority':'P2','analyticsSections':['pages','goals'],'planTasks':[],'planTaskIds':[]}
        conn.execute('INSERT OR IGNORE INTO decisions(id,data,updated) VALUES(?,?,?)',
                     (bank['id'], json.dumps(bank, ensure_ascii=False), stamp))
        conn.execute('INSERT INTO kv VALUES(?,?)', ('vectorOverviewCasesV1', 'true'))

def deliver(conn, case, task, stamp):
    identifier = 'd-vector-'+case['key']
    if conn.execute('SELECT 1 FROM decisions WHERE id=?', (identifier,)).fetchone():
        return
    release = {key:case[key] for key in ('url','segment','baseline','basePeriod','target','visits','start','end','due','metric','kind')}
    release.update(date=case['released'], proof='Изменения сверены с ТЗ и опубликованы.')
    checks = []
    stage = 'Тест'
    if 'fact' in case or 'observedVisits' in case:
        check = dict(case='import', asOf=case['due'], at=case['due']+'T09:00:00+03:00', start=case['start'],
                     end=case['end'], source=case['source'])
        if 'fact' in case:
            check.update(fact=case['fact'], status='Прогноз не достигнут',
                         next='Сверить запросы вне ТОП-10 и уточнить соответствие посадочных интенту.')
            stage = 'На проработке'
        else:
            check.update(visits=case['observedVisits'], status='Недостаточно данных',
                         next='Обновить выгрузку визитов с переходом в каталог за это же окно.')
        checks.append(check)
    decision = {key:case[key] for key in ('title','direction','scope','goal','rationale')}
    decision.update(id=identifier, kpi=case['metric'], forecast=f'{case["baseline"]} → {case["target"]} за 14 дней',
                    priority='P2', clientDecision='Согласовано', lifecycleStage=stage,
                    planTasks=[task], planTaskIds=[task['id']], analyticsSections=[case['section']])
    detail = dict(materials=[], briefs=[], testing={'state':'Тестирование','target':str(case['target'])},
                  pilotDelivery=dict(brief=case['brief'], handoff=dict(taskId=task['id'], assignee='Команда проекта'),
                                     release=release, checks=checks))
    conn.execute('INSERT INTO decisions(id,data,stage,updated) VALUES(?,?,?,?)',
                 (identifier, json.dumps(decision, ensure_ascii=False), 'Замер результата', stamp))
    conn.execute('INSERT INTO entity_details(kind,entity,data,version,updated) VALUES(?,?,?,?,?)',
                 ('decision', identifier, json.dumps(detail, ensure_ascii=False), 1, stamp))
