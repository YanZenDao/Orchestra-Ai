'use strict';

// Loaded only in the isolated interface profile. Tables and answers are test fixtures.
const researchRoutes = {
    'research/home': 'Исследования', 'research/new': 'Новое исследование',
    'research/result': 'Результат', 'research/branch': 'Вариант доработки',
    'research/material': 'Материал',
};
MENU.push({id:'research', title:'Исследования', route:'research/home'});
const researchMenuOrder = ['overview','research','analytics','work','account','competitors','results','materials','reports','commercial','system'];
const researchMenuRank = new Map(researchMenuOrder.map((id,index)=>[id,index]));
MENU.sort((a,b)=>(researchMenuRank.get(a.id)??MENU.length)-(researchMenuRank.get(b.id)??MENU.length));
icons.research = icons.analytics;
for (const [route, title] of Object.entries(researchRoutes)) ROUTES.set(route, {title, group:'research', groupTitle:'Исследования'});

const researchBaseRender = render;
let researchRequest = 0;
let researchChoices;
const researchTemplates = {
    discovery:['Где искать точки роста','Найди три страницы входа из поиска. Сравни вовлечённость и целевые визиты. Объясни, какие страницы стоит проверить глубже.'],
    object:['Что улучшить на выбранной странице','Разбери выбранную страницу и предложи изменение с обоснованием и способом проверки.'],
    goal:['Что мешает достижению цели','Сравни выбранный показатель по входным страницам. Покажи, на каких страницах стоит изучить маршрут к цели.'],
};
const researchHref = (screen, params={}) => '#research/'+screen+(Object.keys(params).length?'?'+new URLSearchParams(params):'');
const researchLink = (title, screen, params={}, style='btn') => `<a class="${style}" href="${esc(researchHref(screen,params))}">${esc(title)}</a>`;
const researchBack = (item,page,question) => ({id:item.id,page,...(question ? {question} : {})});
const researchSources = ids => ids.map(id=>researchChoices.sources[id]).filter(Boolean).join(' · ');

let researchCrumbPath='';
const researchBaseNav=nav;
nav=function() {
    researchBaseNav();
    if (pageRoute.startsWith('research/') && researchCrumbPath) $('#breadcrumbs').innerHTML=researchCrumbPath;
};

function researchCrumbs(item,branch,material) {
    const current=label=>`<span aria-current="page">${esc(label)}</span>`;
    const path=[
        '<a href="#overview">'+esc(project().name)+'</a>',
        item?researchLink('Исследования','home',{},'text-link'):current('Исследования'),
    ];
    if (item) path.push(branch?researchLink(item.title,'result',researchBack(item,branch.page,query.get('question')),'text-link'):current(item.title));
    if (branch) path.push(material?researchLink(branch.title,'branch',
        {...researchBack(item,branch.page,query.get('question')),branch:query.get('branch')},'text-link'):current(branch.title));
    if (material) path.push(current(material));
    researchCrumbPath='<nav class="research-crumbs" aria-label="Путь исследования">'
        +path.join('<span aria-hidden="true">/</span>')+'</nav>';
    $('#breadcrumbs').innerHTML=researchCrumbPath;
}

function researchHead(title, text, controls='') {
    return `<div class="page-head research-head"><div><h1 tabindex="-1">${esc(title)}</h1><p class="description">${esc(text)}</p></div>${controls ? `<div class="head-actions">${controls}</div>`:''}</div>`;
}
function researchPanel(title,content,extra='') {
    return `<section class="panel research-panel ${extra}"><h2>${esc(title)}</h2>${content}</section>`;
}
const researchDateFormatter=new Intl.DateTimeFormat('ru-RU',{
    timeZone:'Europe/Moscow',year:'numeric',month:'long',day:'numeric',
});

function researchMenu(actions, label, attributes='') {
    const dots='<svg aria-hidden="true" viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="19" cy="12" r="1.7"/></svg>';
    return `<details class="research-management" ${attributes}><summary aria-label="${esc(label)}" title="Управление исследованием">${dots}</summary>
        <div class="research-management-actions">${actions}</div></details>`;
}

function researchHistoryRow(item) {
    const local=Boolean(item.route);
    const pending=item.status==='not_started';
    const link=local
        ? `<a class="vector-heading-link" href="${esc(item.route)}">${esc(item.title)}${vectorArrow}</a>`
        : pending?researchLink(item.title,'new',{draft:item.id},'text-link')
            :researchLink(item.title,'result',{id:item.id,page:item.page},'text-link');
    const status=item.archivedAt?'В архиве':local?'Черновик':pending?'Не начато':
        item.conversionResult?.status==='needs_data'?'Нужны данные':item.fromDecision?'Ожидает данных':'Завершено';
    const date=new Date(item.at ?? NaN);
    const dateLabel=Number.isFinite(date.getTime())
        ? `<time datetime="${date.toISOString()}" title="${pending||local?'Дата сохранения':'Дата запуска'}">${esc(researchDateFormatter.format(date))}</time>`
        : '<span>Дата не указана</span>';
    const heading=researchChoices.modes[item.mode]||'Бриф исследования';
    const hasPeriod=!local&&!pending&&(item.brief?item.brief.period:researchSetup(item.mode).segment);
    const archive=`<button type="button" data-history-action="${item.archivedAt?'restore':'archive'}">${item.archivedAt?'Восстановить':'В архив'}</button>`;
    const launch=!item.archivedAt&&(local||pending)?'<button type="button" data-history-action="launch">Начать исследование</button>':'';
    const menu=researchMenu(launch+archive,'Действия · '+item.title,
        `name="research-history-menu" data-history-record="${esc(item.route||item.id)}" ${local?'data-history-local':''}`);
    return `<article class="research-history-row"><div>
        <h3>${link}</h3>
        <p>${esc(heading)}${hasPeriod?` · ${esc(item.period)}`:''}</p></div>
        <div class="research-history-meta">${dateLabel}<span class="research-status">${esc(status)}</span>${menu}</div></article>`;
}

function researchHome(items, archiveOpen) {
    const drafts=Object.entries(researchDrafts()).filter(([route,draft])=>
        route.startsWith('#research/new')&&!new URLSearchParams(route.split('?')[1]).has('draft')&&draft?.title)
        .map(([route,draft])=>({...draft,route,mode:draft.mode||new URLSearchParams(route.split('?')[1]).get('mode')}));
    const history=[...drafts,...items].sort((a,b)=>(Date.parse(b.at)||0)-(Date.parse(a.at)||0));
    const active=history.filter(item=>!item.archivedAt).map(researchHistoryRow).join('');
    const archived=history.filter(item=>item.archivedAt);
    const archiveIcon='<svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><path d="m4 6 4 4 4-4"/></svg>';
    researchCrumbs();
    const quick=typeof vectorGrowthForm==='function';
    const guided=project().vectorLive&&typeof growthDirectionsMarkup==='function';
    return researchHead('Исследования',guided?'Выберите, что хотите улучшить.':'Задайте вопрос о проекте или выберите типовой сценарий.',
        guided?'':researchLink('Кастомное исследование','new',{mode:'custom'},'btn'))
        +(quick&&!guided?researchPanel('Что хотите узнать?',vectorGrowthForm()):'')
        +(guided?growthDirectionsMarkup():`<nav class="research-cards" aria-label="Сценарии исследований">${Object.entries(researchChoiceCards)
            .map(([id,[glyph,value]])=>`<a class="research-choice" href="${esc(researchHref('new',{mode:id}))}">
                <span class="research-choice-icon">${icon(glyph)}</span><strong>${esc(researchChoices.modes[id])}</strong>
                ${vectorArrow}<small>${esc(value)}</small></a>`).join('')}</nav>`)
        +(quick?vectorGrowthHistory():'')
        +(active||archived.length ? researchPanel('Предыдущие исследования',(active||'<p class="research-note">В активной истории пока пусто.</p>')
            +(archived.length?`<details class="research-archive" ${archiveOpen?'open':''}><summary class="btn">Архив (${archived.length}) ${archiveIcon}</summary>
                ${archived.map(researchHistoryRow).join('')}</details>`:'')):'');
}
function selectField(name,label,options,selected) {
    return `<label>${esc(label)}<select name="${name}" aria-label="${esc(label)}">${Object.entries(options).map(([id,title])=>`<option value="${esc(id)}" ${id===selected?'selected':''}>${esc(title)}</option>`).join('')}</select></label>`;
}
function researchPreset(mode) {
    const guide=researchChoices.guides?.[mode];
    if (mode==='custom') return ['Своё исследование',''];
    return guide?[guide.title,guide.task]:researchTemplates[mode];
}
function researchSetup(mode) {
    const guide=researchChoices.guides?.[mode];
    return {
        segment:!guide || !!guide.usesSegment,
        basis:guide?.basis || 'Выгрузка страниц входа, осмотр сайта, сравнение страниц пяти компаний.',
        needs:guide?.needs || '',
        action:['brand','product'].includes(mode)?'Сохранить поручение':'Запустить исследование',
    };
}
const researchChoiceCards = {
    discovery:['overview','Приоритеты для углублённого разбора.'],
    object:['research','Недочёты страницы и что улучшить.'],
    goal:['analytics','Где теряются целевые действия.'],
    traffic:['seo','Куда направить работу по трафику.'],
    engagement:['analytics','Где проверить поведение посетителей.'],
    brand:['account','Чем подтвердить обещания бренда.'],
    product:['materials','Чего не хватает для выбора продукта.'],
    competitors:['competitors','Какие подходы конкурентов проверить.'],
};
const researchPencil = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="m4 16 12-12 4 4L8 20H4zM14 6l4 4"/></svg>';

function researchCheckboxes(key, name, options, defaults, hints={}) {
    return Object.entries(options).map(([id,label])=>`<label class="research-check">
        <input type="checkbox" name="${name}:${key}" value="${esc(id)}" ${defaults.includes(id)?'checked':''}>
        <span>${esc(label)}</span>${hints[id]?`<small>${esc(hints[id])}</small>`:''}</label>`).join('');
}

function researchTopvisorQueries(values=[]) {
    return values.map(value=>`<li><input type="hidden" name="topvisorQuery" value="${esc(value)}">
        <span>${esc(value)}</span><button type="button" class="research-query-remove" data-remove-query
        aria-label="Убрать запрос «${esc(value)}»">×</button></li>`).join('');
}

function researchTopvisorFields(catalog, saved) {
    return `<div class="research-source-block research-semantic-scope"><h4>Какие запросы анализировать</h4>
        <p class="research-note">Без фильтров используется всё учебное семантическое ядро. Группы и точные запросы можно совместить.</p>
        <fieldset class="research-fieldset"><legend>Группы семантического ядра</legend>
            <div class="research-check-grid">${researchCheckboxes('topvisor','semantic',Object.fromEntries(
            catalog.semanticGroups.map(value=>[value,value])),saved?.semanticGroups||[])}</div></fieldset>
        <div class="research-query-editor">
            <label for="research-query-search">Поиск или добавление запроса</label>
            <div class="research-query-row"><input id="research-query-search" type="search" maxlength="120" list="research-semantic-queries"
                placeholder="Введите запрос"><button type="button" class="btn" data-add-query>Добавить</button></div>
            <datalist id="research-semantic-queries">${catalog.semanticQueries.map(value=>`<option value="${esc(value)}"></option>`).join('')}</datalist>
            <p class="research-note research-query-count" role="status">${(saved?.queries||[]).length} из ${catalog.queryLimit} запросов</p>
            <ul class="research-query-list">${researchTopvisorQueries(saved?.queries||[])}</ul>
        </div></div>`;
}

function researchSourceChoices(mode, origin, revising) {
    const catalog=researchChoices.brief;
    const {sources,presets,periodId,trafficChannels,segmentChannels}=catalog;
    const preset=presets[mode];
    const previous=origin?.brief?.sources;
    const settings=preset.allowed.map(key=>{
        const spec=sources[key];
        const fields=preset.fields[key];
        if (spec.disabled) return `<div class="research-source research-source-unavailable">
            <label class="research-check research-source-trigger"><input type="checkbox" name="source" value="${key}" disabled>
            <span>${esc(spec.label)}</span></label><p class="research-note">Подключение запланировано. Частотность, регионы и динамика спроса.</p></div>`;
        const shown=revising && previous ? Object.hasOwn(previous,key) : preset.defaults.includes(key);
        const saved=revising || key==='metrika' ? previous?.[key] : null;
        const checked=saved?.options ?? fields.defaults;
        const grouped=saved?.groups ?? (key==='metrika'?['page']:[]);
        const intersect=(collection,allowed)=>Object.fromEntries(Object.entries(collection).filter(([id])=>allowed.includes(id)));
        const groups=(collection,allowed,kind,values)=>Object.entries(collection||{}).map(([label,choices])=>{
            const available=intersect(choices,allowed);
            return Object.keys(available).length?`<fieldset class="research-fieldset"><legend>${esc(label)}</legend>
                <div class="research-check-grid">${researchCheckboxes(key,kind,available,values)}</div></fieldset>`:'';
        }).join('');
        const analytics=key==='metrika'?`<div class="research-source-block research-metrika-scope"><div class="research-period">
                ${selectField('period','Период выгрузки',{[periodId]:researchChoices.period},periodId)}</div>
            <fieldset class="research-fieldset"><legend>Источники трафика</legend>
                <div class="research-check-grid research-traffic-channels">${researchCheckboxes(key,'channel',trafficChannels,
                saved?.channels ?? segmentChannels[origin?.segment||'search'])}</div>
                <p class="research-note" id="research-traffic-coverage" role="status"></p></fieldset></div>`:'';
        const note=key==='site'?'В пилоте есть наблюдения по интерфейсу и содержанию. Другие пункты требуют отдельных проверок.':
            key==='competitors'?'В пилоте собрано сравнение сценариев обращения для страницы «Контакты».':
            key==='topvisor'?'Учебные позиции и частотность за 16–29 ноября 2026 года. Для позиций конкурентов и снимков нужна выгрузка.':
            ['webmaster','business'].includes(key)?spec.requirement:'';
        return `<div class="research-source">
            <label class="research-check research-source-trigger"><input type="checkbox" name="source" value="${key}"
                aria-controls="research-source-${key}" ${shown?'checked':''}><span>${esc(spec.label)}</span></label>
            <fieldset id="research-source-${key}" class="research-source-settings" aria-label="${esc(spec.label)}" ${shown?'':'hidden disabled'}>
                ${note?`<p class="research-note research-source-note">${esc(note)}</p>`:''}${analytics}
                <div class="research-source-fields">${groups(spec.sections,fields.options,'option',checked)}
                ${groups(spec.dimensions,fields.groups,'group',grouped)}</div>
                ${key==='topvisor'?researchTopvisorFields(catalog,saved):''}
                ${key==='metrika'&&fields.groups.includes('path')?'<p class="research-note">«Куда переходят после входа» — первый переход после страницы входа. Для него нужен отдельный отчёт.</p>':''}
            </fieldset></div>`;
    }).join('');
    return `<section class="research-source-form"><div><h3>Источники для анализа</h3>
        <p class="research-note">${mode==='custom'?'Выберите нужные разделы из полного каталога.':'Набор источников и полей подобран для этого сценария.'}</p></div>
        <div class="research-source-list">${settings}</div></section>`;
}

const researchPendingStatus='<span class="research-status">Не начато</span>';
const researchDraftKey=()=> 'vector-research-drafts:'+project().name;
const researchDraftCheckboxes='input[type="checkbox"][name]';
const researchDraftFields='select[name],textarea[name],input[data-conversion-field],#research-query-search';
const conversionFields=['conversionEnabled','conversionGoal','conversionSort','conversionLimit','conversionDataset'];
const conversionPreset={goal:'form',sort:'rate',limit:3,dataset:'project'};

function researchDrafts() {
    try { return JSON.parse(localStorage.getItem(researchDraftKey())) || {}; }
    catch { return {}; }
}

function researchUpdateDraft(route, update) {
    const drafts=researchDrafts();
    if (update) drafts[route]=update;
    else delete drafts[route];
    localStorage.setItem(researchDraftKey(),JSON.stringify(drafts));
}

function researchSaveDraft(form) {
    const input=$('#research-title-input');
    const title=input.value.trim()||$('[data-edit-research-title] span').textContent;
    const draft={
        title,
        at:new Date().toISOString(),
        mode:form.elements.research_mode.value,
        checks:[...form.querySelectorAll(researchDraftCheckboxes)].map(field=>[field.name,field.value,field.checked]),
        fields:Object.fromEntries([...form.querySelectorAll(researchDraftFields)].map(field=>[field.name||field.id,field.value])),
        queries:[...form.querySelectorAll('[name="topvisorQuery"]')].map(field=>field.value),
    };
    try {
        if (!researchDrafts()[form.dataset.draftRoute]?.archivedAt) researchUpdateDraft(form.dataset.draftRoute,draft);
    } catch { /* The explicit save is available even when browser storage is disabled. */ }
}

function researchUpdateBrief(form) {
    for (const field of form.querySelectorAll('[name="source"][aria-controls]')) {
        const settings=document.getElementById(field.getAttribute('aria-controls'));
        settings.hidden=settings.disabled=!field.checked;
    }
    const note=form.querySelector('#research-traffic-coverage');
    if (!note) return;
    const values=[...form.querySelectorAll('[name="channel:metrika"]:checked')].map(field=>field.value);
    const covered=Object.values(researchChoices.brief.segmentChannels).some(group=>
        group.length===values.length && group.every(channel=>values.includes(channel)));
    note.textContent=covered?'Для этого набора каналов есть учебная выгрузка.':
        'Для такого набора каналов нужна отдельная выгрузка страниц входа.';
}

function researchRestoreDraft(form) {
    if (!form) return;
    const draft=researchDrafts()[form.dataset.draftRoute];
    if (draft) {
        $('#research-title-input').value=draft.title;
        $('[data-edit-research-title] span').textContent=draft.title;
        const checks=new Map(draft.checks.map(([name,value,checked])=>[name+'|'+value,checked]));
        for (const field of form.querySelectorAll(researchDraftCheckboxes+':not(:disabled),fieldset[disabled] '+researchDraftCheckboxes)) {
            const key=field.name+'|'+field.value;
            if (checks.has(key)) field.checked=checks.get(key);
        }
        for (const field of form.querySelectorAll(researchDraftFields)) {
            const key=field.name||field.id;
            if (Object.hasOwn(draft.fields,key)) field.value=draft.fields[key];
        }
        $('#research-task').removeAttribute('data-research-preset');
        const list=form.querySelector('.research-query-list');
        if (list) {
            list.innerHTML=researchTopvisorQueries(draft.queries);
            researchQueryStatus(form);
        }
    }
    researchUpdateBrief(form);
    researchRefreshConversion(form);
}

function researchQueryStatus(container, message) {
    const count=container.querySelectorAll('[name="topvisorQuery"]').length;
    container.querySelector('.research-query-count').textContent=message||count+' из '+researchChoices.brief.queryLimit+' запросов';
}

function researchAddQuery(form) {
    const input=form.querySelector('#research-query-search');
    const value=input.value.trim().replace(/\s+/g,' ');
    const list=form.querySelector('.research-query-list');
    const entries=[...list.querySelectorAll('input')].map(entry=>entry.value.toLocaleLowerCase('ru'));
    if (!value) return researchQueryStatus(form,'Введите запрос.');
    if (entries.includes(value.toLocaleLowerCase('ru'))) return researchQueryStatus(form,'Этот запрос уже добавлен.');
    if (entries.length>=researchChoices.brief.queryLimit) return researchQueryStatus(form,'Можно добавить до 10 запросов.');
    list.insertAdjacentHTML('beforeend',researchTopvisorQueries([value]));
    input.value='';
    researchQueryStatus(form);
    researchSaveDraft(form);
    input.focus();
}

function researchConversionFields(plan) {
    const {goals,sorts,datasets}=researchChoices.conversion;
    return `<input type="hidden" name="conversionEnabled" data-conversion-field value="${plan?'1':''}">
        <fieldset class="research-conversion-settings" ${plan?'':'hidden disabled'}>
            <h3>Что проверим</h3><p data-conversion-summary role="status"></p>
            <details ${plan&&(!plan.goal||!plan.sort)?'open':''}>
                <summary>Параметры расчёта</summary>
                <div class="research-conversion-inputs">
                    ${selectField('conversionGoal','Целевое действие',{'':'Выберите цель',...goals},plan?.goal||'')}
                    ${selectField('conversionSort','Сортировка',{'':'Как определить топ?',...sorts},plan?.sort||'')}
                    <label>Число страниц<input type="number" name="conversionLimit" data-conversion-field min="1" max="20" value="${esc(plan?.limit??3)}"></label>
                    ${selectField('conversionDataset','Данные для примера',datasets,plan?.dataset||'project')}
                </div>
            </details>
        </fieldset>`;
}

function researchRefreshConversion(form) {
    const enabled=form.elements.conversionEnabled;
    if (!enabled) return;
    const plan=form.querySelector('.research-conversion-settings');
    plan.hidden=plan.disabled=enabled.value!=='1';
    const controls=form.elements;
    controls.conversionGoal.required=controls.conversionSort.required=controls.conversionLimit.required=!plan.hidden;
    const {goals,sorts,datasets}=researchChoices.conversion;
    const parts=[
        'Объект — страницы входа',
        goals[controls.conversionGoal.value]||'выберите целевое действие',
        (sorts[controls.conversionSort.value]||'выберите способ сортировки').toLocaleLowerCase('ru'),
        'до '+(controls.conversionLimit.value||'…')+' страниц',
        datasets[controls.conversionDataset.value],
    ];
    if (controls.conversionSort.value==='rate') parts[2]='по доле визитов с выбранной целью';
    plan.querySelector('[data-conversion-summary]').textContent=parts.join(' · ')+'.';
}

function researchAgentPanel(item) {
    if (typeof vectorAiPanel==='function' && item?.id) return vectorAiPanel('research',{target:item.id});
    return researchPanel('Диалог с агентом',`<div class="research-agent-state"${item?.id?` data-research-thread="${esc(item.id)}"`:''}>
        <p>Подключение агента ожидается. Здесь будут уточнения и переписка по этому исследованию.</p>
        <input aria-label="Сообщение агенту" placeholder="Написать агенту" disabled>
    </div>`,'research-agent');
}

function researchNew(source) {
    const proposed=query.get('mode');
    const saved=source?.status==='not_started' ? source : null;
    const revisions=saved?.revises || (source && query.has('revise') ? source.id : '');
    const parent=saved?.fromResearch || (source?.mode==='discovery' && query.has('fromResearch') ? source.id : '');
    const editing=Boolean(saved || revisions);
    const archived=Boolean(saved?.archivedAt || researchDrafts()[location.hash]?.archivedAt);
    const guided=project().vectorLive&&typeof growthDirectionsMarkup==='function';
    if(guided&&!editing&&!parent&&Object.hasOwn(growthDirections,proposed)){
        const selected=growthDirections[proposed];
        researchCrumbs({title:selected.title});
        const description=proposed==='traffic'
            ?'SEO-исследование выявит точки роста в органическом поиске и предложит решения для увеличения поискового трафика.'
            :selected.description;
        return researchBackLink()+researchHead(selected.title,description)+researchPanel('Короткий бриф',growthBriefForm(proposed));
    }
    const mode=editing ? source.mode : parent ? 'object' : guided&&proposed==='sales'?'custom':Object.hasOwn(researchChoices.modes,proposed)?proposed:'discovery';
    if (!editing && !parent && mode!=='custom' && typeof vectorGrowthForm==='function') {
        const [title]=researchPreset(mode);
        researchCrumbs({title});
        return researchBackLink()+researchHead(title,'')+researchPanel('Запрос',vectorGrowthForm(mode));
    }
    const page=editing ? source.page : Object.hasOwn(researchChoices.pages,query.get('page')) ? query.get('page') : 'contacts';
    const from = project().decisions.find(item=>item.id===(editing?source.fromDecision:query.get('from')) &&
        item.researchDelivery?.checks?.some(check=>Number.isFinite(check.fact)));
    const preset=query.get('preset')==='conversion' && mode==='custom' && !editing;
    const conversion=source?.conversionPlan||source?.conversionProposal||
        (preset?{...conversionPreset,dataset:query.get('dataset')==='demo'?'demo':'project'}:null);
    let prompt = researchPreset(mode);
    if (editing) prompt = [source.title,source.task];
    else if (preset) prompt = ['Топ страниц по конверсии','Покажи топ-3 страниц по конверсии в заявку.'];
    else if (parent) prompt = ['Аудит страницы «'+researchChoices.pages[page]+'»',
        'Разбери страницу «'+researchChoices.pages[page]+'». Что может мешать посетителю и как это проверить?'];
    else if (from) prompt = ['Контроль после релиза','Проверь, сохранилась ли динамика на странице «Контакты» в новом сопоставимом окне. Отдельно сверь, доходят ли обращения в нужный отдел.'];
    const context = from ? researchFollowupContext(from.id)+'<input type="hidden" name="fromDecision" value="'+esc(from.id)+'">' : '';
    const related=revisions || parent;
    const relation=related?`<div class="research-origin"><p class="research-note">${revisions?'Повторный запуск сохранится отдельной версией.':'Страница выбрана из результатов исследования.'}</p>
        ${researchLink(saved?(revisions?'Предыдущая версия':'Исходное исследование'):source.title,'result',{id:related},'text-link')}
        <input type="hidden" name="${revisions?'revises':'fromResearch'}" value="${esc(related)}"></div>`:'';
    researchCrumbs({title:saved?'Бриф исследования':revisions?'Новая версия':'Новое исследование'});
    const title = `<div class="page-head research-head research-edit-head"><div class="research-edit-title">
        <h1 tabindex="-1"><button type="button" class="research-title-button" data-edit-research-title aria-label="Изменить название" aria-controls="research-title-input" aria-expanded="false">
        <span>${esc(prompt[0])}</span>${researchPencil}</button></h1>
        <input id="research-title-input" form="research-start" name="title" maxlength="120" value="${esc(prompt[0])}" aria-label="Название исследования" hidden>
        <div class="research-brief-meta"><p class="research-note">${esc(researchChoices.modes[mode])}</p>
        ${archived?'<span class="research-status">В архиве</span>':saved?researchPendingStatus:''}</div></div></div>`;
    const form = `<form id="research-start" class="section-form" data-draft-route="${esc(location.hash)}">${context}${relation}
        <section class="research-request">
        <input type="hidden" name="research_mode" value="${mode}">
        ${saved?`<input type="hidden" name="draftId" value="${esc(saved.id)}">`:''}
        ${mode==='object'?selectField('page','Страница',researchChoices.pages,page):''}
        ${mode==='goal'?selectField('goal','Целевое действие',researchChoices.goals,source?.goal||'inquiries'):''}
        <label for="research-task">Запрос менеджера</label>
        <textarea id="research-task" name="task" rows="4" maxlength="3000" required placeholder="Укажите цели и задачи исследования"
            ${prompt[1]&&!saved?'data-research-preset':''}>${esc(prompt[1])}</textarea></section>
        ${['custom','goal'].includes(mode)?`<section class="research-conversion-brief">
            <div class="research-actions"><button type="button" class="btn" data-research-conversion-preview>Составить план по запросу</button></div>
            <p class="research-note" data-conversion-feedback role="status"></p>
            <div data-conversion-editor>${researchConversionFields(conversion)}</div></section>`:''}
        ${researchSourceChoices(mode,preset?{brief:{sources:{metrika:{options:['visits','form'],groups:['page'],channels:['search']}}}}:source,editing||preset)}
        ${archived?'<p class="research-note">Бриф в архиве. Восстановите его из истории для запуска.</p>':
        '<div class="research-launch"><button class="btn primary" type="submit" value="create">Начать исследование</button>'+
        ''+(project().vectorLive?'':'<button class="btn" type="submit" value="saveDraft" formnovalidate>Сохранить</button>')+'</div>'}
        <p class="research-feedback" role="alert"></p></form>`;
    return researchBackLink()+title+researchPanel('Бриф исследования',form)+(saved||conversion?researchAgentPanel(saved):'');
}

function researchBriefFields(entries,action) {
    const sources = Object.fromEntries(entries.getAll('source').map(key=>[key,{
        options:entries.getAll('option:'+key),groups:entries.getAll('group:'+key),
    }]));
    if (sources.metrika) sources.metrika.channels=entries.getAll('channel:metrika');
    if (sources.topvisor) {
        sources.topvisor.semanticGroups=entries.getAll('semantic:topvisor');
        sources.topvisor.queries=entries.getAll('topvisorQuery');
    }
    const values = {};
    for (const key of ['page','goal','fromDecision','fromResearch','revises','draftId','title','task']) {
        if (entries.has(key)) values[key]=entries.get(key);
    }
    if (entries.get('conversionEnabled')==='1') {
        values.conversionPlan={
            goal:entries.get('conversionGoal'),sort:entries.get('conversionSort'),
            limit:Number(entries.get('conversionLimit')),dataset:entries.get('conversionDataset'),
        };
    }
    return {action,mode:entries.get('research_mode'),...values,
        brief:{sources,period:entries.get('period')}};
}

function researchFinishTitle(input, canceled=false) {
    const button=$('[data-edit-research-title]');
    const last=button.querySelector('span').textContent;
    input.value=(!canceled && input.value.trim())||last;
    button.querySelector('span').textContent=input.value;
    if (!canceled && input.value!==last) researchSaveDraft(input.form);
    button.hidden=false;
    button.setAttribute('aria-expanded','false');
    input.hidden=true;
}

function researchGuideResult(item, guide) {
    const analytics = item.mode==='traffic' || item.mode==='engagement';
    let evidence;
    if (item.mode==='traffic') {
        const title = item.segment==='external'?'Входные страницы внешних каналов':'Страницы с поисковым входом';
        evidence = researchPanel(title,vectorTable(['Страница','Визиты'],item.rows.map(row=>[row.name,row.visits])));
    } else if (item.mode==='engagement') {
        const rows = [...item.rows].sort((a,b)=>b.bounce-a.bounce);
        evidence = researchPanel('Вовлечённость по страницам',vectorTable(['Страница','Отказы','Глубина','Время'],
            rows.map(row=>[row.name,fmt(row.bounce,2)+'%',fmt(row.depth,2),row.time])));
    } else if (item.mode==='competitors') {
        evidence = researchPanel('Сравнение маршрутов обращения',vectorTable(['Компания','Что увидели'],item.competitors));
    } else {
        const observation = item.observations[item.mode==='brand'?'about':'catalog'];
        evidence = researchPanel('Что видно по осмотру','<p>'+esc(observation)+'</p>');
    }
    const plan = ['brand','product'].includes(item.mode);
    return researchResultHead(item,plan?'План проверки':researchChoices.modes[item.mode])
        + researchPanel('Исходное поручение','<p class="research-task">'+esc(item.task)+'</p>'
            +(analytics?'<p class="research-note">'+esc(item.period)+' · '+esc(researchChoices.segments[item.segment])+'</p>':''))
        +evidence+researchPanel('Что нужно для следующего вывода','<p>'+esc(guide.needs)+'</p>'+(item.archivedAt?'':researchReviseLink(item)));
}

function researchBriefTitle(item, ranked) {
    const goal=item.goal;
    if (item.mode==='goal') {
        const best=[...ranked].sort((a,b)=>b[goal]-a[goal])[0];
        return `Больше всего целевых визитов по показателю «${researchChoices.goals[goal]}» у страницы «${best.name}» (${best[goal]}). Для сравнения страниц учитывайте также объём визитов.`;
    }
    if (item.mode==='object') return item.observations[item.page];
    return `Первые три входа — ${ranked.slice(0,3).map(row=>row.name).join(', ')}. На «Контактах» стоит проверить, насколько быстро посетитель находит нужный отдел.`;
}
function researchQuestionCard(question,item,page) {
    const response=question.answer;
    const body=response.rate!==undefined ? `<p>${esc(response.goal)} · визиты с целью — ${response.target} из ${response.visits} (${fmt(response.rate,2)}%).</p>` : `<p>${esc(response.text)}</p>`;
    const examples=response.examples?.length?`<details><summary>Посмотреть пять примеров</summary><ul>${response.examples.map(([name,detail])=>`<li><strong>${esc(name)}</strong> · ${esc(detail)}</li>`).join('')}</ul></details>`:'';
    const options=response.branches?.length?`<div class="research-actions">${response.branches.map(branch=>researchLink(item.branches[branch].title,'branch',{id:item.id,branch,question:question.id,page})).join('')}</div>`:'';
    return `<article class="research-answer" tabindex="-1" data-question="${esc(question.id)}"><h3>${esc(question.text)}</h3><p class="research-status">${esc(response.status)}</p>${body}${examples}${options}${response.sources?.length?`<p class="research-note">${esc(researchSources(response.sources))}</p>`:''}</article>`;
}
function researchFollowupContext(id) {
    const decision=project().decisions.find(item=>item.id===id);
    const check=decision?.researchDelivery?.checks?.findLast(item=>Number.isFinite(item.fact));
    return '<p>По решению '+internal(decision?.title||'из плана','work/decision?id='+encodeURIComponent(id),'text-link')
        + (check?.fact!==undefined?' · '+esc(check.fact)+' целевых визита из '+esc(check.visits) : '')+'.</p>';
}

const researchList = entries=>'<ul class="research-result-list">'+entries.map(text=>'<li>'+esc(text)+'</li>').join('')+'</ul>';

function researchBriefResult(item) {
    const labels = Object.keys(item.brief.sources).map(key=>researchChoices.brief.sources[key].label);
    const channels=item.brief.sources.metrika?.channels;
    const channelLabel=channels?.map(key=>researchChoices.brief.trafficChannels[key]).join(' · ');
    const scope = [researchChoices.modes[item.mode],
        ...(item.brief.period?[item.period,channelLabel||researchChoices.segments[item.segment]]:[])];
    return researchPanel('Исходное поручение','<p class="research-task">'+esc(item.task)
        +'</p><div class="research-context">'+scope.map(value=>'<span>'+esc(value)+'</span>').join('')
        +'</div><p class="research-note">'+esc(labels.join(' · '))+'</p>');
}
function researchReviseLink(item) {
    return researchLink('Уточнить бриф','new',{revise:item.id},'btn');
}

function researchBackLink() {
    return '<div class="research-back"><a class="back-link" href="#research/home"><span aria-hidden="true">←</span> К исследованиям</a></div>';
}

function researchResultHead(item, description) {
    const archive=`<button type="button" data-research-status="${item.archivedAt?'restore':'archive'}">${item.archivedAt?'Восстановить':'В архив'}</button>`;
    const deleteAction=item.canDelete?'<button type="button" data-request-research-delete>Удалить исследование</button>':'';
    const controls=researchMenu(archive+deleteAction,'Управление исследованием');
    const dialog=item.canDelete?`<dialog id="research-delete-dialog" class="research-delete-dialog" aria-labelledby="research-delete-title">
        <h2 id="research-delete-title">Удалить исследование?</h2>
        <p>«${esc(item.title)}» будет удалено без возможности восстановления.</p>
        <div class="research-actions"><button type="button" class="btn" data-cancel-research-delete autofocus>Отмена</button>
        <button type="button" class="btn primary" data-research-status="delete">Удалить</button></div>
        <p class="research-feedback" role="alert"></p></dialog>`:'';
    const links = [
        [item.fromResearch,'Исходное исследование'],
        [item.revises,'Предыдущая версия'],
        [item.revisedBy,'Следующая версия'],
    ].filter(([id])=>id);
    researchCrumbs(item);
    return researchBackLink()+researchHead(item.title,description,controls)+dialog
        +(item.archivedAt?'<p class="research-archived-note">Исследование в архиве. Сохранённые результаты доступны по ссылке.</p>':'')
        +(links.length?`<div class="research-actions research-version-links">${links.map(([id,label])=>researchLink(label,'result',{id},'text-link')).join('')}</div>`:'');
}

function researchCoverage(item) {
    const {used,missing} = item.coverage;
    const how = missing.length ? '<h3>Каких данных не хватает</h3>'+researchList(missing)+
        '<p class="research-note">В этом брифе доступны учебные наборы. Загрузки внешних отчётов здесь пока нет. Если часть данных не нужна для вывода, снимите эти отметки и запустите новую версию.</p>' : '';
    return researchPanel('Данные и ограничения',
        '<h3>Использовано</h3>'+(used.length?researchList(used):'<p>По выбранным условиям пока нет пригодных данных.</p>')
        +how+(item.archivedAt?'':researchReviseLink(item)));
}

function researchAuditLink(item,page,title) {
    return `<a class="vector-heading-link" aria-label="Аудит страницы «${esc(page.name)}»"
        href="${esc(researchHref('new',{mode:'object',page:page.id,fromResearch:item.id}))}">${esc(title)}${vectorArrow}</a>`;
}

function researchMetricValue(row, key) {
    const metric = row[key];
    return key==='bounce'?fmt(metric,2)+'%':key==='depth'?fmt(metric,2):metric;
}
function researchQuestionsPanel(item) {
    return researchPanel('Уточнения',
        '<div class="research-actions research-questions">'+Object.entries(researchChoices.questions)
            .filter(([key])=>key!=='free').map(([key,title])=>'<button type="button" class="btn" data-research-ask="'+key
                +'" data-page="'+esc(item.page)+'">'+esc(title)+'</button>').join('')+'</div>'
        +'<form id="research-question" class="section-form" data-page="'+esc(item.page)
        +'"><label>Свой вопрос<input name="question" maxlength="600" placeholder="Что ещё нужно выяснить?" required></label>'
        +'<button class="btn" type="submit">Сохранить вопрос</button></form><p class="research-feedback" role="status"></p>'
        +item.questions.map(question=>researchQuestionCard(question,item,item.page)).join(''));
}
function researchDirectionsPanel(item) {
    let content;
    if (item.directionsOpened) {
        content = '<div class="research-branches">'+Object.entries(item.branches).map(([id,branch])=>'<article><h3>'
            +esc(branch.title)+'</h3><p>'+esc(branch.change)+'</p>'
            +researchLink(item.decisions[id]?'Продолжить проработку':'Открыть вариант','branch',{id:item.id,page:item.page,branch:id})
            +'</article>').join('')+'</div>';
    } else if (item.directionCount && !item.archivedAt) {
        content = '<p>По найденным основаниям можно раскрыть варианты. Черновик решения появится в банке после выбора и подтверждения.</p>'
            +'<button type="button" class="btn primary" data-research-directions>Предложить направления</button>';
    } else if (item.archivedAt) {
        content = '<p>Восстановите исследование, чтобы продолжить проработку.</p>';
    } else {
        content = '<p>Для вариантов по этой странице нужны наблюдения по интерфейсу или однотипные страницы для сравнения. Соберите основания и уточните бриф.</p>';
    }
    return '<div id="research-directions" tabindex="-1">'+researchPanel('Направления развития',content+
        '<p class="research-feedback" role="status"></p>')+'</div>';
}
function researchAuditResult(item) {
    const row = item.rows.find(entry=>entry.id===item.page);
    const fields = researchChoices.brief.sources.metrika.options;
    const selected = row ? item.metrikaMetrics : [];
    const hasReview = item.brief.sources.site?.options.includes('interface');
    const hasAnalogues = Boolean(item.competitors?.length);
    const facts = [];
    if (selected.length) facts.push(vectorTable(['Показатель',researchChoices.pages[item.page]],selected.map(key=>[fields[key],researchMetricValue(row,key)])));
    if (hasReview) facts.push('<h3>Осмотр страницы</h3><p>'+esc(item.observations[item.page])+'</p>');
    if (hasAnalogues) facts.push('<details><summary>Посмотреть наблюдения по конкурентам</summary>'
        +vectorTable(['Компания','Что увидели'],item.competitors)+'</details>');
    const recommendations = [];
    const interpretations = [];
    if (selected.includes('inquiries') && selected.includes('visits') && row.visits) {
        interpretations.push(fmt(row.inquiries*100/row.visits,2)+'% визитов с обращением ('+row.inquiries+' из '+row.visits
            +'). При таком числе целевых визитов вывод об эффекте изменения потребует следующего сопоставимого среза.');
    }
    if (selected.includes('bounce')) {
        const sample = item.rows.filter(entry=>entry.id!==item.page);
        const mean = sample.reduce((sum,entry)=>sum+entry.visits*entry.bounce,0)/sample.reduce((sum,entry)=>sum+entry.visits,0);
        interpretations.push('Отказы на странице — '+fmt(row.bounce,1)+'%. У остальных страниц выборки — около '
            +fmt(mean,1)+'% с учётом их объёма. Разница показывает, где смотреть глубже.');
    }
    if (hasReview && item.page==='contacts') {
        interpretations.push('Посетителю может быть трудно быстро найти отдел под свою задачу. Это гипотеза по осмотру страницы.');
        recommendations.push('Проверить на мобильном, насколько быстро посетитель находит нужный отдел и способ обращения.');
    } else if (hasReview) {
        const next = {home:'Проверить, заметен ли переход в каталог и понятен ли следующий шаг.',
            catalog:'Проверить доступ к документам в момент сравнения изделий.',
            about:'Проверить, может ли посетитель найти подтверждённый пример опыта компании.'};
        recommendations.push(next[item.page]);
    }
    if (hasAnalogues) recommendations.push('Сопоставить путь к отделу с изученными аналогами и выбрать вариант для проверки.');
    return researchResultHead(item,'Аудит страницы · '+researchChoices.pages[item.page])
        +researchBriefResult(item)+researchCoverage(item)
        +researchPanel('Наблюдения по странице',facts.join('')||'<p>Для наблюдений нужна выгрузка или осмотр выбранной страницы.</p>')
        +researchPanel('Интерпретации и рекомендации',(interpretations.length?researchList(interpretations):'')
            +(recommendations.length?'<h3>Что проверить дальше</h3>'+researchList(recommendations):'<p>Проверьте доступность данных перед выбором изменения.</p>'))
        +(item.archivedAt?'':researchQuestionsPanel(item))+researchDirectionsPanel(item);
}
function researchTopvisorResult(item) {
    const chosen=item.brief.sources.topvisor;
    const rows=item.topvisor?.rows||[];
    if (!chosen || !rows.length) return '';
    const options=chosen.options.filter(key=>researchChoices.brief.sources.topvisor.readyFields.includes(key));
    if (!options.length) return '';
    const optionsLabel=researchChoices.brief.sources.topvisor.options;
    const totals = data=>{
        const visible=data.filter(row=>Number.isFinite(row[2]) && row[2]>0);
        return {
            visible:visible.length,
            top10:visible.filter(row=>row[2]<=10).length,
            top30:visible.filter(row=>row[2]<=30).length,
            top50:visible.filter(row=>row[2]<=50).length,
            average:visible.length?fmt(visible.reduce((sum,row)=>sum+row[2],0)/visible.length,1):'—',
        };
    };
    const stats=totals(rows);
    const summary=options.filter(key=>Object.hasOwn(stats,key));
    const details=options.includes('rank') || options.includes('volume') || options.includes('visible') || chosen.groups.includes('query');
    const headers=['Запрос','Группа СЯ',...(options.includes('rank')?['Позиция']:[]),...(options.includes('volume')?['Частотность']:[])];
    const records=rows.map(([query,group,position,volume])=>[query,group,
        ...(options.includes('rank')?[position]:[]),...(options.includes('volume')?[volume]:[])]);
    const split=chosen.groups.includes('cluster') && summary.length;
    const groups=[...new Set(rows.map(row=>row[1]))];
    return researchPanel('Топвизор · семантика и спрос','<p class="research-note">Учебные позиции и частотность · '
        +esc(researchChoices.period)+'. В выборке '+fmt(rows.length)+' запросов. Пороги топ-10, топ-30 и топ-50 включают более высокие позиции.</p>'
        +(summary.length?`<dl class="research-totals">${summary.map(key=>`<div><dt>${esc(optionsLabel[key])}</dt><dd>${stats[key]}</dd></div>`).join('')}</dl>`:'')
        +(split?vectorTable(['Группа СЯ',...summary.map(key=>optionsLabel[key])],groups.map(group=>{
            const byGroup=totals(rows.filter(row=>row[1]===group));
            return [group,...summary.map(key=>byGroup[key])];
        })):'')
        +(details?vectorTable(headers,records):''));
}

function researchStructuredResult(item) {
    const metrics = researchChoices.brief.sources.metrika.options;
    const selected = item.metrikaMetrics;
    const hasVisits = selected.includes('visits');
    const hasReview = item.brief.sources.site?.options.includes('interface');
    const guide = researchChoices.guides[item.mode];
    let evidence = '';
    if (['traffic','engagement','discovery','goal','custom'].includes(item.mode) && selected.length && item.rows.length) {
        const columns = selected.filter(key=>item.mode!=='engagement'||['bounce','depth','time'].includes(key));
        if (columns.length) {
            const ranked = item.mode==='engagement' && columns.includes('bounce')
                ? [...item.rows].sort((a,b)=>b.bounce-a.bounce):item.rows;
            const title = item.mode==='discovery'?'Страницы для дальнейшей проверки':
                item.mode==='engagement'?'Показатели вовлечённости':'Показатели по страницам входа';
            let comment = hasVisits && ['traffic','discovery'].includes(item.mode)
                ? '<p>По объёму визитов лидирует «'+esc(ranked[0].name)+'». Это отправная точка для оценки потенциала.</p>':'';
            if (item.mode==='goal') {
                const label = researchChoices.goals[item.goal];
                const hasGoal = columns.includes(item.goal);
                comment = hasGoal ? '<p>Выбранная цель — '+esc(label)+'. Сопоставьте целевые визиты и объём трафика по страницам.</p>'
                    : '<p>Для оценки цели «'+esc(label)+'» добавьте соответствующий показатель Метрики в бриф.</p>';
            }
            const pick = item.mode==='discovery' && !item.archivedAt;
            if (pick) comment += '<p class="research-note">Нажмите на название страницы, чтобы открыть бриф её аудита.</p>';
            evidence = researchPanel(title,comment+vectorTable(['Страница',...columns.map(key=>metrics[key])],
                ranked.map(row=>[row.name,...columns.map(key=>researchMetricValue(row,key))]),false,
                pick ? (cell,index)=>researchAuditLink(item,ranked[index],cell) : null));
        }
    } else if (item.mode==='competitors' && item.brief.sources.competitors?.options.includes('routes')) {
        evidence = researchPanel('Сравнение маршрутов обращения',vectorTable(['Компания','Наблюдение'],item.competitors));
    } else if (hasReview && ['brand','product'].includes(item.mode)) {
        evidence = researchPanel('Что видно по осмотру','<p>'+esc(item.observations[item.mode==='brand'?'about':'catalog'])+'</p>');
    }
    const next = guide?.needs || (item.mode==='discovery'
        ? 'Для выбора страницы добавьте в бриф показатели Метрики.'
        : 'Поручение сохранено. Выбранные данные можно использовать для следующего шага исследования.');
    const topvisor=researchTopvisorResult(item);
    const site=item.mode==='custom' && hasReview?researchPanel('Наблюдения аудита сайта',
        vectorTable(['Страница','Наблюдение'],Object.entries(item.observations).map(([id,observation])=>[researchChoices.pages[id],observation]))):'';
    const guidance=item.mode==='discovery'&&(evidence||item.archivedAt)?'':
        researchPanel('Что делать дальше','<p>'+esc(item.mode==='custom'
            ? (evidence||topvisor||site?'Проверьте результаты и ограничения по выбранным данным.':'Для расчёта по этому запросу потребуются данные из блока «Данные и ограничения».')
            : next)+'</p>');
    return researchResultHead(item,researchChoices.modes[item.mode])
        +researchBriefResult(item)+researchCoverage(item)+evidence+topvisor+site+guidance;
}

function researchConversionResult(item) {
    const plan=item.conversionPlan||item.conversionProposal;
    const data=item.conversionResult;
    const {goals,sorts,datasets}=researchChoices.conversion;
    const links=item.archivedAt?'':researchReviseLink(item);
    const scriptPlan=`<p>${esc(goals[plan.goal]||'Цель требует уточнения')} · ${esc(sorts[plan.sort]||'Сортировка требует уточнения')} · до ${plan.limit} страниц.</p>`;
    let output;
    if (!data) {
        output='<p>В исходном запуске сохранились визиты. Для рейтинга нужна выгрузка по страницам входа с визитами и визитами по выбранной цели (для заявки — отправка формы). Используйте тот же период и каналы из брифа.</p>'+links;
    } else {
        const channels=data.channels.map(key=>researchChoices.brief.trafficChannels[key]).filter(Boolean);
        const context=`<p class="research-note">${esc(datasets[plan.dataset])} · ${esc(data.period)}${channels.length?' · '+esc(channels.join(', ')):''}</p>`;
        if (data.status==='needs_data') {
            output=context+`<p>Нужна выгрузка Метрики по страницам входа за указанный период и по выбранным каналам. Поля выгрузки — ${esc(data.missing)}.</p>`
                +links;
        } else {
            output=context+vectorTable(['Место','Страница входа','Визиты','Визиты с целью','Конверсия'],
                data.rows.map((row,index)=>[index+1,row.name+' '+row.url,fmt(row.visits),fmt(row.target),fmt(row.rate,2)+'%']))+links;
        }
    }
    const resultTitle=data?.status==='ready'?'Рейтинг страниц':'Нужны данные';
    const legacy=!data&&item.rows.length?'<details class="panel research-panel"><summary>Визиты из исходного результата</summary>'
        +vectorTable(['Страница входа','Визиты'],item.rows.map(row=>[row.name,fmt(row.visits)]))+'</details>':'';
    return researchResultHead(item,'Расчёт по страницам входа')+researchBriefResult(item)
        +researchPanel('Что проверим',scriptPlan)+researchPanel(resultTitle,output,'research-conversion-result')+legacy;
}

function researchResult(item) {
    return researchResultBody(item)+researchAgentPanel(item);
}

function researchResultBody(item) {
    if(item.fromDecision) {
        return researchResultHead(item,'Повторная проверка после замера.')
            +researchPanel('Что проверяем дальше',researchFollowupContext(item.fromDecision)+'<p>'+esc(item.task)
                +'</p><p>Для нового вывода нужен следующий сопоставимый срез и данные о доставке обращений. Поручение сохранено.</p>'+(item.archivedAt?'':researchReviseLink(item)));
    }
    if (item.conversionPlan || item.conversionProposal) return researchConversionResult(item);
    if (item.brief) return item.mode==='object'?researchAuditResult(item):researchStructuredResult(item);
    const guide = researchChoices.guides?.[item.mode];
    if (guide) return researchGuideResult(item,guide);
    const ranked=item.rows;
    const page=ranked.find(row=>row.id===query.get('page'))||ranked.find(row=>row.id===item.page);
    const visits=ranked.reduce((sum,row)=>sum+row.visits,0);
    const goal=researchChoices.goals[item.goal];
    const status=ranked.slice(0,3).some(row=>row.id===page.id)?ranked.slice(0,3):[...ranked.slice(0,3),page];
    const table=`<p class="research-note">${visits} визитов в выбранном сегменте · ранжирование по визитам.</p><div class="table-scroll research-table"><table><thead><tr><th scope="col">Страница входа</th><th scope="col">Визиты</th><th scope="col">Отказы</th><th scope="col">Целевые визиты</th></tr></thead><tbody>${status.map(row=>`<tr ${row.id===page.id?'class="research-selected"':''}><th scope="row"><a ${row.id===page.id?'aria-current="true"':''} href="${esc(researchHref('result',{id:item.id,page:row.id}))}"><span class="research-rank">${row.rank}</span>${esc(row.name)}</a></th><td>${row.visits}</td><td>${row.bounce}%</td><td>${row[item.goal]}</td></tr>`).join('')}</tbody></table></div>`;
    const questions=item.questions.filter(question=>question.page===page.id);
    const proposed=Object.entries(item.branches).filter(([,branch])=>branch.page===page.id);
    return researchResultHead(item,'Результат по выбранному сценарию.')
        + researchPanel('Исходное поручение',`<p class="research-task">${esc(item.task)}</p><div class="research-context"><span>${esc(item.period)}</span><span>${esc(researchChoices.segments[item.segment])}</span><span>Цель · ${esc(goal)}</span></div><h3>Главный вывод</h3><p>${esc(researchBriefTitle(item,ranked))}</p><details class="research-sources"><summary>Данные и условия расчёта</summary><p>${esc(researchChoices.channels[item.segment].join(' · '))}. Целевые визиты уже посчитаны по выбранной цели в выгрузке.</p><p>${esc(researchSources(['report','review','comparison']))}.</p></details>`,'research-summary')
        +researchPanel('Страницы входа',table+'<p class="research-note">Выберите страницу, чтобы перейти к её разбору ниже.</p>')
        +researchPanel('Разбор страницы «'+page.name+'»',`<p class="research-note">${esc(page.url)} · ${page.rank}-е место по визитам</p>
            <div class="research-metrics"><div><strong>${page.visits}</strong><span>Визиты</span></div>
            <div><strong>${page.depth.toLocaleString('ru-RU')}</strong><span>Глубина</span></div>
            <div><strong>${esc(page.time)}</strong><span>Время визита</span></div></div>
            <p>${esc(item.observations[page.id])}</p><p class="research-note">${esc(researchChoices.sources.review)}</p>
            ${item.mode==='discovery'&&!item.archivedAt?researchAuditLink(item,page,'Аудит этой страницы'):''}`)
        +researchPanel('Уточнения по странице',`
            ${item.archivedAt?'':`<div class="research-actions research-questions">${Object.entries(researchChoices.questions).filter(([key])=>key!=='free').map(([key,title])=>
                `<button type="button" class="btn" data-research-ask="${key}" data-page="${page.id}">${esc(title)}</button>`).join('')}</div>
            <form id="research-question" class="section-form" data-page="${page.id}"><label>Свой вопрос<input name="question" maxlength="600" placeholder="Что ещё нужно выяснить?" required></label>
            <button class="btn" type="submit">Сохранить вопрос</button></form><p class="research-feedback" role="status"></p>`}
            ${questions.length?`<div class="research-answers"><h3>Ответы и уточнения</h3>${questions.map(question=>researchQuestionCard(question,item,page.id)).join('')}</div>`:''}`)
        +(proposed.length?researchPanel('Варианты из исследования',`<div class="research-branches research-branch-cards">${proposed.map(([id,branch])=>
            `<article><h3>${esc(branch.title)}</h3><p>${esc(branch.change)}</p>
            ${researchLink(item.decisions[id]?'Продолжить вариант':'Открыть вариант','branch',{id:item.id,branch:id,page:page.id})}</article>`).join('')}</div>`):'');
}
function researchBranch(item, id, branch) {
    const origin=item.questions.find(question=>question.id===query.get('question')&&question.answer.branches?.includes(id));
    const related={...researchBack(item,branch.page,origin?.id),branch:id};
    const decision=item.decisions[id];
    const sameTitle=project().decisions.some(item=>item.title.trim().toLocaleLowerCase('ru')===branch.title.toLocaleLowerCase('ru'));
    const decisionAction=sameTitle?'Связать с существующим решением':'Создать черновик решения';
    const draftKinds=Object.keys(researchChoices.materials);
    researchCrumbs(item,branch);
    return researchHead(branch.title,`${researchChoices.pages[branch.page]} · ${branch.kind}`,researchLink('К результату','result',researchBack(item,branch.page,origin?.id)))
        + `<div class="research-grid">${researchPanel('Обоснование',`${origin?`<p class="research-note">Уточнение менеджера · ${esc(origin.text)}</p>`:''}<h3>Почему стоит рассмотреть</h3><p>${esc(branch.why)}</p><p class="research-note">${esc(researchSources(branch.sources))}</p><h3>Что предлагаем изменить</h3><p>${esc(branch.change)}</p><h3>Гипотеза эффекта</h3><p>${esc(branch.hypothesis)}</p><h3>Как измерим</h3><p>${esc(branch.measure)}</p>`)}${researchPanel('Следующее действие',`<div class="research-material-list">${draftKinds.map(kind=>`<article><h3>${esc(researchChoices.materials[kind])}</h3>${item.materials[id]?.[kind]?researchLink('Открыть черновик','material',{...related,kind}):`<button class="btn" data-research-material="${kind}" data-branch="${esc(id)}">Подготовить</button>`}</article>`).join('')}</div><div class="research-actions">${decision?`<a class="btn primary" href="#work/decision?id=${esc(encodeURIComponent(decision))}">Открыть карточку решения</a>`:`<button class="btn primary" data-research-decision="${esc(id)}">${decisionAction}</button>`}</div><p class="research-note">Можно создать черновик или связать исследование с найденным решением. Согласование и план открываются из карточки решения.</p><p class="research-feedback" role="status"></p>`)}</div>`
        +(!decision&&typeof vectorAiPanel==='function'?vectorAiPanel('research-decision',{target:item.id,branch:id,question:origin?.id}):'');
}
function researchMaterial(item, id, branch, kind) {
    const name=researchChoices.materials[kind];
    if (!name || !item.materials[id]?.[kind]) return researchBranch(item,id,branch);
    const origin=query.get('question');
    const related={...researchBack(item,branch.page,origin),branch:id};
    let body;
    if (kind==='brief') body=[['Объём работ',branch.change],['Поведение','Посетитель видит понятное следующее действие на компьютере и телефоне. Ожидаемые ссылки и ответ получателя проверяются перед выпуском.'],['Входные материалы','Взять текущий экран и наблюдения из исследования. Подтвердить тексты и назначение элементов перед передачей.'],['Приёмка','Проверить действия с клавиатуры и на узкой ширине. Контрольное действие должно попасть в согласованную цель.'],['Замер',branch.measure]];
    else if (kind==='presentation') body=[['Слайд 1 · Задача',item.task],['Слайд 2 · Основания',branch.why],['Слайд 3 · Изменение',branch.change],['Слайд 4 · Как проверить',branch.measure]];
    else body=[['Сценарий',branch.change],['Ожидаемый результат',branch.hypothesis]];
    const preview=kind==='concept'&&branch.preview?`<div class="research-preview"><h3>Попробовать маршрут</h3><div class="research-actions">${Object.keys(branch.preview).map((step,i)=>`<button class="btn" type="button" data-research-preview="${i}">${esc(step)}</button>`).join('')}</div><p id="research-preview-detail" role="status">Выберите задачу посетителя.</p></div>`:'';
    researchCrumbs(item,branch,name);
    return researchHead(name+' · '+branch.title,'Черновик.',researchLink('К обоснованию','branch',related))
        + researchPanel('Материал',`${body.map(([heading,copy])=>`<h3>${esc(heading)}</h3><p>${esc(copy)}</p>`).join('')}${preview}<p class="research-note">Из исследования «${esc(item.title)}». ${esc(researchSources(branch.sources))}.</p>`,'research-material')
        +(typeof vectorAiPanel==='function'?vectorAiPanel('research-material',{target:item.id,branch:id,material:kind}):'');
}

let researchCurrent=null;
render=function() {
    const version=++researchRequest;
    researchCurrent=null;
    researchCrumbPath='';
    if (!LIVE || !pageRoute.startsWith('research/')) {
        researchBaseRender();
        if (!LIVE) return;
        const toolbar=$('#main .local-bar');
        if (toolbar) toolbar.innerHTML='<span data-vector-project-note>Вектор</span>';
        if (pageRoute==='overview' || ['analytics/overview','analytics/pages','analytics/goals'].includes(pageRoute)) {
            $('#main .page-head')?.insertAdjacentHTML('beforeend',`<div class="head-actions">${researchLink('Начать исследование','new',pageRoute==='analytics/pages'?{mode:'object'}:pageRoute==='analytics/goals'?{mode:'goal'}:{},'btn primary')}</div>`);
        }
        if (pageRoute==='work/decision' && query.get('id')) {
            localAPI('research?decision='+encodeURIComponent(query.get('id'))).then(data=>{
                if (version!==researchRequest || !data.links.length) return;
                $('#main .page-head')?.insertAdjacentHTML('afterend',`<div class="research-return">${data.links.map(link=>researchLink('Обоснование в исследовании «'+link.title+'»','branch',{id:link.research,branch:link.branch,...(link.question?{question:link.question}:{})},'text-link')).join('')}</div>`);
            }).catch(error=>{if(version===researchRequest)toast(error.message);});
        }
        if (pageRoute==='work/task' && query.get('id')) {
            const taskId=query.get('id');
            const linked=project().decisions.filter(item=>item.planTaskIds?.includes(taskId)),decision=linked[0];
            if(decision&&project().vectorLive){
                if(query.get('tab')==='details')$('#section-task-form')?.insertAdjacentHTML('afterend','<div class="vector-task-origin"><span>Связанные решения</span>'+linked.map(item=>internal(item.title,'work/decision?id='+encodeURIComponent(item.id),'text-link')).join('')+'</div>');
                if(decision.researchDelivery)$('#main .page-head')?.insertAdjacentHTML('afterend',researchDeliveryCard(decision,taskId));
            }else if(decision)$('#main .page-head')?.insertAdjacentHTML('afterend',`<div class="research-return">${internal('Решение и основания','work/decision?id='+encodeURIComponent(decision.id),'btn')}</div>${decision.researchDelivery ? researchDeliveryCard(decision,taskId) : ''}`);
        }
        return;
    }
    nav();
    if (pageRoute!=='research/home') {
        const navLink=$('#navigation a[href="#research/home"]');
        navLink?.classList.add('active');
        navLink?.setAttribute('aria-current','location');
    }
    const main=$('#main');
    if(['research/flow','research/option'].includes(pageRoute) && typeof vectorGrowthPanel==='function'){
        researchCrumbs({title:pageRoute==='research/option'?'Вариант развития':'Результат исследования'});
        main.innerHTML='<div class="research-shell">'+vectorGrowthPanel()+'</div>';
        return;
    }
    const archiveOpen=Boolean(main.querySelector('.research-archive[open]'));
    main.innerHTML='<div class="panel" role="status">Открываем исследование…</div>';
    const id=query.get('id');
    const loadChoices=researchChoices?Promise.resolve({choices:researchChoices}):localAPI('research');
    const source = query.get('draft') || query.get('revise') || query.get('fromResearch');
    const chooseDirection=pageRoute==='research/new'&&!source&&!query.get('mode')&&project().vectorLive;
    const load = pageRoute==='research/new'&&!chooseDirection
        ? (source?localAPI('research?id='+encodeURIComponent(source)):loadChoices)
        : localAPI('research'+(pageRoute==='research/home'||!id?'':'?id='+encodeURIComponent(id)));
    Promise.all([loadChoices,load]).then(([catalog,data])=>{
        if (version!==researchRequest) return;
        researchChoices=catalog.choices;
        let markup;
        if (pageRoute==='research/new'&&!chooseDirection) markup=researchNew(data.item);
        else if (!data.item) markup=researchHome(data.items,archiveOpen);
        else if (data.item.status==='not_started') {
            goto(researchHref('new',{draft:data.item.id}).slice(1));
            return;
        } else {
            researchCurrent=data.item;
            const branchId=query.get('branch');
            const branch=Object.hasOwn(data.item.branches,branchId)?data.item.branches[branchId]:null;
            if (pageRoute==='research/material'&&branch) markup=researchMaterial(data.item,branchId,branch,query.get('kind'));
            else if (pageRoute==='research/branch'&&branch) markup=researchBranch(data.item,branchId,branch);
            else markup=researchResult(data.item);
        }
        main.innerHTML=`<div class="research-shell">${markup}</div>`;
        researchRestoreDraft(main.querySelector('#research-start'));
        main.querySelector('#research-delete-dialog')?.addEventListener('close',()=>{
            const menu=main.querySelector('.research-management');
            if (menu) {
                menu.open=false;
                menu.querySelector('summary').focus();
            }
        });
        if (researchCurrent?.archivedAt) {
            for (const control of main.querySelectorAll('[data-research-ask],#research-question :is(input,button),[data-research-material],[data-research-decision]')) {
                control.disabled = true;
            }
        }
        const question=query.get('question');
        const answer=pageRoute==='research/result'&&question?[...main.querySelectorAll('[data-question]')].find(item=>item.dataset.question===question):null;
        (answer||main.querySelector('h1'))?.focus();
    }).catch(error=>{if(version===researchRequest)main.innerHTML=empty('Исследование не открылось',error.message)+researchLink('К исследованиям','home');});
};

function researchFail(error) {
    const status=$('#research-delete-dialog[open] .research-feedback')||$('#main .research-feedback');
    if(status) status.textContent=error.message;
    else toast(error.message);
}
function researchApply(body,onReady,control) {
    const request=researchRequest;
    const buttons=Array.isArray(control)?control:control?[control]:[];
    for (const button of buttons) button.disabled=true;
    localAPI('research',body).then(data=>{if(request===researchRequest)onReady(data.item);})
        .catch(error=>{if(request===researchRequest)researchFail(error);})
        .finally(()=>{for (const button of buttons) button.disabled=false;});
}
document.addEventListener('change',event=>{
    const field=event.target;
    const form=field.closest('#research-start');
    if (!form) return;
    if (field.type==='checkbox') researchUpdateBrief(form);
    researchRefreshConversion(form);
    researchSaveDraft(form);
});
document.addEventListener('input',event=>{
    const field=event.target;
    const form=field.closest('#research-start');
    if (form && (field.id==='research-task' || field.id==='research-query-search')) {
        if (field.id==='research-task' && form.elements.conversionEnabled?.value==='1') {
            form.querySelector('[data-conversion-feedback]').textContent='Запрос изменён. Сверьте план или составьте его заново.';
        }
        researchSaveDraft(form);
    }
});
document.addEventListener('focusin',event=>{
    if (event.target.id==='research-task') event.target.removeAttribute('data-research-preset');
});
document.addEventListener('focusout',event=>{
    if (event.target.id==='research-title-input' && !event.target.hidden) researchFinishTitle(event.target);
});
document.addEventListener('keydown',event=>{
    if (event.key==='Enter' && event.target.id==='research-query-search' && !event.isComposing) {
        event.preventDefault();
        researchAddQuery(event.target.form);
        return;
    }
    if (event.target.id!=='research-title-input' || !['Enter','Escape'].includes(event.key)) return;
    event.preventDefault();
    researchFinishTitle(event.target,event.key==='Escape');
    $('[data-edit-research-title]')?.focus();
});
document.addEventListener('submit',event=>{
    const form=event.target;
    if(form.id==='research-start'){
        event.preventDefault();
        const buttons=[...form.querySelectorAll('button[type="submit"]')];
        if (!buttons.length || buttons.some(button=>button.disabled)) return;
        const action=event.submitter?.value==='saveDraft'?'saveDraft':'create';
        if (action==='create' && project().vectorLive && typeof vectorGrowthStart==='function') {
            const brief=researchBriefFields(new FormData(form),action);
            vectorGrowthStart(form,brief.mode,brief.task,brief.brief.sources,brief.title,brief.brief.period);
            return;
        }
        researchApply(researchBriefFields(new FormData(form),action),item=>{
            try { researchUpdateDraft(form.dataset.draftRoute,null); } catch {}
            if (action==='saveDraft') {
                toast('Исследование сохранено');
                goto(researchHref('new',{draft:item.id}).slice(1));
            } else goto(researchHref('result',{id:item.id,page:item.page}).slice(1));
        },buttons);
    }else if(form.id==='research-question'&&researchCurrent){
        event.preventDefault();
        researchAsk(form.dataset.page,'free',new FormData(form).get('question'),form.querySelector('button'));
    }
});
function researchAsk(page,topic,question,button) {
    researchApply({action:'ask',id:researchCurrent.id,page,topic,question},item=>{
        const latest=item.questions[item.questions.length-1];
        goto(researchHref('result',{id:item.id,page,question:latest.id}).slice(1));
    },button);
}
async function researchLocalLaunch(route, draft) {
    const params=new URLSearchParams(route.split('?')[1]);
    const revisions=params.get('revise');
    const parent=params.get('fromResearch');
    let mode=draft.mode||params.get('mode')||'discovery';
    if (revisions && !draft.mode) {
        const {item}=await localAPI('research?id='+encodeURIComponent(revisions));
        mode=item.mode;
    } else if (parent) mode='object';
    const entries=new FormData();
    entries.set('research_mode',Object.hasOwn(researchChoices.modes,mode)?mode:'discovery');
    entries.set('title',draft.title);
    entries.set('task',draft.fields.task||'');
    for (const [field,id] of [['revises',revisions],['fromResearch',parent],['fromDecision',params.get('from')]]) {
        if (id) entries.set(field,id);
    }
    for (const field of ['page','goal','period',...conversionFields]) {
        const value=draft.fields[field];
        if (value) entries.set(field,value);
    }
    for (const [name,value,checked] of draft.checks) {
        if (checked && !(name==='source' && researchChoices.brief.sources[value]?.disabled)) entries.append(name,value);
    }
    for (const value of draft.queries||[]) entries.append('topvisorQuery',value);
    return researchBriefFields(entries,'create');
}

async function researchHistoryAction(button) {
    const menu=button.closest('[data-history-record]');
    const id=menu.dataset.historyRecord;
    const action=button.dataset.historyAction;
    const version=researchRequest;
    button.disabled=true;
    try {
        if (menu.hasAttribute('data-history-local')) {
            const draft=researchDrafts()[id];
            if (!draft) throw new Error('Черновик недоступен. Обновите историю исследований.');
            if (action==='launch') {
                if (draft.archivedAt) throw new Error('Сначала восстановите черновик из архива.');
                await localAPI('research',await researchLocalLaunch(id,draft));
                researchUpdateDraft(id,null);
            } else {
                researchUpdateDraft(id,{...draft,archivedAt:action==='archive'?new Date().toISOString():undefined});
            }
        } else await localAPI('research',{action,id});
        if (version!==researchRequest) return;
        toast({launch:'Результат доступен в истории',archive:'Исследование в архиве',restore:'Исследование восстановлено'}[action]);
        render();
    } catch (error) {
        if (version===researchRequest) researchFail(error);
    } finally { button.disabled=false; }
}

document.addEventListener('click',event=>{
    const button=event.target.closest('button');
    if (!button) return;
    if (button.hasAttribute('data-research-conversion-preview')) {
        const form=button.form;
        const feedback=form.querySelector('[data-conversion-feedback]');
        const task=form.elements.task.value.trim();
        if (!task) {
            feedback.textContent='Введите запрос менеджера.';
            form.elements.task.focus();
            return;
        }
        const version=researchRequest;
        button.disabled=true;
        localAPI('research',{action:'previewConversion',task}).then(({proposal})=>{
            if (version!==researchRequest || form.elements.task.value.trim()!==task) return;
            feedback.textContent=proposal?'Проверьте параметры, которые извлёк сценарий.':
                'Сценарий распознаёт запрос на топ страниц по заявкам, обращениям или скачиваниям. Укажите цель и число страниц.';
            if (!proposal) return;
            form.querySelector('[data-conversion-editor]').innerHTML=researchConversionFields(proposal);
            researchRefreshConversion(form);
            researchSaveDraft(form);
            form.querySelector('.research-conversion-settings summary').focus();
        }).catch(error=>{ if (version===researchRequest) feedback.textContent=error.message; })
            .finally(()=>{ button.disabled=false; });
        return;
    }
    if (button.dataset.historyAction) {
        researchHistoryAction(button);
        return;
    }
    if (button.hasAttribute('data-add-query')) {
        researchAddQuery(button.form);
        return;
    }
    if (button.hasAttribute('data-remove-query')) {
        const form=button.form;
        button.closest('li').remove();
        researchQueryStatus(form);
        researchSaveDraft(form);
        form.querySelector('#research-query-search').focus();
        return;
    }
    if (button.hasAttribute('data-edit-research-title')) {
        const input=$('#research-title-input');
        button.setAttribute('aria-expanded','true');
        input.hidden=false;
        input.focus();
        input.select();
        button.hidden=true;
        return;
    }
    if (!researchCurrent) return;
    if (button.hasAttribute('data-request-research-delete')) {
        $('#research-delete-dialog').showModal();
        return;
    }
    if (button.hasAttribute('data-cancel-research-delete')) {
        $('#research-delete-dialog').close();
        return;
    }
    if (button.dataset.researchStatus) {
        const action=button.dataset.researchStatus;
        researchApply({action,id:researchCurrent.id,...(action==='delete'?{confirmed:true}:{})},()=>{
            toast({archive:'Исследование в архиве',restore:'Исследование восстановлено',delete:'Исследование удалено'}[action]);
            if (action==='restore') render();
            else goto('research/home');
        },button);
        return;
    }
    if (button.hasAttribute('data-research-directions')) {
        researchApply({action:'directions',id:researchCurrent.id},item=>{
            researchCurrent=item;
            $('#main .research-shell').innerHTML=researchResult(item);
            $('#research-directions')?.focus();
        },button);
        return;
    }
    const {researchAsk:ask,researchMaterial:material,researchDecision:decision,researchPreview:preview,branch,page}=button.dataset;
    if(ask)researchAsk(page,ask,null,button);
    if(material){
        const origin=query.get('question');
        const request=researchRequest;
        researchApply({action:'material',id:researchCurrent.id,branch,kind:material,question:origin},async item=>{
            try {
                if(item.decisions[branch] && material==='brief')await reloadLive(false);
                if(request===researchRequest)goto(researchHref('material',{id:item.id,branch,kind:material,...(origin?{question:origin}:{})}).slice(1));
            } catch(error) {
                if(request===researchRequest)researchFail(error);
            }
        },button);
    }
    if(decision)researchApply({action:'decision',id:researchCurrent.id,branch:decision,question:query.get('question')},item=>{
        reloadLive(false).then(()=>goto('work/decision?id='+encodeURIComponent(item.decisions[decision]))).catch(researchFail);
    },button);
    if(preview!==undefined){
        const branchData=researchCurrent.branches[query.get('branch')];
        $('#research-preview-detail').textContent=Object.values(branchData.preview)[Number(preview)];
        for(const control of $$('#main [data-research-preview]'))control.setAttribute('aria-pressed',String(control===button));
    }
});
const researchPreviousNext=paNext;
paNext=function(decision) {
    const stage=sectionStatus(decision);
    if(decision.researchDelivery && ['В плане','Внедрение','Тест','Подтверждено'].includes(stage)){
        return '<h2>'+esc(stage)+'</h2><p>Передача специалисту и релиз открываются из мероприятия.</p>'
            +decision.planTaskIds.map(id=>internal('Открыть мероприятие','work/task?id='+encodeURIComponent(id),'btn primary')).join('');
    }
    if(stage==='На согласовании') return '<p class="eyebrow">Следующий шаг</p><h2>На согласовании</h2>'
        +'<p>Зафиксируйте ответ клиента.</p>'
        +'<div class="research-actions"><button class="btn primary" data-pa-advance="Согласовано">Зафиксировать согласование</button>'
        +'<button class="btn" data-pa-advance="На проработке">Вернуть на доработку</button></div>';
    let panel=researchPreviousNext(decision);
    if(stage==='На проработке' && !decision.growthOrigin) panel += '<div class="research-return"><button class="btn" type="button" data-research-prepare>Заполнить параметры согласования</button></div>';
    if(stage==='Готово к согласованию') panel += '<p class="research-note">Менеджер проверил готовность. Следом фиксируется ответ клиента.</p>';
    if(stage==='Согласовано') panel += '<p class="research-note">До подтверждения записи мероприятие остаётся черновиком.</p>';
    if(stage==='В плане') panel += (decision.planTaskIds||[]).map(id=>internal('Открыть мероприятие','work/task?id='+encodeURIComponent(id),'btn')).join('');
    return panel;
};

async function researchPrepare(decision) {
    if(paOutbox['decision:'+decision.id]){toast('Дождитесь сохранения правок карточки.');return;}
    const detail=await localAPI('entity?kind=decision&id='+encodeURIComponent(decision.id));
    const liveDecision=project().decisions.find(item=>item.id===decision.id);
    if(pageRoute!=='work/decision'||query.get('id')!==decision.id)return;
    if(liveDecision?.version!==decision.version){toast('Карточка обновилась. Откройте форму ещё раз.');return;}
    const metrics=project().resultModel.data.metrics;
    const suggested=/презентаци|документ/i.test(decision.title)?'metric-demo-materials':'metric-demo-inquiries';
    const selected=decision.kpiMetricIds?.[0]||suggested;
    const inputs=(name,label,value)=>`<label>${label}<input name="${name}" value="${esc(value)}" required></label>`;
    const estimate=detail.estimate||{};
    const range=decision.forecastRange||{};
    openLocalDialog('Параметры согласования',`<form id="research-prepare" class="section-form" data-id="${esc(decision.id)}" data-version="${decision.version}" data-detail="${detail.version}">
        <p>Проверьте значения. После сохранения менеджер отдельно подтверждает готовность.</p>
        <label>Обоснование<textarea name="rationale" required>${esc(decision.rationale||decision.problem||'')}</textarea></label>
        ${selectField('metric','Показатель',Object.fromEntries(metrics.map(metric=>[metric.id,metric.name])),selected)}
        <div class="local-fields">${inputs('hoursMin','Минимум часов',estimate.hoursMin??2)}${inputs('hoursMax','Максимум часов',estimate.hoursMax??4)}</div>
        ${inputs('method','Способ проверки',detail.testing?.method||'Сравнить две сопоставимые выборки до и после изменения.')}
        ${inputs('pessimistic','Пессимистичный сценарий',range.pessimistic||'Изменений не замечено.')}
        ${inputs('base','Базовый сценарий',range.base||'Целевых действий стало больше.')}
        ${inputs('optimistic','Оптимистичный сценарий',range.optimistic||'Рост подтверждается в двух последовательных срезах.')}
        ${inputs('assumptions','Допущения',range.assumptions||'Состав трафика сопоставим, цель измеряется одинаково.')}
        ${inputs('horizon','Срок оценки',range.horizon||'14 дней после изменения.')}
        <button class="btn primary" type="submit">Сохранить параметры</button><p class="save-feedback" role="status"></p></form>`);
}
document.addEventListener('click',event=>{
    if(!event.target.closest('[data-research-prepare]'))return;
    const decision=project().decisions.find(item=>item.id===query.get('id'));
    if(decision)researchPrepare(decision).catch(error=>toast(error.message));
});
document.addEventListener('submit',async event=>{
    const form=event.target;
    if(form.id!=='research-prepare')return;
    event.preventDefault();
    const value=Object.fromEntries(new FormData(form));
    const submit=form.querySelector('button');submit.disabled=true;
    const current=project().decisions.find(item=>item.id===form.dataset.id);
    try {
        await localAPI('autosave',{kind:'decision',id:form.dataset.id,version:Number(form.dataset.version),
            detailVersion:Number(form.dataset.detail),mutationId:crypto.randomUUID(),data:{
                core:{rationale:value.rationale,kpi:current?.kpi||'Показатель результата',kpiMetricIds:[value.metric],
                    forecastRange:Object.fromEntries(['pessimistic','base','optimistic','assumptions','horizon'].map(key=>[key,value[key]]))},
                detail:{estimate:{hoursMin:value.hoursMin,hoursMax:value.hoursMax},testing:{method:value.method}}
            }});
        $('#local-dialog').close();await reloadLive();toast('Параметры согласования сохранены');
    }catch(error){form.querySelector('.save-feedback').textContent=error.message;}
    finally{if(submit.isConnected)submit.disabled=false;}
});
function researchDeliveryCard(decision,taskId) {
    const data=decision.researchDelivery;
    const stage=sectionStatus(decision);
    const release=data.release;
    const latest=data.checks?.findLast(item=>Number.isFinite(item.fact));
    const related={id:data.origin,branch:'routing',page:'contacts'};
    const form=(action,fields,submit)=> '<form class="section-form" data-vector-delivery="'+action+'" data-id="'+esc(decision.id)+'" data-task="'+esc(taskId)+'">'+fields+
        '<button class="btn primary" type="submit">'+esc(submit)+'</button><p class="save-feedback" role="status"></p></form>';
    const dateLabel=value=>value.split('-').reverse().join('.');
    let active='';
    if(stage==='В плане'){
        active=data.hasBrief ? form('handoff',
            '<label>Специалист<input name="assignee" value="Разработчик проекта" maxlength="120" required></label>'+
            '<label>Что проверяем при приёмке<textarea name="acceptance" required>На телефоне и компьютере видны три маршрута. Тема формы совпадает с выбранным отделом. Номер и переход по кнопке проверены на стенде.</textarea></label>',
            'Передать специалисту') : '<p>Подготовьте ТЗ в исходном варианте и вернитесь к мероприятию.</p>'+researchLink('К подготовке ТЗ','branch',related);
    }else if(stage==='Внедрение'){
        active=form('release',
            '<label>Дата релиза<input name="released" type="date" value="2026-11-30" required></label>'+
            '<label>Подтверждение выпуска<textarea name="proof" required>Приёмка: проверены три маршрута, выбор темы формы и номер отдела на стенде.</textarea></label>'+
            '<label><input name="accepted" type="checkbox" required> Реализация сверена с ТЗ</label>',
            'Зафиксировать релиз');
    }else if(stage==='Тест'){
        active=form('measure',selectField('case','Какой отчёт проверить',data.cases,'early'),'Запустить замер');
    }

    const handoff=data.handoff?
        '<h3>Передано специалисту</h3><p>'+esc(data.handoff.assignee)+'</p><p>'+esc(data.handoff.acceptance)+'</p>':'';
    const released=release?
        '<h3>Релиз и план замера</h3><p>Выпуск '+dateLabel(release.date)+'. '+esc(release.proof)+'</p>'+
        '<p>'+esc(release.segment)+'. База '+esc(release.baseline)+' из '+esc(release.visits)+' ('+esc(release.basePeriod)+'). Прогноз '+esc(release.target)+' визита с обращением за контрольное окно.</p>'+
        '<p>Контроль '+dateLabel(release.start)+' – '+dateLabel(release.end)+'. Первый замер '+dateLabel(release.due)+'.</p>':'';
    const result=latest?'<h3 tabindex="-1" data-vector-status>'+esc(latest.status)+'</h3><p>Срез от '+dateLabel(latest.asOf)+'.</p>'+
        (latest.fact!==undefined?'<p><strong>'+esc(latest.fact)+' из '+esc(latest.visits)+' ('+fmt(latest.ratio,2)+'%)</strong> против '+fmt(latest.baseRatio,2)+'% до релиза. Источник — '+esc(latest.source)+'.</p>'+
            '<p class="research-note">Сравнение показывает динамику. Доставку и правильность маршрутизации обращений нужно сверить отдельно.</p>':'')+
        (latest.events!==undefined?'<p>В отчёте '+latest.events+' срабатываний. Долю визитов с целью пока рассчитать нельзя.</p>':'')+
        '<p>'+esc(latest.next)+'</p>':'';
    const history=data.checks?.length?'<details><summary>История замеров ('+data.checks.length+')</summary><ul>'+
        data.checks.map(check=>'<li>'+dateLabel(check.asOf)+' · '+esc(check.status)+' — '+esc(check.next)+'</li>').join('')+'</ul></details>':'';
    const followup=latest?.fact!==undefined?
        researchLink('Начать повторное исследование','new',{mode:'object',from:decision.id},'btn'):'';
    return researchPanel('Внедрение и замер',
        '<p class="research-status">'+esc(stage)+'</p>'+
        (data.hasBrief?researchLink('Открыть ТЗ','material',{...related,kind:'brief'}):'')+
        handoff+released+result+active+history+followup,'vector-delivery');
}

document.addEventListener('submit',async event=>{
    const form=event.target;
    const action=form.dataset.vectorDelivery;
    if(!action)return;
    event.preventDefault();
    const decision=project().decisions.find(item=>item.id===form.dataset.id);
    const button=form.querySelector('button');
    const feedback=form.querySelector('.save-feedback');
    button.disabled=true;
    feedback.textContent='Сохраняем…';
    try {
        await localAPI('research',{...Object.fromEntries(new FormData(form)),action,
            id:decision.id,taskId:form.dataset.task,version:decision.version,detailVersion:decision.researchDelivery.detailVersion});
        await reloadLive();
        if(pageRoute==='work/task' && query.get('id')===form.dataset.task) {
            const heading=$('#main [data-vector-status]')||$('#main .vector-delivery h2');
            heading?.setAttribute('tabindex','-1');
            heading?.focus();
            toast('Изменения сохранены');
        }
    } catch(error) {
        feedback.textContent=error.message;
    } finally {
        if(button.isConnected)button.disabled=false;
    }
});

parseRoute();
if(LIVE)render();

document.addEventListener('keydown',event=>{
    const menu=$('.research-management[open]');
    if (event.key==='Escape' && menu?.contains(event.target) && !$('#research-delete-dialog[open]')) {
        menu.open=false;
        menu.querySelector('summary').focus();
    }
});
document.addEventListener('click',event=>{
    const menu=$('.research-management[open]');
    if (menu && !menu.contains(event.target) && !$('#research-delete-dialog[open]')) menu.open=false;
});
