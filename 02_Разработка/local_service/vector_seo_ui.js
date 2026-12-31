'use strict';

const seoRoutes = [
    ['overview','Сводка SEO','Семантика, позиции, аудит и решения'],
    ['semantics','Семантическое ядро','Все поисковые фразы проекта, группы, спрос и позиции'],
    ['map','SEO-карта','Страницы сайта и выбранные для них запросы'],
    ['metadata','Сниппеты и заголовки','Сравнение сайта и SEO-карты'],
    ['texts','SEO-тексты','Материалы для посадочных страниц'],
    ['statistics','Статистика','Видимость сайта и охват спроса по регионам'],
    ['positions','Динамика позиций по запросам','Изменения по датам замеров'],
    ['competitors','Карта конкурентов','Выдача, посадочные и сравнение страниц'],
    ['technical','Технический аудит','Наблюдения по URL и даты проверок'],
    ['opportunities','SEO-аудит и рекомендации','Точки роста охвата и трафика'],
    ['imports','Выгрузки','СЯ, позиции, снимки выдачи и технические проверки']
];
const seoKind = {core:'Семантика', positions:'Позиции', serp:'Снимки выдачи', technical:'Технический аудит',landing:'SEO-конкуренты',snippet:'Сниппеты',seo_material:'SEO-тексты и ТЗ'};
let seoCache = {};
let seoNotice = '';
let seoFilterTimer;
let seoFilterDraft;
const seoSearchValue = ()=>seoFilterDraft?.href===location.hash?seoFilterDraft.value:query.get('q')||'';

function seoHref(view, values={}) {
    const params = new URLSearchParams(Object.entries(values).filter(([, value])=>value !== '' && value != null));
    return '#seo/'+view+(params.size?'?'+params:'');
}

function seoPanel(title, body) {
    return '<section class="panel vector-widget vector-seo-panel">'+(title?'<h2>'+esc(title)+'</h2>':'')+body+'</section>';
}

function seoCriteria(data, view) {
    return '<form class="vector-seo-controls seo-tech-filter" data-seo-filter="'+view+'" data-seo-live>'
        +'<input type="search" name="q" aria-label="Адрес страницы" placeholder="Введите адрес страницы" value="'+esc(seoSearchValue())+'"></form>';
}

function seoPagination(data, view) {
    const options = Object.fromEntries(query);
    const make = (label,page)=>vectorLink(label,seoHref(view,{...options,page}), 'btn small');
    if (!data.total) return '';
    return '<nav class="vector-seo-controls" aria-label="Страницы списка"><span>'
        + (data.page*data.pageSize+1)+'–'+Math.min((data.page+1)*data.pageSize,data.total)+' из '+data.total+'</span>'
        +(data.page>0?make('Назад',data.page-1):'')
        +(data.total>(data.page+1)*data.pageSize?make('Далее',data.page+1):'')+'</nav>';
}

function seoRows(markup) {
    return '<div class="table-scroll"><table class="table vector-data-table">'+markup+'</table></div>';
}

function seoColumns(labels) {
    return '<thead><tr>'+labels.map(label=>'<th scope="col">'+esc(label)+'</th>').join('')+'</tr></thead>';
}

function seoExternal(url) {
    if (!url) return '—';
    return /^https?:\/\//i.test(url)
        ? '<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+esc(url)+'</a>'
        : esc(url);
}

const seoFlowLabels = {collect:'Собрать полное СЯ', expand:'Расширить СЯ', coverage:'Подобрать новые запросы', group:'Распределить по группам', assign:'Подбор запросов', metadata:'Подготовить сниппет', headings:'Подготовить заголовки', audit:'SEO-аудит на рост трафика'};
const seoStatuses = {optimization:'На оптимизации',reserve:'Резерв',excluded:'Исключён',candidate:'Кандидат'};
const seoSourceLink = (id,label,style='text-link')=>'<a class="'+style+'" href="/api/vector/seo/source?id='+encodeURIComponent(id)+'" download>'+esc(label)+'</a>';
const seoNumber = value=>value == null?'—':Number(value).toLocaleString('ru-RU');
const seoOption = (value,label,selected)=>'<option value="'+esc(value)+'"'+(value===selected?' selected':'')+'>'+esc(label)+'</option>';
const seoFlowLabel = (mode,url)=>mode==='assign'&&url?'Подобрать запросы для страницы':seoFlowLabels[mode];
const seoFlow = (mode,url='',primary=false)=>'<button type="button" class="btn'+(primary?' primary':'')+'" data-seo-flow="'+mode+'" data-url="'+esc(url)+'">'+seoFlowLabel(mode,url)+'</button>';
const seoSelected=new Map();
const seoCoreActions={group:'Изменить группу',purpose:'Изменить назначение',page:'Изменить страницу',delete:'Удалить'};
function seoCoreButtons(row) {
    return Object.entries(seoCoreActions).map(([id,label])=>
        '<button type="button" data-seo-core-action="'+id+'"'+(row?' data-key="'+esc(row.key)+'"':'')+'>'+label+'</button>').join('');
}
function seoCoreMenu(row,preview=false) {
    const action=preview?'data-kit-example':'popovertarget="seo-core-menu" data-seo-menu="'+esc(row.key)+'"';
    return '<button class="seo-row-edit" type="button" aria-label="Действия для «'+esc(row.query)+'»" '+action+'>'
        +'<svg viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"><circle cx="4" cy="10" r="1.7"/><circle cx="10" cy="10" r="1.7"/><circle cx="16" cy="10" r="1.7"/></svg></button>';
}
function seoCoreToolbar(data) {
    const collect=data.summary.total?'<button type="button" class="btn" disabled title="СЯ уже собрано. Для новых запросов используйте расширение.">Собрать полное СЯ</button>':seoFlow('collect','',true);
    return '<div class="seo-toolbar seo-core-toolbar">'+collect+seoFlow('expand','',!!data.summary.total)
        +'<button type="button" class="btn" data-seo-core-action="add">+ Добавить запросы</button></div>';
}

function seoOverviewMetrics(data) {
    const s=data.summary;
    const differences=data.pageRows.filter(p=>seoSnippetStatus(p).id==='diff').length;
    const metrics=[
        [s.total,'Полное СЯ',seoHref('semantics')],
        [s.optimization+(s.approvedGroups?s.pending:0),'На оптимизации',seoHref('semantics',{status:'optimization'})],
        [s.assignedPages,'Страниц с запросами',seoHref('map',{status:'assigned'})],
        [differences,'Отличия в сниппетах',seoHref('metadata',{status:'diff'})]
    ];
    return '<div class="seo-summary">'+metrics.map(([value,label,href])=>
        '<a href="'+esc(href)+'"><span>'+esc(label)+'</span><strong>'+seoNumber(value)+'</strong></a>').join('')+'</div>';
}
function seoCoreFilters(data) {
    const status=query.get('status')||(query.get('assigned')?'optimization':'');
    const choices=[['','Полное СЯ · '+seoNumber(data.summary.total)],['optimization','На оптимизации · '+seoNumber(data.summary.approvedGroups?data.summary.optimization+data.summary.pending:data.summary.optimization)],
        ...(data.summary.pending?[['pending','На развитие · '+seoNumber(data.summary.pending)]]:[]),
        ...(data.summary.candidates?[['candidate','Кандидаты · '+seoNumber(data.summary.candidates)]]:[]),
        ['reserve','Резерв · '+seoNumber(data.summary.reserve)],['excluded','Исключённые · '+seoNumber(data.summary.excluded)]];
    return '<nav class="seo-core-tabs" aria-label="Состав ядра">'+choices.map(([value,label])=>'<a href="'+esc(seoHref('semantics',{...Object.fromEntries(query),assigned:'',status:value,page:0}))+'" class="seo-core-tab'+(value===status?' selected':'')+'"'+(value===status?' aria-current="page"':'')+'>'+esc(label)+'</a>').join('')+'</nav>'
        +'<form class="seo-core-filters" data-seo-filter="semantics" data-seo-live><input type="hidden" name="status" value="'+esc(status)+'">'
        +'<label class="seo-search">Поиск<input type="search" name="q" placeholder="Запрос, группа или URL" value="'+esc(seoSearchValue())+'"></label>'
        +'<label>Группа<select name="group">'+seoOption('','Все группы',query.get('group')||'')+data.groups.map(g=>seoOption(g,g,query.get('group'))).join('')+'</select></label>'
        +seoRegionField(data)+'</form>';
}
function seoCompactTable(labels,rows,type='') {
    const keys={'seo-core-table':['query','group','base','phrase','position'],'seo-tech-table':['url','check','state','day']}[type];
    const key=query.get('sort')||keys?.[0];
    const desc=(query.get('order')||(['base','phrase'].includes(key)?'desc':'asc'))==='desc';
    let header=keys?vectorSortHead(labels,keys,{key,desc},'data-seo-sort'):seoColumns(labels);
    if(type==='seo-core-table'&&query.get('status')!=='candidate'){
        header=header.replace('<button','<input type="checkbox" data-seo-all aria-label="Выбрать все запросы на этой странице"><button');
    }
    const scrollLabel={'seo-snippet-matrix':'Таблица сниппетов','seo-comparison-table':'Сравнение сайтов','seo-map-table':'Запросы страницы','seo-doc-queries':'Запросы из ТЗ'}[type.split(' ')[0]];
    return '<div class="seo-table-wrap"'+(scrollLabel?' tabindex="0" role="region" aria-label="'+scrollLabel+'"':'')+'><table class="seo-compact-table '+type+'">'+header+'<tbody>'+rows+'</tbody></table></div>';
}
function seoSourceDemand(row,region,measure) {
    return seoNumber(row.frequencies?.[region+' · '+measure]);
}
function seoRegionField(data,allowAll=false) {
    const all=allowAll?seoOption('all','Все регионы',''):'';
    return '<label class="seo-region-field">Регион<select name="region">'+all+(data.regions.length?data.regions.map(r=>seoOption(r,r,query.get('region')||data.region)).join(''):seoOption('','Нет данных',''))+'</select></label>';
}
function seoPositionValue(row) {
    const observation=row.sitePosition;
    if(!observation) return '<span class="muted" title="Нет замера">—</span>';
    const date=seoDate(observation.day);
    const label=observation.rank==null?'Вне диапазона':String(observation.rank);
    return '<span class="seo-measure" title="'+esc(label+' · '+date)+'" aria-label="'+esc(label+' · '+date)+'">'+(observation.rank??'—')+'</span>';
}
function seoPositionCaption(data) {
    const scope=data.positionContext;
    return scope?'Позиции · '+scope.scope.split(' / ').join(' · ')+' · до '+seoDate(scope.day):'Позиции в выбранном регионе пока не загружены';
}

function developmentHref(mode,group='') {
    return '#research/new?mode='+mode+(group?'&group='+encodeURIComponent(group):'');
}

function seoDevelopment(data) {
    const publication=query.get('mode')==='publication';
    const formats=publication?['Статья','Новость','Кейс','Проект','Исследование']:['Листинг','Категория','Страница услуги','Раздел','Страница выдачи'];
    const group=query.get('group')||'';
    const rows=data.rows.filter(row=>group&&row.group===group);
    const auto=publication?'Подобрать темы по трафику, запросам и отраслевым публикациям.':'Найти пробелы в структуре, оценить спрос и сравнить страницы конкурентов.';
    const manual=publication?'Выбрать запросы, задать тему или получить варианты.':'Указать раздел, аудиторию и задачу новой страницы.';
    const formatOptions=formats.map(name=>seoOption(name,name,'')).join('');
    const task=publication?'Например, объяснить, как выбрать систему для конкретной модели техники.':'Например, собрать комплектующие по типу техники и вести к заявке.';
    return seoPanel('', '<form class="section-form seo-development" data-seo-development>'
        +'<fieldset class="seo-dev-method"><legend>Как начать</legend>'
        +[['brief','По брифу',manual],['analysis','ИИ-решения',auto]].map(([mode,title,note],i)=>
            '<label><input type="radio" name="method" value="'+mode+'"'+(i?'':' checked')+'><span><strong>'+title+'</strong><small>'+note+'</small></span></label>').join('')+'</fieldset>'
        +'<div class="seo-dev-fields"><label>Формат<select name="format">'+formatOptions+'</select></label>'
        +'<label data-seo-dev-auto hidden>Формат<select name="autoFormat" disabled>'+seoOption('','Подобрать по данным','')+formatOptions+'</select></label>'
        +'<fieldset data-seo-dev-manual><input type="hidden" name="scope" value="keywords">'
        +'<div class="growth-target-picker" data-target-picker><label for="growth-target-search">Поисковые запросы · до 10</label>'
        +'<div class="growth-target-field"><div data-target-chips></div><input id="growth-target-search" type="search" role="combobox" autocomplete="off" aria-autocomplete="list" aria-expanded="false" aria-controls="growth-target-options" placeholder="Начните вводить поисковый запрос"></div>'
        +'<div id="growth-target-options" class="growth-target-options" role="listbox" aria-label="Подсказки" hidden></div><small data-target-status role="status"></small></div>'
        +'<div class="seo-dev-topic"><label>Тема<input name="topic" maxlength="180" required value="'+esc(rows.length?group:'')+'" placeholder="Введите тему"></label>'
        +'<label class="seo-dev-suggest"><input type="checkbox" name="suggest"> Предложить тему с помощью ИИ</label></div>'
        +(publication?'':'<label>Родительский раздел<select name="parentUrl">'+seoOption('','Подобрать по SEO-карте','')
            +data.pages.map(page=>seoOption(page.url,page.title+' · '+page.url.replace(/^https?:\/\/[^/]+/,'') ,'')).join('')+'</select></label>'
            +'<label>Для кого создаём страницу?<input name="audience" maxlength="300" placeholder="Например, инженеры по эксплуатации"></label>'
            +'<label>Целевое действие<input name="goal" maxlength="300" placeholder="Например, запросить комплектацию"></label>')
        +'<label>Описание · необязательно<textarea name="description" rows="2" maxlength="1200" placeholder="'+(publication?'Что важно рассказать читателю?':'Какие позиции, фильтры и блоки нужны?')+'"></textarea></label></fieldset>'
        +'<label data-seo-dev-task>Задача<textarea name="task" rows="3" maxlength="2000" required placeholder="'+esc(task)+'"></textarea></label>'
        +'</div><div class="seo-toolbar"><button type="submit" class="btn primary" data-seo-dev-submit>'
        +(publication?'Сгенерировать публикацию':'Подготовить ТЗ')+'</button></div><p role="status"></p></form>');
}

function seoDevelopmentSetup(){
    const form=$('[data-seo-development]');
    if(!form||form.growthTargets)return;
    const group=query.get('group');
    const rows=seoCache.data.rows.filter(row=>group&&row.group===group);
    form.growthTargets={keywords:rows.slice(0,10).map(row=>({value:row.query,label:row.query}))};
    targetChips(form.querySelector('[data-target-picker]'));
    if(rows.length>10)form.querySelector('[data-target-status]').textContent='Выбраны первые 10 запросов группы. Можно изменить состав.';
}
document.addEventListener('change',event=>{
    const form=event.target.closest('[data-seo-development]');
    if(!form||!['method','suggest'].includes(event.target.name))return;
    const auto=form.elements.method.value==='analysis';
    const manual=form.querySelector('[data-seo-dev-manual]');
    manual.hidden=manual.disabled=auto;
    form.elements.format.disabled=form.elements.format.closest('label').hidden=auto;
    form.elements.autoFormat.disabled=form.elements.autoFormat.closest('label').hidden=!auto;
    form.elements.task.required=!auto;
    form.querySelector('[data-seo-dev-task]').firstChild.textContent=auto?'Уточнение · необязательно':'Задача';
    const suggest=form.elements.suggest.checked;
    form.elements.topic.disabled=suggest;
    form.elements.topic.required=!suggest;
    form.elements.topic.placeholder=suggest?'ИИ предложит варианты по запросам':'Введите тему';
    form.querySelector('[data-seo-dev-submit]').textContent=auto?'Найти решения':suggest?'Предложить темы':
        query.get('mode')==='publication'?'Сгенерировать публикацию':'Подготовить ТЗ';
    form.querySelector('[role=status]').textContent='';
});
document.addEventListener('submit',async event=>{
    const form=event.target;
    if(!form.matches('[data-seo-development]'))return;
    event.preventDefault();
    const status=form.querySelector('[role=status]');
    const fields=Object.fromEntries(new FormData(form));
    const direct=fields.method==='brief'&&!fields.suggest;
    const targets=fields.method==='brief'?form.growthTargets.keywords.map(row=>row.value):[];
    if(fields.method==='brief'&&!targets.length){status.textContent='Выберите хотя бы один поисковый запрос.';return;}
    if(direct&&!fields.topic.trim()){status.textContent='Введите тему или отметьте «Предложить тему с помощью ИИ».';return;}
    const buttons=form.querySelectorAll('button[type=submit]');
    buttons.forEach(button=>button.disabled=true);
    status.textContent='Запускаем исследование…';
    try{
        const result=await localAPI('vector/seo',{action:'workspace-develop',kind:query.get('mode'),
            stage:direct?'material':'ideas',...fields,format:fields.format||fields.autoFormat,targets});
        if(form.isConnected)location.hash='#research/flow?id='+encodeURIComponent(result.id);
    }catch(error){status.textContent=error.message;}
    finally{buttons.forEach(button=>button.disabled=false);}
});

function seoSemantics(data) {
    const status=query.get('status')||'';
    if(status==='candidate')seoSelected.clear();
    const rows=data.rows.map(r=>{
        if(seoSelected.has(r.key))seoSelected.set(r.key,r);
        const candidate=r.status==='candidate';
        const wait=r.pending;
        const target=candidate?(r.targetLabel||r.target):wait?r.selection.title:'';
        const check=candidate?'':'<input type="checkbox"'+(seoSelected.has(r.key)?' checked':'')+' data-seo-select="'+esc(r.key)+'" aria-label="Выбрать «'+esc(r.query)+'»">';
        return '<tr><td class="seo-phrase"><div>'+check+'<a href="'+esc(seoHref('positions',{keyword:r.query,scope:data.positionContext?.scope}))+'">'+esc(r.query)+'</a></div></td><td class="seo-group">'+esc(r.group||'Без группы')+'</td>'
            +'<td class="seo-num">'+seoSourceDemand(r,data.region,'широкая')+'</td><td class="seo-num">'+seoSourceDemand(r,data.region,'в кавычках')+'</td><td class="seo-num">'+seoPositionValue(r)+'</td>'
            +'<td><span class="seo-state '+r.status+'">'+(wait?'На развитие':r.selection?.projectPath&&r.assigned===r.selection.projectPath?'Проектный путь':seoStatuses[r.status])+'</span>'
            +(r.assigned?'<a class="seo-target-link" href="'+esc(seoHref('map',{q:r.assigned}))+'" title="'+esc(r.assigned)+'">'+esc(r.assigned.replace(/^https?:\/\/[^/]+/,'')||'/')+'</a>':target?'<small class="seo-selection-note">'+esc(target)+'</small>':'')
            +'</td><td>'+(candidate?'':seoCoreMenu(r))+'</td></tr>';
    }).join('');
    const development=status==='pending'?'<div class="seo-toolbar">'
        +vectorLink('Создать публикацию',developmentHref('publication',query.get('group')),'btn small')
        +vectorLink('Расширить структуру',developmentHref('structure',query.get('group')),'btn small')+'</div>':'';
    if(seoSelected.size)queueMicrotask(()=>{
        if($('.seo-core-bar'))seoCoreSelection();
    });
    return seoJobs(data)+seoPanel('',development+seoCoreToolbar(data)+seoCoreFilters(data)
        +(rows?seoCompactTable(['Запрос','Группа','Базовая','Фразовая','Позиция','Оптимизация',''],rows,'seo-core-table')+seoPagination(data,'semantics'):'<p class="muted">Запросы по этим условиям не найдены.</p>')
        +(status!=='candidate'?'<div id="seo-core-menu" popover></div><div class="seo-core-bar" hidden role="group" aria-label="Выбранные запросы"><span role="status"></span>'+seoCoreButtons()+'<button type="button" data-seo-unselect aria-label="Снять выделение">×</button></div>':'')
        +'<div class="seo-table-caption">'+(data.summary.sourceCore?seoSourceLink('approved-core','Исходное СЯ · '+seoNumber(data.summary.sourceCore)+' строк (CSV)'):'')+'<span>— нет записанной позиции</span>'+'<span>'+esc(seoPositionCaption(data))+'</span>'+(data.summary.sourceSelection?seoSourceLink('map','Скачать SEO-карту (XLSX)'):vectorLink('Загрузить данные','#seo/imports'))+'</div>');
}
function seoPageSearch(view,filters='') {
    const clear=query.get('q')?'<button type="button" class="btn small" data-seo-clear>Все страницы</button>':'';
    return '<form class="vector-seo-controls seo-page-filter" data-seo-filter="'+view+'" data-seo-live><label>Страница<input name="q" type="search" placeholder="Название или URL" value="'+esc(seoSearchValue())+'"></label>'
        +filters+clear+'</form>';
}
function seoPageContext() {
    return {from:query.get('from'),q:query.get('q'),status:query.get('status'),region:query.get('region'),scope:query.get('scope')};
}
function seoPageHref(url,tab='',mode='') {
    const context=seoPageContext();
    return seoHref('page',{...context,url,tab,mode,region:seoCache.data?.region??context.region});
}
function seoPageName(p) {
    const title=seoActionLink(p.title,seoPageHref(p.url));
    return '<div class="seo-page-name"><b>'+title+'</b><small>'+(p.planned?esc(p.url)+' · рабочий адрес':seoExternal(p.url))+'</small></div>';
}
function seoQueryActions(row,primary) {
    const star='<svg viewBox="0 0 24 24" fill="'+(primary?'currentColor':'none')+'" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="m12 2 3.1 6.4 7.1 1-5.1 5 .9 7.1-6-3.4-6 3.4.9-7.1-5.1-5 7.1-1z"/></svg>';
    const bin='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></svg>';
    const label=primary?'Основной запрос':'Сделать основным';
    return '<td class="seo-query-actions"><button class="seo-row-edit" type="button" data-seo-primary="'+esc(row.key)+'" aria-pressed="'+primary+'" title="'+label+'" aria-label="'+label+' · '+esc(row.query)+'"'+(primary?' disabled':'')+'>'+star+'</button>'
        +'<button class="seo-row-edit" type="button" data-seo-remove="'+esc(row.key)+'" title="Убрать со страницы" aria-label="Убрать запрос '+esc(row.query)+'">'+bin+'</button></td>';
}

function seoMapQueries(page,data,editable=false) {
    const regions=data.regions;
    const rows=page.queries.map(r=>{
        const primary=page.primary===r.key;
        const phrase=seoActionLink(r.query,seoHref('positions',{keyword:r.query,scope:data.positionContext?.scope}));
        const actions=editable?seoQueryActions(r,primary):'';
        return '<tr><th scope="row">'+phrase+(primary&&!editable?'<small class="seo-secondary">Основной запрос</small>':'')+'</th>'
            +regions.map(region=>'<td class="seo-num">'+seoSourceDemand(r,region,'в кавычках')+'</td>').join('')
            +'<td class="seo-num">'+seoPositionValue(r)+'</td>'+actions+'</tr>';
    }).join('');
    const labels=['Запрос',...regions,'Позиция'+(data.region?' · '+data.region:'')];
    if(editable)labels.push('Действия');
    return seoCompactTable(labels,rows,editable?'seo-map-table seo-edit-table':'seo-map-table');
}
function seoMap(data) {
    const status=query.get('status')||'';
    const needs=p=>p.inPlan&&p.withDemand<5;
    const tabs=[['','Все страницы',()=>true],['assigned','С запросами',p=>p.queryCount>0],
        ['empty','Без запросов',p=>!p.queryCount],['needs','Нужен подбор',needs]];
    const active=tabs.find(([id])=>id===status)||tabs[0];
    const filters={q:query.get('q'),region:data.region};
    const nav='<nav class="seo-core-tabs" aria-label="Страницы SEO-карты">'+tabs.map(([id,label,match])=>
        '<a class="seo-core-tab'+(active[0]===id?' selected':'')+'" href="'+esc(seoHref('map',{...filters,status:id}))+'"'
        +(active[0]===id?' aria-current="page"':'')+'>'+label+' · '+data.pages.filter(match).length+'</a>').join('')+'</nav>';
    const pages=data.pageRows.filter(active[2]);
    const picks=pages.filter(p=>p.queries.length<10);
    const rows=pages.map(p=>'<article class="seo-page-card"><header>'+seoPageName(p)
        +'</header>'
        +(p.queries.length?seoMapQueries(p,data):'<p class="muted">Запросы пока не назначены.</p>')
        +(p.review?.length?'<details class="seo-source-text"><summary>Проверить спрос · '+p.review.length+'</summary><div>'+p.review.map(r=>'<p>'+esc(r.query)+'<small class="seo-secondary">'+esc([r.stage,r.reason].filter(Boolean).join(' · '))+'</small></p>').join('')+'</div></details>':'')
        +'<div class="seo-toolbar">'+vectorLink(p.queries.length?'Изменить запросы':'Выбрать запросы',seoPageHref(p.url,'queries'),'btn small')
        +(p.queries.length<10?vectorLink('Подобрать с Qwen',seoPageHref(p.url,'queries','assign'),'btn small'):'')
        +(p.queries.length?vectorLink('Сниппеты',seoPageHref(p.url,'metadata'),'btn small')+vectorLink('SEO-тексты',seoPageHref(p.url,'texts'),'btn small'):'')+'</div></article>').join('');

    return seoJobs(data)+seoPanel('',nav+seoPageSearch('map',seoRegionField(data))
        +'<div class="seo-toolbar seo-core-toolbar">'+(picks.length?'<button class="btn primary" type="button" data-seo-bulk>Подобрать запросы с Qwen</button>':'')
        +(data.summary.pending?vectorLink('Запросы без страницы · '+data.summary.pending,seoHref('semantics',{status:'pending',region:data.region}),'btn'):'')
        +(data.summary.sourceSelection?seoSourceLink('map','Скачать XLSX','btn'):'')+'</div>'
        +'<div class="seo-page-list">'+(rows||'<p>Страницы не найдены.</p>')+'</div>'
        +(data.distribution?.length?'<details class="seo-source-text"><summary>Распределение СЯ · '+data.distribution.length+' фраз · мониторинг '+data.summary.monitored+'</summary><div>'
            +seoSourceLink('distribution','Скачать распределение (CSV)')+seoCompactTable(['Запрос','Страница или тема','Назначение','Позиция 03.12','Выдача 07.12','Мониторинг'],data.distribution.map(r=>'<tr><td>'+esc(r.query)+'</td><td>'+esc(r.title)+'<small class="seo-secondary">'+esc(r.url||r.projectPath||r.pathLabel)+'</small></td><td>'+esc(r.stage+' · '+r.role)+'</td><td>'+seoNumber(r.position03)+'</td><td>'+esc(r.serp||'—')+'</td><td>'+(r.monitor?'Да':'—')+'</td></tr>').join(''),'seo-distribution-table')+'</div></details>':'')
        +seoAssignmentHistory(data));
}

function seoAssignmentHistory(data) {
    const history=data.history.map(item=>'<details class="seo-source-text"><summary>'+esc(new Date(item.created).toLocaleString('ru-RU'))+' · '+item.changes.length+' изменений</summary><div>'
        +item.changes.map(c=>Object.hasOwn(c,'primaryBefore')?'<p><b>Основной запрос</b><br>'+esc(c.primaryBefore||'—')+' → '+esc(c.primaryAfter||'—')+'</p>'
            :'<p><b>'+esc(c.key)+'</b><br>'+esc(c.before||'Резерв')+' → '+esc(c.after||'Резерв')+'</p>').join('')
        +'<button type="button" class="btn" data-seo-restore="'+item.id+'">Вернуть прежний состав</button></div></details>').join('');
    return '<details class="seo-source-text"><summary>История назначений</summary><div>'+(history||'<p>Здесь появятся изменения после сохранения.</p>')+'</div></details>';
}

function seoBulkDialog(data) {
    const available=data.pages.filter(p=>p.queryCount<10);
    const need=available.filter(p=>p.inPlan&&p.withDemand<5);
    const status=query.get('status')||'';
    const picked=new Set(data.pageRows.filter(p=>status==='empty'?!p.queryCount:status==='assigned'?p.queryCount:status==='needs'?need.includes(p):true).map(p=>p.url));
    const visible=available.filter(p=>picked.has(p.url));
    const scope=status==='empty'?'Без запросов':'На текущей вкладке';
    const checkbox=p=>'<label class="seo-proposal-item"><input type="checkbox" name="urls" value="'+esc(p.url)+'"'
        +(picked.has(p.url)?' checked':'')+'><span>'+esc(p.title)+'<small>Назначено '+p.queryCount+' · со спросом '+p.withDemand+'</small></span></label>';
    openLocalDialog('Подбор запросов для страниц','<form class="section-form" data-seo-generate="assign"><p>Qwen предложит дополнения из резерва СЯ. Проверьте их перед назначением.</p>'
        +'<label>Страницы<select name="batch"><option value="visible">'+scope+' · '+visible.length+'</option><option value="needs">Нужен подбор · '+need.length+'</option><option value="selected">Выбрать страницы</option></select></label>'
        +'<p class="muted">«Нужен подбор» — страницы в работе, у которых меньше пяти запросов со спросом. Всего без запросов — '+data.pages.filter(p=>!p.queryCount).length+'.</p>'
        +visible.map(p=>'<input type="hidden" name="visible" value="'+esc(p.url)+'">').join('')
        +'<div class="seo-pick-list" hidden>'+available.map(checkbox).join('')+'</div>'
        +'<input type="hidden" name="region" value="'+esc(data.region)+'"><p class="muted">Регион — '+esc(data.region)+'</p>'
        +'<button type="submit" class="btn primary">Запустить подбор</button><p role="status"></p></form>');
}

function seoPoolSearch(data,page,term,selected) {
    if(!term)return [];
    const review=new Set((page.review||[]).map(r=>r.key));
    const matches=data.pool.filter(r=>!selected.has(r.key)&&(r.query+' '+r.group).toLowerCase().includes(term));
    return matches.sort((a,b)=>Number(review.has(b.key))-Number(review.has(a.key))
        ||Number(Boolean(a.assigned))-Number(Boolean(b.assigned))||(b.frequency??-1)-(a.frequency??-1));
}
function seoSavePage(data,page,selected,primary=page.primary||selected[0]||'') {
    const before=Object.fromEntries(data.pool.map(r=>[r.key,r.assigned]));
    return localAPI('vector/seo',{action:'workspace-page',url:page.url,before,selected,primary,beforePrimary:page.primary});
}
async function seoChangeQuery(key,remove) {
    const data=seoCache.data,page=data.pageRows[0];
    const remaining=page.queries.filter(r=>!remove||r.key!==key);
    const primary=remove?(key===page.primary?remaining[0]?.key||'':page.primary):key;
    if(remove){
        const note=key===page.primary&&primary?' Основным станет «'+primary+'».':'';
        if(!confirm('Убрать «'+key+'» со страницы? Запрос останется в СЯ.'+note))return;
    }
    const panel=$('.seo-edit-table').closest('section');
    panel.inert=true;
    try {
        await seoSavePage(data,page,remaining.map(r=>r.key),primary);
        if(seoCache.data===data)seoRefresh();
        toast(remove?'Запрос убран со страницы':'Основной запрос изменён');
    }catch(error){panel.querySelector('[role=status]').textContent=error.message;}
    finally{panel.inert=false;}
}

function seoMetadataFields(item) {
    return [...(item?.title?[['Title','title'],['Description','description']]:[]),...(item?.h1?[['H1','h1']]:[])].map(([label,key])=>'<div class="seo-meta-field"><dt>'+label+'</dt><dd>'+esc(item?.[key]||'—')+'</dd></div>').join('')
        +(item?.blocks?.length?'<div class="seo-meta-field"><dt>Заголовки и блоки</dt><dd><ul>'+item.blocks.map(b=>'<li>'+esc(b)+'</li>').join('')+'</ul></dd></div>':'');
}
function seoSnippetStatus(page) {
    const site=page.actual, plan=page.sourceSnippet;
    if(!plan)return {id:'missing',label:'Нет в SEO-карте'};
    if(!site.day||site.state)return {id:'check',label:'Нужна проверка'};
    const fields=['Title','Description'].filter(name=>(site[name.toLowerCase()]||'')!==(plan[name.toLowerCase()]||''));
    return fields.length?{id:'diff',label:'Есть отличия',fields}:{id:'match',label:'Совпадает'};
}
function seoMetadata(data) {
    const tabs=[['','Все страницы'],['diff','Есть отличия'],['missing','Нет в SEO-карте'],['check','Нужна проверка'],['match','Совпадают']];
    const active=query.get('status')||'';
    const pages=data.pageRows.map(p=>({p,status:seoSnippetStatus(p)}));
    const nav='<nav class="seo-core-tabs" aria-label="Сравнение сниппетов">'+tabs.map(([id,label])=>{
        const count=pages.filter(row=>!id||id===row.status.id).length;
        return '<a class="seo-core-tab'+(active===id?' selected':'')+'"'+(active===id?' aria-current="page"':'')
            +' href="'+esc(seoHref('metadata',{status:id,q:query.get('q')}))+'">'+label+' · '+count+'</a>';
    }).join('')+'</nav>';
    const rows=pages.filter(row=>!active||row.status.id===active).sort((a,b)=>tabs.findIndex(t=>t[0]===a.status.id)-tabs.findIndex(t=>t[0]===b.status.id)).map(({p,status})=>{
        const link=seoHref('page',{url:p.url,tab:'metadata',from:'metadata',status:active,q:query.get('q')});
        const fields=status.fields?.join(', ')||p.actual.state||'';
        const date=day=>day?esc(seoDate(day)):'—';
        const site=p.actual.day&&!p.actual.state?['Title','Description'].filter(k=>!p.actual[k.toLowerCase()]):[];
        return '<tr><th scope="row">'+seoActionLink(p.title,link)+'<small class="seo-secondary">'+esc(p.url.replace(/^https?:\/\/[^/]+/,''))+'</small></th>'
            +'<td><a class="seo-verdict '+status.id+'" href="'+esc(link)+'">'+status.label+'</a>'
            +(fields?'<small class="seo-secondary">'+esc(fields)+'</small>':'')+'</td>'
            +'<td data-sort-value="'+esc(p.actual.day||'')+'">'+date(p.actual.day)+(site.length?'<small class="seo-secondary">Нет '+site.join(', ')+'</small>':'')+'</td>'
            +'<td data-sort-value="'+esc(p.sourceSnippet?.revisionDay||'')+'">'+date(p.sourceSnippet?.revisionDay)+'</td>'
            +'<td>'+seoActionLink('Заголовки',link.replace('tab=metadata','tab=headings'))+'</td></tr>';
    }).join('');
    const topics=data.topicSnippets?.length?'<details class="seo-source-text"><summary>Темы без адреса · '+data.topicSnippets.length+'</summary><div>'+data.topicSnippets.map(s=>'<details class="seo-source-text"><summary>'+esc(s.pageTitle)+'</summary><div><dl>'+seoMetadataFields(s)+'</dl></div></details>').join('')+'</div></details>':'';
    return seoPanel('',nav+seoPageSearch('metadata',data.counts.snippet?seoSourceLink('snippets','Скачать XLSX','btn'):'')
        +(rows?seoCompactTable(['Страница','Сниппет','Проверка сайта','Редакция карты','H1–H6'],rows,'seo-snippet-matrix seo-overview-table'):'<p>Страницы не найдены.</p>')+topics);
}

function seoPositionControls(data,point) {
    const contexts=data.positionContexts;
    const source=contexts.length>1?'<label>Выгрузка<select name="scope">'+contexts.map(c=>
        seoOption(c.scope,seoScopeLabel(c.scope),data.positionContext.scope)).join('')+'</select></label>':'';
    const date=point?'<label>Дата замера<select name="day">'+(data.dates||data.statistics.map(row=>row.day)).map(day=>
        seoOption(day,seoDate(day),point.day)).join('')+'</select></label>':'';
    return '<div class="vector-seo-controls seo-measure-controls" data-seo-measures>'+seoRegionField(data)+source+date+'</div>';
}

function seoStats(data) {
    const point=data.statistics.find(r=>r.day===query.get('day'))||data.statistics[0];
    const controls=seoPositionControls(data,point);
    if(!point)return seoPanel('',controls+'<p>В этом регионе пока нет замеров позиций.</p>');
    const visible=point.bands.at(-1);
    const cards=[['Запросов в замере',point.measured],['В ТОП-100',visible.count],['Средняя позиция',point.average],['Охват спроса',visible.coverage]];
    const totals='<div class="seo-summary">'+cards.map(([label,value])=>'<div><span>'+label+'</span><strong>'+seoNumber(value)+'</strong></div>').join('')+'</div>';
    const rows=point.bands.map(b=>{
        const label=b.limit===100?'ТОП-100 · видимые':'ТОП-'+b.limit;
        const missing=b.count-b.known;
        const href=seoHref('positions',{region:data.region,scope:data.positionContext.scope,day:point.day,top:b.limit});
        return '<tr data-seo-band><th scope="row">'+seoActionLink(label,href)+'</th><td class="seo-num">'+seoNumber(b.count)+'</td>'
            +'<td class="seo-num">'+seoNumber(b.average)+'</td><td><meter aria-label="Доля запросов в '+label+'" value="'+b.count+'" max="'+point.measured+'"></meter></td>'
            +'<td class="seo-num">'+seoNumber(b.coverage)+(missing?'<small class="seo-secondary">Без частоты · '+missing+'</small>':'')+'</td></tr>';
    }).join('');
    const method='<details class="seo-tech-detail"><summary>Как считаются показатели</summary><p>Учитываются запросы рабочего СЯ в выбранной выгрузке на эту дату. Средняя позиция рассчитана по местам с 1-го по 100-е. Охват — сумма известных фразовых частотностей по региону. Диапазоны вложены друг в друга.</p></details>';
    return seoPanel('',controls+totals)+seoPanel('Позиции и спрос',seoCompactTable(['Диапазон','Запросы','Ср. позиция','Доля в замере','Охват спроса'],rows,'seo-stat-table')+method
        +vectorLink('Динамика позиций',seoHref('positions',{region:data.region,scope:data.positionContext.scope,day:point.day}),'btn small'));
}

function seoSourceBlock(block) {
    if(block.table) return '<div class="seo-table-wrap"><table class="seo-compact-table"><tbody>'+block.table.map(row=>'<tr>'+row.map(value=>'<td>'+esc(value)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
    if(block.style.startsWith('Heading')) return '<h4>'+esc(block.text)+'</h4>';
    return '<p class="'+(block.style.startsWith('List')?'seo-text-list-item':'')+'">'+esc(block.text)+'</p>';
}
function seoTexts(data,detail=false) {
    if(data.documentError)return seoPanel('',esc(data.documentError));
    if(detail===true)return seoDocumentEditor(data);
    const pathOf=url=>url.replace(/^https?:\/\/[^/]+/,'').replace(/\/+$/,'')||'/';
    const names=new Map(data.pages.map(page=>[pathOf(page.url),page.title]));
    if(!names.has('/tekhnika'))names.set('/tekhnika','Техника');
    const term=seoSearchValue().toLowerCase().trim();
    const root={children:new Map()};
    for(const page of data.documents||[]){
        if(term&&!((page.title+' '+page.url).toLowerCase().includes(term)))continue;
        const path=pathOf(page.url);
        let parent=root,current='';
        for(const part of path==='/'?['']:path.slice(1).split('/')){
            current+='/'+part;
            if(!parent.children.has(current)){
                parent.children.set(current,{path:current,title:names.get(current)||part,children:new Map()});
            }
            parent=parent.children.get(current);
        }
        parent.page=page;
    }
    function branch(node){
        const page=node.page;
        const href=page?seoHref('page',{url:page.url,tab:'texts',from:'texts',q:query.get('q')}):'';
        const label=page?.revision?'Редакция '+page.revision.number+' · '+seoDate(page.revision.date):page?'Подготовить ТЗ':'';
        const row='<span><b>'+esc(node.title)+'</b><small>'+esc(node.path)+'</small></span>'
            +(page?'<span>'+esc(label)+(page.queryCount?'':'<small>Только чтение</small>')+'</span>'+vectorArrow:'');
        const content=page?'<a href="'+esc(href)+'">'+row+'</a>':'<span class="seo-doc-folder">'+row+'</span>';
        const children=[...node.children.values()].sort((a,b)=>a.path.localeCompare(b.path,'ru')).map(branch).join('');
        const branchContent=children?'<details open><summary>'+content+'</summary><ul>'+children+'</ul></details>':content;
        return '<li class="seo-doc-node">'+branchContent+'</li>';
    }
    const home=root.children.get('/');
    root.children.delete('/');
    const tree=(home?'<ul class="seo-doc-tree seo-doc-home">'+branch(home)+'</ul>':'')
        +([...root.children.values()].length?'<ul class="seo-doc-tree">'+[...root.children.values()]
            .sort((a,b)=>a.title.localeCompare(b.title,'ru')).map(branch).join('')+'</ul>':'');
    const topics=data.sourceTexts.filter(r=>r.sourceId==='approved-tz'&&!r.urls.length);
    const originals=data.sourceDocuments.map(r=>'<div class="seo-text-item"><div><b>'+esc(r.title)+'</b><small>'+esc(seoDate(r.day))+'</small></div>'+seoSourceLink(r.sourceId,'Скачать DOCX','btn small')+'</div>').join('');
    const drafts=data.materials.map(r=>'<article class="seo-text-item"><div><b>'+esc(r.title)+'</b><small>'+esc(r.url)+'</small></div><time>'+esc(seoDate(r.created))+'</time></article>').join('');
    return seoPanel('',seoPageSearch('texts')+(tree||'<p>Документы не найдены.</p>')
        +(topics.length?'<details class="seo-doc-group"><summary>Темы без адреса · '+topics.length+'</summary>'+topics.map(r=>'<details class="seo-source-text"><summary>'+esc(r.title)+'</summary><div>'+r.blocks.map(seoSourceBlock).join('')+'</div></details>').join('')+'</details>':'')
        +'<details class="seo-doc-group"><summary>Исходные документы и черновики</summary>'+originals+drafts+'</details>');
}

function seoDocumentEditor(data) {
    const page=data.pageRows[0], doc=data.document;
    if(!doc)return seoPanel('SEO-тексты','<p>Для подготовки ТЗ назначьте запросы.</p>'+vectorLink('Выбрать запросы',seoPageHref(page.url,'queries'),'btn'));
    const current=doc.history.find(r=>r.id===doc.current);
    const editable=page.queries.length&&(!current||doc.history[0].id===current.id);
    const link=revision=>seoHref('page',{...seoPageContext(),url:page.url,tab:'texts',revision});
    const download='/api/vector/seo/document?'+new URLSearchParams({url:page.url,revision:doc.current});
    const actions=current?'<a class="btn small" href="'+esc(download)+'" download>Скачать DOCX</a>'
        +'<button type="button" class="btn small" data-seo-copy-doc="'+esc(link(doc.current))+'">Скопировать ссылку</button>':'';
    const history=doc.history.length>1?'<details class="seo-source-text"><summary>История редакций · '+doc.history.length+'</summary><div>'
        +doc.history.map(r=>seoActionLink('Редакция '+r.number+' · '+seoDate(r.date),link(r.id))).join('<br>')+'</div></details>':'';
    const field=key=>{
        const label=data.documentLabels[key], value=doc.fields[key];
        const rows=Math.min(13,Math.max(2,Math.ceil(value.length/94)+value.split('\n').length-1));
        return '<div class="seo-doc-field"><label>'+label+'<textarea name="'+key+'" rows="'+rows+'" maxlength="12000"'+(editable?'':' readonly')+'>'+esc(value)+'</textarea></label>'
            +(editable?'<details data-seo-block="'+key+'"><summary>Проработать с Qwen</summary><label>Задача для блока «'+label+'»<textarea rows="2" maxlength="1500" placeholder="Например, уточнить, какие данные нужны для подбора"></textarea></label>'
                +'<button type="button" class="btn small" data-seo-rewrite>Получить вариант</button><div role="status" data-seo-review></div></details>':'')+'</div>';
    };
    const queries=page.queries.map(r=>'<tr><th scope="row">'+esc(r.query)+'</th><td>'+ (page.primary===r.key?'Основной':'Дополнительный')+'</td>'
        +['Москва','Россия'].map(region=>['широкая','в кавычках'].map(kind=>'<td class="seo-num">'+seoSourceDemand(r,region,kind)+'</td>').join('')).join('')+'</tr>').join('');
    const table=queries?seoCompactTable(['Запрос','Роль','МСК баз.','МСК фраз.','РФ баз.','РФ фраз.'],queries,'seo-doc-queries'):'';
    const group=(title,keys,help='')=>'<section class="seo-doc-section"><h3>'+title+'</h3>'+help+keys.map(field).join('')+'</section>';
    const help='<small>Каждый пункт с новой строки. Разделитель между названием и текстом — →.</small>';
    const handoff=current&&page.queries.length?vectorLink('Подготовить задачу',seoHref('decision',{...seoPageContext(),url:page.url,revision:current.id}),'btn small'):'';
    const header='<div class="seo-verdict-heading"><h2>SEO-тексты</h2><span>'+(current?'Редакция '+current.number+' · '+esc(seoDate(current.date)):'Новое ТЗ')+'</span></div>'
        +'<div class="seo-toolbar">'+actions+handoff+'</div>'+history;
    const required=!page.queries.length?vectorLink('Назначить запросы для редактирования',seoPageHref(page.url,'queries'),'btn'):
        !editable?vectorLink('Открыть последнюю редакцию',link(''),'btn'):'';
    return seoPanel('',header+required+'<form class="seo-doc-form" data-seo-document>'
        +group('Задача страницы',['goal','scenarios'],help)
        +'<section class="seo-doc-section"><h3>Запросы страницы</h3>'+table+(doc.stale?'<p role="status">При сохранении в ТЗ попадёт текущий состав запросов.</p>':'')
        +vectorLink('Изменить запросы',seoPageHref(page.url,'queries'),'btn small')+'</section>'
        +group('Метатеги и заголовки',['title','description','h1'])
        +group('Блоки страницы',['placement','body'],help)
        +group('Микроразметка',['schema'])+group('Условия публикации и проверка',['before','test','after'])
        +(editable?'<div class="seo-doc-save"><button class="btn primary" type="submit">Сохранить новую редакцию</button><span role="status"></span></div>':'')+'</form>');
}

document.addEventListener('submit',async event=>{
    const form=event.target;
    if(!form.matches('[data-seo-document]'))return;
    event.preventDefault();
    const button=form.querySelector('button[type="submit"]');
    const status=form.querySelector('.seo-doc-save [role="status"]');
    const {document:doc,pageRows:[page]}=seoCache.data;
    const fields=Object.fromEntries(new FormData(form));
    button.disabled=true;
    status.textContent='Сохраняем DOCX…';
    try {
        const revision=await localAPI('vector/seo',{action:'workspace-save-document',url:page.url,version:doc.current,
            hash:doc.hash,fields,queries:page.queries.map(r=>r.key)});
        toast('Сохранена редакция '+revision.number);
        if(form.isConnected){
            seoCache={};
            const href=seoHref('page',{...Object.fromEntries(query),revision:''});
            history.replaceState(history.state,'',href);
            parseRoute();
            render();
        }
    } catch(error){status.textContent=error.message;}
    finally{button.disabled=false;}
});

document.addEventListener('click',async event=>{
    const copy=event.target.closest('[data-seo-copy-doc]');
    if(copy){
        const url=new URL(copy.dataset.seoCopyDoc,location.href).href;
        try{await navigator.clipboard.writeText(url);toast('Скопирована локальная ссылка на редакцию');}
        catch{window.prompt('Локальная ссылка на редакцию',url);}
        return;
    }
    const button=event.target.closest('[data-seo-rewrite]');
    if(!button)return;
    const block=button.closest('[data-seo-block]');
    const field=block.dataset.seoBlock, input=button.form.elements.namedItem(field);
    const task=block.querySelector('textarea').value.trim(), review=block.querySelector('[data-seo-review]');
    const value=input.value;
    if(!task){review.textContent='Опишите задачу для этого блока.';return;}
    review.textContent='Qwen готовит вариант…';
    button.disabled=true;
    try{
        const result=await localAPI('vector/seo',{action:'workspace-edit-block',url:seoCache.data.pageRows[0].url,field,task,value});
        review.innerHTML='<div class="seo-page-versions"><section><h3>Было</h3><p>'+esc(value)+'</p></section><section><h3>Предложение Qwen</h3><p>'+esc(result.value)+'</p></section></div>'
            +'<div class="seo-toolbar"><button type="button" class="btn small" data-accept>Принять в редактор</button><button type="button" class="btn small" data-reject>Отклонить</button></div>';
        review.querySelector('[data-accept]').onclick=()=>{
            if(input.value!==value){toast('Текст изменился. Запросите новый вариант.');return;}
            input.value=result.value;
            review.textContent='Вариант принят. Сохраните редакцию, чтобы обновить DOCX.';
            input.focus();
        };
        review.querySelector('[data-reject]').onclick=()=>review.replaceChildren();
    }catch(error){review.textContent=error.message;}
    finally{button.disabled=false;}
});

function seoPageTabs(data,page,active) {
    const tabs=[['result','Позиции'],['queries','Запросы'],['metadata','Сниппеты'],['headings','Заголовки'],['texts','SEO-тексты']];
    if(!page.queries.length)tabs.splice(2,active==='texts'?2:3);
    return '<nav class="seo-core-tabs" aria-label="Работа со страницей">'+tabs.map(([id,label])=>
        '<a href="'+esc(seoPageHref(page.url,id))+'" class="seo-core-tab'+(id===active?' selected':'')+'"'
        +(id===active?' aria-current="page"':'')+'>'+label+'</a>').join('')+'</nav>';
}

function seoSearchRows(data,page,search) {
    if(!search.term.trim())return '';
    const current=new Set(page.queries.map(r=>r.key));
    const matches=seoPoolSearch(data,page,search.term.trim().toLowerCase(),current);
    const titles=new Map(data.pages.map(p=>[p.url,p.title]));
    const rows=matches.slice(0,search.limit).map(r=>{
        const assigned=r.assigned?'<small class="seo-secondary">На странице «'+esc(titles.get(r.assigned)||r.assigned)+'» · перенос</small>':'';
        const checkbox='<input type="checkbox" name="keys" value="'+esc(r.key)+'" aria-label="'+esc(r.query)+'"'
            +(search.keys.has(r.key)?' checked':'')+'>';
        return '<tr><th scope="row"><label>'+checkbox+'<span>'+esc(r.query)+assigned+'</span></label></th>'
            +data.regions.map(region=>'<td class="seo-num">'+seoSourceDemand(r,region,'в кавычках')+'</td>').join('')
            +'<td class="seo-num">'+seoPositionValue(r)+'</td></tr>';
    }).join('');
    const caption='Найдено · '+seoNumber(matches.length);
    const columns=['Запрос',...data.regions,'Позиция'];
    const source=data.region?'Фразовый спрос · Позиция ('+esc(data.region)+')':'Позиция';
    return '<div class="seo-table-head" role="status">'+caption+'<span>'+source+'</span></div>'
        +(rows?seoCompactTable(columns,rows,'seo-map-table seo-search-table')
            :'<p class="muted">Новых запросов по этому поиску нет.</p>')
        +(matches.length>search.limit?'<button class="btn small" type="button" data-seo-more>Показать ещё · '+(matches.length-search.limit)+'</button>':'');
}

function seoSearchSelection(data,page,search) {
    const rows=data.pool.filter(r=>search.keys.has(r.key));
    if(!rows.length)return '';
    const available=10-page.queries.length;
    return '<div class="seo-checked-terms">'+rows.map(r=>'<button type="button" class="btn small" data-seo-uncheck="'+esc(r.key)
        +'" aria-label="Снять отметку '+esc(r.query)+'">'+esc(r.query)+' ×</button>').join('')+'</div>'
        +'<div class="seo-toolbar"><button type="submit" class="btn primary"'+(rows.length>available?' disabled':'')
        +'>Добавить к оптимизации · '+rows.length+'</button>'
        +(rows.length>available?'<span role="alert">Можно добавить ещё '+available+'. Снимите лишние отметки.</span>':'')+'</div>';
}

function seoPageQueries(data,page) {
    const mode=query.get('mode');
    if(mode==='assign'&&page.queries.length<10){
        return seoPanel('Подбор с Qwen',seoFlowForm('assign',page.url)
            +seoMapQueries(page,data));
    }
    const search=seoCache.search??={term:'',keys:new Set(),limit:20};
    const current=seoPanel('Запросы страницы',(page.queries.length?seoMapQueries(page,data,true):'<p>Запросы пока не назначены.</p>')+'<p class="seo-query-message" role="status"></p>'+seoAssignmentHistory(data));
    if(page.queries.length>=10)return current;
    return current+seoPanel('Добавить запросы','<form data-seo-search><label>'+icon('research')+'<input type="search" name="term" aria-label="Поиск по всему СЯ" autocomplete="off" placeholder="Поиск по всему СЯ · запрос или группа" value="'+esc(search.term)+'"></label>'
        +'<div data-seo-results>'+seoSearchRows(data,page,search)+'</div>'
        +'<div data-seo-selection>'+seoSearchSelection(data,page,search)+'</div><p role="status" data-seo-message></p></form>'
        +'<div class="seo-qwen-link">'+vectorLink('Подобрать с Qwen',seoPageHref(page.url,'queries','assign'),'btn small')+'</div>');
}

const seoFieldLabels={title:'Title',description:'Description',h1:'H1',blocks:'H2–H6'};
const seoFieldKeys=tab=>tab==='metadata'?['title','description']:['h1','blocks'];
const seoFieldText=value=>Array.isArray(value)?value.join('\n'):value||'';

function seoFieldEditor(page,tab) {
    const keys=seoFieldKeys(tab);
    const queries='<section class="seo-editor-queries"><h3>Запросы страницы</h3><ul>'
        +page.queries.map(r=>'<li>'+esc(r.query)+'</li>').join('')+'</ul></section>';
    const controls='<div class="seo-core-tabs" role="group" aria-label="Поле SEO-карты">'+keys.map((key,i)=>
        '<button type="button" class="seo-core-tab" aria-pressed="'+(i===0)+'" data-seo-field="'+key+'">'+seoFieldLabels[key]+'</button>').join('')+'</div>';
    const panels=keys.map((key,i)=>{
        const stored=seoFieldText(page.sourceSnippet?.[key]);
        const text=stored||(['h1','blocks'].includes(key)?seoFieldText(page.actual?.[key]):'');
        const rows=key==='blocks'?8:key==='description'?5:2;
        const hint=key==='blocks'?'<small>По одному на строку, например H2 · Услуги</small>':'';
        const source=!stored&&text?'<small>Заголовки с сайта · '+seoDate(page.actual.headingsDay||page.actual.day)+'</small>':'';
        return '<form class="seo-field-editor" data-seo-field-editor="'+key+'"'+(i?' hidden':'')+'>'
            +'<label>'+seoFieldLabels[key]+'<textarea name="value" required rows="'+rows+'" maxlength="12000">'+esc(text)+'</textarea>'+source+hint+'</label>'
            +'<div class="seo-editor-generate"><input name="note" aria-label="Что учесть при генерации" maxlength="1000" placeholder="Что учесть при генерации?">'
            +'<button type="button" class="btn small" data-seo-variants>Сгенерировать варианты</button></div>'
            +'<p role="status"></p><div data-seo-choices></div>'
            +'<div class="seo-toolbar"><button type="submit" class="btn small primary">Сохранить в SEO-карту</button>'
            +'<a class="btn small" href="'+esc(seoPageHref(page.url,tab))+'">Отмена</a></div></form>';
    }).join('');
    return seoPanel('', '<div class="seo-editor-layout">'+queries+'<div>'+controls+panels+'</div></div>');
}

document.addEventListener('click',async event=>{
    const field=event.target.closest('[data-seo-field]');
    if(field){
        const editor=field.closest('.seo-editor-layout');
        editor.querySelectorAll('[data-seo-field]').forEach(button=>button.setAttribute('aria-pressed',String(button===field)));
        editor.querySelectorAll('form').forEach(form=>form.hidden=form.dataset.seoFieldEditor!==field.dataset.seoField);
        return;
    }
    const form=event.target.closest('[data-seo-field-editor]');
    if(!form)return;
    const option=event.target.closest('[data-seo-choice]');
    if(option){
        form.elements.value.value=form.variants[Number(option.dataset.seoChoice)];
        form.querySelectorAll('[data-seo-choice]').forEach(button=>button.setAttribute('aria-pressed',String(button===option)));
        return;
    }
    const generate=event.target.closest('[data-seo-variants]');
    if(!generate)return;
    const page=seoCache.data.pageRows[0];
    const choices=form.querySelector('[data-seo-choices]');
    const status=form.querySelector('[role=status]');
    generate.disabled=true;
    status.textContent='Готовим варианты…';
    try{
        const result=await localAPI('vector/seo',{action:'workspace-field-variants',url:page.url,
            field:form.dataset.seoFieldEditor,version:page.metadataVersion||0,note:form.elements.note.value,previous:form.variants||[]});
        form.variants=result.variants;
        choices.innerHTML=form.variants.map((variant,i)=>'<button type="button" data-seo-choice="'+i+'" aria-pressed="false">'+esc(variant)+'</button>').join('');
        generate.textContent='Сгенерировать заново';
        status.textContent='Выберите вариант или напишите свой.';
    }catch(error){status.textContent=error.message;}
    finally{generate.disabled=false;}
});

document.addEventListener('input',event=>{
    if(!event.target.matches('[data-seo-field-editor] textarea'))return;
    event.target.form.querySelector('[data-seo-choice][aria-pressed=true]')?.setAttribute('aria-pressed','false');
});

document.addEventListener('submit',async event=>{
    const form=event.target;
    if(!form.matches('[data-seo-field-editor]'))return;
    event.preventDefault();
    const cache=seoCache,page=cache.data.pageRows[0],field=form.dataset.seoFieldEditor;
    const status=form.querySelector('[role=status]');
    const button=form.querySelector('[type=submit]');
    const control=form.elements.value,value=control.value.trim();
    if(value===control.defaultValue.trim()&&seoFieldText(page.sourceSnippet?.[field])===value){
        status.textContent='Измените текст или выберите вариант.';
        return;
    }
    button.disabled=true;
    try{
        const saved=await localAPI('vector/seo',{action:'workspace-save-field',url:page.url,field,
            version:page.metadataVersion||0,value});
        if(cache!==seoCache||!form.isConnected)return;
        page.metadataVersion=saved.version;
        page.sourceSnippet={...page.sourceSnippet,[field]:saved.value,revisionDay:saved.day};
        control.defaultValue=control.value=seoFieldText(saved.value);
        status.textContent=seoFieldLabels[field]+' сохранён в SEO-карте.';
        if(!Array.from(form.closest('.seo-editor-layout').querySelectorAll('textarea')).some(input=>input.value!==input.defaultValue)){
            location.hash=seoPageHref(page.url,field==='title'||field==='description'?'metadata':'headings');
            toast('Сохранено в SEO-карте');
        }
    }catch(error){status.textContent=error.message;}
    finally{button.disabled=false;}
});

function seoPageMeta(page,tab,preview=false) {
    const snippet=tab==='metadata';
    const fields=seoFieldKeys(tab).map(key=>[seoFieldLabels[key],key]);
    const status=seoSnippetStatus(page);
    const heading=snippet?'<div class="seo-verdict-heading"><h2>Сниппеты</h2><span class="seo-verdict '+status.id+'">'+status.label
        +(status.fields?' · '+status.fields.join(', '):'')+'</span></div>':'<h2>Заголовки</h2>';
    const card=(name,item,day,kind,action)=>{
        const date=day?kind+' · '+seoDate(day):name==='На сайте'?'Пока нет проверки':'Нет редакции';
        const content=fields.map(([label,key])=>{
            const value=item?.[key];
            const text=Array.isArray(value)?value.map(esc).join('<br>'):esc(value||'');
            const diff=snippet&&name!=='Черновик Qwen'&&status.fields?.includes(label);
            return '<div class="seo-meta-field'+(diff?' seo-meta-diff':'')+'"><dt>'+label+'</dt><dd>'+(text||'—')+'</dd></div>';
        }).join('');
        return '<section><h3>'+name+'</h3><small>'+esc(item?.state&&name==='На сайте'?date+' · '+item.state:date)+'</small><dl>'+content+'</dl>'+action+'</section>';
    };
    const check=preview?vectorLink('Открыть сравнение','#seo/metadata','btn small'):'<button type="button" class="btn small" data-seo-check-snippet>'
        +(snippet?'Проверить сниппет':'Проверить заголовки')+'</button>';
    const actions=preview?vectorLink('Открыть SEO-карту','#seo/map','btn small'):page.queries.length
        ?vectorLink(snippet?'Проработать сниппет':'Проработать заголовки',seoHref('page',{...seoPageContext(),url:page.url,tab,edit:snippet?'snippet':'headings'}),'btn small')
        :vectorLink('Выбрать запросы',seoPageHref(page.url,'queries'),'btn small');
    const draft=page.proposal&&fields.some(([,key])=>Object.hasOwn(page.proposal,key))?
        card('Черновик Qwen',page.proposal,page.proposal.updated,'Сохранён',''):'';
    return seoPanel('',heading+'<div class="seo-page-versions seo-comparison">'+card('На сайте',page.actual,snippet?page.actual.day:(page.actual.headingsDay??page.actual.day),'Проверка',check)
        +card('SEO-карта',page.sourceSnippet,page.sourceSnippet?.revisionDay,'Редакция',actions)+'</div>'
        +(draft?'<div class="seo-page-versions">'+draft+'</div>':'')+'<p role="status" data-seo-check-status></p>');
}

document.addEventListener('click',async event=>{
    const button=event.target.closest('[data-seo-check-snippet]');
    if(!button)return;
    const cache=seoCache;
    const status=$('[data-seo-check-status]');
    button.disabled=true;
    status.textContent='Проверяем HTML страницы…';
    try {
        const check=await localAPI('vector/seo',{action:'workspace-check-snippet',url:cache.data.pageRows[0].url});
        if(cache===seoCache){
            const page=cache.data.pageRows[0];
            Object.assign(page.actual,check,{headingsDay:check.day});
            render();
            const result=$('[data-seo-check-status]');
            if(!result)return;
            result.textContent=check.state||'Сниппет и заголовки обновлены.';
            $('[data-seo-check-snippet]')?.focus({preventScroll:true});
        }
    } catch(error){status.textContent=error.message;}
    finally{button.disabled=false;}
});

function seoMovement(history,day) {
    const index=history.findIndex(m=>m.day===day);
    if(index<0)return seoPositionValue({});
    const current=history[index], previous=history[index+1];
    const value=seoPositionValue({sitePosition:current});
    if(current.rank==null||previous?.rank==null)return value;
    const delta=previous.rank-current.rank;
    if(!delta)return value;
    const label=(delta>0?'↑ ':'↓ ')+Math.abs(delta);
    const title=(delta>0?'Рост на ':'Снижение на ')+Math.abs(delta)+' · '+seoDate(previous.day)+' → '+seoDate(day);
    return value+'<span class="seo-delta '+(delta>0?'seo-rise':'seo-fall')+'" title="'+esc(title)+'" aria-label="'+esc(title)+'">'+label+'</span>';
}
function seoTrendHead(dates,sort) {
    return vectorSortHead(['Запрос',...dates.map(seoDate)],['query',...dates],sort,'data-trend-sort');
}
function seoTrendTable(first,dates,rows,sort=null) {
    const columns=Array.from({length:dates.length},()=>'<col>').join('');
    return '<div class="seo-table-wrap" tabindex="0" role="region" aria-label="Динамика позиций">'
        +'<table class="seo-compact-table seo-trend-grid" style="--trend-dates:'+dates.length+'">'
        +'<colgroup><col class="seo-trend-query">'+columns+'</colgroup>'
        +(sort?seoTrendHead(dates,sort):seoColumns([first,...dates.map(seoDate)]))+'<tbody>'+rows+'</tbody></table></div>';
}
function seoTrendGrid(terms,history,dates,details=false) {
    const sort=details?seoTrendOrder(terms,history,dates):null;
    const rows=terms.map(r=>{
        const cells=dates.map(day=>'<td class="seo-num"><span class="seo-trend-value">'+seoMovement(history[r.key]||[],day)+'</span></td>').join('');
        const label=details?seoActionLink(r.query,seoHref('positions',{...Object.fromEntries(query),keyword:r.query,q:''})):esc(r.query);
        const url=details&&r.assigned?'<small class="seo-secondary">'+seoCompactUrl(r.assigned,true)+'</small>':'';
        return '<tr><th scope="row">'+label+url+'</th>'+cells+'</tr>';
    }).join('');
    return seoTrendTable('Запрос',dates,rows,sort);
}
function seoTrendOrder(terms,history,dates) {
    const requested=query.get('sort');
    const key=requested==='query'||dates.includes(requested)?requested:dates[0];
    const desc=query.get('order')==='desc'&&requested===key;
    const direction=desc?-1:1;
    const alpha=new Intl.Collator('ru',{sensitivity:'base',numeric:true});
    const positions=key==='query'?null:new Map(terms.map(t=>[t.key,history[t.key]?.find(m=>m.day===key)?.rank]));
    terms.sort((a,b)=>{
        const byName=alpha.compare(a.query,b.query);
        if(key==='query')return direction*byName;
        const x=positions.get(a.key),y=positions.get(b.key);
        if(x==null||y==null)return Number(x==null)-Number(y==null)||byName;
        return direction*(x-y)||byName;
    });
    return {key,desc};
}

document.addEventListener('click',event=>{
    const button=event.target.closest('[data-trend-sort],[data-seo-sort]');
    if(!button)return;
    const table=button.closest('.seo-table-wrap');
    const sort=button.dataset.trendSort||button.dataset.seoSort;
    const order=button.closest('th').getAttribute('aria-sort')==='ascending'?'desc':'asc';
    const left=table.scrollLeft;
    const view=pageRoute.split('/')[1];
    history.replaceState(history.state,'',seoHref(view,{...Object.fromEntries(query),sort,order,page:''}));
    parseRoute();
    render();
    const next=$('[data-trend-sort="'+sort+'"],[data-seo-sort="'+sort+'"]');
    next.closest('.seo-table-wrap').scrollLeft=left;
    next.focus({preventScroll:true});
});
function seoPageResult(data,page) {
    const controls=seoPositionControls(data);
    if(!page.queries.length)return seoPanel('Позиции по запросам',controls+'<p>Запросы пока не назначены.</p>'+vectorLink('Выбрать запросы',seoPageHref(page.url,'queries'),'btn'));
    const dates=[...new Set(Object.values(data.positionHistory).flatMap(history=>history.map(r=>r.day)))].sort().reverse();
    if(!dates.length)return seoPanel('Позиции по запросам',controls+'<p>Для запросов страницы в этом регионе пока нет замеров.</p>');
    return seoPanel('Позиции по запросам',controls+seoTrendGrid(page.queries,data.positionHistory,dates));
}

function seoEditingTab() {
    const tab=query.get('tab');
    return (tab==='metadata'&&query.get('edit')==='snippet')||(tab==='headings'&&query.get('edit')==='headings');
}

function seoPage(data) {
    const page=data.pageRows[0];
    const tab=query.get('tab')||(query.get('mode')?'queries':'result');
    const views={queries:()=>seoPageQueries(data,page),metadata:()=>seoPageMeta(page,'metadata'),
        headings:()=>seoPageMeta(page,'headings'),texts:()=>seoTexts(data,true),result:()=>seoPageResult(data,page)};
    const active=Object.hasOwn(views,tab)?tab:'result';
    const jobs=data.jobs.filter(j=>j.mode===(active==='queries'?'assign':active));
    if(seoEditingTab()&&page.queries.length)return seoFieldEditor(page,active);
    return seoPageTabs(data,page,active)+seoJobs({jobs})+views[active]();
}

function seoUpdateSearch(form) {
    const {data,search}=seoCache;
    const page=data.pageRows[0];
    form.querySelector('[data-seo-results]').innerHTML=seoSearchRows(data,page,search);
    form.querySelector('[data-seo-selection]').innerHTML=seoSearchSelection(data,page,search);
    form.querySelector('[data-seo-message]').textContent='';
}

document.addEventListener('input',event=>{
    const form=event.target.closest('[data-seo-search]');
    if(!form||event.target.name!=='term')return;
    seoCache.search.term=event.target.value;
    seoCache.search.limit=20;
    seoUpdateSearch(form);
});
document.addEventListener('change',event=>{
    const box=event.target;
    if(!box.matches('[data-seo-search] input[name="keys"]'))return;
    const {search,data}=seoCache;
    if(box.checked)search.keys.add(box.value);
    else search.keys.delete(box.value);
    box.form.querySelector('[data-seo-selection]').innerHTML=seoSearchSelection(data,data.pageRows[0],search);
});
document.addEventListener('click',event=>{
    const action=event.target.closest('[data-seo-primary],[data-seo-remove]');
    if(action&&!action.disabled){
        seoChangeQuery(action.dataset.seoPrimary||action.dataset.seoRemove,action.hasAttribute('data-seo-remove'));
        return;
    }
    const button=event.target.closest('[data-seo-more],[data-seo-uncheck]');
    if(!button)return;
    const form=button.form;
    const more=button.hasAttribute('data-seo-more');
    const start=seoCache.search.limit;
    if(more)seoCache.search.limit+=20;
    else seoCache.search.keys.delete(button.dataset.seoUncheck);
    seoUpdateSearch(form);
    if(more)form.querySelectorAll('input[name="keys"]')[start]?.focus();
    else form.elements.term.focus({preventScroll:true});
});
document.addEventListener('submit',async event=>{
    const form=event.target;
    if(!form.matches('[data-seo-search]'))return;
    event.preventDefault();
    const {search,data}=seoCache;
    const page=data.pageRows[0];
    const selected=[...page.queries.map(r=>r.key),...search.keys];
    if(!search.keys.size||selected.length>10||form.hasAttribute('aria-busy'))return;
    const transfers=data.pool.filter(r=>search.keys.has(r.key)&&r.assigned);
    if(transfers.length){
        const list=transfers.map(r=>r.query+' — '+(data.pages.find(p=>p.url===r.assigned)?.title||r.assigned));
        if(!confirm('Перенести на «'+page.title+'»? Эти запросы будут сняты с прежних страниц.\n'+list.join('\n')))return;
    }
    form.setAttribute('aria-busy','true');
    const button=form.querySelector('button[type="submit"]');
    button.disabled=true;
    form.inert=true;
    try {
        await seoSavePage(data,page,selected);
        toast('Добавлено к оптимизации · '+search.keys.size);
        if(seoCache.data===data)seoRefresh();
    } catch(error) {
        form.querySelector('[data-seo-message]').textContent=error.message;
    } finally {
        button.disabled=false;
        form.inert=false;
        form.removeAttribute('aria-busy');
    }
});

function seoJobs(data) {
    return data.jobs.map(job=>{
        const result=job.result||{};
        let content='';
        if(job.state==='running') content='<p role="status">Qwen UM готовит предложения…</p>';
        if(job.state==='error') content='<p role="status">'+esc(result.error)+'</p>';
        if(job.state==='applied') content='<p class="muted">Принято · '+seoNumber(result.appliedCount)+'</p>';
        if(job.state==='ready') {
            const isMeta=['metadata','headings'].includes(job.mode);
            let fields=isMeta?'<dl>'+seoMetadataFields(result)+'</dl><p>'+esc(result.reason||'')+'</p>':(result.items||[]).map(r=>'<label class="seo-proposal-item"><input type="checkbox" name="keys" value="'+esc(r.key)+'" checked><span><b>'+esc(r.query)+'</b><small>'+esc([job.mode==='group'&&Object.hasOwn(r,'previousGroup')?(r.previousGroup||'Без группы')+' → '+r.group:r.group,r.url,r.reason].filter(Boolean).join(' · '))+'</small></span></label>').join('');
            if(!isMeta&&!result.items?.length) fields='<p>'+ (job.mode==='group'?'Подходящих изменений групп не найдено.':'Новых подходящих запросов не найдено.')+'</p>';
            content='<form data-seo-apply="'+esc(job.id)+'">'+fields+((isMeta||result.items?.length)?'<button class="btn primary" type="submit">'+(isMeta?'Сохранить черновик':job.mode==='group'?'Применить группы':job.mode==='assign'?'Назначить выбранные':'Добавить выбранные в СЯ')+'</button>':'')+'<p role="status"></p></form>';
        }
        return seoPanel(seoFlowLabels[job.mode]||job.mode,(job.url?'<p>'+esc(job.url)+'</p>':'')+content+(result.model?'<small class="muted">'+esc(result.model)+'</small>':''));
    }).join('');
}

const seoFlowHelp = {
    collect:['Собрать исходный список запросов под продукты, услуги и страницы проекта.', 'Qwen опирается на паспорт проекта, доступные страницы и известные запросы. Проверьте предложения, прежде чем добавлять их в ядро.'],
    expand:['Дополнить уже проработанные группы новыми формулировками.', 'Qwen берёт подборку фраз из выбранной группы или из существующих групп. Она предлагает синонимы и уточнения по типу техники, модели или применению. Повторы отсеиваются. Добавляются только отмеченные вами фразы. Спрос для новых фраз появится после загрузки замеров.'],
    coverage:['Найти темы, услуги, отрасли и задачи покупателей, которые ядро слабо покрывает.', 'Qwen сверяет состав ядра с паспортом, страницами сайта и доступными наблюдениями о конкурентах. Для каждой фразы объясняет, какой пробел она закрывает и стоит ли проверить новую страницу. Спрос подтверждается отдельным замером.'],
    group:['Предложить группы для уже существующих запросов.', 'В первую очередь Qwen берёт фразы без группы и со статусом «Требует кластеризации». Она учитывает продукт, услугу, отрасль и интент, затем предлагает существующую или новую группу. После принятия меняется только группа выбранных фраз.'],
    assign:['Подобрать запросы к страницам с учётом уже назначенных.', 'За запуск обрабатывается подборка фраз. Qwen учитывает назначение страницы, интент и измеренный спрос. Назначения сохраняются после проверки.'],
    headings:['Подготовить H1 и структуру H2–H5 для выбранной страницы.','Заголовки сохраняются отдельно от Title, Description и текстов. Проверьте структуру перед сохранением.'],
    metadata:['Подготовить черновик Title и Description для выбранной страницы.', 'Qwen учитывает назначенные запросы и текущие метатеги. Сохранение черновика в кабинете выполняется после проверки. Публикация на сайте проводится отдельно.'],
    audit:['Найти точки роста по доступным данным SEO.', 'Результат открывается как исследование с предложениями решений.'],
};

function seoPagePicker(pages,url,allowAll) {
    const options=allowAll?[{title:'Все страницы · подборка за запуск',url:''}]:[];
    const names=new Map();
    for (const page of pages) {
        const title=page.title===page.url?'Страница без названия':page.title;
        const count=(names.get(title)||0)+1;
        names.set(title,count);
        options.push({title:title+(count>1?' · '+count:''),url:page.url});
    }
    const selected=options.find(p=>p.url===url);
    return '<div class="seo-page-picker"><span>Страница</span><details><summary>'+esc(selected?.title||'Выберите страницу')+'</summary>'
        +'<div role="radiogroup" aria-label="Страница">'+options.map(p=>'<label><input type="radio" name="url" value="'+esc(p.url)+'"'
            +(p===selected?' checked':'')+(allowAll?'':' required')+'><span>'+esc(p.title)+'</span></label>').join('')+'</div></details></div>';
}
function seoFlowForm(mode,url) {
    const data=seoCache.data;
    const pageRequired=['assign','metadata','headings'].includes(mode);
    const page=pageRequired&&url?data.pages.find(p=>p.url===url):null;
    const pageField=page?'<input type="hidden" name="url" value="'+esc(url)+'"><div class="seo-page-name"><b>'+esc(page.title)+'</b><small>'+esc(url)+'</small></div>'
        :pageRequired?seoPagePicker(data.pages,url,mode==='assign'):'';
    const groupField=['expand','group','assign','collect'].includes(mode)?'<label>Группа<select name="group">'+seoOption('','Все группы СЯ','')+data.groups.map(g=>seoOption(g,g,query.get('group'))).join('')+'</select></label>':'';
    const regionField=(groupField||mode==='coverage')&&data.regions.length?seoRegionField(data,mode==='assign'):'';
    const [summary,method]=seoFlowHelp[mode];
    const direction=['expand','coverage'].includes(mode)?'<label>Что искать<select data-seo-direction>'
        +seoOption('expand','Новые запросы для текущих групп',mode)+seoOption('coverage','Новые темы и страницы',mode)+'</select></label>':'';
    const inline=pageRoute==='seo/page'&&mode==='assign';
    const actions=inline?vectorLink('Отмена',seoPageHref(url,'queries'),'btn'):'';
    const hint=mode==='assign'?'<span class="muted">Укажите, какие товары, услуги или задачи покупателей учесть и какие темы исключить. Например, подобрать запросы для заказа систем, исключить ремонт.</span>':'';
    const submit=mode==='assign'?'Запустить подбор':'Запустить';
    return '<form class="section-form" data-seo-generate="'+mode+'">'+direction+'<p>'+esc(page&&mode==='assign'?'Подбор запросов из СЯ для выбранной страницы.':summary)+'</p><details class="seo-flow-method"><summary>Как это работает</summary><p>'+esc(method)+'</p></details>' +(inline?'<input type="hidden" name="url" value="'+esc(url)+'">':pageField)+groupField+regionField+'<label>Уточнение <span class="muted">· необязательно</span>'+hint+'<textarea rows="3" name="note" maxlength="1500"></textarea></label><div class="seo-toolbar"><button class="btn primary" type="submit">'+submit+'</button>'+actions+'</div><p role="status"></p></form>';
}
function seoFlowDialog(mode,url) {
    const title=mode==='metadata'&&pageRoute==='seo/page'&&seoCache.data.pageRows[0].sourceSnippet?'Проработать сниппет':seoFlowLabel(mode,url);
    openLocalDialog(mode==='coverage'?seoFlowLabels.expand:title,seoFlowForm(mode,url));
}
function seoCoreDialog(operation,keys) {
    const data=seoCache.data;
    const rows=keys.map(key=>seoSelected.get(key)||data.rows.find(row=>row.key===key));
    const row=rows.length===1?rows[0]:null;
    const title=operation==='add'?'Добавить запросы':seoCoreActions[operation];
    const context=row?esc(row.query):seoSelectionLabel(rows.filter(r=>data.rows.some(item=>item.key===r.key)).length);
    const group=row?.group||'';
    const groupPicker='<label>Группа<select name="group" data-seo-group-choice>'+seoOption('','Без группы',group)
        +seoOption('__new__','+ Создать группу…','')+data.groups.map(g=>seoOption(g,g,group)).join('')+'</select></label>'
        +'<label data-seo-new-group hidden>Название новой группы<input name="newGroup" maxlength="180" disabled></label>';
    const page=row?.assigned||'';
    const pagePicker='<label data-seo-core-page>Страница<select name="url" required>'+seoOption('','Выберите страницу',page)
        +data.pages.map(p=>seoOption(p.url,(p.title?p.title+' · ':'')+(p.url.replace(/^https?:\/\/[^/]+/,'')||'/'),page)).join('')+'</select></label>';
    const purpose=row?.pending?'pending':row?.status||'reserve';
    const pending=rows.length&&rows.every(r=>r.selection&&!r.selection.url&&!r.selection.projectPath)
        ?seoOption('pending','На развитие',purpose):'';
    const actions={
        add:'<label>Запросы<textarea name="queries" rows="7" required placeholder="По одному запросу на строку"></textarea></label>'
            +'<small>До 500 запросов за раз. Повторы пропустим.</small>'+groupPicker,
        group:groupPicker,
        purpose:'<label>Назначение<select name="purpose" data-seo-purpose>'
            +seoOption('reserve','В резерв',purpose)+seoOption('optimization','На оптимизацию',purpose)+pending
            +seoOption('excluded','Исключить',purpose)+'</select></label>'+pagePicker
            +'<small>При переводе в резерв или исключении привязка к странице снимается.</small>',
        page:rows.some(r=>r.status==='excluded')?'<p>Сначала верните исключённые запросы через «Изменить назначение».</p>':pagePicker,
        delete:'<p>'+(row?'Запрос перейдёт':'Запросы перейдут')+' в «Исключённые». Привязка к странице снимется. Вернуть запросы можно через «Изменить назначение».</p>'
    };
    const blocked=operation==='page'&&rows.some(r=>r.status==='excluded');
    const submit=operation==='add'?'Добавить':operation==='delete'?'Удалить из рабочего СЯ':'Сохранить';
    const dialog=openLocalDialog(title,'<form class="section-form" data-seo-core-form="'+operation+'">'
        +(operation==='add'?'':'<p class="seo-core-context">'+context+'</p>')+actions[operation]
        +(blocked?'':'<button type="submit" class="btn primary">'+submit+'</button>')+'<p role="status"></p></form>');
    const form=dialog.querySelector('form');
    form.keysSelected=keys;
    if(operation==='purpose')seoPurposeFields(form);
}
function seoPurposeFields(form) {
    const enabled=form.elements.purpose.value==='optimization';
    form.querySelector('[data-seo-core-page]').hidden=!enabled;
    form.elements.url.disabled=!enabled;
}
function seoSelectionLabel(visible) {
    const hidden=seoSelected.size-visible;
    return 'Выбрано · '+seoSelected.size+(hidden?' · Вне списка '+hidden:'');
}
function seoCoreSelection() {
    const boxes=Array.from(document.querySelectorAll('[data-seo-select]'));
    const count=boxes.filter(box=>box.checked).length;
    const all=$('[data-seo-all]');
    if(all){
        all.checked=count===boxes.length;
        all.indeterminate=count>0&&!all.checked;
    }
    const bar=$('.seo-core-bar');
    bar.hidden=!seoSelected.size;
    bar.querySelector('[role=status]').textContent=seoSelectionLabel(count);
}
document.addEventListener('change',event=>{
    const input=event.target;
    if(input.matches('[data-seo-all],[data-seo-select]')){
        const boxes=input.matches('[data-seo-all]')?document.querySelectorAll('[data-seo-select]'):[input];
        for(const box of boxes){
            const key=box.dataset.seoSelect;
            box.checked=input.checked;
            if(box.checked)seoSelected.set(key,seoCache.data.rows.find(row=>row.key===key));
            else seoSelected.delete(key);
        }
        seoCoreSelection();
    }
    if(input.matches('[data-seo-purpose]'))seoPurposeFields(input.form);
    if(input.matches('[data-seo-direction]')){
        const form=input.form;
        const note=form.elements.note.value,region=form.elements.region?.value;
        form.outerHTML=seoFlowForm(input.value);
        const next=$('#local-dialog form');
        next.elements.note.value=note;
        if(region&&next.elements.region)next.elements.region.value=region;
        next.querySelector('[data-seo-direction]').focus();
    }
});
document.addEventListener('click',event=>{
    if(event.target.closest('[data-seo-upload]')){
        openLocalDialog('Добавить выгрузку',$('#seo-import-template').innerHTML);
        return;
    }
    if(event.target.closest('[data-seo-unselect]')){
        seoSelected.clear();
        document.querySelectorAll('[data-seo-select]').forEach(box=>box.checked=false);
        seoCoreSelection();
        return;
    }
    const trigger=event.target.closest('[data-seo-menu]');
    if(trigger){
        const menu=$('#seo-core-menu');
        const row=seoCache.data.rows.find(r=>r.key===trigger.dataset.seoMenu);
        menu.innerHTML=seoCoreButtons(row);
        const rect=trigger.getBoundingClientRect();
        menu.style.left=Math.max(8,rect.right-224)+'px';
        menu.style.top=(rect.bottom+196<innerHeight?rect.bottom+4:Math.max(8,rect.top-196))+'px';
        return;
    }
    const action=event.target.closest('[data-seo-core-action]');
    if(!action)return;
    const operation=action.dataset.seoCoreAction;
    const keys=action.dataset.key?[action.dataset.key]:Array.from(seoSelected.keys());
    action.closest('[popover]')?.hidePopover();
    seoCoreDialog(operation,keys);
});

function seoRefresh() {seoCache={};render();}
window.addEventListener('hashchange',()=>{
    if(!location.hash.startsWith('#seo/semantics'))seoSelected.clear();
});
let seoJobTimer;
function seoPollJobs(data) {
    clearTimeout(seoJobTimer);
    if(data.jobs?.some(j=>j.state==='running')) seoJobTimer=setTimeout(()=>{if(pageRoute.startsWith('seo/')) {if($('#local-dialog')?.open)seoPollJobs(data);else seoRefresh();}},2400);
}
document.addEventListener('click',event=>{
    if(event.target.closest('[data-seo-retry]')) {seoRefresh();return;}
    if(event.target.closest('[data-seo-bulk]')){seoBulkDialog(seoCache.data);return;}
    const restore=event.target.closest('[data-seo-restore]');
    if(restore){
        openLocalDialog('Вернуть прежний состав','<form class="section-form" data-seo-apply="'+esc(restore.dataset.seoRestore)+'" data-seo-revert><p>Будут восстановлены назначения из этой записи истории. Если запрос уже перенесли, сначала проверьте его текущую страницу.</p><button type="submit" class="btn primary">Восстановить</button><p role="status"></p></form>');
        return;
    }
    const flow=event.target.closest('[data-seo-flow]');
    if(flow) {seoFlowDialog(flow.dataset.seoFlow,flow.dataset.url);return;}

});
document.addEventListener('submit',async event=>{
    const form=event.target;
    if(!form.matches('[data-seo-generate],[data-seo-core-form],[data-seo-apply]'))return;
    event.preventDefault();
    const fields=Object.fromEntries(new FormData(form)),button=form.querySelector('button[type=submit]'),status=form.querySelector('[role=status]');
    button.disabled=true;
    status.textContent='Сохраняем…';
    try {
        if(form.hasAttribute('data-seo-generate')) {
            const mode=form.dataset.seoGenerate;
            if(fields.batch==='selected'||fields.batch==='visible')fields.urls=new FormData(form).getAll(fields.batch==='visible'?'visible':'urls');
            else delete fields.urls;
            delete fields.visible;
            const response=await localAPI('vector/seo',{...fields,action:mode==='audit'?'workspace-audit':'workspace-generate',mode});
            form.closest('dialog')?.close();
            if(mode==='audit') {location.hash='#research/flow?id='+encodeURIComponent(response.id);return;}
            toast('SEO-задача запущена');
        } else if(form.hasAttribute('data-seo-core-form')) {
            if(fields.group==='__new__'){fields.group=fields.newGroup.trim();if(!fields.group)throw Error('Введите название новой группы.');}
            delete fields.newGroup;
            const operation=form.dataset.seoCoreForm;
            const result=await localAPI('vector/seo',{...fields,action:'workspace-core',operation,keys:form.keysSelected});
            for(const key of form.keysSelected)seoSelected.delete(key);
            form.closest('dialog').close();
            toast(operation==='add'?'Добавлено · '+result.count+' · Повторов · '+result.duplicates:'Обновлено запросов · '+result.count);
            if(operation==='add'&&query.get('status')==='candidate')location.hash='#seo/semantics';
        } else if(form.hasAttribute('data-seo-revert')){
            await localAPI('vector/seo',{action:'workspace-restore',id:Number(form.dataset.seoApply)});
            form.closest('dialog').close();
            toast('Состав восстановлен');
        } else {
            const response=await localAPI('vector/seo',{action:'workspace-apply',id:form.dataset.seoApply,keys:new FormData(form).getAll('keys')});
            toast('Сохранено · '+response.count);
        }
        seoRefresh();
    } catch(error) {status.textContent=error.message;} finally {button.disabled=false;}
});

function seoImports(data) {
    const samples = {
        core:'Запрос;Группа;Баз. МСК;Фраз. МСК;Баз. РФ;Фраз. РФ;Предварительный URL',
        positions:'query;date;domain;position;url',
        serp:'query;date;position;domain;url;snippet_title;snippet_description',
        technical:'url;date;check;state;detail;page_title;page_description;h1'
    };
    return '<template id="seo-import-template"><form data-seo-import class="section-form vector-seo-import">'
        +'<label>Вид выгрузки<select name="kind">'+Object.keys(samples).map(id=>'<option value="'+id+'">'+seoKind[id]+'</option>').join('')+'</select></label>'
        +'<div class="vector-seo-controls" data-seo-context hidden><label>Поисковик<select name="engine"><option>Яндекс</option><option>Google</option></select></label>'
        +'<label>Регион<input name="region" placeholder="Например, Москва" maxlength="100"></label>'
        +'<label>Устройство<select name="device"><option value="">Выберите</option><option>Компьютеры</option><option>Смартфоны</option><option>Все устройства</option></select></label>'
        +'<label data-seo-owner>Свой сайт в выгрузке<input name="owner" maxlength="160" placeholder="Домен или имя в шапке"></label></div>'
        +'<label>Файл CSV, TSV или XLSX<input name="upload" type="file" accept=".csv,.tsv,.xlsx" required></label>'
        +'<details><summary>Поддерживаемые форматы</summary><p>Загрузите СЯ из Топвизора, лист «Полное СЯ», матрицу позиций, XLSX снимка выдачи или таблицу с указанными заголовками. Дата в текстовом файле — ГГГГ-ММ-ДД. Размер файла до 8 МБ.</p>'
        +Object.entries(samples).map(([id,sample])=>'<p><strong>'+seoKind[id]+'</strong><br><code>'+sample+'</code></p>').join('')
        +'</details><div><button class="btn primary" type="submit">Загрузить</button></div><p role="status">'+'</p></form></template>'
        +seoPanel('История загрузок',(seoNotice?'<p role="status">'+esc(seoNotice)+'</p>':'')+(data.imports.length?vectorTable(['Файл','Вид','Контекст','Строки','Загружено'],data.imports.map(item=>
            [item.name,seoKind[item.kind],item.scope || '—',item.amount,seoDate(item.imported)])):'<p>Выгрузок пока нет.</p>'));
}

function seoDate(value) {
    return value?new Intl.DateTimeFormat('ru-RU',{dateStyle:'medium',timeZone:'Europe/Moscow'}).format(new Date(value)):'—';
}

function seoRank(row) {
    return row ? (row.rank??'Вне диапазона') : 'Нет замера';
}

function seoDomain(label) {
    return String(label??'').trim().toLowerCase().replace(/^www\./,'');
}

function seoPicker(name,label,options,selected) {
    const current=options.find(([value])=>value===selected)||options[0];
    if(!current)return '';
    const id='seo-picker-'+name;
    const compact=name==='scope'?current[1].replace(/ · [^()]+\(([^)]+)\)/,' · $1'):current[1];
    const items=options.map(([value,text])=>'<button type="button" role="option" tabindex="-1" data-value="'+esc(value)
        +'" aria-selected="'+(value===current[0])+'"'+(value===current[0]?' autofocus':'')+'>'+esc(text)+'</button>').join('');
    return '<div class="seo-picker"><input type="hidden" name="'+name+'" value="'+esc(current[0])+'">'
        +'<button type="button" class="seo-picker-button" popovertarget="'+id+'" aria-haspopup="listbox" aria-expanded="false" aria-label="'+esc(label+' · '+current[1])+'">'
        +'<span>'+esc(current[1])+'</span><span class="seo-picker-compact">'+esc(compact)+'</span><svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4" stroke="currentColor" fill="none" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg></button>'
        +'<div id="'+id+'" class="seo-picker-list" role="listbox" aria-label="'+esc(label)+'" popover>'+items+'</div></div>';
}

function seoTrendFilters(data,term) {
    const regions=data.regions.map(r=>[r,r]);
    const scopes=data.positionContexts.map(c=>[c.scope,seoScopeLabel(c.scope)]);
    const days=data.dates.map(day=>[day,seoDate(day)]);
    const clear=seoHref('positions',{region:data.region,scope:data.positionContext?.scope,q:term,sort:query.get('sort'),order:query.get('order')});
    const band=data.top?'<a href="'+esc(clear)+'" aria-label="Сбросить диапазон ТОП-'+data.top+'" title="Сбросить диапазон">ТОП-'+data.top+' ×</a>':'';
    return '<form class="vector-seo-controls seo-trend-controls" data-seo-live data-seo-filter="positions">'
        +'<input type="search" name="q" aria-label="Поисковый запрос" placeholder="Введите поисковый запрос" value="'+esc(seoFilterDraft?.value??term)+'">'
        +seoPicker('region','Регион',regions,data.region)
        +(scopes.length?seoPicker('scope','Выгрузка',scopes,data.positionContext.scope):'')
        +(data.top&&days.length?seoPicker('day','Дата замера',days,data.day):'')+band+'</form>';
}

document.addEventListener('beforetoggle',event=>{
    const list=event.target;
    if(!list.matches('.seo-picker-list')||event.newState!=='open')return;
    const button=list.previousElementSibling;
    const rect=button.getBoundingClientRect();
    const below=innerHeight-rect.bottom-16;
    const above=rect.top-16;
    const upwards=below<190&&above>below;
    const width=Math.min(Math.max(rect.width,230),innerWidth-24);
    list.style.width=width+'px';
    list.style.left=Math.max(12,Math.min(rect.left,innerWidth-width-12))+'px';
    list.style.maxHeight=Math.min(320,upwards?above:below)+'px';
    list.style.top=upwards?'auto':rect.bottom+6+'px';
    list.style.bottom=upwards?innerHeight-rect.top+6+'px':'auto';
},true);

document.addEventListener('toggle',event=>{
    const list=event.target;
    if(!list.matches('.seo-picker-list'))return;
    const button=list.previousElementSibling;
    button.setAttribute('aria-expanded',String(event.newState==='open'));
},true);

document.addEventListener('keydown',event=>{
    const list=event.target.closest('.seo-picker-list');
    const trigger=event.target.closest('.seo-picker-button');
    if(trigger&&['ArrowDown','ArrowUp'].includes(event.key)){
        event.preventDefault();
        trigger.nextElementSibling.showPopover();
        return;
    }
    if(!list)return;
    const items=Array.from(list.querySelectorAll('button'));
    const index=items.indexOf(event.target);
    const target={ArrowDown:Math.min(index+1,items.length-1),ArrowUp:Math.max(index-1,0),Home:0,End:items.length-1}[event.key];
    if(target!=null){
        event.preventDefault();
        items[target].focus();
    }
});

document.addEventListener('click',event=>{
    const option=event.target.closest('.seo-picker-list [role="option"]');
    if(!option)return;
    const list=option.parentElement;
    const button=list.previousElementSibling;
    const field=button.previousElementSibling;
    list.hidePopover();
    if(field.value===option.dataset.value){button.focus();return;}
    const params=Object.fromEntries(query);
    const name=field.name;
    if(!field.form){
        const previous=list.querySelector('[aria-selected="true"]');
        previous.setAttribute('aria-selected','false');
        previous.removeAttribute('autofocus');
        option.setAttribute('aria-selected','true');
        option.setAttribute('autofocus','');
        field.value=option.dataset.value;
        button.querySelectorAll('span').forEach(span=>span.textContent=option.textContent);
        button.setAttribute('aria-label',list.getAttribute('aria-label')+' · '+option.textContent);
        button.focus();
        return;
    }
    const term=field.form.elements.q.value.trim();
    if(term!==(params.keyword||params.q||'')){
        delete params.keyword;
        delete params.domain;
        params.q=term;
    }
    params[name]=option.dataset.value;
    if(name==='region')delete params.scope;
    if(name==='region'||name==='scope'){
        delete params.day;
        if(params.sort!=='query'){delete params.sort;delete params.order;}
    }
    location.hash=seoHref('positions',params);
});

function seoPositionView(data) {
    const term=query.get('keyword')||query.get('q')||'';
    const match=s=>s.toLowerCase().replaceAll('ё','е').replace(/\s+/g,' ').trim();
    const terms=data.terms.filter(t=>query.has('keyword')?match(t.query)===match(term):match(t.query).includes(match(term)));
    const dates=data.dates.filter(day=>day<=data.day);
    const filters=seoTrendFilters(data,term);
    const grid=terms.length?seoTrendGrid(terms,data.positionHistory,dates,true):'<p>'+(data.dates.length?'Запросы не найдены.':'В этом регионе пока нет замеров.')+'</p>';
    let comparison='';
    if(query.get('keyword')&&data.positionContext){
        const keyword=query.get('keyword'), scope=data.positionContext.scope;
        const hosts=Object.keys(data.comparisons);
        const selected=hosts.filter(host=>host===query.get('domain')||data.favorites.includes(seoDomain(host)));
        const picker=hosts.length?'<label>Сравнить с конкурентом<select data-seo-compare>'+seoOption('','Из мониторинга',query.get('domain'))
            +hosts.map(host=>seoOption(host,host,query.get('domain'))).join('')+'</select></label>':'';
        const rows=selected.map(host=>'<tr><th scope="row">'+esc(host)+' '+seoFavorite(host,data,true)+'</th>'
            +dates.map(day=>'<td class="seo-num"><span class="seo-trend-value">'+seoMovement(data.comparisons[host],day)+'</span></td>').join('')+'</tr>').join('');
        comparison='<div class="seo-toolbar">'+picker+vectorLink('Снимки выдачи',seoHref('competitors',{keyword,scope}),'btn small')
            +vectorLink('Подготовить решение',seoHref('decision',{keyword,scope}),'btn small')+'</div>'
            +(rows?seoTrendTable('Конкуренты',dates,rows):'');
    }
    const title=query.get('keyword')||seoRoutes.find(([id])=>id==='positions')[1];
    const description='Изменения по датам замеров · Запросы: '+seoNumber(terms.length);
    return heading(title,description)+'<section class="seo-dynamics">'+filters+grid+comparison+'</section>';
}

function seoActionLink(label,href) {
    return '<a class="seo-action-link" href="'+esc(href)+'">'+esc(label)+'</a>';
}
function seoCompactUrl(value,omitHost=false) {
    if(!value) return '<span class="muted">—</span>';
    if(!/^https?:\/\//i.test(value))return esc(value);
    let parsed;
    try {parsed=new URL(value);} catch {return esc(value);}
    const short=(omitHost?'':parsed.host)+parsed.pathname+parsed.search;
    return '<a class="seo-compact-url" href="'+esc(value)+'" title="'+esc(value)+'" aria-label="'+esc(value)+'" target="_blank" rel="noopener noreferrer">'+esc(short)+'</a>';
}
function seoFavorite(label,data,icon=false) {
    const key=seoDomain(label);
    const saved=data.favorites.includes(key);
    const title=pageRoute==='seo/competitors'?(saved?'Убрать из мониторинга':'В мониторинг'):(saved?'Убрать из избранных':'В избранные');
    return '<button class="btn small'+(icon?' seo-mark-button':'')+'" type="button" aria-pressed="'+saved+'" data-seo-favorite="'+esc(key)+'"'
        +(icon?' title="'+title+'" aria-label="'+esc(title+' · '+label)+'"':'')+'>'
        +(icon?(saved?'★':'☆'):title)+'</button>';
}
function seoScopeLabel(scope) {
    const parts=scope.split(' / ');
    return parts.filter(p=>p!=='Устройство не указано').join(' · ');
}
function seoCompetitorFilters(data,keyword) {
    const snapshot=keyword?data.evidence:data.comparison;
    const days=snapshot.days||[];
    const contexts=data.scopes.map(item=>{
        const region=item.split(' / ')[1]||item;
        const label=region.replace(/\s*\([^)]*\)$/,'');
        const date=data.scopeDates?.[item];
        return seoOption(item,label+(date?' · '+date.slice(8,10)+'.'+date.slice(5,7):''),data.scope);
    }).join('');
    const state=['set','site','domain'].filter(k=>query.get(k)).map(k=>'<input type="hidden" name="'+k+'" value="'+esc(query.get(k))+'">').join('');
    return '<form class="seo-competitor-filter" data-seo-filter="competitors" data-seo-live>'+state+'<label class="seo-serp-search">Поисковый запрос<input type="search" name="keyword" placeholder="Запрос из снимка выдачи" value="'+esc(seoFilterDraft?.value??keyword)+'"></label>'
        +'<label>Регион<select name="scope">'+contexts+'</select></label>'
        +(days.length?'<label>Дата снимка<select name="day">'+days.map(day=>seoOption(day,seoDate(day),snapshot.day)).join('')+'</select></label>':'')
        +'</form>';
}
function seoCompetitorComparison(data,chosen,own,target) {
    if(!chosen)return '';
    const ownUrl=own?.url||target;
    const latest=url=>(data.evidence.technical?.[url]||[]).find(row=>row.title||row.description);
    const left=latest(ownUrl),right=latest(chosen.url);
    const fields=[['Посадочная',seoCompactUrl(ownUrl),seoCompactUrl(chosen.url)],['Позиция в снимке',esc(own?.rank??'—'),esc(chosen.rank)],
        ['Заголовок в выдаче',esc(own?.snippetTitle||'—'),esc(chosen.snippetTitle||'—')],['Описание в выдаче',esc(own?.snippetDescription||'—'),esc(chosen.snippetDescription||'—')],
        ['Title в HTML',esc(left?.title||'—'),esc(right?.title||'—')],['Description в HTML',esc(left?.description||'—'),esc(right?.description||'—')],
        ['Дата проверки HTML',esc(seoDate(left?.day)),esc(seoDate(right?.day))]];
    return seoPanel('Сравнение с '+chosen.domain,seoCompactTable(['Поле',data.owner||'Наш сайт',chosen.domain],fields.map(([name,a,b])=>
        '<tr><th scope="row">'+esc(name)+'</th><td>'+a+'</td><td>'+b+'</td></tr>').join(''),'seo-serp-compare'));
}
function seoSerpResults(data,rows,keyword,selectedDomain) {
    const result=rows.map(item=>{
        const own=seoDomain(item.domain)===seoDomain(data.owner);
        const params={keyword,scope:data.scope,day:data.evidence.day,domain:seoDomain(item.domain)};
        return '<tr class="'+(own?'seo-own-site':seoDomain(item.domain)===selectedDomain?'seo-compared-site':'')+'"><td class="seo-num"><strong>'+esc(item.rank)+'</strong></td>'
            +'<td><strong>'+esc(item.domain)+'</strong>'+(own?'<small class="seo-secondary">Наш сайт</small>':'')+'</td>'
            +'<td>'+seoCompactUrl(item.url)+(item.snippetTitle?'<small class="seo-secondary seo-compact-line" title="'+esc(item.snippetTitle)+'">'+esc(item.snippetTitle)+'</small>':'')+'</td>'
            +'<td><div class="seo-row-tools">'+(own?seoActionLink('Позиции',seoHref('positions',params)):
                seoActionLink('Сравнить',seoHref('competitors',params))+seoActionLink('Динамика',seoHref('positions',params))+seoFavorite(item.domain,data,true))+'</div></td></tr>';
    }).join('');
    return seoPanel('Снимок выдачи','<p class="seo-serp-keyword">'+esc(keyword)+'</p><div class="seo-source-caption"><span>'+esc(seoScopeLabel(data.scope))+' · '+esc(seoDate(data.evidence.day))+'</span>'
        +vectorLink('Подготовить решение',seoHref('decision',{keyword,scope:data.scope,day:data.evidence.day,domain:selectedDomain,from:'competitors'}),'btn small')+'</div>'
        +seoCompactTable(['Место','Домен','Страница','Действия'],result,'seo-serp-table'));
}
function seoCompetitorHref(data, values={}) {
    return seoHref('competitors',{scope:data.scope,day:data.comparison.day,set:query.get('set'),...values});
}
function seoCompetitorName(data,host) {
    const registry=data.competitorRegistry;
    const entries=query.get('set')==='monitor'?[...registry.domains,...registry.client]:[...registry.client,...registry.domains];
    return host===seoDomain(data.owner)?(host==='vector.example'?'Вектор':host)
        :entries.find(item=>seoDomain(item.domain)===host)?.company||host;
}
function seoCompetitorMetrics(data,host) {
    const snapshot=data.comparison;
    const item=Object.hasOwn(snapshot.metrics,host)?snapshot.metrics[host]:null;
    const count=value=>item?seoNumber(value):snapshot.queryCount?'0':'—';
    const coverage=value=>snapshot.demandCount?count(value):'—';
    return [count(item?.visible),count(item?.top10),count(item?.top3),coverage(item?.demand10),coverage(item?.demand3),count(item?.landings)];
}
function seoCompetitorOverview(data) {
    const tab=query.get('set')||'';
    const monitoring=tab==='monitor';
    const snapshots=tab==='snapshots';
    const owner=seoDomain(data.owner);
    const roster=snapshots?data.mapRows:monitoring?data.favorites:data.competitorRegistry.client.map(item=>item.domain);
    const selected=[...new Set([owner,...roster].filter(Boolean).map(seoDomain))];
    const snapshot=data.comparison;
    const nav='<nav class="seo-core-tabs" aria-label="Списки конкурентов">'+[['','От клиента'],['snapshots','Снимки выдачи'],['monitor','Мониторинг']].map(([value,label])=>{
        const active=tab===value;
        return '<a class="seo-core-tab'+(active?' selected':'')+'"'+(active?' aria-current="page"':'')+' href="'+esc(seoCompetitorHref(data,{set:value}))+'">'+label+'</a>';
    }).join('')+'</nav>';
    const rows=selected.map(host=>{
        const own=host===owner;
        const name=seoCompetitorName(data,host);
        return '<tr'+(own?' class="seo-own-site"':'')+'><th scope="row">'+seoActionLink(name,seoCompetitorHref(data,{site:host}))
            +(name!==host?'<small class="seo-secondary">'+esc(host)+'</small>':'')+'</th>'
            +seoCompetitorMetrics(data,host).map(value=>'<td class="seo-num">'+value+'</td>').join('')
            +'<td class="seo-num">'+seoNumber(snapshot.metrics[host]?.average)+'</td>'
            +(snapshots?'<td>'+(own?'':seoFavorite(host,data,true))+'</td>':'')+'</tr>';
    }).join('');
    const context=[seoScopeLabel(data.scope),snapshot.day?seoDate(snapshot.day):'',seoNumber(snapshot.queryCount)+' фраз СЯ в снимке'].filter(Boolean).join(' · ');
    const method='<details class="seo-tech-detail seo-coverage-method"><summary>Как считаются показатели</summary>'
        +'<p>Видимыми считаются запросы рабочего СЯ, по которым домен есть в выбранном снимке. Для ТОП-10 и ТОП-3 берётся лучшая позиция домена по фразе. Средняя позиция — среднее лучших мест по видимым запросам СЯ. Посадочные — уникальные URL домена, записанные в этом снимке.</p>'
        +'<p>Спрос в ТОПе — сумма фразовых частотностей по уникальным запросам в пределах ТОП-10 или ТОП-3. Регион — '+esc(snapshot.region||'не указан')+'. Замеры есть для '+seoNumber(snapshot.demandCount)+' фраз из '+seoNumber(snapshot.queryCount)+'.</p></details>';
    const columns=['Компания','Видимые запросы','Запросов в ТОП-10','Запросов в ТОП-3','Охват спроса в ТОП-10','Охват спроса в ТОП-3','Посадочные','Ср. позиция по СЯ'];
    if(snapshots)columns.push('Мониторинг');
    return seoPanel('Сравнение с сайтом проекта',nav
        +'<div class="seo-source-caption"><span>'+esc(context)+'</span>'+(data.competitorRegistry.domains.length?seoSourceLink('competitors','Скачать XLSX'):'')+'</div>'
        +(rows?seoCompactTable(columns,rows,'seo-comparison-table'+(snapshots?' seo-domain-table':'')):'')
        +(selected.every(host=>host===owner)?'<p class="seo-selection-note">'+(snapshots?'Для этого региона нет снимков выдачи.':monitoring?'Добавьте домен из снимка выдачи или из карточки конкурента клиента.':'В подключённом паспорте проекта нет списка конкурентов.')+'</p>':'')
        +method);
}
function seoCompetitorDetail(data,site) {
    const registry=data.competitorRegistry;
    const snapshot=data.comparison;
    const reference=registry.domains.find(r=>seoDomain(r.domain)===site);
    const examples=registry.landings.filter(r=>seoDomain(new URL(r.url).hostname)===site);
    const fromClient=registry.client.some(r=>seoDomain(r.domain)===site);
    const rows=snapshot.siteRows.map(r=>'<tr><th scope="row">'+seoActionLink(r.query,seoHref('competitors',{keyword:r.query,scope:data.scope,day:snapshot.day,domain:site,set:query.get('set')}))+'</th>'
        +'<td class="seo-num">'+seoNumber(r.rank)+'</td><td>'+seoCompactUrl(r.url,true)+'</td></tr>').join('');
    const counts=seoCompetitorMetrics(data,site);
    return seoPanel(seoCompetitorName(data,site),'<div class="seo-source-caption">'+seoActionLink('← К сравнению',seoCompetitorHref(data))
        +(site!==seoDomain(data.owner)?seoFavorite(site,data):'')+'</div>'
        +'<p class="seo-selection-note">'+esc([site,fromClient?'Из паспорта проекта':'',seoScopeLabel(data.scope),snapshot.day?seoDate(snapshot.day):''].filter(Boolean).join(' · '))+'</p>'
        +'<dl class="seo-competitor-kpis">'+[[counts[0],'Видимые запросы'],[counts[1],'ТОП-10'],[counts[2],'ТОП-3'],[counts[5],'Посадочные']].map(([n,label])=>'<div><dt>'+label+'</dt><dd>'+n+'</dd></div>').join('')+'</dl>')
        +seoPanel('Запросы и посадочные в выдаче',rows?seoCompactTable(['Запрос','Позиция','Посадочная'],rows,'seo-competitor-landings'):'<p>По запросам СЯ в этом снимке результатов для домена нет.</p>')
        +(reference||examples.length?seoPanel('Наблюдения из исследования',(reference?'<p>'+esc(reference.why)+'</p>':'')+examples.map(r=>
            '<details class="seo-source-text"><summary>'+esc(r.topic)+'</summary><div>'+seoExternal(r.url)+'<p>'+esc(r.observation)+'</p>'
            +(r.application?'<p>'+esc(r.application)+'</p>':'')+'</div></details>').join('')):'');
}
function seoCompetitors(data) {
    const keyword=query.get('keyword')||'';
    const rows=data.evidence.serp||[];
    const own=rows.find(item=>seoDomain(item.domain)===seoDomain(data.owner));
    const selectedDomain=query.get('domain')||'';
    const chosen=rows.find(item=>item!==own&&seoDomain(item.domain)===selectedDomain);
    const target=data.evidence.core?.assigned||data.evidence.core?.target||'';
    return seoPanel('',seoCompetitorFilters(data,keyword)+(keyword&&!rows.length?'<p role="status">Для этой фразы в выбранном контексте пока нет снимка.</p>':''))
        +seoCompetitorComparison(data,chosen,own,target)
        +(rows.length?seoSerpResults(data,rows,keyword,selectedDomain):'')
        +(!keyword?(query.get('site')?seoCompetitorDetail(data,seoDomain(query.get('site'))):seoCompetitorOverview(data))
            :'<p>'+seoActionLink('← К сравнению',seoHref('competitors',{scope:data.scope,set:query.get('set')}))+'</p>');
}
function seoTechnical(data) {
    const list=data.rows.map(row=>'<tr><td>'+seoCompactUrl(row.url,true)+'</td><td><strong>'+esc(row.check)+'</strong>'
        +((row.detail||row.source)?'<details class="seo-tech-detail"><summary>Подробнее</summary>'+(row.detail?'<p>'+esc(row.detail)+'</p>':'')
          +(row.source?'<small class="seo-secondary">'+esc(row.source)+'</small>':'')+'</details>':'')+'</td><td><span class="seo-state'
        +(String(row.http||'')==='200'?' optimization':Number(row.http)>=400?' excluded':'')+'">'+esc(row.state)+'</span></td><td>'+esc(seoDate(row.day))+'</td><td>'
        +vectorLink('Решение',seoHref('decision',{url:row.url,check:row.check,day:row.day}),'seo-action-link')+'</td></tr>').join('');
    return seoPanel('',seoCriteria(data,'technical')+(list
        ?'<div class="seo-tech-results">'+seoCompactTable(['Страница','Проверка','Статус','Дата','Действие'],list,'seo-tech-table')+'</div>'+seoPagination(data,'technical')
        :'<p>'+(data.counts.technical?'По этому адресу нет наблюдений.':'Загрузите структурированную выгрузку техаудита.')+'</p>'));
}

function seoDecision(data) {
    const ev = data.evidence||{};
    const phrase = ev.core?.query || query.get('keyword');
    const url = ev.core?.assigned || ev.core?.target || query.get('url') || '';
    const observed = ev.positions?.find(row=>seoDomain(row.domain)===seoDomain(data.owner));
    const competitors = query.has('domain')?ev.serp?.filter(item=>seoDomain(item.domain)===query.get('domain')):ev.serp;
    const technical = query.get('check');
    const notes = [];
    if (phrase) {
        notes.push('Запрос «'+phrase+'»'+(url?' · '+url:' · целевая страница не назначена'));
        notes.push('Частотность · '+(ev.core?.frequency??'нет в загруженном ядре')
            +(ev.core?.frequencySource?' · '+ev.core.frequencySource:'')+(ev.core?.source?' ('+ev.core.source+')':''));
        if (data.scope) notes.push('Условия поиска · '+data.scope);
        notes.push(observed?'Своя позиция · '+seoRank(observed)+' · '+seoDate(observed.day)
            +(observed.url?' · '+observed.url:'')+' ('+observed.source+')':'Своих замеров по запросу нет.');
        if (competitors?.length) {
            for (const row of competitors.filter(item=>seoDomain(item.domain)!==seoDomain(data.owner)).slice(0,5)) {
                notes.push('Выдача · '+seoDate(row.day)+' · '+row.rank+' · '+row.domain
                    +(row.url?' · '+row.url:'')+(row.snippetTitle?' · '+row.snippetTitle:'')+' ('+row.source+')');
            }
        } else notes.push('Снимок выдачи по запросу отсутствует.');
        for (const row of (ev.technical?.[url] || []).slice(0,3)) {
            notes.push('Аудит · '+row.check+' · '+row.state+' · '+seoDate(row.day)+' ('+row.source+')');
        }
    } else if (technical) {
        const match = data.rows.find(row=>row.url===url && row.check===technical && row.day===query.get('day'));
        notes.push(url+' · '+technical+' · '+seoDate(query.get('day')));
        if (match) notes.push(match.state+' · '+(match.detail || 'Без комментария')+' ('+match.source+')');
    }
    const revision=query.get('revision');
    const handoff=revision&&url&&!phrase&&!technical;
    const page=data.pageRows?.[0];

    let title=phrase?'Оптимизация · '+phrase:technical?'Техническая проверка · '+technical:'';
    let change='',kpi=phrase?'Позиция запроса в том же поисковом контексте':'';
    if(handoff){
        const number=revision.match(/^(\d+)-/);
        const version=number?'№ '+Number(number[1]):revision;
        const name=page?.title||url;
        title='Внедрить SEO-текст · '+name;
        notes.push('Страница '+url,'Редакция '+version);
        change='Внедрить изменения из ТЗ для '+name+' по редакции '+version+'.';
        kpi='Сверить опубликованную страницу с условиями приёмки в ТЗ.';
    }
    const metadata = (ev.technical?.[url] || []).find(item=>item.h1 || item.title || item.description);
    let proposal = '';
    if (technical) {
        proposal = 'Перепроверить «'+technical+'» на '+url+' и зафиксировать ожидаемое состояние. После исправления повторить ту же проверку и сравнить результаты.';
    } else if (phrase && !url) {
        proposal = 'Проверить назначение фразы «'+phrase+'» на существующие посадочные и выбрать страницу по интенту. Если подходящей нет, подготовить вариант новой посадочной и сверить пересечение с текущим ядром.';
    } else if (phrase && observed?.url && url !== observed.url
        && new URL(observed.url, location.origin).pathname !== new URL(url, location.origin).pathname) {
        proposal = 'Проверить, почему по фразе «'+phrase+'» ранжируется '+observed.url+' при целевой '+url+'. Сверить интент и внутренние ссылки обеих страниц. После правок измерить позицию и проверить URL в выдаче в прежнем поисковом контексте.';
    } else if (phrase && metadata && (!metadata.h1 || !metadata.title || !metadata.description)) {
        const fields = [['H1',metadata.h1],['Title',metadata.title],['Description',metadata.description]].filter(([,item])=>!item).map(([name])=>name);
        proposal = 'Перепроверить '+fields.join(', ')+' на '+url+' в актуальной версии сайта. Если поле отсутствует, подготовить его текст под интент фразы «'+phrase+'». После публикации проверить метаданные и повторить замер позиции.';
    } else if (phrase) {
        proposal = 'Сверить соответствие страницы '+url+' интенту фразы «'+phrase+'». '
            +(competitors?.some(item=>item.url && seoDomain(item.domain)!==seoDomain(data.owner))
                ?'Сравнить видимые в выдаче посадочные, их коммерческие блоки и сниппеты. '
                :'Для предметного сравнения добавить снимок выдачи с URL посадочных. ')
            +'Зафиксировать одно проверяемое изменение, сравнить позицию и ранжируемый URL после внедрения.';
    }
    return seoPanel('', '<form id="new-local-decision" class="section-form">'
        +'<input type="hidden" name="direction" value="SEO"><input type="hidden" name="priority" value="P2">'
        +'<label>Название<input name="title" maxlength="160" required value="'+esc(title.slice(0,160))+'"></label>'
        +'<label>Наблюдение и основания<textarea name="problem" maxlength="3000" rows="'+(handoff?4:notes.length?8:3)+'">'+esc(notes.join('\n').slice(0,3000))+'</textarea></label>'
        +(proposal?'<details><summary>Предложение по данным</summary><p>'+esc(proposal)+'</p>'
            +'<button type="button" class="btn small" data-seo-proposal="'+esc(proposal)+'">Перенести в «Что изменить»</button></details>':'')
        +'<label>Что изменить<textarea name="scope" maxlength="3000" required placeholder="Например, уточнить Title и раскрыть характеристики на целевой странице">'+esc(change)+'</textarea></label>'
        +(handoff?'<a class="btn small" download href="/api/vector/seo/document?'+esc(new URLSearchParams({url,revision}))+'">Скачать эту редакцию для исполнителя</a>':'')
        +'<label>Как проверим<input name="kpi" maxlength="240" value="'+esc(kpi)+'"></label>'
        +'<div><button class="btn primary" type="submit">Сохранить черновик</button></div></form>')
        +(typeof vectorAiPanel==='function'?vectorAiPanel('decision',{keyword:phrase,scope:data.scope,
            day:ev.day||query.get('day'),url,check:technical}):'');
}

function vectorSeoWorkspace(view) {
    if(view==='page'&&!query.get('url')){
        return vectorCrumbMarkup([['SEO','#seo/overview']],'Страница сайта')
            +heading('Страница сайта','Выберите страницу в SEO-карте.',vectorLink('Открыть SEO-карту','#seo/map','btn primary'));
    }
    const labels = Object.fromEntries(seoRoutes.map(([id,label,description])=>[id,[label,description]]));
    if(view==='development')labels.development=query.get('mode')==='publication'
        ?['Создание публикаций','Подготовить материал по теме проекта.']
        :['Расширение структуры','Определить место страницы на сайте и подготовить задание.'];
    const [title, description] = labels[view] || ['Подготовить SEO-решение','Черновик попадёт в общий банк решений.'];
    const keyword=view==='positions'&&query.get('keyword');
    const parents=view==='overview'?[]:view==='development'
        ?[['Исследования','#research/home']]
        :[['SEO','#seo/overview']];
    if(keyword)parents.push(['Динамика позиций',seoHref('positions',{region:query.get('region'),scope:query.get('scope'),day:query.get('day'),top:query.get('top')})]);
    const pageTask=view==='decision'&&query.has('url')&&query.has('revision');
    if(view==='page'||pageTask){
        const from=query.get('from');
        parents.push(from==='metadata'?['Сниппеты и заголовки',seoHref('metadata',{q:query.get('q'),status:query.get('status')})]:
            from==='texts'?['SEO-тексты',seoHref('texts',{q:query.get('q')})]:['SEO-карта',seoHref('map',{q:query.get('q'),region:query.get('region'),status:query.get('status')})]);
    }
    if(pageTask){
        const tab='texts';
        const page=seoCache.data?.pageRows?.[0];
        const link=seoHref('page',{...seoPageContext(),url:query.get('url'),tab,revision:query.get('revision')});
        parents.push([page?.title||'Страница сайта',seoHref('page',{...seoPageContext(),url:query.get('url')})]);
        const revision=query.get('revision').match(/^(\d+)-/);
        const label=query.get('from')==='texts'&&revision?'Редакция № '+Number(revision[1]):'SEO-тексты';
        parents.push([label,link]);
    }else if(view==='decision'&&query.has('check')){
        parents.push(['Технический аудит',seoHref('technical',{q:query.get('url')})]);
    }else if(view==='decision'&&query.has('keyword')){
        const from=query.get('from');
        const origin=from==='semantics'?'semantics':from==='competitors'||query.has('domain')?'competitors':'positions';
        const source=origin==='semantics'?{q:query.get('keyword')}:{keyword:query.get('keyword'),scope:query.get('scope'),day:query.get('day'),domain:query.get('domain')};
        parents.push([labels[origin][0],seoHref(origin,source)]);
    }
    let current=keyword?'Запрос':title;
    if(view==='page'){
        const name=seoCache.data?.pageRows?.[0]?.title||'Страница сайта';
        const tab=query.get('tab')||(query.get('mode')?'queries':'result');
        const active={result:'Позиции',queries:'Запросы',metadata:'Сниппеты',headings:'Заголовки',texts:'SEO-тексты'}[tab];
        if(active)parents.push([name,seoHref('page',{...seoPageContext(),url:query.get('url')})]);
        current=active||name;
        if(seoEditingTab()){
            parents.push([active,seoHref('page',{...seoPageContext(),url:query.get('url'),tab})]);
            current=tab==='metadata'?'Проработать сниппет':'Проработать заголовки';
        }
        if(tab==='texts'&&query.get('from')==='texts'){
            const revision=seoCache.data?.document?.history.find(r=>r.id===seoCache.data.document.current);
            current=revision?'Редакция № '+revision.number:'ТЗ';
        }
    }
    const crumbs = vectorCrumbMarkup(parents,current);
    const lead = crumbs+heading(keyword||title,keyword?'Позиции сайта и конкурентов по запросу':description,view==='imports'
        ?'<button class="btn primary" type="button" data-seo-upload>+ Добавить выгрузку</button>':'');
    if (view === 'overview') {
        const path='vector/seo?view=metadata';
        if(seoCache.path!==path){
            const pending={path,view,loading:true};
            seoCache=pending;
            localAPI(path).then(data=>{pending.data=data;}).catch(err=>{pending.error=err.message;})
                .finally(()=>{pending.loading=false;if(seoCache===pending&&pageRoute==='seo/overview')render();});
        }
        const metrics=seoCache.data?seoOverviewMetrics(seoCache.data):'<p role="status">'+esc(seoCache.error||'Загружаем показатели…')+'</p>';
        return lead+metrics+'<div class="vector-route-grid">'
            +seoRoutes.slice(1).map(([id,label,desc])=>
            vectorRouteCard(id==='competitors'?'competitors':'seo',label,desc,'#seo/'+id)).join('')
            +vectorRouteCard('work','Банк решений SEO','Черновики, согласование и план','#work/decisions?direction=SEO')+'</div>';
    }
    const params = new URLSearchParams(query);
    if(view==='page'){
        if(query.get('tab')==='texts')params.set('documents','1');
        params.delete('tab');
        params.delete('mode');
    }
    params.set('view',pageTask?'page':view==='decision'&&query.has('check')?'technical':view);
    if(view==='page')params.delete('edit');
    if(view==='development'){
        params.set('view','semantics');
        params.set('status','pending');
        params.delete('group');
    }

    if (view==='decision' && query.has('check')) params.set('q',query.get('url'));
    if(view==='statistics')params.delete('day');
    if(view==='positions'){
        params.delete('q');params.delete('domain');params.delete('sort');params.delete('order');
    }
    if(view==='texts')params.delete('q');
    const path = 'vector/seo?'+params;
    if (seoCache.path !== path) {
        const live=['semantics','metadata','map','texts','technical','competitors'].includes(view);
        const pending = {path,view,data:live&&seoCache.view===view?seoCache.data:null,loading:true};
        seoCache = pending;
        localAPI(path).then(data=>{pending.data=data;}).catch(err=>{pending.error=err.message;})
            .finally(()=>{
                pending.loading=false;
                const route=view==='development'?'research/new':'seo/'+view;
                if(seoCache===pending&&pageRoute===route)render();
            });
    }
    if (!seoCache.data) return lead+seoPanel('','<p role="status">'+esc(seoCache.error || 'Загружаем данные…')+'</p>'
        +(seoCache.error?'<button class="btn" data-seo-retry type="button">Повторить загрузку</button>':''));
    const data = seoCache.data;
    if(view==='positions')return crumbs+seoPositionView(data);
    const count={semantics:'Запросы',technical:'Наблюдения'}[view];
    const listLead=count?crumbs+heading(title,description+' · '+count+': '+seoNumber(data.total)):lead;
    const screens = {development:seoDevelopment,page:seoPage,imports:seoImports,semantics:seoSemantics,competitors:seoCompetitors,
        technical:seoTechnical,decision:seoDecision,map:seoMap,metadata:seoMetadata,texts:seoTexts,statistics:seoStats};
    if(view==='development')queueMicrotask(seoDevelopmentSetup);
    seoPollJobs(data);
    const page=view==='page'&&data.pageRows[0];
    const pageLead=page?crumbs+'<div class="page-head seo-detail-head"><div><h1>'+esc(seoEditingTab()?current:page.title)+'</h1>'
        +'<p>'+(page.planned?esc(page.url)+' · рабочий адрес':seoExternal(page.url))+'</p></div></div>':listLead;
    return pageLead+(seoCache.error?seoPanel('','<p role="status">'+esc(seoCache.error)+'</p><button class="btn" data-seo-retry type="button">Повторить загрузку</button>'):'')
        +'<div class="vector-seo-stack"'+(seoCache.loading?' aria-busy="true"':'')+'>'+screens[view](data,view)+'</div>';
}

function seoLiveFilterFocus() {
    const active=document.activeElement,form=active?.form;
    if(active?.matches('[data-seo-sort]')){
        const key=active.dataset.seoSort;
        const left=active.closest('.seo-table-wrap').scrollLeft;
        return ()=>{
            const next=$('[data-seo-sort="'+CSS.escape(key)+'"]');
            if(!next)return;
            next.closest('.seo-table-wrap').scrollLeft=left;
            next.focus({preventScroll:true});
        };
    }
    if(!form?.matches('[data-seo-live]')||pageRoute!=='seo/'+form.dataset.seoFilter)return null;
    const {name,selectionStart,selectionEnd}=active;
    return ()=>{
        const next=$('[data-seo-live]')?.elements.namedItem(name);
        if(!next)return;
        next.focus({preventScroll:true});
        if(selectionStart!=null)next.setSelectionRange(selectionStart,selectionEnd);
    };
}

function seoApplyLiveFilters(form) {
    clearTimeout(seoFilterTimer);
    seoFilterTimer=null;
    seoFilterDraft=null;
    if(!form?.isConnected||pageRoute!=='seo/'+form.dataset.seoFilter)return;
    const values=Object.fromEntries(new FormData(form));
    if(['map','metadata'].includes(form.dataset.seoFilter))values.status=query.get('status')||'';
    if(['semantics','technical','positions'].includes(form.dataset.seoFilter)){
        values.sort=query.get('sort');values.order=query.get('order');
    }
    if(form.dataset.seoFilter==='positions'){
        values.top=query.get('top');values.day=query.get('day');values.scope=seoCache.data.positionContext?.scope;
    }
    const search=form.dataset.seoFilter==='competitors'?'keyword':'q';
    values[search]=values[search].trim();
    const href=seoHref(form.dataset.seoFilter,values);
    if(href===location.hash)return;
    history.replaceState(history.state,'',href);
    parseRoute();
    render();
}

document.addEventListener('input',event=>{
    const form=event.target.form;
    if(!event.target.matches('input[type="search"]')||!form?.matches('[data-seo-live]')||event.isComposing)return;
    clearTimeout(seoFilterTimer);
    const draft={href:location.hash,value:event.target.value};
    seoFilterDraft=draft;
    seoFilterTimer=setTimeout(()=>{
        if(location.hash===draft.href)seoApplyLiveFilters($('[data-seo-live]'));
    },220);
});
window.addEventListener('hashchange',()=>{clearTimeout(seoFilterTimer);seoFilterTimer=null;seoFilterDraft=null;});
document.addEventListener('click',event=>{
    const band=event.target.closest('[data-seo-band]');
    if(band&&!event.target.closest('a')&&!window.getSelection().toString())band.querySelector('a').click();
    const button=event.target.closest('[data-seo-clear]');
    if(!button)return;
    const input=button.form.elements.q;
    input.value='';
    input.focus({preventScroll:true});
    seoApplyLiveFilters(button.form);
});

function seoImportFields(form) {
    const kind = form.elements.kind.value;
    const context = form.querySelector('[data-seo-context]');
    context.hidden = !['positions','serp'].includes(kind);
    form.querySelector('[data-seo-owner]').hidden = kind!=='positions';
    for (const name of ['region','device','owner']) {
        const enabled = !context.hidden && (name!=='owner' || kind==='positions');
        form.elements[name].disabled = !enabled;
        form.elements[name].required = enabled;
    }
}

document.addEventListener('change',event=>{
    const form = event.target.form;
    if(event.target.matches('[data-seo-compare]')){
        location.hash=seoHref('positions',{...Object.fromEntries(query),domain:event.target.value});return;
    }
    if(event.target.matches('[data-seo-measures] select')){
        const params=Object.fromEntries(query);
        const {name,value}=event.target;
        params[name]=value;
        if(name==='region')delete params.scope;
        if(name!=='day')delete params.day;
        location.hash=seoHref(pageRoute.split('/')[1],params);
        return;
    }
    if(event.target.matches('[name=batch]')&&form?.matches('[data-seo-generate="assign"]')){
        form.querySelector('.seo-pick-list').hidden=event.target.value!=='selected';
    }
    if(event.target.matches('.seo-page-picker input[type="radio"]')) {
        const picker=event.target.closest('details');
        const summary=picker.querySelector('summary');
        summary.textContent=event.target.nextElementSibling.textContent;
        picker.open=false;
        summary.focus({preventScroll:true});
    }
    if(form?.matches('[data-seo-live]')&&event.target.matches('select'))seoApplyLiveFilters(form);
    if(event.target.matches('[data-seo-group-choice]')) {
        const creating=event.target.value==='__new__';
        form.querySelector('[data-seo-new-group]').hidden=!creating;
        form.elements.newGroup.disabled=!creating;
        form.elements.newGroup.required=creating;
        if(creating)form.elements.newGroup.focus();
    }
    if (form?.matches('[data-seo-import]') && event.target.name==='kind') seoImportFields(form);
});

document.addEventListener('submit',async event=>{
    const form = event.target;
    if (form.matches('[data-seo-filter]')) {
        event.preventDefault();
        if(form.hasAttribute('data-seo-live'))seoApplyLiveFilters(form);
        else location.hash = seoHref(form.dataset.seoFilter,Object.fromEntries(new FormData(form)));
        return;
    }
    if (!form.matches('[data-seo-import],[data-seo-assignment]')) return;
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
        const fields = Object.fromEntries(new FormData(form));
        if (form.matches('[data-seo-import]')) {
            const file = fields.upload;
            if (!file || file.size > 8000000 || !file.size) throw Error('Выберите файл размером до 8 МБ.');
            const content = await new Promise((resolve,reject)=>{
                const reader = new FileReader();
                reader.onload = ()=>resolve(reader.result.split(',')[1]);
                reader.onerror = ()=>reject(Error('Не удалось открыть файл.'));
                reader.readAsDataURL(file);
            });
            delete fields.upload;
            const result = await localAPI('vector/seo',{...fields,action:'import',name:file.name,content});
            form.closest('dialog')?.close();
            seoNotice = (result.duplicate?'Этот файл уже загружен. Строк в импорте · ':'Загружено строк · ')+result.count;
        } else {
            await localAPI('vector/seo',{action:'assign',key:form.dataset.seoAssignment,url:fields.url});
            toast(fields.url?'Страница назначена':'Назначение снято');
        }
        seoCache = {};
        if (form.isConnected) render();
    } catch (error) {
        const status = form.querySelector('[role="status"]');
        if (status) status.textContent = error.message;
        else toast(error.message);
    } finally { button.disabled = false; }
});

document.addEventListener('click',async event=>{
    const proposal = event.target.closest('[data-seo-proposal]');
    if (proposal) {
        const output = proposal.form.elements.scope;
        const text = proposal.dataset.seoProposal;
        if (!output.value.includes(text)) output.value = (output.value.trim()?output.value.trim()+'\n\n':'')+text;
        output.focus();
        return;
    }
    const button = event.target.closest('[data-seo-favorite]');
    if (!button) return;
    button.disabled = true;
    try {
        await localAPI('vector/seo',{action:'favorite',domain:button.dataset.seoFavorite,
            enabled:button.getAttribute('aria-pressed')!=='true'});
        seoCache = {};
        if (button.isConnected) render();
    } catch (error) { toast(error.message); }
    finally { button.disabled = false; }
});

if (LIVE && pageRoute.startsWith('seo/')) render();
