"""Research brief catalog, scenario scope and coverage for the Vector pilot."""

TRAFFIC_CHANNELS = {
    'search': 'Поисковые системы', 'direct': 'Прямые заходы', 'referral': 'Ссылки с сайтов',
    'social': 'Социальные сети', 'messenger': 'Мессенджеры', 'paid': 'Реклама',
    'email': 'Рассылки', 'internal': 'Внутренние переходы',
}
SEGMENT_CHANNELS = {'search': ['search'], 'external': ['search','referral','social','messenger']}
PERIOD_ID = 'nov16-29'

SOURCES = {
    'metrika': {
        'label': 'Яндекс Метрика',
        'sections': {
            'Трафик': {'visits':'Визиты','visitors':'Посетители','views':'Просмотры'},
            'Вовлечённость': {'bounce':'Отказы','depth':'Глубина просмотра','time':'Время визита',
                              'frequency':'Частота визитов','return_rate':'Доля вернувшихся посетителей'},
            'Конверсии и действия': {'inquiries':'Визиты с любым обращением','form':'Заявка','phone':'Клик по телефону',
                                     'messenger':'Переход в мессенджер','email':'Клик по почте',
                                     'materials':'Визиты со скачиванием','site_search':'Поиск по сайту'},
        },
        'dimensions': {
            'Содержимое и маршрут': {'page':'Страница входа','exit':'Страница выхода',
                                     'path':'Куда переходят после входа'},
            'Аудитория': {'device':'Тип устройства','geo':'География','visitor_type':'Новые и вернувшиеся посетители'},
        },
    },
    'site': {
        'label': 'Аудит сайта',
        'sections': {
            'Интерфейс и сценарии': {'interface':'Интерфейс и содержание','route':'Путь до целевого действия',
                                    'navigation':'Навигация и структура','mobile':'Мобильная версия',
                                    'forms':'Формы и ошибки заполнения','accessibility':'Доступность'},
            'Контент и техника': {'products':'Представление продукции','trust':'Доверие и доказательства',
                                  'metadata':'Метаданные и сниппеты','performance':'Скорость загрузки'},
        },
    },
    'competitors': {
        'label': 'Конкуренты',
        'sections': {
            'Предложение и отличия': {'positioning':'Позиционирование','offers':'УТП и решения',
                                     'promotions':'Спецпредложения','industry':'Отраслевые преимущества'},
            'Ассортимент и обслуживание': {'products':'Продукция','services':'Услуги','service':'Сервис',
                                            'routes':'Сценарии обращения'},
            'Аудит сайтов': {'site_navigation':'Навигация','site_structure':'Структура сайта',
                                         'site_conversion':'Конверсия и целевые действия','site_copy':'Тексты и контент',
                                         'site_mobile':'Мобильная версия'},
            'SEO-аудит': {'seo_rank':'Позиции в поиске','seo_queries':'Поисковые запросы',
                                      'seo_snippets':'Сниппеты','seo_visibility':'Поисковая видимость'},
        },
    },
    'webmaster': {
        'label': 'Яндекс Вебмастер',
        'sections': {
            'Состояние сайта': {'iks':'ИКС','indexing':'Индексация страниц','indexed':'Страницы в поиске',
                                'snippets':'Заголовки и описания','diagnostics':'Диагностика сайта'},
            'Поиск и видимость': {'queries':'Мониторинг запросов','impressions':'Показы','clicks':'Клики',
                                  'ctr':'CTR в поиске','alice':'Видимость в Алисе AI'},
        },
        'dimensions': {'Разрез': {'query':'Запрос','page':'Страница'}},
    },
    'topvisor': {
        'label': 'Топвизор',
        'sections': {
            'Видимость и позиции': {'rank':'Позиции по запросам','visible':'Видимые запросы','top10':'Запросы в топ-10',
                                    'top30':'Запросы в топ-30','top50':'Запросы в топ-50','average':'Средняя позиция'},
            'Выдача и спрос': {'competitor_rank':'Позиции конкурентов','snapshots':'Снимки выдачи','volume':'Частотность запросов'},
        },
        'dimensions': {'Разрез': {'query':'По запросам','cluster':'По группам семантического ядра'}},
    },
    'wordstat': {
        'label': 'Вордстат',
        'sections': {'Спрос': {'demand':'Частотность','dynamics':'Динамика спроса'}},
        'dimensions': {'Разрез': {'query':'Запрос','region':'Регион'}},
        'disabled': True,
    },
    'business': {
        'label': 'Паспорт проекта',
        'sections': {
            'Бизнес клиента': {'audience':'Целевая аудитория и задачи','positioning':'Позиционирование',
                               'products':'Продукция и документы','services':'Услуги','service':'Сервис',
                               'promotions':'Спецпредложения'},
            'Бренд и доказательства': {'philosophy':'Философия бренда','brandbook':'Брендбук','cases':'Кейсы и доказательства'},
        },
    },
}
for source in SOURCES.values():
    source['options'] = {key: label for section in source['sections'].values() for key,label in section.items()}
    source['groups'] = {key: label for group in source.get('dimensions',{}).values() for key,label in group.items()}

METRIKA_READY = {'visits','bounce','depth','time','inquiries','materials'}
TOPVISOR_READY = {'rank','visible','top10','top30','top50','average','volume'}
READY_FIELDS = {
    'metrika': METRIKA_READY, 'site': {'interface'}, 'competitors': {'routes'}, 'topvisor': TOPVISOR_READY,
}
READY_GROUPS = {'metrika': {'page'}, 'topvisor': {'query','cluster'}}

# Every scoped source lists selectable options, suggested options, and selectable dimensions.
SCOPES = {
    'object': {
        'metrika': ('visits bounce depth time inquiries form phone messenger email materials', 'visits bounce inquiries', 'page device path'),
        'site': ('interface route navigation mobile forms accessibility', 'interface', ''),
        'competitors': ('routes offers service site_navigation site_conversion', 'routes', ''),
        'business': ('audience products services cases', 'audience', ''),
    },
    'discovery': {
        'metrika': ('visits bounce depth time inquiries materials', 'visits bounce depth inquiries', 'page device'),
        'site': ('interface navigation mobile', 'interface', ''),
        'competitors': ('routes positioning offers', 'routes', ''),
        'webmaster': ('queries impressions clicks', 'queries', 'query page'),
        'topvisor': ('visible top10 average volume', 'visible', 'query cluster'),
    },
    'goal': {
        'metrika': ('visits inquiries form phone messenger email materials', 'visits inquiries materials', 'page device path'),
        'site': ('interface route mobile forms accessibility', 'interface', ''),
        'competitors': ('routes offers', 'routes', ''),
    },
    'traffic': {
        'metrika': ('visits visitors views', 'visits', 'page'),
        'webmaster': ('queries impressions clicks ctr indexing indexed snippets alice', 'queries', 'query page'),
        'topvisor': ('rank visible top10 top30 top50 average volume', 'visible top10', 'query cluster'),
        'wordstat': ('demand dynamics', 'demand', 'query region'),
    },
    'engagement': {
        'metrika': ('visits bounce depth time frequency return_rate site_search', 'bounce depth time', 'page exit path device visitor_type'),
        'site': ('interface route navigation mobile', 'interface', ''),
    },
    'brand': {
        'site': ('interface trust', 'interface', ''),
        'competitors': ('positioning offers industry', 'positioning', ''),
        'business': ('audience positioning philosophy brandbook cases', 'positioning philosophy', ''),
    },
    'product': {
        'site': ('interface navigation products trust', 'interface products', ''),
        'competitors': ('products offers services service', 'products', ''),
        'business': ('products services service cases audience', 'products cases', ''),
    },
    'competitors': {
        'competitors': ('positioning offers promotions industry products services service routes '
                        'site_navigation site_structure site_conversion site_copy site_mobile '
                        'seo_rank seo_queries seo_snippets seo_visibility', 'routes', ''),
        'site': ('interface route trust products', 'interface', ''),
        'business': ('positioning products services cases', 'positioning', ''),
        'topvisor': ('competitor_rank snapshots', 'competitor_rank', 'query cluster'),
    },
}
DEFAULT_SOURCES = {
    'object': ['metrika','site','competitors'], 'discovery': ['metrika','site','competitors'],
    'goal': ['metrika','site'], 'traffic': ['metrika'], 'engagement': ['metrika','site'],
    'brand': ['site','business'], 'product': ['site','business'], 'competitors': ['competitors'], 'custom': [],
}

SOURCE_REQUIREMENTS = {
    'metrika': 'Нужна выгрузка Метрики за выбранный период с этим показателем.',
    'site': 'Нужна отдельная проверка сайта по выбранному пункту.',
    'competitors': 'Нужны наблюдения по сопоставимым страницам конкурентов.',
    'webmaster': 'Нужен соответствующий отчёт Яндекс Вебмастера.',
    'topvisor': 'Нужна выгрузка по выбранным запросам из Топвизора.',
    'wordstat': 'Подключение Вордстата пока недоступно.',
    'business': 'Нужен подтверждённый раздел паспорта проекта.',
}
MISSING_GROUPS = {
    'device': 'Нужен отчёт Метрики по типам устройств.',
    'path': 'Нужен отчёт с первым переходом после страницы входа за тот же период.',
}
METRIKA_SLICE_MISSING = 'Нужна выгрузка страниц входа по выбранным каналам. Сейчас есть поиск отдельно и общий срез по поиску, сайтам, соцсетям и мессенджерам.'


def scope(mode, key):
    spec = SOURCES[key]
    if mode == 'custom':
        defaults = [field for field in spec['options'] if field in READY_FIELDS.get(key, ())]
        return list(spec['options']), defaults[:1] or list(spec['options'])[:1], list(spec['groups'])
    return tuple(value.split() for value in SCOPES[mode][key])


def catalog(semantics):
    sources = {}
    for key, source in SOURCES.items():
        sources[key] = {**source, 'requirement': SOURCE_REQUIREMENTS[key],
                        'readyFields': [field for field in source['options'] if field in READY_FIELDS.get(key, ())],
                        'readyGroups': [field for field in source['groups'] if field in READY_GROUPS.get(key, ())]}
    presets = {}
    for mode, defaults in DEFAULT_SOURCES.items():
        allowed = list(SOURCES if mode=='custom' else SCOPES[mode])
        presets[mode] = {'allowed': allowed, 'defaults': defaults, 'fields': {}}
        for key in allowed:
            options, selected, groups = scope(mode,key)
            presets[mode]['fields'][key] = {'options': options, 'defaults': selected, 'groups': groups}
    return {'sources': sources, 'presets': presets, 'trafficChannels': TRAFFIC_CHANNELS,
            'segmentChannels': SEGMENT_CHANNELS, 'periodId': PERIOD_ID, 'queryLimit': 10,
            'semanticGroups': list(dict.fromkeys(row[1] for row in semantics)),
            'semanticQueries': [row[0] for row in semantics]}


def selected_values(raw, allowed):
    if not isinstance(raw, list) or len(raw)>len(allowed) or any(
        not isinstance(value, str) or value not in allowed for value in raw
    ):
        raise ValueError('Выберите значения из доступного списка.')
    return list(dict.fromkeys(raw))


def selected_queries(raw):
    if not isinstance(raw,list) or len(raw)>10:
        raise ValueError('Можно добавить до 10 запросов.')
    result = {}
    for value in raw:
        if not isinstance(value,str):
            raise ValueError('Введите запрос текстом.')
        clean = ' '.join(value.split())
        if not clean or len(clean)>120:
            raise ValueError('Запрос должен содержать от 1 до 120 символов.')
        result.setdefault(clean.casefold(),clean)
    return list(result.values())


def selection(mode, brief, segment, semantics, *, draft=False):
    if not isinstance(brief,dict) or not isinstance(brief.get('sources'),dict):
        raise ValueError('Выберите источники для исследования.')
    allowed = SOURCES if mode=='custom' else SCOPES[mode]
    selected = brief['sources']
    if (not selected and not draft) or set(selected) - set(allowed):
        raise ValueError('Выберите хотя бы один источник, доступный для этого сценария.')
    result = {}
    for key, values in selected.items():
        spec = SOURCES[key]
        if spec.get('disabled'):
            raise ValueError('Вордстат пока недоступен для исследования.')
        if not isinstance(values,dict):
            raise ValueError('Проверьте параметры источника.')
        options, _, groups = scope(mode,key)
        choices = selected_values(values.get('options'),options)
        if not choices and not draft:
            raise ValueError('Укажите, что проверить в источнике «'+spec['label']+'».')
        result[key] = {'options':choices, 'groups':selected_values(values.get('groups'),groups)}
        if key=='metrika':
            channels = selected_values(values.get('channels',SEGMENT_CHANNELS[segment]),TRAFFIC_CHANNELS)
            if not channels and not draft:
                raise ValueError('Выберите хотя бы один канал визитов.')
            result[key]['channels'] = channels
        if key=='topvisor':
            result[key]['semanticGroups'] = selected_values(values.get('semanticGroups',[]),{row[1] for row in semantics})
            result[key]['queries'] = selected_queries(values.get('queries',[]))
    if 'metrika' in result and brief.get('period') != PERIOD_ID:
        raise ValueError('Выберите период доступной выгрузки Метрики.')
    return {'sources':result, 'period':PERIOD_ID if 'metrika' in result else None}


def metrika_segment(brief, fallback):
    metrika = brief['sources'].get('metrika',{})
    channels = metrika.get('channels')
    if channels is None:
        return fallback
    return next((key for key,group in SEGMENT_CHANNELS.items() if set(channels)==set(group)),None)


def available(brief, key, field, page):
    source = brief['sources'].get(key, {})
    return (field in source.get('options', ()) and field in READY_FIELDS.get(key, ())
            and (key!='metrika' or metrika_segment(brief,'search') is not None)
            and (key!='competitors' or page=='contacts'))


def topvisor_result(brief, semantics):
    selection = brief['sources'].get('topvisor')
    if not selection:
        return None
    groups = selection.get('semanticGroups',[])
    queries = {query.casefold() for query in selection.get('queries',[])}
    base = [row for row in semantics if not groups or row[1] in groups]
    rows = [row for row in base if not queries or row[0].casefold() in queries]
    found = {row[0].casefold() for row in rows}
    return {'rows': [[row[0], row[1], row[2], row[4]] for row in rows],
            'missing': [query for query in selection.get('queries',[]) if query.casefold() not in found]}


def coverage(brief, page, topvisor):
    used, missing = [], []
    for key, values in brief['sources'].items():
        spec = SOURCES[key]
        metrika_gap = key=='metrika' and metrika_segment(brief,'search') is None
        has_topvisor_rows = key!='topvisor' or bool(topvisor and topvisor['rows'])
        if metrika_gap:
            missing.append(METRIKA_SLICE_MISSING)
        for field in values['options']:
            if metrika_gap and field in METRIKA_READY:
                continue
            label = f"{spec['label']} · {spec['options'][field]}"
            if available(brief,key,field,page) and has_topvisor_rows:
                used.append(label)
            else:
                requirement = ('Нужны результаты SEO-сравнения по выбранным конкурентам.'
                               if key=='competitors' and field.startswith('seo_') else SOURCE_REQUIREMENTS[key])
                missing.append(f'{label}. {requirement}')
        for group in values['groups']:
            label = f"{spec['label']} · разрез «{spec['groups'][group]}»"
            if group in READY_GROUPS.get(key,()) and not metrika_gap and has_topvisor_rows:
                used.append(label)
            elif not (metrika_gap and group=='page'):
                requirement = MISSING_GROUPS.get(group,SOURCE_REQUIREMENTS[key])
                missing.append(f'{label}. {requirement}')
    if topvisor and topvisor['missing']:
        missing.append('В выбранном наборе семантики нет запросов: '+', '.join(topvisor['missing'])+'.')
    return {'used':used, 'missing':missing}
