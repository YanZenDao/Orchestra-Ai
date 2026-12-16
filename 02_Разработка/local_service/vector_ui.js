'use strict';

// Visual layer loaded in the Vector profile.
document.body.classList.add('vector-ui');

const vectorSections = [
    {label:'Работа по проекту', ids:['overview','analytics','research','seo','work']},
    {label:'Контекст и материалы', ids:['account','competitors','results','materials','reports','commercial']},
    {label:'Настройки', ids:['system']},
];
const vectorSeoGroup = {id:'seo', title:'SEO', children:[
    ['seo/overview','Сводка SEO'], ['seo/semantics','Семантика'], ['seo/competitors','Карта конкурентов'],
    ['seo/map','SEO-карта'], ['seo/positions','Позиции'], ['seo/technical','Технический аудит'],
    ['seo/imports','Выгрузки'], ['seo/texts','Тексты и ТЗ']
]};
MENU.push(vectorSeoGroup);
icons.seo = 'M3 19h18M5 15l4-4 3 3 7-8m-5 0h5v5';
for (const [route,title] of vectorSeoGroup.children) ROUTES.set(route,{title,group:'seo',groupTitle:'SEO'});
ROUTES.set('seo/decision',{title:'Новая гипотеза SEO',group:'seo',groupTitle:'SEO'});
const vectorOrder = vectorSections.flatMap(group => group.ids);
MENU.sort((a,b) => vectorOrder.indexOf(a.id) - vectorOrder.indexOf(b.id));
icons.research = 'M15.5 15.5 21 21M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13Z';
const vectorWork = MENU.find(group => group.id === 'work');
vectorWork.children.push(['work/monitoring','Мониторинг']);
for (const [route,title] of [['work/monitoring','Мониторинг'],['work/monitoring-detail','Карточка мониторинга'],['work/bank','Банк решений']]) {
    ROUTES.set(route,{title, group:'work', groupTitle:vectorWork.title});
}
const vectorArrow = '<svg class="vector-arrow" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 12h15m-6-6 6 6-6 6"/></svg>';
const vectorHome = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m3 10 9-7 9 7v10H3zM9 20v-6h6v6"/></svg>';

const vectorSidebar = $('#sidebar');
const vectorSidebarApp = $('.app');
const vectorReducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const vectorSidebarFooter = vectorSidebar.querySelector('.sidebar-foot');
const vectorCloudLink = vectorSidebarFooter.querySelector('#cloud-root');
vectorSidebarFooter.replaceChildren(vectorCloudLink);
vectorSidebarFooter.insertAdjacentHTML('beforeend','<button type="button" class="vector-sidebar-pin" aria-controls="sidebar"></button>');
const vectorPin = vectorSidebarFooter.querySelector('.vector-sidebar-pin');
const vectorPinIcon = pinned=>'<svg width="20" height="20" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M3 4h18v16H3zM9 4v16M'+(pinned?'16 9l-3 3 3 3':'13 9l3 3-3 3')+'"/></svg>';
if (!Object.hasOwn(uiPreferences,'sidebarCollapsed')) uiPreferences.sidebarCollapsed = true;

const vectorSidebarHead = document.createElement('div');
vectorSidebarHead.className = 'vector-sidebar-head';
const vectorBrand = vectorSidebar.querySelector('.brand');
vectorBrand.before(vectorSidebarHead);
vectorSidebarHead.append(vectorBrand,vectorSidebar.querySelector('.project-switch'));

const vectorHoverMedia = matchMedia('(min-width:851px) and (hover:hover) and (pointer:fine)');
let vectorSidebarPreview = false;
let vectorHoverBlocked = false;
let vectorSidebarTimer;
let vectorExpandedGroup = null;

const vectorBaseSyncSidebar = syncSidebar;
syncSidebar = function() {
    vectorBaseSyncSidebar();
    const mobile = mobileSidebar.matches;
    const pinned = mobile ? vectorSidebar.classList.contains('open') : !uiPreferences.sidebarCollapsed;
    if (!mobile) vectorSidebarApp.classList.remove('is-collapsed');
    const compact = !mobile && !pinned && !vectorSidebarPreview;
    vectorSidebarApp.toggleAttribute('data-vector-rail',compact);
    vectorSidebar.querySelector('.project-switch').inert = compact;
    
    const label = mobile ? (pinned?'Скрыть меню':'Открыть меню') : (pinned?'Свернуть меню':vectorSidebarPreview?'Закрепить меню':'Развернуть меню');
    vectorPin.title = label;
    vectorPin.setAttribute('aria-label',label);
    if (mobile) {
        vectorPin.removeAttribute('aria-pressed');
        vectorPin.setAttribute('aria-expanded',String(pinned));
    } else {
        vectorPin.removeAttribute('aria-expanded');
        vectorPin.setAttribute('aria-pressed',String(pinned));
    }
    vectorPin.innerHTML = vectorPinIcon(pinned);
};

function vectorPreviewSidebar(open) {
    clearTimeout(vectorSidebarTimer);
    if (!vectorHoverMedia.matches || !uiPreferences.sidebarCollapsed || vectorHoverBlocked) return;
    if (open && vectorSidebarPreview) return;
    vectorSidebarTimer = setTimeout(()=>{
        if (open && vectorPin.matches(':hover')) return;
        if (!open && vectorSidebar.querySelector(':focus-visible')) return;
        vectorSidebarPreview = open;
        syncSidebar();
    },open?180:130);
}
vectorSidebar.addEventListener('pointerenter',event=>{
    if (event.pointerType==='mouse') vectorPreviewSidebar(true);
});
vectorSidebar.addEventListener('pointerleave',event=>{
    if (event.pointerType!=='mouse') return;
    vectorHoverBlocked = false;
    vectorPreviewSidebar(false);
});
vectorSidebar.addEventListener('focusout',event=>{
    if (!vectorSidebar.contains(event.relatedTarget) && !vectorSidebar.matches(':hover')) vectorPreviewSidebar(false);
});
vectorHoverMedia.addEventListener('change',()=>{
    clearTimeout(vectorSidebarTimer);
    vectorSidebarPreview = vectorHoverBlocked = false;
    syncSidebar();
});
vectorPin.addEventListener('click',()=>{
    clearTimeout(vectorSidebarTimer);
    vectorHoverBlocked = !mobileSidebar.matches && !uiPreferences.sidebarCollapsed && vectorSidebar.matches(':hover');
    vectorSidebarPreview = false;
    toggleSidebar();
    if (mobileSidebar.matches && !vectorSidebar.classList.contains('open')) $('#mobile-menu').focus();
});
mobileSidebar.addEventListener('change',()=>nav());

function vectorNavLinks(navigation) {
    for (const button of navigation.querySelectorAll('button[data-group]')) {
        const id = button.dataset.group;
        const entry = MENU.find(group=>group.id===id);
        const row = document.createElement('div');
        row.className = 'vector-nav-entry';
        button.type = 'button';
        button.removeAttribute('title');
        button.setAttribute('aria-label',entry.title);
        button.innerHTML = icon(id)+'<span class="nav-label">'+esc(entry.title)+'</span>'
            +'<span class="vector-nav-toggle" aria-hidden="true"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="m6 8 4 4 4-4"/></svg></span>';
        const subnav = button.nextElementSibling;
        subnav.id = 'vector-subnav-'+id;
        button.removeAttribute('data-group');
        button.dataset.vectorGroup = id;
        button.setAttribute('aria-controls',subnav.id);
        const desktop = !mobileSidebar.matches;
        const expanded = desktop ? vectorExpandedGroup===id : opened.has(id);
        button.setAttribute('aria-expanded',String(expanded));
        subnav.hidden = !expanded;
        button.replaceWith(row);
        row.append(button);
    }
}

const vectorPreviousNav = nav;
nav = function() {
    const navigation = $('#navigation');
    const scroll = navigation.scrollTop;
    vectorPreviousNav();
    vectorCloudLink.hidden = vectorCloudLink.getAttribute('href') === '#';
    vectorNavLinks(navigation);
    let node = navigation.firstElementChild;
    for (const section of vectorSections) {
        const group = document.createElement('div');
        group.className = 'vector-nav-group';
        group.innerHTML = '<p class="vector-nav-heading">'+esc(section.label)+'</p>';
        navigation.insertBefore(group,node);
        for (const id of section.ids) {
            if (node !== null && MENU.some(item => item.id === id)) {
                const next = node.nextElementSibling;
                group.append(node);
                node = next;
            }
        }
    }
    navigation.scrollTop = scroll;
    const top = $('.topbar');
    if (!top.querySelector('.vector-home')) {
        top.querySelector('#mobile-menu').insertAdjacentHTML('afterend',
            '<a class="vector-home" href="#overview">'+vectorHome+'<span>В обзор</span></a>');
    }
    top.querySelector('.vector-home').hidden = pageRoute === 'overview';
    if (pageRoute === 'work/monitoring-detail') {
        navigation.querySelector('a[href="#work/monitoring"]')?.setAttribute('aria-current','location');
    }
};

function vectorTaskLink(id) {
    return '#work/task?id='+encodeURIComponent(id);
}
function vectorMonitorLink(id) {
    return '#work/monitoring-detail?id='+encodeURIComponent(id);
}

function vectorLink(label, href, classes='') {
    return '<a class="'+classes+'" href="'+esc(href)+'">'+esc(label)+vectorArrow+'</a>';
}

function vectorMeasurement(decision, taskId) {
    const delivery = decision?.researchDelivery;
    const check = delivery && vectorChecks(delivery).findLast(entry=>Number.isFinite(entry.fact));
    if (!check || !delivery.release) return null;
    const release = delivery.release;
    return {check, release, taskId:taskId||delivery.handoff?.taskId, title:decision.title, decisionId:decision.id};
}

function vectorMeasureValue(check, release) {
    return release.kind==='count' ? fmt(check.fact) : fmt(check.ratio,2)+'%';
}

function vectorPlot({check, release}) {
    const count = release.kind==='count';
    const rows = [
        ['До релиза', count?release.baseline:check.baseRatio, release.baseline, release.visits],
        ['После релиза', count?check.fact:check.ratio, check.fact, check.visits],
    ];
    const max = Math.max(...rows.map(row=>row[1]),1);
    return '<div class="vector-plot" role="group" aria-label="Показатель до и после релиза">'
        +rows.map(([title, value, fact, total],index) => {
            const length = Math.max(0, Math.min(100, value/max*100));
            return '<div class="vector-plot-row"><div><strong>'+esc(title)+'</strong>'
                +(count?'':'<span>'+esc(fact)+' из '+esc(total)+' визитов</span>')+'</div>'
                +'<span class="vector-bar" aria-hidden="true"><i class="'+(index?'vector-bar-after':'')+'" style="--bar:'+length+'%"></i></span>'
                +'<strong>'+fmt(value,2)+(count?'':'%')+'</strong></div>';
        }).join('')+'</div>';
}

function vectorRouteCard(iconName, title, detail, href, metric) {
    const split=title.lastIndexOf(' ')+1;
    return '<a href="'+esc(href)+'" class="vector-route-card"><span class="vector-route-icon">'+icon(iconName)
        +'</span><span class="vector-route-caption"><strong>'+esc(title.slice(0,split))
        +'<span class="vector-route-title-end">'+esc(title.slice(split))+vectorArrow+'</span></strong><span>'
        +(metric===undefined?'':'<b class="vector-route-value">'+fmt(metric)+'</b> ')+esc(detail)+'</span></span></a>';
}

function vectorHeading(title, route) {
    return vectorLink(title, '#'+route, 'vector-heading-link');
}

function vectorTable(headers, rows, compact=false, rowLink=null) {
    return '<div class="table-scroll"><table class="table vector-data-table'+(compact?' vector-kpi-table':'')+'"><thead><tr>'
        +headers.map(label=>'<th scope="col">'+esc(label)+'</th>').join('')
        +'</tr></thead><tbody>'+rows.map((row,rowIndex)=>'<tr>'+row.map((cell,index)=>
            index ? '<td>'+esc(cell)+'</td>' : '<th scope="row">'+(rowLink?rowLink(cell,rowIndex):esc(cell))+'</th>').join('')+'</tr>').join('')
        +'</tbody></table></div>';
}

function vectorChartBars(rows, unit, scale) {
    const max = scale || Math.max(1,...rows.map(row=>Number(row[1])));
    const percentage = unit==='%';
    return '<ul class="vector-widget-bars">'+rows.map(([label,value])=>
        '<li><span>'+esc(label)+'</span><strong>'+fmt(value,percentage?2:0)+(percentage?'%':'')
        +'</strong><span class="vector-bar" aria-hidden="true">'
        +'<i style="--bar:'+Math.round(Number(value)/max*100)+'%"></i></span></li>').join('')
        +'</ul>'+(percentage?'':'<small>'+esc(unit)+'</small>');
}

function vectorDayLabel(iso) {
    return iso.slice(8,10)+'.'+iso.slice(5,7);
}

function vectorChartLine(rows, label, unit='', scale) {
    const max = scale || Math.max(1,...rows.map(row=>row[1]));
    const points = rows.map(([day,value],i)=>[6+288*i/Math.max(1,rows.length-1),46-39*value/max]);
    const valueLabel = value=>fmt(value,2)+unit;
    return '<svg class="vector-widget-line" viewBox="0 0 300 50" role="img" aria-label="'+esc(label)+
        '" preserveAspectRatio="none">'
        +'<path class="vector-trend-axis" d="M6 46h288" fill="none" vector-effect="non-scaling-stroke"/>'
        +'<polyline points="'+points.map(point=>point.join(',')).join(' ')+'" fill="none" stroke="currentColor" stroke-width="1.8" vector-effect="non-scaling-stroke"/>'
        +points.map(([x,y],i)=>'<circle cx="'+x+'" cy="'+y+'" r="2" fill="currentColor"><title>'
            +vectorDayLabel(rows[i][0])+' · '+esc(valueLabel(rows[i][1]))+'</title></circle>').join('')
        +'</svg><div class="vector-line-caption"><span>'+vectorDayLabel(rows[0][0])+' · '+esc(valueLabel(rows[0][1]))+'</span>'
        +'<span>'+vectorDayLabel(rows.at(-1)[0])+' · '+esc(valueLabel(rows.at(-1)[1]))+'</span></div>';
}

function vectorWidgetBody(widget) {
    const total = widget.value===undefined ? '' : '<p class="vector-widget-total">'+fmt(widget.value)+' <small>'+esc(widget.unit)+'</small></p>';
    if (widget.groups) {
        const scale = Math.max(1,...widget.groups.flatMap(([,rows])=>rows.map(([,value])=>value)));
        return '<div class="vector-goal-groups">'+widget.groups.map(([label,rows])=>
            '<div><h4>'+esc(label)+'</h4>'+vectorChartBars(rows,widget.unit,scale)+'</div>').join('')+'</div>';
    }
    if (widget.view==='bars') return total+vectorChartBars(widget.rows,widget.unit);
    if (widget.view==='line') return total+vectorChartLine(widget.rows,'Поисковые визиты по дням');
    if (widget.view==='table') return vectorTable(widget.headers,widget.rows,true);
    const scale = Math.max(1,...widget.rows.flatMap(([,rows])=>rows.map(([,value])=>value)));
    return '<div class="vector-conversion-trends">'+widget.rows.map(([label,rows])=>
        '<div><strong>'+esc(label)+'</strong>'+vectorChartLine(rows,'Доля по цели «'+label+'»',widget.unit,scale)+'</div>').join('')+'</div>';
}

function vectorPreference(key, value) {
    try {
        if (value !== undefined) localStorage.setItem('orchestra.vector.summary.'+key,value);
        return localStorage.getItem('orchestra.vector.summary.'+key);
    } catch { return null; }
}

function vectorWidget(widget) {
    return '<article class="panel vector-widget"><header><h3>'+vectorHeading(widget.title,widget.href)+'</h3></header>'
        +'<div class="vector-widget-body">'+vectorWidgetBody(widget)+'</div>'
        +(widget.note?'<p class="vector-widget-note">'+esc(widget.note)+'</p>':'')+'</article>';
}

function vectorAnalyticsSummary(periods) {
    const index = vectorPreference('period')==='0' ? 0 : periods.length-1;
    return '<section class="vector-metric-section"><div class="vector-section-title"><h2>Ключевые показатели сайта</h2>'
        +'<label class="vector-format"><span>Период</span><select data-vector-period aria-label="Период показателей">'
        +periods.map((period,i)=>'<option value="'+i+'"'+(i===index?' selected':'')+'>'+esc(period.label)+'</option>').join('')
        +'</select></label></div><div class="vector-widget-grid vector-kpi-grid">'
        +periods[index].summary.map(vectorWidget).join('')+'</div></section>';
}

document.addEventListener('change',event=>{
    const field = event.target;
    if (!field.matches('[data-vector-period]')) return;
    vectorPreference('period',field.value);
    const periods = project().vectorCatalog.periods;
    const updated = periods[Number(field.value)];
    if (updated) field.closest('.vector-metric-section').querySelector('.vector-kpi-grid').innerHTML = updated.summary.map(vectorWidget).join('');
});

function vectorWorkData() {
    const data = project();
    const tasks = data.plan.years.flatMap(year=>year.tasks).filter(item=>item.month!=='Резерв');
    const monitors = data.decisions.filter(decision=>decision.researchDelivery?.release);
    const bank = data.decisions.filter(decision=>!decision.planTaskIds?.length);
    const planned = data.decisions.length-bank.length;
    return {tasks,monitors,bank,planned,decisions:data.decisions};
}

function vectorToday() {
    return new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Moscow'}).format(new Date());
}

function vectorNeedsMeasurement(delivery) {
    return vectorChecks(delivery).at(-1)?.status==='Недостаточно данных' || vectorNextWindow(delivery).due <= vectorToday();
}

function vectorOverview() {
    const data = project();
    const {monitors,bank,planned} = vectorWorkData();
    const latest = monitors.map(decision=>vectorMeasurement(decision)).filter(sample=>sample && sample.check.asOf<=vectorToday())
        .sort((a,b)=>(b.check.asOf||'').localeCompare(a.check.asOf||''))[0];
    const periods = data.vectorCatalog?.periods;
    if (!periods?.length) return empty('Подготавливаем сводку проекта');
    const reports = Object.keys(periods.at(-1)?.sections||{}).length+1;
    const studies = data.vectorStudyStats||{total:0,withOutcomes:0};
    const due = monitors.filter(decision=>vectorNeedsMeasurement(decision.researchDelivery));
    const signals = [
        ...due.map(decision=>[decision,'upload',vectorChecks(decision.researchDelivery).at(-1)?.status==='Недостаточно данных'
            ?'Дополнить выгрузку':'Загрузить данные за контрольное окно']),
        ...monitors.filter(decision=>vectorMonitorStatus(decision.researchDelivery)==='Прогноз не достигнут' && !due.includes(decision))
            .map(decision=>[decision,'result','Разобрать, почему прогноз не достигнут']),
    ];
    const chart = latest ? '<figure class="vector-impact"><div class="vector-section-title"><div><p>Последний замер · '
        +vectorDate(latest.check.asOf)+'</p><h2>'+vectorLink(latest.release.metric||'Визиты с обращением',
            vectorMonitorLink(latest.decisionId),'vector-heading-link')+'</h2></div>'
        +'<strong class="vector-impact-value">'+esc(vectorMeasureValue(latest.check,latest.release))+'</strong></div>'
        +vectorPlot(latest)+'<figcaption>'+vectorLink(latest.title,vectorMonitorLink(latest.decisionId)+'&tab=milestones','vector-heading-link')
        +'</figcaption></figure>' : '';
    return '<div class="vector-overview"><header class="vector-headline"><div><p class="vector-project"><i></i> Проект «Вектор»</p>'
        +'<h1>Развитие сайта</h1><p class="vector-lead">Упростить обращения по подбору оборудования и сервису.</p></div>'
        +vectorLink('Начать исследование','#research/new','btn primary vector-start')+'</header>'
        +'<section class="vector-path"><div class="vector-section-title"><h2>Работа по проекту</h2></div><div class="vector-route-grid">'
        +vectorRouteCard('analytics','Аналитика','отчётов с данными','#analytics/overview',reports)
        +vectorRouteCard('research','Исследования','всего · '+studies.withOutcomes+' с решениями','#research/home',studies.total)
        +vectorRouteCard('work','План мероприятий','в плане','#work/plan',planned)
        +vectorRouteCard('results','Банк решений','вне плана','#work/bank',bank.length)
        +vectorRouteCard('analytics','SEO','в SEO-карте','#seo/overview',data.vectorCatalog.seoMap.length)
        +vectorRouteCard('results','Мониторинг','решений · '+due.length+' к замеру','#work/monitoring',monitors.length)
        +'</div></section>'+vectorAnalyticsSummary(periods)
        +'<section class="vector-metric-section"><div class="vector-section-title"><h2>Что требует внимания</h2></div>'
        +'<div class="vector-overview-grid">'+chart+'<section class="panel vector-signals"><h3>Следующие действия</h3>'
        +(signals.length ? '<ul>'+signals.map(([decision,tab,text])=>'<li>'
            +vectorLink(decision.title,vectorMonitorLink(decision.id)+'&tab='+tab,'vector-heading-link')
            +'<small>'+esc(text)+'</small></li>').join('')+'</ul>'
          : '<p>Ближайшие контрольные окна можно посмотреть в мониторинге.</p>')
        +'</section></div></section></div>';
}

function vectorWorkspaceSummary() {
    const {tasks,decisions,bank} = vectorWorkData();
    const counts = (items,key) => [...items.reduce((map,item)=>map.set(key(item),(map.get(key(item))||0)+1),new Map())];
    const plan = counts(tasks,item=>item.status);
    const portfolio = counts(decisions,item=>item.lifecycleStage||item.stage);
    return vectorCrumbMarkup([], 'Управление развитием')+heading('Управление развитием','План внедрения и портфель решений.')
        +'<div class="vector-widget-grid"><section class="panel vector-widget"><h2>'+vectorHeading('План мероприятий','work/plan')+'</h2>'
        +'<p>Мероприятия по статусу выполнения.</p>'+vectorChartBars(plan,'мероприятий')+'</section>'
        +'<section class="panel vector-widget"><h2>'+vectorHeading('Решения и гипотезы','work/decisions')+'</h2>'
        +'<p>Этап каждого решения от проработки до оценки результата.</p>'+vectorChartBars(portfolio,'решений')+'</section>'
        +'<section class="panel vector-widget"><h2>'+vectorHeading('Банк решений','work/bank')+'</h2>'
        +'<p>'+bank.length+' решений вне плана. Здесь можно вернуться к отложенной идее или взять новую в проработку.</p></section></div>';
}

function vectorBank() {
    const {bank} = vectorWorkData();
    return vectorCrumbMarkup([['Управление развитием','#work/overview']], 'Банк решений')
        +heading('Банк решений','Решения и гипотезы, которые ещё не связаны с мероприятиями.')
        +(bank.length ? '<div class="vector-widget-grid">'+bank.map(decision=>'<article class="panel vector-widget"><p class="research-status">'
            +esc(decision.lifecycleStage||decision.stage)+'</p><h2>'+vectorHeading(decision.title,'work/decision?id='+encodeURIComponent(decision.id))
            +'</h2><p>'+esc(decision.scope||decision.goal)+'</p></article>').join('')+'</div>' : empty('Все решения связаны с планом'));
}

function vectorReport() {
    const id = pageRoute.split('/')[1];
    const periods = project().vectorCatalog.periods;
    const report = periods[vectorPreference('period')==='0'?0:periods.length-1];
    const section = report.sections[id];
    const meta = ROUTES.get(pageRoute);
    const crumb = vectorCrumbMarkup(id==='overview'?[]:[['Аналитика','#analytics/overview']],meta.title);
    if (id==='overview') return crumb+heading('Аналитика','Показатели сайта и отчёты по направлениям.')
        +vectorAnalyticsSummary(periods)
        +'<section class="vector-metric-section"><h2>Отчёты и источники</h2><div class="vector-route-grid">'
        +MENU.find(group=>group.id==='analytics').children.filter(([route])=>route!==pageRoute).map(([route,title])=>
            vectorRouteCard('analytics',title,'', '#'+route)).join('')+'</div></section>';
    if (id==='operations') {
        const {tasks,monitors,bank} = vectorWorkData();
        return crumb+heading(meta.title,'Состояние рабочих объектов на текущий момент.')
            +'<section class="panel vector-widget">'+vectorTable(['Объект','Всего'],[
                ['Мероприятия в плане',tasks.length],['Решения вне плана',bank.length],['Решения под мониторингом',monitors.length]
            ])+'</section>';
    }
    if (!section) return crumb+empty('Отчёт не найден');
    const action = ['traffic','pages','goals','queries','positions'].includes(id)
        ? vectorLink('Начать исследование',researchHref('new',id==='pages'?{mode:'object'}:id==='goals'?{mode:'goal'}:{}),'btn primary')
        : '';
    const trend = section.daily && query.get('view')==='trend';
    const daily = section.daily;
    const tabs = daily ? '<nav class="vector-monitor-tabs" aria-label="Представление отчёта">'
        +'<a href="#'+pageRoute+'"'+(!trend?' aria-current="page"':'')+'>За период</a><a href="#'+pageRoute
        +'?view=trend"'+(trend?' aria-current="page"':'')+'>По дням</a></nav>' : '';
    return crumb+heading(section.title,report.label,action)+tabs
        +'<section class="panel vector-widget"><p>'+esc(section.note)+'</p>'
        +(trend ? vectorTable(daily.labels,daily.rows.map(([date,...row])=>[vectorDayLabel(date),...row]))
            : vectorTable(section.labels,section.rows))+'</section>'
        +(typeof vectorAiPanel==='function'?vectorAiPanel('analysis-report',{section:id,period:report.label,view:trend?'trend':'main'}):'');
}

function vectorSeo() {
    const id = pageRoute.split('/')[1];
    const catalog = project().vectorCatalog;
    const titles = {overview:'SEO',decision:'Новая гипотеза SEO',semantics:'Семантика',map:'SEO-карта',texts:'Тексты и ТЗ',competitors:'Карта конкурентов'};
    const crumb = vectorCrumbMarkup(id==='overview'?[]:[['SEO','#seo/overview']],titles[id]);
    if (id!=='texts') return typeof vectorSeoWorkspace === 'function' ? vectorSeoWorkspace(id) : '';
    if (id==='texts') return crumb+heading(titles[id],'Задания и черновики для посадочных страниц.')
        +'<div class="vector-widget-grid">'+catalog.seoMap.map(([url,h1,,,brief])=>'<section class="panel vector-widget"><p><code>'+esc(url)
            +'</code></p><h2>'+esc(h1)+'</h2><h3>Задание автору</h3><p>'+esc(brief)+'</p>'
            +(url==='/guides/selection'?'<h3>Начало текста</h3><p>Выбор системы контроля начинается с условий эксплуатации. Определите, что нужно отслеживать, как часто требуется получать данные и кто будет обслуживать оборудование.</p>':'')
            +'<div>'+vectorLink('Подготовить текст','#seo/texts?url='+encodeURIComponent(url),'btn small')+'</div></section>').join('')+'</div>'
        +(typeof vectorAiPanel==='function'?vectorAiPanel('seo-text',{url:query.get('url')}):'');

}

overview = vectorOverview;
const vectorPreviousMobileChrome = paMobileChrome;
paMobileChrome = function() {
    vectorPreviousMobileChrome();
    const brand = $('.topbar .pa-mobile-brand');
    if (brand) {
        brand.innerHTML = '<a href="#overview" aria-label="В обзор">Вектор</a>';
        brand.title='В обзор';
    }
};
const vectorPreviousRender = render;
render = function() {
    const screens = {'work/monitoring':vectorMonitorList, 'work/monitoring-detail':vectorMonitorDetail,
        'work/overview':vectorWorkspaceSummary,'work/bank':vectorBank};
    const screen = screens[pageRoute] || (pageRoute.startsWith('analytics/') ? vectorReport : null)
        || (pageRoute.startsWith('seo/') ? vectorSeo : null);
    if (LIVE && !window.OSR_BOOTSTRAP_PENDING && project().vectorCatalog && screen) {
        document.body.classList.remove('vector-on-overview');
        nav();
        $('#main').innerHTML = screen();
        paMobileChrome();
        return;
    }
    if (pageRoute==='work/decisions' && query.has('direction')) {
        F.decisions = {...(F.decisions||{q:'',status:'all',priority:'all'}), direction:query.get('direction')};
    }
    vectorPreviousRender();
    if (!LIVE) return;
    if (pageRoute.startsWith('research/')) paMobileChrome();
    document.body.classList.toggle('vector-on-overview',pageRoute === 'overview');
    $('#pa-report-by')?.closest('.toolbar')?.classList.add('vector-report-filters');
    const note = $('#main .local-bar');
    if (note?.querySelector('[data-vector-project-note]')) note.hidden = true;
    if (pageRoute === 'work/decision') {
        const decision = project().decisions.find(item=>item.id===query.get('id'));
        if (decision && typeof vectorAiPanel==='function') {
            $('#main').insertAdjacentHTML('beforeend',vectorAiPanel('material',{target:decision.id}));
        }
        if (decision?.researchDelivery?.brief) {
            $('#main .page-head')?.insertAdjacentHTML('afterend',
                '<section class="panel vector-widget" id="vector-decision-brief"><h2>Материалы решения</h2><h3>Техническое задание</h3><p>'
                +esc(decision.researchDelivery.brief)+'</p></section>');
        }
    }
    if (pageRoute === 'work/task') {
        const taskId = query.get('id');
        const decision = project().decisions.find(item => item.planTaskIds?.includes(taskId));
        if (taskId && typeof vectorAiPanel==='function' && query.get('tab')==='materials') {
            $('#main').insertAdjacentHTML('beforeend',vectorAiPanel('task-material',{target:taskId}));
        }
        $('#main .section-nav')?.remove();
        const head = $('#main .page-head');
        const back = $('#main .back-link');
        if (head && back) {
            back.insertAdjacentHTML('beforebegin',vectorCrumbMarkup([['План мероприятий',back.getAttribute('href')||'#work/plan']],head.querySelector('h1')?.textContent||'Мероприятие'));
            back.textContent='← К плану мероприятий';
            const tabs = $('#main .wf-tabs');
            if (tabs) head.after(tabs);
        }
        if (decision?.researchDelivery?.release) {
            $('#main .vector-delivery')?.remove();
            $('#main .research-return')?.insertAdjacentHTML('beforeend',vectorLink('В мониторинг',vectorMonitorLink(decision.id),'btn'));
        }
    }
};

function vectorCrumbs(parents,current) {
    const links = [['Обзор','#overview'],...parents];
    return Object.assign(document.createElement('nav'), {className:'vector-crumbs', innerHTML:
        links.map(([label,href]) => '<a href="'+esc(href)+'">'+esc(label)+'</a><span aria-hidden="true">/</span>').join('')
        +'<span aria-current="page">'+esc(current)+'</span>'});
}

function vectorCrumbMarkup(parents,current) {
    const element = vectorCrumbs(parents,current);
    element.setAttribute('aria-label','Хлебные крошки');
    return element.outerHTML;
}

function vectorChecks(delivery) {
    return [...(delivery.checks||[])].sort((a,b)=>(a.end||delivery.release.end).localeCompare(b.end||delivery.release.end));
}

function vectorMonitorStatus(delivery) {
    const last=vectorChecks(delivery).at(-1);
    return last?.status || (delivery.release.due>vectorToday()?'Ждём срок замера':'Нужен первый замер');
}

function vectorMonitorList() {
    const direction = query.get('direction');
    const decisions = vectorWorkData().monitors.filter(item=>!direction || item.direction===direction);
    return '<div class="vector-monitor">'+vectorCrumbMarkup([], 'Мониторинг')
        +'<header class="page-head"><div><h1>Мониторинг'+(direction?' · '+esc(direction):'')+'</h1><p class="description">Внедрённые решения, прогнозы и контрольные замеры.</p></div></header>'
        +(direction ? vectorLink('Все направления','#work/monitoring','vector-monitor-back') : '')
        +(decisions.length ? '<div class="vector-monitor-list">'+decisions.map(decision=>{
            const delivery = decision.researchDelivery;
            const {release} = delivery;
            const sample = vectorMeasurement(decision);
            return '<article class="panel vector-monitor-row"><div><p class="research-status">'+esc(decision.direction)
                +' · '+esc(vectorMonitorStatus(delivery))+'</p><h2>'+vectorLink(decision.title,vectorMonitorLink(decision.id),'vector-heading-link')+'</h2>'
                +'<p>'+esc(release.metric||'Визиты с обращением')+'</p></div>'
                +'<div><strong>Цель '+esc(release.target)+'</strong><p>'+(sample ? 'Факт '+esc(sample.check.fact) : 'Факт ожидается')+'</p></div>'
                +'<div><strong>'+esc(vectorDate(vectorNextWindow(delivery).due))+'</strong><p>Контрольная дата</p></div></article>';
        }).join('')+'</div>' : empty('Пока нет решений под мониторингом','Решение появится здесь после подтверждения релиза.'))+'</div>';
}

function vectorDate(value) {
    return value.split('-').reverse().join('.');
}

function vectorDayAfter(value,days) {
    return new Date(Date.parse(value)+days*86400000).toISOString().slice(0,10);
}

function vectorNextWindow({release,checks=[]}) {
    const last = vectorChecks({release,checks}).findLast(check=>Number.isFinite(check.fact));
    if (!last) return {start:release.start,end:release.end,due:release.due};
    const end = last.end||release.end;
    const interval = (Date.parse(release.end)-Date.parse(release.start))/86400000+1;
    return {start:vectorDayAfter(end,1),end:vectorDayAfter(end,interval),due:vectorDayAfter(end,interval+1)};
}

function vectorEvidence(check, release) {
    if (!check?.source) return '';
    const evidence = '<p class="vector-evidence">Источник · '+esc(check.source)+'</p>';
    if (!check.start || !check.end) return evidence;
    const count = release.kind==='count';
    const format = 'url;segment;period_start;period_end;'+(count?'value':'visits;target_visits');
    const data = [release.url||'/contacts',release.url?release.segment:'search',check.start,check.end,
        ...(count?[check.fact]:[check.visits,check.fact])].join(';');
    return evidence+'<a class="vector-text-link" download="monitoring-'+esc(check.end)+'.csv" href="data:text/csv;charset=utf-8,'
        +encodeURIComponent(format+'\r\n'+data+'\r\n')+'">Скачать строку замера</a>';
}

function vectorMilestones(delivery) {
    const {release} = delivery;
    const checks=vectorChecks(delivery);
    const next = vectorNextWindow(delivery);
    const window = (start,end) => vectorDate(start)+' — '+vectorDate(end);
    const item = (when,title,detail,check) => '<li><time>'+esc(when)+'</time><div><strong>'+esc(title)
        +'</strong><p>'+esc(detail)+'</p>'+vectorEvidence(check,release)+'</div></li>';
    return '<section class="panel vector-monitor-panel"><h2>Вехи мониторинга</h2><ol class="vector-milestones">'
        +item(vectorDate(release.date),'Релиз',release.proof||'Внедрение зафиксировано')
        +item(window(release.start,release.end),'Первое контрольное окно','Сравнение с базовым периодом')
        +checks.map(check => item(vectorDate(check.asOf),check.status,
            check.fact!==undefined ? 'Факт '+check.fact+(release.kind==='count'?'':' из '+check.visits+' визитов · '+fmt(check.ratio,2)+'%')
                +(check.start?' · '+window(check.start,check.end):'')
            : check.next||'Ожидается отчёт',check)).join('')
        +item(vectorDate(next.due),next.start===release.start?'Срок первого замера':'Следующий замер',
            'Контрольное окно '+window(next.start,next.end)+'. Загрузите выгрузку после окончания периода.')
        +'</ol></section>';
}

function vectorMonitorUpload(decision,taskId) {
    const delivery = decision.researchDelivery;
    const {release} = delivery;
    const next = vectorNextWindow(delivery);
    const count = release.kind==='count';
    const url = release.url||'/contacts';
    const segment = release.url?release.segment:'search';
    const format = 'url;segment;period_start;period_end;'+(count?'value':'visits;target_visits');
    const last = vectorChecks(delivery).at(-1);
    return '<section class="panel vector-monitor-panel"><h2>Новый замер</h2>'
        +'<p><strong>'+esc(release.metric||'Визиты с обращением')+'</strong> · '+esc(url)+' · сегмент '+esc(segment)+'</p>'
        +'<p>Загрузите одну сводную строку CSV за полное окно '+vectorDate(next.start)+' — '+vectorDate(next.end)+'.</p>'
        +(last?.status==='Недостаточно данных' ? '<p class="research-note">'+esc(last.next)+'</p>' : '')
        +'<details><summary>Формат CSV</summary><code>'+format+'<br>'+esc(url+';'+segment+';'+next.start+';'+next.end+';'+(count?'8':'40;4'))
        +'</code><p>Даты в формате ГГГГ-ММ-ДД. Если целевого показателя нет в выгрузке, оставьте последнее поле пустым.</p></details>'
        +'<form id="vector-monitor-upload" class="section-form" data-id="'+esc(decision.id)+'" data-task="'+esc(taskId)
        +'"><label>Выгрузка CSV<input type="file" name="report" accept=".csv,text/csv" required></label>'
        +'<button class="btn primary" type="submit">Рассчитать и сохранить</button><p class="save-feedback" role="status"></p></form></section>';
}

function vectorMonitorDetail() {
    const decision=project().decisions.find(item=>item.id===query.get('id') && item.researchDelivery?.release);
    const moduleLink='#work/monitoring';
    if (!decision) return vectorCrumbMarkup([], 'Мониторинг')+empty('Карточка мониторинга не найдена')+vectorLink('К мониторингу',moduleLink,'btn');
    const delivery=decision.researchDelivery;
    const release=delivery.release;
    const sample=vectorMeasurement(decision);
    const taskId=delivery.handoff?.taskId || decision.planTaskIds[0];
    const tabs={result:'Результат',milestones:'Вехи',upload:'Новый замер'};
    const tab=Object.hasOwn(tabs,query.get('tab'))?query.get('tab'):'result';
    const link=vectorMonitorLink(decision.id);
    let panel;
    if(tab==='milestones') panel=vectorMilestones(delivery);
    else if(tab==='upload') panel=vectorMonitorUpload(decision,taskId);
    else panel='<div class="vector-overview-grid"><section class="panel vector-monitor-panel"><h2>Прогноз и факт</h2>'
        +'<p>'+esc(release.metric||'Визиты с обращением')+' · '+esc(release.url||'/contacts')+'</p>'
        +'<p><strong>Цель '+esc(release.target)+'</strong> за окно '+vectorDate(release.start)+' — '+vectorDate(release.end)
        +'. База '+esc(release.baseline)+(release.kind==='count'?'':' из '+esc(release.visits))+' за '+esc(release.basePeriod)+'.</p>'
        +(sample ? vectorPlot(sample)+'<p class="vector-monitor-achievement">Выполнение прогноза <strong>'
          +fmt(sample.check.fact / Math.max(release.target,1)*100,1)+'%</strong></p><p>'+esc(sample.check.source)+'</p>'
          : '<p>Ожидается сопоставимая выгрузка.</p>')
        +(vectorChecks(delivery).at(-1)?.status==='Недостаточно данных' ? '<p class="research-note">'+esc(vectorChecks(delivery).at(-1).next)+'</p>' : '')
        +'</section><section class="panel vector-monitor-panel"><h2>Что изменили</h2><p>'+esc(decision.scope||'Описание доступно в карточке решения.')+'</p>'
        +vectorLink('Мероприятие в плане',vectorTaskLink(taskId),'vector-text-link')
        +vectorLink('Решение и материалы','#work/decision?id='+encodeURIComponent(decision.id),'vector-text-link')
        +(sample ? vectorLink('Начать повторное исследование',researchHref('new',{mode:'object',from:decision.id}),'vector-text-link') : '')+'</section></div>';
    return '<div class="vector-monitor">'+vectorCrumbMarkup([['Мониторинг',moduleLink]],decision.title)
        +vectorLink('К списку мониторинга',moduleLink,'vector-monitor-back')
        +'<header class="page-head"><div><h1>'+esc(decision.title)+'</h1><p class="description">Карточка мониторинга · '+esc(decision.direction)+'</p></div></header>'
        +'<div class="vector-monitor-status"><span>Внедрение <strong>Реализовано</strong></span><span>Последний замер <strong>'+esc(vectorMonitorStatus(delivery))+'</strong></span></div>'
        +'<nav class="vector-monitor-tabs" aria-label="Карточка мониторинга">'+Object.entries(tabs).map(([id,label])=>
            '<a href="'+esc(link+'&tab='+id)+'"'+(id===tab?' aria-current="page"':'')+'>'+label+'</a>').join('')+'</nav>'
        +'<div class="vector-monitor-content">'+panel+'</div></div>';
}

document.addEventListener('submit',async event=>{
    const form=event.target;
    if(form.id!=='vector-monitor-upload')return;
    event.preventDefault();
    const file=form.elements.report.files[0];
    const feedback=form.querySelector('.save-feedback');
    if (!file || file.size>65536) {
        feedback.textContent='Выберите CSV до 64 КБ с одной сводной строкой.';
        return;
    }
    const button=form.querySelector('button');
    button.disabled=true;
    const decision=project().decisions.find(item=>item.id===form.dataset.id);
    try {
        const reply=await localAPI('research',{action:'monitor_import',id:decision.id,taskId:form.dataset.task,
            version:decision.version,detailVersion:decision.researchDelivery.detailVersion,csv:await file.text(),source:file.name});
        await reloadLive(false);
        if(form.isConnected)goto(vectorMonitorLink(decision.id).slice(1)+'&tab=milestones');
        toast(reply.duplicate?'Этот результат уже сохранён':'Замер сохранён');
    } catch (error) {
        feedback.textContent=error.message;
    } finally {
        button.disabled=false;
    }
});

document.addEventListener('click',event=>{
    if (!event.target.closest('[data-pa-mobile-more]')) return;
    const field=$('#local-dialog .pa-mobile-sections');
    const current=$('#project-context-mobile');
    if (!field || !current) return;
    const label=document.createElement('label');
    label.textContent='Проект';
    const select=current.cloneNode(true);
    select.removeAttribute('id');
    select.value=current.value;
    select.addEventListener('change',()=>{
        current.value=select.value;
        current.dispatchEvent(new Event('change'));
    });
    label.append(select);
    field.before(label);
});

const vectorPreviousPlanRows = planRows;
planRows = function() {
    vectorPreviousPlanRows();
    for (const row of $$('#plan-results tr[id^="plan-"]')) {
        const link = row.querySelector('.plan-row-actions a[href^="#work/task?"]');
        const title = row.querySelector('td.title');
        if (!link || !title) continue;
        const text = title.firstChild;
        link.textContent = text.textContent;
        link.className = 'vector-heading-link';
        link.insertAdjacentHTML('beforeend',vectorArrow);
        text.replaceWith(link);
    }
};

$('#navigation').addEventListener('click',event=>{
    const button = event.target.closest('button[data-vector-group]');
    if (!button) return;
    const id = button.dataset.vectorGroup;
    const desktop = !mobileSidebar.matches;
    const compact = desktop && vectorSidebarApp.hasAttribute('data-vector-rail');
    const wasOpen = desktop ? vectorExpandedGroup===id && !compact : opened.has(id);
    if (compact) {
        clearTimeout(vectorSidebarTimer);
        vectorSidebarPreview = true;
        syncSidebar();
    }
    if (desktop) vectorExpandedGroup = wasOpen ? null : id;
    else if (wasOpen) opened.delete(id);
    else opened.add(id);
    for (const control of $$('#navigation [data-vector-group]')) {
        const expanded = desktop ? control.dataset.vectorGroup===vectorExpandedGroup : opened.has(control.dataset.vectorGroup);
        control.setAttribute('aria-expanded',String(expanded));
        document.getElementById(control.getAttribute('aria-controls')).hidden = !expanded;
    }
});

function vectorUpgradeCardLinks(card) {
    const title = card.querySelector('h2,h3');
    if (!title || title.closest('article')!==card) return;
    const titleLink = title.querySelector('a[href^="#"]');
    const details = [...card.querySelectorAll('a[href^="#"]')].find(link=>!title.contains(link)
        && link.closest('article')===card
        && /^Открыть(?: (?:решение|карточку|подробности|исследование|отчёт|материал|мероприятие))?\s*→?$/i.test(link.textContent.trim()));
    if (titleLink && details && titleLink.getAttribute('href')!==details.getAttribute('href')) return;
    if (!titleLink && (!details || title.querySelector('a'))) return;
    const link = titleLink || details;
    if (!titleLink) {
        link.textContent = title.textContent;
        title.replaceChildren(link);
    }
    link.classList.remove('btn','small','primary','text-link');
    link.classList.add('vector-heading-link');
    if (!link.querySelector('.vector-arrow')) link.insertAdjacentHTML('beforeend',vectorArrow);
    if (titleLink && details) {
        const container = details.parentElement;
        details.remove();
        if (container.matches('.links,.cp-solution-footer') && !container.textContent.trim() && !container.children.length) container.remove();
    }
}

new MutationObserver(records=>{
    const cards = new Set();
    for (const record of records) {
        for (const node of record.addedNodes) {
            if (!(node instanceof Element)) continue;
            const card = node.closest('article');
            if (card) cards.add(card);
            node.querySelectorAll('article').forEach(item=>cards.add(item));
        }
    }
    cards.forEach(vectorUpgradeCardLinks);
}).observe($('#main'),{childList:true,subtree:true});

window.addEventListener('hashchange',()=>{
    if (vectorReducedMotion.matches) return;
    const target = $('#main .vector-monitor-content') || $('#main :is(.page-head,.vector-headline)');
    target?.animate([{opacity:.65,translate:'0 4px'},{opacity:1,translate:'none'}],
        {duration:185,easing:'cubic-bezier(.22,.7,.25,1)'});
});

syncSidebar();
if (LIVE) render();
requestAnimationFrame(()=>requestAnimationFrame(()=>vectorSidebarApp.classList.add('vector-sidebar-ready')));
