"""Deterministic research workflow for the isolated Orchestra UI pilot."""
import re
import secrets

import entity_details as fields
import research_brief

MODES = {
    'discovery': 'Найти точки роста', 'object': 'Аудит страницы', 'goal': 'Повышение конверсии',
    'traffic': 'Рост трафика', 'engagement': 'Повышение вовлечённости', 'brand': 'Развитие бренда',
    'product': 'Представление продукции', 'competitors': 'Анализ конкурентов', 'custom': 'Своё исследование',
}
GUIDES = {
    'traffic': {
        'title': 'Где можно нарастить трафик',
        'task': 'Сравни страницы входа по визитам. Определи, какие посадочные стоит проверить на потенциал роста, и укажи, какие данные нужны для оценки.',
        'basis': 'Страницы входа и число визитов выбранного сегмента.',
        'needs': 'Для оценки потенциала нужны поисковые запросы, показы и позиции по этим страницам за сопоставимый период.',
        'usesSegment': True,
    },
    'engagement': {
        'title': 'Где посетители теряют интерес',
        'task': 'Сравни отказы, глубину и время визита по страницам входа. Укажи, где стоит дополнительно проверить пользовательский путь.',
        'basis': 'Отказы, глубина и время визита по страницам входа.',
        'needs': 'Чтобы понять, почему посетители уходят, проверяем маршрут после входа и действия на странице по устройствам.',
        'usesSegment': True,
    },
    'brand': {
        'title': 'Какие доказательства усилят бренд',
        'task': 'Проверь, как сайт объясняет специализацию и подтверждает опыт компании. Найди, какие кейсы и доказательства стоит показать целевой аудитории.',
        'basis': 'Осмотр основных страниц сайта.',
        'needs': 'Для выводов о восприятии бренда нужны материалы компании, целевая аудитория и данные от клиентов.',
    },
    'product': {
        'title': 'Как понятнее представить продукцию',
        'task': 'Проверь, хватает ли посетителю характеристик, примеров применения и документов для выбора и сравнения продукции.',
        'basis': 'Осмотр каталога и доступных карточек.',
        'needs': 'Для предметной проверки нужны актуальные характеристики, паспорта продукции и примеры применения.',
    },
    'competitors': {
        'title': 'Какие решения используют конкуренты',
        'task': 'Сравни однотипные страницы конкурентов. Найди, какие элементы и предложения стоит проверить на нашем сайте, и укажи границы сравнения.',
        'basis': 'Подготовленные наблюдения по страницам контактов пяти компаний.',
        'needs': 'Для сравнения по другому разделу сайта нужны адреса однотипных страниц и задача посетителя.',
    },
}
GOALS = {'inquiries': 'Обращения', 'materials': 'Скачивание материалов'}
PAGES = {'home': ('Главная', '/'), 'contacts': ('Контакты', '/contacts'),
         'catalog': ('Каталог', '/catalog'), 'about': ('О компании', '/about')}
PERIOD = '16–29 ноября 2026'
SEGMENTS = {'search': 'Визиты из поиска', 'external': 'Визиты из внешних каналов'}
CHANNELS = {'search': ['Поисковые системы'],
            'external': ['Поисковые системы', 'Ссылки с сайтов', 'Мессенджеры', 'Соцсети']}
# Visits, bounce percentage, depth, time, inquiries, downloads. All figures are invented.
METRICS = {
    'search': {'home': (58, 12, 3.5, '2:41', 4, 3), 'contacts': (37, 16, 2.4, '1:26', 2, 1),
               'catalog': (29, 21, 4.1, '3:12', 1, 5), 'about': (11, 18, 2.8, '2:03', 0, 0)},
    'external': {'home': (80, 14, 3.3, '2:34', 5, 4), 'contacts': (49, 18, 2.3, '1:20', 3, 2),
                 'catalog': (59, 20, 3.8, '2:55', 3, 9), 'about': (22, 16, 2.9, '2:04', 1, 1)},
}
OBSERVATIONS = {
    'home': 'На первом экране есть общий заголовок и ссылка в каталог. Отраслевые примеры находятся ниже.',
    'contacts': 'На мобильной версии первыми видны реквизиты снабжения. Подбор оборудования и сервис находятся ниже.',
    'catalog': 'Посетитель видит список изделий. Техническую документацию нужно искать внутри карточек.',
    'about': 'У раздела есть описание компании. Примеры применения оборудования находятся в каталоге.',
}
COMPETITORS = [
    ('Орион', 'У каждой карточки отдела есть название задачи и прямой номер.'),
    ('Спектр', 'Форма сохраняет тему обращения при переходе из карточки отдела.'),
    ('Волна', 'Презентация оборудования открывается из блока подбора.'),
    ('Маяк', 'Сервис вынесен отдельным пунктом перед общими реквизитами.'),
    ('Меридиан', 'На контактах есть краткое пояснение, какой отдел отвечает за каждый тип запроса.'),
]
SOURCES = {'report': 'Учебная выгрузка страниц входа', 'review': 'Учебный аудит сайта',
           'comparison': 'Учебное сравнение пяти компаний'}
BRANCHES = {
    'routing': {'title': 'Выбор отдела по задаче', 'page': 'contacts', 'kind': 'Доработка страницы',
                'why': 'Посетитель должен найти нужный номер среди реквизитов. Два учебных аналога подписывают назначение отдела и показывают его контакт рядом.',
                'change': 'Перед реквизитами добавить три входа: подбор, сервис, снабжение. После выбора показывать прямой номер и форму с выбранной темой.',
                'hypothesis': 'Если выбор задачи станет доступен первым, больше обращений будут направлены в подходящий отдел.',
                'measure': 'Доля обращений, направленных в подходящий отдел. Отдельно — события выбора, звонка и отправки.',
                'sources': ['review', 'comparison'],
                'preview': {'Подобрать оборудование': 'Откроется номер отдела продаж и форма с темой «Подбор».',
                            'Получить сервис': 'Откроется контакт сервиса и форма с темой «Сервис».',
                            'Вопрос снабжения': 'Откроются контакты отдела снабжения.'}},
    'presentation': {'title': 'Презентация рядом с подбором', 'page': 'contacts', 'kind': 'Доработка страницы',
                     'why': 'Презентация лежит в разделе документов. В учебном примере «Волна» её можно открыть прямо рядом с подбором.',
                     'change': 'Показать актуальную презентацию рядом с входом в подбор. Подписать, что читатель найдёт внутри.',
                     'hypothesis': 'Если релевантный материал виден там, где человек выбирает оборудование, больше посетителей откроют его до обращения.',
                     'measure': 'Визиты с открытием конкретной презентации и обращения после её просмотра.',
                     'sources': ['review', 'comparison']},
    'overview-proof': {'title': 'Кейс рядом с входом в каталог', 'page': 'home', 'kind': 'Доработка страницы',
                       'why': 'Посетитель видит общий оффер, а подходящий пример использования приходится искать ниже.',
                       'change': 'Показать один кейс применения рядом с переходом в соответствующий раздел каталога.',
                       'hypothesis': 'Конкретный пример поможет посетителю раньше определить, подходит ли продукт для его задачи.',
                       'measure': 'Переходы к кейсу, в каталог и к целевому обращению.', 'sources': ['review']},
    'catalog-docs': {'title': 'Документы рядом с карточкой изделия', 'page': 'catalog', 'kind': 'Доработка страницы',
                     'why': 'Посетителю приходится открывать карточки, чтобы найти документ для сравнения.',
                     'change': 'Добавить на одну категорию прямые ссылки на актуальные паспорта изделий.',
                     'hypothesis': 'Доступ к документу на шаге выбора упростит техническое сравнение.',
                     'measure': 'Доля визитов с открытием паспорта и переходом в карточку изделия.', 'sources': ['review']},
    'about-cases': {'title': 'Связать опыт с кейсом', 'page': 'about', 'kind': 'Доработка страницы',
                    'why': 'Описание компании говорит об опыте, а посетителю нужен конкретный пример.',
                    'change': 'Показать один проверенный пример из каталога рядом с тезисом об опыте.',
                    'hypothesis': 'Подтверждённый кейс поможет оценить применимость предложения.',
                    'measure': 'Переходы к выбранному кейсу и последующее целевое действие.', 'sources': ['review']},
}
MATERIALS = {'brief': 'ТЗ', 'concept': 'Концепт', 'presentation': 'План презентации'}
QUESTIONS = {'conversion': 'Какая доля целевых визитов?', 'path': 'Куда переходят дальше?',
             'competitors': 'Что предлагают конкуренты?', 'free': 'Другой вопрос'}

# Earlier Vector records retain their original text on disk.
DISPLAY_COPY = {
    'Учебная выгрузка': 'Выгрузка',
    'учебной выгрузке': 'выгрузке',
    'Учебный осмотр': 'Осмотр',
    'Учебное сравнение': 'Сравнение',
    'учебных аналога': 'аналога',
    'в учебном примере «Волна»': 'на сайте «Волна»',
    'В учебном примере «Волна»': 'На сайте «Волна»',
    'Учебные аналоги': 'Примеры конкурентов',
    'Учебный ответ': 'Результат сравнения',
    'Расчёт по учебным данным': 'Расчёт по выгрузке',
    'Учебный черновик': 'Черновик',
    'Учебное исследование': 'Исследование',
    'в учебном исследовании': 'в исследовании',
    'Учебный релиз и приёмка': 'Релиз и приёмка',
    'Учебный релиз зафиксирован': 'Релиз зафиксирован',
    'Учебное ТЗ': 'ТЗ',
    'учебное ТЗ': 'ТЗ',
    'мероприятие учебного решения': 'мероприятие решения',
    'Для этого учебного кейса': 'Для этого решения',
    'Для учебного замера': 'Для замера',
    'учебный срез': 'отчёт',
    'на учебном срезе': 'по контрольному срезу',
    'Учебный срез': 'Исходный срез',
    'учебный объём для прохождения замера': 'объём работ и условия замера',
    'для учебного плана': 'для плана',
    'Учебная приёмка': 'Приёмка',
    'Учебный клиент': 'Клиент',
    'Учебный разработчик': 'Разработчик проекта',
    'Учебный план': 'План развития',
    'Учебный пример': 'Проверка ключевых маршрутов',
}


def display_copy(obj):
    if isinstance(obj, dict):
        return {key: display_copy(value) for key,value in obj.items()}
    if isinstance(obj, list):
        return [display_copy(value) for value in obj]
    if isinstance(obj, str):
        for before, after in DISPLAY_COPY.items():
            if before in obj:
                obj=obj.replace(before,after)
    return obj


def choices():
    from vector_data import SEMANTICS

    return {'modes': MODES, 'guides': GUIDES, 'goals': GOALS, 'pages': {k: v[0] for k, v in PAGES.items()},
            'segments': SEGMENTS, 'channels': CHANNELS, 'period': PERIOD, 'sources': SOURCES,
            'materials': MATERIALS, 'questions': QUESTIONS,
            'brief': research_brief.catalog(SEMANTICS),
            'conversion':{'goals':CONVERSION_GOALS,'sorts':CONVERSION_SORTS,'datasets':CONVERSION_DATASETS}}


def choice(value, options, label):
    if not isinstance(value, str) or value not in options:
        raise ValueError(f'Выберите {label} из списка.')
    return value


def rows(segment):
    ordered = sorted(METRICS[segment].items(), key=lambda item: -item[1][0])
    result = []
    for rank, (key, values) in enumerate(ordered, 1):
        visits, bounce, depth, time, inquiries, materials = values
        result.append({'id': key, 'name': PAGES[key][0], 'url': PAGES[key][1], 'rank': rank, 'visits': visits,
                       'bounce': bounce, 'depth': depth, 'time': time, 'inquiries': inquiries, 'materials': materials})
    return result


CONVERSION_GOALS = {'form':'Заявка', **GOALS}
CONVERSION_SORTS = {'rate':'По доле целевых визитов', 'count':'По числу целевых визитов'}
CONVERSION_DATASETS = {'project':'Срез проекта в пилоте', 'demo':'Демонстрационные данные с заявками'}
# Explicitly synthetic visits with submitted forms for the runnable example.
DEMO_FORM_VISITS = {
    'search': {'home':2, 'contacts':2, 'catalog':1, 'about':0},
    'external': {'home':2, 'contacts':3, 'catalog':1, 'about':1},
}


def propose_conversion(task):
    """Recognize only the supported ranking request and leave ambiguity visible."""
    prompt = task.casefold()
    limit = re.search(r'(?<!\w)(?:топ|top)[\s\-‑–]*(\d{1,2})(?!\d)',prompt)
    if not limit or not 1 <= int(limit[1]) <= 20 or 'страниц' not in prompt:
        return None
    goal_matches = [key for key,phrase in (('form','заявк'),('inquiries','обращен'),('materials','скачиван')) if phrase in prompt]
    goal = goal_matches[0] if len(goal_matches)==1 else None
    rate = any(word in prompt for word in ('конверси','по доле','по процент'))
    count = any(word in prompt for word in ('по количеству','по числу'))
    sort = ('rate' if rate else 'count') if rate != count else None
    return {'goal':goal,'sort':sort,'limit':int(limit[1]),'dataset':'project'}


def validate_conversion(plan, draft):
    if not isinstance(plan,dict):
        raise ValueError('Проверьте параметры расчёта.')
    goal = plan.get('goal')
    sort = plan.get('sort')
    if goal or not draft:
        choice(goal,CONVERSION_GOALS,'цель для расчёта')
    if sort or not draft:
        choice(sort,CONVERSION_SORTS,'способ сортировки')
    limit = plan.get('limit')
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError('Укажите лимит от 1 до 20 страниц.')
    dataset = choice(plan.get('dataset'),CONVERSION_DATASETS,'набор данных')
    return {'goal':goal,'sort':sort,'limit':limit,'dataset':dataset}


def conversion_result(record):
    plan = record['conversionPlan']
    brief = record['brief']
    metrika = brief['sources'].get('metrika')
    segment = research_brief.metrika_segment(brief,record['segment']) if metrika else None
    context = {'period':record['period'],'channels':metrika.get('channels',[]) if metrika else []}
    goal = plan['goal']
    if not segment or (plan['dataset']=='project' and goal=='form'):
        missing = 'визиты и визиты с отправкой формы «Заявка»' if goal=='form' else (
            'визиты и целевые визиты по цели «'+CONVERSION_GOALS[goal]+'»')
        return {**context,'status':'needs_data','missing':missing}
    calculated = []
    for row in rows(segment):
        if not row['visits']:
            continue
        target = DEMO_FORM_VISITS[segment][row['id']] if goal=='form' else row[goal]
        calculated.append({'name':row['name'],'url':row['url'],'visits':row['visits'],
                           'target':target,'rate':target / row['visits'] * 100})
    sort_key = 'rate' if plan['sort']=='rate' else 'target'
    calculated.sort(key=lambda row:(-row[sort_key],-row['visits'],row['url']))
    return {**context,'status':'ready','rows':calculated[:plan['limit']]}


def audit_directions(record):
    brief, page = record['brief'], record['page']
    has_site = research_brief.available(brief,'site','interface',page)
    has_analogues = research_brief.available(brief,'competitors','routes',page)
    return {key:branch for key,branch in BRANCHES.items() if branch['page']==page and has_site
            and ('comparison' not in branch['sources'] or has_analogues)}


def detail(record):
    from vector_data import SEMANTICS

    result = {**record, 'rows': rows(record['segment']), 'observations': OBSERVATIONS, 'branches': BRANCHES}
    if record['mode'] == 'competitors':
        result['competitors'] = COMPETITORS
    if 'brief' in record:
        brief = record['brief']
        segment = research_brief.metrika_segment(brief,record['segment'])
        result['rows'] = rows(segment) if segment else []
        result['topvisor'] = research_brief.topvisor_result(brief,SEMANTICS)
        result['coverage'] = research_brief.coverage(brief,record['page'] if record['mode'] in ('object','competitors') else None,result['topvisor'])
        result['metrikaMetrics'] = [field for field in brief['sources'].get('metrika',{}).get('options',[])
                                    if research_brief.available(brief,'metrika',field,None)]
        if record['mode'] in ('custom','goal') and 'conversionPlan' not in record:
            result['conversionProposal'] = propose_conversion(record['task'])
        if record['mode']=='object':
            candidates = audit_directions(record)
            result['directionCount'] = len(candidates)
            result['branches'] = candidates if record.get('directionsOpened') else {}
            if research_brief.available(record['brief'],'competitors','routes',record['page']):
                result['competitors'] = COMPETITORS
    return result


def answer(record, page, topic):
    if record.get('brief') and record['mode']=='object':
        brief = record['brief']
        if topic=='conversion' and not all(research_brief.available(brief,'metrika',field,page) for field in ('visits',record['goal'])):
            return {'status':'Нужна выгрузка','text':'Для расчёта нужны визиты и выбранная цель по тем же каналам.','sources':[]}
        if topic=='competitors':
            if not research_brief.available(brief,'competitors','routes',page):
                return {'status':'Нужно сравнение','text':'Для этого аудита нужны наблюдения по однотипным страницам конкурентов.','sources':[]}
            return {'status':'Доступные наблюдения','text':'Сравниваем, как посетитель выбирает нужный отдел и находит способ связаться.',
                    'examples':COMPETITORS,'sources':['comparison']}
    if topic == 'free':
        return {'status': 'Сохранено для разбора', 'text': 'Уточнение сохранено в истории этого исследования.', 'sources': []}
    if topic == 'path':
        return {'status': 'Нужен срез', 'text': 'В учебной выгрузке есть только страницы входа. Для ответа нужен отчёт о следующем URL с тем же периодом и сегментом.', 'sources': ['report']}
    if topic == 'competitors':
        if page != 'contacts':
            return {'status': 'Нужен осмотр', 'text': 'Учебные аналоги собраны для страницы «Контакты». Для выбранной страницы требуется отдельное сравнение.', 'sources': ['review']}
        return {'status': 'Учебный ответ', 'text': 'По задаче контактов выделены два варианта для проработки: выбор отдела и доступ к презентации.',
                'examples': COMPETITORS, 'branches': ['routing', 'presentation'], 'sources': ['comparison']}
    segment = research_brief.metrika_segment(record['brief'],record['segment']) if 'brief' in record else record['segment']
    if segment is None:
        return {'status':'Нужна выгрузка','text':research_brief.METRIKA_SLICE_MISSING,'sources':[]}
    row = next(item for item in rows(segment) if item['id'] == page)
    goal = record['goal']
    target = row[goal]
    return {'status': 'Расчёт по учебным данным', 'target': target, 'visits': row['visits'],
            'rate': round(target * 100 / row['visits'], 2), 'goal': GOALS[goal], 'sources': ['report']}


def can_delete(record, records):
    record_id = record['id']
    return bool(record.get('archivedAt')) and not (
        any(record.get(key) for key in ('decisions','materials','fromResearch','fromDecision','revises'))
        or any(record_id in (item.get('fromResearch'),item.get('revises')) for item in records.values())
    )


def read(ws, identifier=None, decision_id=None):
    records = ws.setting('researchPilot', {})
    if decision_id:
        return {'links': [{'research': record['id'], 'branch': branch, 'title': record['title'],
                           'question': record.get('decisionOrigins', {}).get(branch)}
                          for record in records.values() for branch, decision in record['decisions'].items()
                          if decision == decision_id]}
    if identifier:
        if identifier not in records:
            raise ValueError('Учебное исследование не найдено.')
        stored = records[identifier]
        if stored.get('status')=='not_started':
            return {'item': stored}
        record = detail(stored)
        record['canDelete'] = can_delete(record,records)
        successor = next((other['id'] for other in reversed(list(records.values()))
                          if other.get('revises') == identifier and other.get('status')!='not_started'),None)
        if successor:
            record['revisedBy'] = successor
        return {'item': record}
    return {'items': list(reversed(list(records.values()))), 'choices': choices()}


def save(ws, obj, now, generated=None):
    action = obj.get('action')
    if action=='previewConversion':
        task = fields.text(obj,'task',3000,True)
        return {'proposal':propose_conversion(task)}
    with ws.lock:
        records = ws.setting('researchPilot', {})
        if action=='launch':
            stored = records.get(obj.get('id'))
            if not stored or stored.get('status')!='not_started' or stored.get('archivedAt'):
                raise ValueError('Запустить можно сохранённый бриф из активной истории.')
            obj = {**stored, 'draftId':stored['id']}
            action = 'create'
        if action in ('create','saveDraft'):
            draft = action=='saveDraft'
            mode = choice(obj.get('mode'), MODES, 'режим')
            draft_id = fields.text(obj,'draftId',100)
            if draft_id:
                existing = records.get(draft_id)
                if not existing or existing.get('status')!='not_started' or existing.get('archivedAt') or existing['mode']!=mode:
                    raise ValueError('Этот бриф уже запущен или недоступен. Откройте его из истории исследований.')
            page = choice(obj.get('page'), PAGES, 'страницу') if mode == 'object' else 'contacts'
            goal = choice(obj.get('goal'), GOALS, 'показатель') if mode == 'goal' else 'inquiries'
            segment = choice(obj.get('segment','search' if 'brief' in obj else None), SEGMENTS, 'сегмент')
            task = fields.text(obj, 'task', 3000)
            if not draft and not task:
                raise ValueError('Укажите цели и задачи в брифе исследования.')
            record = {'id': draft_id or 'r-' + secrets.token_hex(7), 'mode': mode, 'page': page, 'goal': goal,
                      'segment': segment, 'period': PERIOD, 'title': fields.text(obj, 'title', 120, True),
                      'task': task, 'at': now(), 'questions': [],
                      'materials': {}, 'decisions': {}}
            if obj.get('fromResearch'):
                parent = records.get(fields.text(obj,'fromResearch',100,True))
                if not parent or parent['mode']!='discovery' or parent.get('archivedAt') or parent.get('status')=='not_started' or mode!='object':
                    raise ValueError('Аудит нужно открыть из найденной страницы исходного исследования.')
                record['fromResearch'] = parent['id']
            if obj.get('revises'):
                previous = records.get(fields.text(obj,'revises',100,True))
                if not previous or previous['mode']!=mode or previous.get('archivedAt') or previous.get('status')=='not_started':
                    raise ValueError('Для обновления откройте бриф активного исследования.')
                for link in ('fromResearch','fromDecision'):
                    if previous.get(link):
                        record[link] = previous[link]
                record['revises'] = previous['id']
            if obj.get('fromDecision'):
                decision_id = fields.text(obj, 'fromDecision', 100, True)
                checks = fields.get(ws, 'decision', decision_id).get('pilotDelivery', {}).get('checks', [])
                if not any('fact' in check for check in checks):
                    raise ValueError('У исходного решения ещё нет сохранённого замера.')
                record['fromDecision'] = decision_id
            if 'brief' in obj:
                from vector_data import SEMANTICS

                record['brief'] = research_brief.selection(mode,obj['brief'],segment,SEMANTICS,draft=draft)
            elif draft or mode=='custom':
                raise ValueError('Передайте бриф исследования.')
            if mode in ('custom','goal'):
                if obj.get('conversionPlan') is not None:
                    record['conversionPlan'] = validate_conversion(obj['conversionPlan'],draft)
                    if 'brief' not in record:
                        raise ValueError('Передайте бриф исследования.')
                    if not draft:
                        record['conversionResult'] = conversion_result(record)
                elif not draft and propose_conversion(task):
                    raise ValueError('Перед запуском проверьте параметры в блоке «Что проверим» в брифе.')
            if draft:
                record['status'] = 'not_started'
            records[record['id']] = record
        else:
            record = records.get(obj.get('id'))
            if record is None:
                raise ValueError('Учебное исследование не найдено.')
            if action=='delete':
                if obj.get('confirmed') is not True or not can_delete(record,records):
                    raise ValueError('Удаление доступно после подтверждения для архивной записи без связанных материалов, решений и исследований.')
                del records[record['id']]
                ws.set('researchPilot',records)
                return {'deleted':record['id']}
            if action in ('archive','restore'):
                if action=='archive' and not record.get('archivedAt'):
                    record['archivedAt'] = now()
                elif action=='restore':
                    record.pop('archivedAt',None)
                ws.set('researchPilot',records)
                return {'item': record if record.get('status')=='not_started' else detail(record)}
            if record.get('status')=='not_started':
                raise ValueError('Сначала запустите исследование из брифа.')
            if record.get('archivedAt'):
                raise ValueError('Для продолжения восстановите исследование из архива.')
            if record['mode'] in GUIDES or record['mode']=='custom':
                raise ValueError('У этого сценария доступен результат с основаниями и планом проверки.')
            audit = record['mode']=='object' and 'brief' in record and not record.get('fromDecision')
            if action=='directions' and audit:
                if not audit_directions(record):
                    raise ValueError('Для проработки направлений нужно собрать основания.')
                record['directionsOpened'] = True
            elif action == 'ask':
                page = choice(obj.get('page'), PAGES, 'страницу')
                if audit and page != record['page']:
                    raise ValueError('Уточнение должно относиться к странице из брифа.')
                topic = choice(obj.get('topic'), QUESTIONS, 'уточнение')
                text = fields.text(obj, 'question', 600, True) if topic == 'free' else QUESTIONS[topic]
                record['questions'].append({'id': 'q-' + secrets.token_hex(5), 'page': page, 'text': text,
                                            'answer': answer(record, page, topic)})
            elif action in ('material', 'decision'):
                allowed = BRANCHES
                if audit:
                    if not record.get('directionsOpened'):
                        raise ValueError('Сначала откройте направления в результате аудита.')
                    allowed = audit_directions(record)
                branch_id = choice(obj.get('branch'), allowed, 'вариант')
                branch = BRANCHES[branch_id]
                origin = next((q['id'] for q in record['questions'] if q['id'] == obj.get('question')
                               and branch_id in q['answer'].get('branches', [])), None)
                if action == 'material':
                    kind = choice(obj.get('kind'), MATERIALS, 'материал')
                    record['materials'].setdefault(branch_id, {}).setdefault(kind, {'at': now(), 'status': 'Учебный черновик', 'question': origin})
                elif branch_id not in record['decisions']:
                    draft=generated or {}
                    result = ws.create_decision({'title': draft.get('title',branch['title']), 'direction': 'Конверсия и обращения',
                                                 'problem': branch['why'], 'scope': draft.get('body',branch['change']), 'goal': GOALS[record['goal']],
                                                 'forecast': branch['hypothesis'], 'kpi': branch['measure']})
                    record['decisions'][branch_id] = result['decision']['id']
                    if origin:
                        record.setdefault('decisionOrigins', {})[branch_id] = origin
            else:
                raise ValueError('Это действие не поддерживается в учебном исследовании.')
        ws.set('researchPilot', records)
        return {'item': record if record.get('status')=='not_started' else detail(record)}
