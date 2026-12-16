"""Rehearse release and measurement for the Vector contact-page decision."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import csv
import io
import json

import entity_details as fields
import lifecycle
import research_pilot


CASES = {
    'early': 'Срок замера ещё не наступил',
    'missing': 'Есть срабатывания цели, нет целевых визитов',
    'complete': 'Есть сопоставимая выгрузка с целевыми визитами',
}
BASE_PERIOD = '16–29 ноября 2026'
SEGMENT = 'Поисковые визиты с входом на /contacts'
EXPORT_FIELDS = ['url', 'segment', 'period_start', 'period_end', 'visits', 'target_visits']


def report_measurement(obj, release, now):
    raw = fields.text(obj, 'csv', 65536, True).lstrip('\ufeff')
    header = raw.splitlines()[0]
    reader = csv.DictReader(io.StringIO(raw), delimiter=';' if ';' in header else ',')
    ratio = release.get('kind') != 'count'
    columns = EXPORT_FIELDS if ratio else [*EXPORT_FIELDS[:4], 'value']
    if reader.fieldnames != columns:
        raise ValueError('Используйте формат из карточки: '+', '.join(columns)+'.')
    rows = list(reader)
    if len(rows) != 1 or None in rows[0] or any(value is None for value in rows[0].values()):
        raise ValueError('Нужна одна сводная строка за контрольный период.')
    row = {key: value.strip() for key,value in rows[0].items()}
    object_url, segment = release.get('url', '/contacts'), release.get('segment') if 'url' in release else 'search'
    if row['url'] != object_url or row['segment'] != segment:
        raise ValueError(f'В отчёте должны быть URL {object_url} и сегмент {segment}.')
    try:
        start, end = date.fromisoformat(row['period_start']), date.fromisoformat(row['period_end'])
        visits = int(row['visits']) if ratio else None
        value = row['target_visits' if ratio else 'value']
        fact = int(value) if value else None
    except ValueError:
        raise ValueError('Проверьте даты в формате ГГГГ-ММ-ДД и целые значения показателя.') from None
    first = date.fromisoformat(release['start'])
    span = (date.fromisoformat(release['end']) - first).days + 1
    if start < first or (start-first).days % span or (end-start).days+1 != span:
        raise ValueError(f'Нужно целое контрольное окно в {span} дней. Сверьте даты на вкладке «Вехи».')
    if fact is not None and fact < 0 or ratio and (visits < 0 or fact is not None and fact > visits):
        raise ValueError('Проверьте, что число целевых визитов не превышает число визитов, а значения неотрицательные.' if ratio
                         else 'Значение показателя должно быть неотрицательным.')
    stamp = now()
    today = datetime.fromisoformat(stamp).astimezone(ZoneInfo('Europe/Moscow')).date()
    if end >= today:
        raise ValueError('Контрольное окно ещё не завершилось. Повторите замер после окончания периода.')
    result = {'case':'import','at':stamp,'asOf':str(end+timedelta(days=1)),
              'start':str(start),'end':str(end), 'source':fields.text(obj,'source',255,True)}
    if ratio:
        result['visits'] = visits
    if visits == 0 or fact is None:
        reason = 'В сегменте отсутствуют визиты за период.' if visits == 0 else 'В отчёте отсутствует значение целевого показателя.'
        return {**result, 'status':'Недостаточно данных','next':reason+' Проверьте выгрузку и повторите замер.'}
    if ratio:
        result.update(ratio=round(fact*100/visits,2), baseRatio=round(release['baseline']*100/release['visits'],2))
    return {**result, 'fact':fact,
            'status':'Прогноз достигнут' if fact >= release['target'] else 'Прогноз не достигнут',
            'next':'Сравните со следующим контрольным окном.'}


def origins(ws):
    return {
        record['decisions']['routing']: record
        for record in ws.setting('researchPilot', {}).values()
        if record['decisions'].get('routing') and record['segment'] == 'search'
    }


def enrich(ws, data):
    studies = list(ws.setting('researchPilot', {}).values())
    data['vectorStudyStats'] = {'total': len(studies), 'withOutcomes': sum(bool(item.get('decisions')) and any(item['decisions'].values()) for item in studies)}
    sources = origins(ws)
    tasks = {task['id']: task for year in data['plan']['years'] for task in year['tasks']}
    for decision in data['decisions']:
        origin = sources.get(decision['id'])
        if tasks.keys().isdisjoint(decision.get('planTaskIds', [])):
            continue
        detail = fields.get(ws, 'decision', decision['id'])
        delivery = detail.get('pilotDelivery', {})
        if not origin and not delivery:
            continue
        decision['researchDelivery'] = {
            'origin': origin['id'] if origin else None, 'detailVersion': detail.get('version', 0),
            'hasBrief': bool(origin and origin['materials'].get('routing', {}).get('brief')),
            'cases': CASES if origin else {}, **delivery,
        }
        route = decision['researchDelivery']
        task = tasks.get(route.get('handoff', {}).get('taskId'))
        if task is None:
            continue
        task['status'] = 'Реализовано' if route.get('release') else 'В работе'
        if route.get('release'):
            release = route['release']
            data.setdefault('taskDetails', {}).setdefault(task['id'], {})['implementation'] = {
                'endDate': release['date'], 'result': 'Релиз зафиксирован',
                'evidence': release['proof'],
            }


def workflow(ws, obj, conflict, now):
    with ws.lock:
        decision = ws.decision(obj.get('id'))
        origin = origins(ws).get(obj.get('id'))
        if not decision or obj.get('taskId') not in decision.get('planTaskIds', []):
            raise ValueError('Откройте связанное мероприятие.')
        fields.resolve(ws, 'task', obj['taskId'])
        detail = fields.get(ws, 'decision', decision['id'])
        if obj.get('version') != decision['version'] or obj.get('detailVersion') != detail['version']:
            raise conflict('Карточка обновилась. Перезагрузите страницу перед повтором.')
        state = lifecycle.stage(decision)
        route = detail.get('pilotDelivery', {})
        testing = detail.get('testing', {})
        action = obj.get('action')
        if not origin and (action != 'monitor_import' or route.get('handoff', {}).get('taskId') != obj['taskId']):
            raise ValueError('Действие недоступно для этого мероприятия.')
        target = None

        if action == 'handoff' and state == 'В плане':
            if not origin['materials'].get('routing', {}).get('brief'):
                raise ValueError('Подготовьте учебное ТЗ в исходном варианте.')
            route['handoff'] = {
                'taskId': obj['taskId'], 'assignee': fields.text(obj, 'assignee', 120, True),
                'acceptance': fields.text(obj, 'acceptance', 2000, True), 'at': now(),
            }
            target, reason = 'Внедрение', 'Учебное ТЗ передано специалисту.'
        elif action == 'release' and state == 'Внедрение':
            if not route.get('handoff'):
                raise ValueError('Сначала зафиксируйте передачу специалисту.')
            released = date.fromisoformat(fields.text(obj, 'released', 10, True))
            if released < date(2026, 11, 30) or released > date(2026, 12, 31):
                raise ValueError('Для этого учебного кейса укажите дату в интервале 30.11–31.12.2026.')
            if obj.get('accepted') != 'on':
                raise ValueError('Подтвердите проверку реализации по ТЗ.')
            if decision.get('kpiMetricIds') != ['metric-demo-inquiries']:
                raise ValueError('Для учебного замера выберите утверждённый KPI «Визиты с обращением».')
            goal = decision['kpiBinding']['metrics'][0]
            row = next(item for item in research_pilot.rows('search') if item['id'] == 'contacts')
            start, end = released + timedelta(days=1), released + timedelta(days=14)
            route['release'] = {
                'date': released.isoformat(), 'start': start.isoformat(), 'end': end.isoformat(),
                'due': (end + timedelta(days=1)).isoformat(), 'proof': fields.text(obj, 'proof', 2000, True),
                'basePeriod': BASE_PERIOD, 'segment': SEGMENT, 'target': goal['target'],
                'baseline': row['inquiries'], 'visits': row['visits'],
            }
            testing.update(releaseDate=released.isoformat(), startDate=start.isoformat(), endDate=end.isoformat(),
                           period=f'{start:%d.%m.%Y} – {end:%d.%m.%Y}', baseline=str(row['inquiries']),
                           target=str(goal['target']), methodKey='periods')
            target, reason = 'Тест', 'Учебный релиз и приёмка зафиксированы. План замера сохранён.'
        elif action == 'monitor_import' and route.get('release'):
            measure = report_measurement(obj, route['release'], now)
            checks = route.setdefault('checks', [])
            keys = ('start','end','visits','fact','status')
            previous = next((check for check in reversed(checks) if check.get('start')==measure['start']
                             and check.get('end')==measure['end']), None)
            if previous and all(previous.get(key)==measure.get(key) for key in keys):
                return {'saved': True,'duplicate': True}
            checks.append(measure)
            if 'fact' in measure and state == 'Тест':
                testing.update(actual=str(measure['fact']),conclusion=measure['status'],evidence=measure['source'])
                target = 'Подтверждено' if measure['fact']>=route['release']['target'] else 'Не подтверждено'
                reason = measure['status']+' по контрольной выгрузке.'
        elif action == 'measure' and state == 'Тест' and route.get('release'):
            case = research_pilot.choice(obj.get('case'), CASES, 'учебный срез')
            checks = route.setdefault('checks', [])
            if checks and checks[-1]['case'] == case:
                return {'saved': True}
            release = route['release']
            due = date.fromisoformat(release['due'])
            measure = {'case': case, 'at': now(), 'asOf': str(due - timedelta(days=1) if case == 'early' else due)}
            if case == 'early':
                measure.update(status='Ждём срок замера', next='Откройте отчёт после завершения контрольного окна.')
            elif case == 'missing':
                measure.update(status='Недостаточно данных', events=7,
                               next='Нужны целевые визиты по цели «Обращение» с теми же датами, сегментом и URL. Затем повторите замер.')
            else:
                fact, visits = 4, 40
                reached = fact >= release['target']
                measure.update(status='Прогноз достигнут' if reached else 'Прогноз не достигнут',
                               fact=fact, visits=visits, ratio=round(fact * 100 / visits, 2),
                               baseRatio=round(release['baseline'] * 100 / release['visits'], 2),
                               source='Учебная выгрузка целевых визитов · Контакты',
                               next='Проверить устойчивость в следующем окне и отдельно сверить доставку обращений.')
                testing.update(actual=str(fact), conclusion=measure['status'], evidence=measure['source'])
                target = 'Подтверждено' if reached else 'Не подтверждено'
                reason = measure['status'] + ' на учебном срезе. Метод «до и после» показывает динамику.'
            checks.append(measure)
        else:
            raise ValueError('Это действие пока недоступно для текущего этапа.')

        patch = {'pilotDelivery': route, 'testing': testing}
        if target:
            lifecycle.advance(ws, {'id': decision['id'], 'version': decision['version'], 'target': target,
                                   'reason': reason}, conflict, now, pilot_details=patch)
        else:
            with ws.db() as conn:
                conn.execute('UPDATE entity_details SET data=?,version=version+1,updated=? WHERE kind=? AND entity=?',
                             (json.dumps(fields.stored({**detail, **patch}), ensure_ascii=False), now(), 'decision', decision['id']))
        return {'saved': True}
