'use strict';

const PA46_HISTORICAL = 'Нет в текущем плане — историческая запись';

function pa46GoogleLabel() {
    return {
        connected: 'Подключён',
        reauth_required: 'Нужен повторный вход',
        not_connected: 'Не подключён',
        unavailable: 'Не удалось проверить подключение',
        checking: 'Проверяем подключение'
    }[LIVE.status.driveStatus?.state] || 'Подключение не проверено';
}

function pa46Original() {
    return '<div class="pa46-original">' +
        '<button class="btn" type="button" data-pa46-open>Открыть в Excel</button>' +
        '<span class="pa46-plan-path">' + esc(project().planLocalPath) + '</span>' +
        external('Снимок в Google от 12.11 — не оригинал', project().planUrl, 'text-link') +
        '</div>';
}

const pa46DecisionBefore = localDecision;
localDecision = function () {
    const html = pa46DecisionBefore();
    const decision = project().decisions.find(d => d.id === query.get('id'));
    const records = project().historicalPlanTasks || {};
    const missing = (decision?.planTaskIds || []).filter(id => records[id]);
    if (!missing.length) return html;
    return html + '<section class="panel section"><h2>Исторические мероприятия</h2>' +
        '<p>' + PA46_HISTORICAL + '</p>' +
        missing.map(id => '<p>' + internal(records[id].title, 'work/task?id=' + encodeURIComponent(id), 'text-link') + '</p>').join('') +
        '</section>';
};

const pa46TaskBefore = iterationTask;
iterationTask = function () {
    const id = query.get('id');
    const historical = project().historicalPlanTasks?.[id];
    if (!historical) return pa46TaskBefore();
    const detail = project().taskDetails?.[id] || {};
    const linked = project().decisions.filter(d => d.planTaskIds?.includes(id));
    return '<a class="back-link" href="#work/plan">← План мероприятий</a>' +
        localHeading(historical.title, PA46_HISTORICAL) +
        '<section class="panel"><h2>Сохранённое досье</h2>' +
        Object.entries({description:'Описание',goal:'Цель',tasks:'Задачи',rationale:'Обоснование'}).map(([key,label]) =>
            detail.narrative?.[key] ? wfText(label, detail.narrative[key]) : '').join('') +
        (detail.testing?.conclusion ? wfText('Вывод проверки', detail.testing.conclusion) : '') +
        (linked.length ? '<h3>Связанные решения</h3>' + linked.map(d => '<p>' + internal(d.title, 'work/decision?id=' + d.id, 'text-link') + '</p>').join('') : '') +
        '</section>';
};

const pa46RenderBefore = render;
render = function () {
    pa46RenderBefore();
    if (!LIVE) return;
    $('#snapshot-foot').textContent = 'Google: ' + pa46GoogleLabel().toLocaleLowerCase('ru') +
        '. ' + (project().planMaster === 'local' ? 'Локальный план работает. ' : '') +
        'Генерация ИИ выключена.';
    if (project().planMaster !== 'local') return;
    const original = $('#plan-original');
    if (original?.tagName === 'A') {
        original.outerHTML = '<button id="plan-original" class="btn pa-secondary" type="button" data-pa46-open>Открыть в Excel</button>';
    }
    if (!$('#pa46-header-path')) {
        $('#plan-original')?.insertAdjacentHTML('afterend',
            '<span class="pa46-header-path" id="pa46-header-path">' + esc(project().planLocalPath) + '</span>');
    }
    if (pageRoute === 'work/plan') {
        const originalLink = [...document.querySelectorAll('#main .page-head a')].find(a => a.href === project().planUrl);
        if (originalLink) originalLink.outerHTML = pa46Original();
    }
};

window.addEventListener('click', async event => {
    const button = event.target.closest('[data-pa46-open]');
    if (!button) return;
    event.preventDefault();
    button.disabled = true;
    try {
        await localAPI('plan/open', {});
        toast('Файл передан в Excel');
    } catch (error) {
        toast(error.message);
    } finally {
        if (button.isConnected) button.disabled = false;
    }
}, true);
