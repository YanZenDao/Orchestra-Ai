'use strict';

// Visual layer loaded in the Vector profile.
document.body.classList.add('vector-ui');
ROUTES.set('system/ui-kit',{title:'UI-кит',group:'system',groupTitle:'Настройки'});

const vectorSections = [
    {label:'Работа по проекту', ids:['overview','analytics','research','seo','work']},
    {label:'Контекст и материалы', ids:['account','competitors','results','materials','reports','commercial']},
    {label:'Настройки', ids:['system']},
];
const vectorSeoGroup = {id:'seo', title:'SEO', children:[
    ['seo/overview','Сводка'], ['seo/semantics','СЯ'], ['seo/map','SEO-карта'],
    ['seo/metadata','Сниппеты и заголовки'], ['seo/texts','SEO-тексты'], ['seo/statistics','Статистика'],
    ['seo/positions','Динамика позиций'], ['seo/competitors','Карта конкурентов'],
    ['seo/technical','Технический аудит'], ['seo/opportunities','SEO-аудит и рекомендации'], ['seo/imports','Выгрузки']
]};
MENU.push(vectorSeoGroup);
icons.seo = 'M3 19h18M5 15l4-4 3 3 7-8m-5 0h5v5';
for (const [route,title] of vectorSeoGroup.children) ROUTES.set(route,{title,group:'seo',groupTitle:'SEO'});
ROUTES.set('seo/development',{title:'Исследования',group:'research',groupTitle:'Исследования'});
ROUTES.set('seo/decision',{title:'Новая гипотеза SEO',group:'seo',groupTitle:'SEO'});
ROUTES.set('seo/page',{title:'Страница сайта',group:'seo',groupTitle:'SEO'});
const vectorOrder = vectorSections.flatMap(group => group.ids);
MENU.sort((a,b) => vectorOrder.indexOf(a.id) - vectorOrder.indexOf(b.id));
icons.research = 'M15.5 15.5 21 21M10.5 17a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13Z';
const vectorWork = MENU.find(group => group.id === 'work');
vectorWork.children.push(['work/monitoring','Мониторинг']);
vectorWork.children.find(item=>item[0]==='work/decisions')[1]='Банк решений';
ROUTES.get('work/decisions').title='Банк решений';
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
    },open?160:240);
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
    vectorKitFooter();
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
    const search=top.querySelector('#global-search button');
    if(search&&!search.querySelector('svg'))search.innerHTML=icon('research');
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

const vectorCollator=new Intl.Collator('ru',{numeric:true,sensitivity:'base'});
function vectorSortIcon() {
    return '<svg class="vector-sort-icon" aria-hidden="true" focusable="false" width="16" height="16" viewBox="0 0 16 16"'
        +' fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
        +'<path d="M4.5 6 8 2.5 11.5 6"/><path d="M4.5 10 8 13.5 11.5 10"/></svg>';
}

function vectorSortButton(label,key,active,descending,attribute='data-vector-sort') {
    const hint=active&&!descending?'по убыванию':'по возрастанию';
    return '<button type="button" '+attribute+'="'+esc(key)+'" title="Сортировать '+hint+'" aria-label="'+esc(label+' · Сортировать '+hint)+'">'
        +esc(label)+vectorSortIcon()+'</button>';
}

function vectorSortHead(labels,keys,sort,attribute) {
    return '<thead><tr>'+labels.map((label,i)=>{
        const key=keys[i];
        const active=key!=null&&sort.key===key;
        const state=active?' aria-sort="'+(sort.desc?'descending':'ascending')+'"':'';
        return '<th scope="col"'+state+'>'+(key==null?esc(label):vectorSortButton(label,key,active,sort.desc,attribute))+'</th>';
    }).join('')+'</tr></thead>';
}

function vectorSortValue(raw) {
    if(raw==null||raw==='')return null;
    if(typeof raw==='number')return raw;
    const value=String(raw).trim();
    if(!value||/^[—–-]$/.test(value)||value==='Не указано')return null;
    const number=value.replace(/[\s\u00a0\u202f]/g,'').replace(',','.').replace('−','-').replace(/%$/,'');
    if(/^[+-]?\d+(?:\.\d+)?$/.test(number))return Number(number);
    const date=value.match(/^(\d{1,2})\.(\d{1,2})\.(\d{4})$/);
    if(date)return Number(date[3]+date[2].padStart(2,'0')+date[1].padStart(2,'0'));
    return value;
}

function vectorSortedRows(rows,value,descending) {
    return rows.map(row=>({row,value:vectorSortValue(value(row))})).sort((a,b)=>{
        if(a.value==null||b.value==null)return Number(a.value==null)-Number(b.value==null);
        const delta=typeof a.value==='number'&&typeof b.value==='number'?a.value-b.value:vectorCollator.compare(a.value,b.value);
        return descending?-delta:delta;
    }).map(pair=>pair.row);
}

function vectorEnableTableSort(table) {
    const header=table.tHead?.rows[0], body=table.tBodies[0];
    if(!header||!body||body.rows.length<2||table.tBodies.length!==1||table.tHead.rows.length!==1)return;
    if(table.matches('.seo-core-table,.seo-tech-table,.seo-stat-table,.seo-trend-grid,.seo-serp-table,.seo-serp-compare,.seo-search-table,.seo-doc-queries,.matrix,.vector-plan-table')||
        table.closest('[data-gst-rows],.vector-kpi-grid,.vector-overview,.vector-growth-evidence')||
        table.querySelector('thead :is(button,input,select),tbody tr.row-expand,tbody [rowspan],tbody [colspan]'))return;
    if(!table.matches('.seo-compact-table,.vector-data-table,.pa-registry,.table'))return;
    const cells=[...header.cells];
    const records=[...body.rows];
    if(records.some(row=>row.cells.length!==cells.length))return;
    cells.forEach((cell,index)=>{
        const label=cell.textContent.trim();
        if(!label||/^(Действия|Действие|Мониторинг|H1–H6|Отбор|Скачать|Открыть|Выбор)$/i.test(label)||cell.querySelector('a'))return;
        if(!records.some(row=>row.cells[index].textContent.trim()))return;
        cell.innerHTML=vectorSortButton(label,index,false,false);
    });
}

function vectorTableCellValue(cell) {
    const value=cell.dataset.sortValue;
    if(value!=null)return value;
    const primary=cell.querySelector('.seo-measure,.seo-action-link,.vector-heading-link,.seo-state,.seo-verdict');
    if(primary)return primary.textContent;
    const text=cell.firstChild?.textContent?.trim();
    return text||cell.textContent;
}

document.addEventListener('click',event=>{
    const button=event.target.closest('button[data-vector-sort]');
    if(!button)return;
    const table=button.closest('table'),header=button.closest('th');
    const index=Number(button.dataset.vectorSort);
    vectorApplySort(table,index,header.getAttribute('aria-sort')==='ascending');
    header.firstElementChild.focus({preventScroll:true});
});

function vectorApplySort(table,index,desc) {
    const header=table.tHead.rows[0].cells[index];
    const body=table.tBodies[0];
    const fixed=row=>row.matches('.seo-own-site,.seo-compared-site')||/^(Итого|Всего|Итог)$/i.test(row.cells[0].textContent.trim());
    const rows=[...body.rows];
    const main=rows.filter(row=>!row.matches('.row-expand'));
    const sorted=vectorSortedRows(main.filter(row=>!fixed(row)),r=>vectorTableCellValue(r.cells[index]),desc);
    const details=new Map(rows.filter(r=>r.matches('.row-expand')).map(r=>[r.previousElementSibling,r]));
    const ordered=[...main.filter(fixed),...sorted];
    body.append(...ordered.flatMap(row=>details.has(row)?[row,details.get(row)]:[row]));
    vectorReveal(body,true);
    for(const th of table.tHead.rows[0].cells){
        const control=th.querySelector('button[data-vector-sort]');
        if(!control)continue;
        const label=control.firstChild.textContent;
        th.removeAttribute('aria-sort');
        if(th===header)th.setAttribute('aria-sort',desc?'descending':'ascending');
        th.innerHTML=vectorSortButton(label,control.dataset.vectorSort,th===header,desc);
    }
    if(table.matches('.vector-plan-table'))F.plan.vectorOrder={index,desc};
}

function vectorTable(headers, rows, compact=false, rowLink=null, label='',order=null) {
    // Let descriptive columns wrap while keeping a metric and its unit together.
    const numeric = headers.map((_,index)=>{
        if ((!compact&&!order) || index===0) return false;
        const values=rows.map(row=>String(row[index]??'').trim()).filter(value=>value && value!=='—');
        return values.length>0 && values.every(value=>/^[−+-]?\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,:]\d+)*(?:\s*%)?$/.test(value));
    });
    const align=index=>numeric[index]?' class="vector-table-number"':'';
    const scrollLabel=label?' tabindex="0" role="region" aria-label="'+esc(label)+'"':'';
    return '<div class="table-scroll"'+scrollLabel+'><table class="table vector-data-table'+(compact?' vector-kpi-table':'')+'">'
        +(order?vectorSortHead(headers,headers.map((_,i)=>i),order,'data-gst-sort'):'<thead><tr>'
        +headers.map((value,index)=>'<th scope="col"'+align(index)+'>'+esc(value)+'</th>').join('')+'</tr></thead>')
        +'<tbody>'+rows.map((row,rowIndex)=>'<tr>'+row.map((cell,index)=>
            index ? '<td'+align(index)+'>'+esc(cell)+'</td>' : '<th scope="row">'+(rowLink?rowLink(cell,rowIndex):esc(cell))+'</th>').join('')+'</tr>').join('')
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

function vectorLineMarkup(labels,series,label,unit='',scale) {
    const data={labels,series,label,unit,scale};
    return '<div class="vector-line-chart" data-vector-line="'+esc(JSON.stringify(data))+'">'
        +'<div class="vector-line-summary" aria-live="polite" aria-atomic="true"></div>'
        +'<svg class="vector-widget-line" role="group" aria-label="'+esc(label)+'"></svg></div>';
}

function vectorChartLine(rows, label, unit='', scale) {
    return vectorLineMarkup(rows.map(([day])=>day),[{name:'',values:rows.map(([,value])=>value)}],label,unit,scale);
}

function vectorChartPeriods(labels) {
    const monthly=labels.every(label=>/^\d{4}-\d{2}$/.test(label));
    const daily=labels.every(label=>/^\d{4}-\d{2}-\d{2}$/.test(label));
    const dates=labels.map(label=>monthly||daily?new Date(label):null);
    const month=new Intl.DateTimeFormat('ru-RU',{month:'long',timeZone:'UTC'});
    const day=new Intl.DateTimeFormat('ru-RU',{dateStyle:'long',timeZone:'UTC'});
    const dative=['январю','февралю','марту','апрелю','маю','июню','июлю','августу','сентябрю','октябрю','ноябрю','декабрю'];
    const monthIndex=date=>date.getUTCFullYear()*12+date.getUTCMonth();
    const chronological=(monthly||daily)&&dates.every((date,i)=>Number.isFinite(+date)&&(!i||date>dates[i-1]));
    return labels.map((label,i)=>{
        const date=dates[i];
        const full=monthly?month.format(date)+' '+date.getUTCFullYear():daily?day.format(date):String(label);
        const short=monthly?month.format(date).slice(0,3):daily?vectorDayLabel(label):String(label);
        const axis=short.length>12?short.slice(0,11)+'…':short;
        return {
            full, short:axis,
            fraction:labels.length===1?.5:chronological?(date-dates[0])/(dates.at(-1)-dates[0]):i/(labels.length-1),
            adjacent:i>0&&(!monthly||monthIndex(date)-monthIndex(dates[i-1])===1),
            comparison:'к '+(monthly?dative[date.getUTCMonth()]:daily?short:full)
        };
    });
}

function vectorChartChange(series,i,periods,data) {
    const value=series.values[i], prev=series.values[i-1];
    if(!periods[i].adjacent||!Number.isFinite(value)||!Number.isFinite(prev)) return '';
    const caption=series.name+' '+data.label;
    const position=/средн\S* позици|^позици|avg\. position/i.test(caption.trim());
    const lowerBetter=position||/отказ/i.test(caption);
    const change=value-prev;
    const percentage=data.unit==='%';
    if(!position&&!percentage&&prev===0) return '';
    const amount=position||percentage?change:change/Math.abs(prev)*100;
    const number=new Intl.NumberFormat('ru-RU',{maximumFractionDigits:position||percentage?3:1,signDisplay:'exceptZero'});
    const text=number.format(amount)+(position?'':percentage?' п.п.':'%');
    const direction=change>0?'↗ ':change<0?'↘ ':'';
    const tone=Math.sign(change)*(lowerBetter?-1:1);
    return '<span class="vector-line-comparison"><span class="vector-line-delta" data-change="'+tone+'">'
        +direction+esc(text)+'</span><span>'+esc(periods[i-1].comparison)+'</span></span>';
}

function vectorChartPaths(values,periods,x,y,base) {
    let line='',area='',start=0;
    periods.forEach((period,i)=>{
        if (!Number.isFinite(values[i])) return;
        const cx=x(i), cy=y(values[i]);
        if (!period.adjacent||!Number.isFinite(values[i-1])) {
            start=cx;
            line+='M'+cx+' '+cy;
            area+='M'+cx+' '+base+'V'+cy;
        } else {
            // Сглаживание сохраняет экстремумы между соседними замерами.
            const middle=(x(i-1)+cx)/2;
            const curve='C'+middle+' '+y(values[i-1])+' '+middle+' '+cy+' '+cx+' '+cy;
            line+=curve;
            area+=curve;
        }
        if (!periods[i+1]?.adjacent||!Number.isFinite(values[i+1])) area+='V'+base+'H'+start+'Z';
    });
    return {line,area};
}

function drawVectorLine(node) {
    const svg=node.querySelector('svg');
    const summary=node.querySelector('.vector-line-summary');
    const data=JSON.parse(node.dataset.vectorLine);
    const width=Math.round(svg.clientWidth),height=Math.round(svg.clientHeight);
    if (!width||!height||node.dataset.chartSize===width+'x'+height) return;
    node.dataset.chartSize=width+'x'+height;
    const values=data.series.flatMap(s=>s.values.slice(0,data.labels.length)).filter(Number.isFinite);
    if (!values.length) {
        svg.innerHTML='<text x="50%" y="50%" text-anchor="middle" class="vector-axis-label">Нет числовых данных</text>';
        return;
    }
    const smallest=Math.min(0,...values), largest=Math.max(data.scale||0,...values);
    const delta=largest-smallest||1;
    const power=10**Math.floor(Math.log10(delta/4));
    const step=[1,2,2.5,5,10].find(n=>n*power>=delta/4)*power;
    const bottom=Math.floor(smallest/step)*step,top=Math.ceil(largest/step)*step||step;
    const number=new Intl.NumberFormat('ru-RU',{maximumFractionDigits:6});
    const print=value=>number.format(value)+(data.unit==='%'?'%':data.unit?' '+data.unit:'');
    const ticks=[];
    for(let i=0;i<12&&bottom+i*step<=top+step/100;i++) ticks.push(bottom+i*step);
    const left=Math.max(40,Math.max(...ticks.map(value=>print(value).length))*7.5+10);
    const right=12,upper=16,base=height-33,plotWidth=Math.max(1,width-left-right);
    const periods=vectorChartPeriods(data.labels);
    const x=i=>left+periods[i].fraction*plotWidth;
    const y=value=>base-(value-bottom)/(top-bottom)*(base-upper);
    const grid=ticks.map(value=>'<line class="vector-line-grid" x1="'+left+'" y1="'+y(value)+'" x2="'+(width-right)+'" y2="'+y(value)+'"/>'
        +'<text class="vector-axis-label" x="'+(left-8)+'" y="'+(y(value)+4)+'" text-anchor="end">'+esc(print(value))+'</text>').join('');
    const last=periods.length-1;
    let labels='', previous=-Infinity;
    periods.forEach(({short},i)=>{
        const distance=Math.max(43,Math.max(short.length,periods[last].short.length)*8+14);
        if (i!==last && (x(i)-previous<distance || x(last)-x(i)<distance)) return;
        const anchor=i===0?'start':i===last?'end':'middle';
        labels+='<text class="vector-axis-label" x="'+x(i)+'" y="'+(base+23)+'" text-anchor="'+anchor+'">'+esc(short)+'</text>';
        previous=x(i);
    });
    const multiple=data.series.length>1;
    const gradient='vector-fill-'+crypto.randomUUID();
    const lines=data.series.map((series,j)=>{
        const {line,area}=vectorChartPaths(series.values,periods,x,y,base);
        const dash=['','7 4','2 4','9 4 2 4'][j%4];
        return (multiple?'':'<path fill="url(#'+gradient+')" d="'+area+'"/>')
            +'<path class="vector-line-path" data-series="'+j%4+'" stroke-dasharray="'+dash+'" d="'+line+'"/>';
    }).join('');
    const points=[];
    periods.forEach((period,i)=>{
        const circles=data.series.map((series,j)=>{
            const value=series.values[i];
            if (!Number.isFinite(value)) return '';
            const center=' cx="'+x(i)+'" cy="'+y(value)+'"';
            return '<circle class="vector-line-halo"'+center+' r="11"/>'
                +'<circle class="vector-line-dot" data-series="'+j%4+'"'+center+' r="3.5"/>';
        }).join('');
        if(circles) points.push({i,cx:x(i),circles});
    });
    const dotsMarkup=points.map(({i,circles})=>{
        const label=data.series.map(s=>[s.name,Number.isFinite(s.values[i])?print(s.values[i]):'—'].filter(Boolean).join(' '));
        return '<g class="vector-line-point" role="img" aria-label="'+esc([periods[i].full,...label].join(' · '))+'" tabindex="-1">'+circles+'</g>';
    }).join('');
    svg.innerHTML='<defs><linearGradient id="'+gradient+'" x2="0" y2="1"><stop stop-color="var(--red)" stop-opacity=".16"/>'
        +'<stop offset="1" stop-color="var(--red)" stop-opacity=".01"/></linearGradient></defs>'+grid+labels+lines
        +'<line class="vector-line-guide" y1="'+upper+'" y2="'+base+'"/>'+dotsMarkup;
    const dots=svg.querySelectorAll('.vector-line-point');
    const guide=svg.querySelector('.vector-line-guide');
    let active=-1;
    function select(index) {
        if (index===active) return;
        if (active>=0) {
            dots[active].classList.remove('selected');
            dots[active].tabIndex=-1;
        }
        active=index;
        dots[active].tabIndex=0;
        dots[active].classList.add('selected');
        const {i,cx}=points[active];
        guide.setAttribute('x1',cx);
        guide.setAttribute('x2',cx);
        const date='<span class="vector-line-date">'+esc(periods[i].full)+'</span>';
        const rows=data.series.map((series,j)=>{
            const value=series.values[i];
            const amount='<strong>'+esc(Number.isFinite(value)?print(value):'—')+'</strong>';
            const change=vectorChartChange(series,i,periods,data);
            if(!multiple) return amount+date+change;
            return '<span class="vector-line-row" data-series="'+j%4+'"><span>'+esc(series.name)+'</span>'+amount+change+'</span>';
        }).join('');
        summary.innerHTML=multiple?date+rows:rows;
    }
    function pick(event) {
        const offset=event.clientX-svg.getBoundingClientRect().left;
        const index=points.findIndex((point,k)=>k===points.length-1||offset<(point.cx+points[k+1].cx)/2);
        const focused=svg.contains(document.activeElement);
        select(index);
        if (focused) dots[index].focus({preventScroll:true});
    }
    svg.onpointermove=event=>{ if (event.pointerType==='mouse') pick(event); };
    svg.onpointerdown=pick;
    svg.onpointerleave=event=>{
        if (event.pointerType==='mouse' && !svg.contains(document.activeElement)) select(points.length-1);
    };
    svg.onfocusin=event=>{
        const i=Array.from(dots).indexOf(event.target);
        if (i>=0) select(i);
    };
    svg.onfocusout=event=>{ if (!svg.contains(event.relatedTarget)) select(points.length-1); };
    svg.onkeydown=event=>{
        const end=points.length-1;
        const target={ArrowLeft:Math.max(0,active-1),ArrowRight:Math.min(end,active+1),Home:0,End:end}[event.key];
        if (target===undefined) return;
        event.preventDefault();
        select(target);
        dots[target].focus({preventScroll:true});
    };
    select(points.length-1);
}

const vectorChartResize=new ResizeObserver(entries=>entries.forEach(entry=>drawVectorLine(entry.target)));
function observeVectorCharts(root,attach) {
    if(!(root instanceof Element)) return;
    const nodes=[...(root.matches('[data-vector-line]')?[root]:[]),...root.querySelectorAll('[data-vector-line]')];
    for(const node of nodes) {
        if(attach) vectorChartResize.observe(node);
        else vectorChartResize.unobserve(node);
    }
}
const vectorChartObserver=new MutationObserver(records=>{
    for(const record of records) {
        for(const node of record.removedNodes) observeVectorCharts(node,false);
        for(const node of record.addedNodes) observeVectorCharts(node,true);
    }
});
vectorChartObserver.observe(document.body,{childList:true,subtree:true});
observeVectorCharts(document.body,true);

function vectorWidgetBody(widget) {
    const total = widget.value==null ? '' : '<p class="vector-widget-total">'+fmt(widget.value)+' <small>'+esc(widget.unit)+'</small></p>';
    if (widget.groups) {
        const scale = Math.max(1,...widget.groups.flatMap(([,rows])=>rows.map(([,value])=>value)));
        return '<div class="vector-goal-groups">'+widget.groups.map(([label,rows])=>
            '<div><h4>'+esc(label)+'</h4>'+vectorChartBars(rows,widget.unit,scale)+'</div>').join('')+'</div>';
    }
    if (widget.view==='bars') return total+vectorChartBars(widget.rows,widget.unit);
    if (widget.view==='line') return total+vectorChartLine(widget.rows,'Поисковые визиты по дням');
    if (widget.view==='table') return vectorTable(widget.headers,widget.rows,true,null,widget.title);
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
    return '<article class="panel vector-widget'+(widget.view==='gst-history'?' gst-summary-history':'')+'"><header><h3>'+vectorHeading(widget.title,widget.href)+'</h3></header>'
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
    const actions = [
        ['Проработка', 'На проработке', 'work/decisions'],
        ['Подготовка к согласованию', 'Готово к согласованию', 'work/decisions'],
        ['Ожидают согласования', 'На согласовании', 'work/decisions'],
        ['Добавить в план', 'Согласовано', 'work/plan'],
        ['Подготовить внедрение', 'В плане', 'work/plan'],
        ['Ждут замера', 'Тест', 'work/monitoring'],
    ];
    const signals=actions.map(([label,stage,route])=>[label,route==='work/decisions'?route+'?status='+encodeURIComponent(stage):route,data.decisions
        .filter(d=>d.workflowStatus===stage&&!d.researchDelivery?.release&&(stage!=='Согласовано'||!d.planTaskIds?.length))
        .map(d=>[d.title,'#work/decision?id='+encodeURIComponent(d.id)+(stage==='Тест'?'&tab=testing':''),
            stage==='Тест'?(d.testingSummary?.endDate||''):''])]);
    const windows=monitors.filter(d=>vectorMonitorStatus(d.researchDelivery)!=='Прогноз достигнут')
        .map(d=>[d.title,vectorMonitorLink(d.id),vectorNextWindow(d.researchDelivery).due])
        .sort((a,b)=>a[2].localeCompare(b[2]));
    if(windows.length) signals.push(['Контрольные окна','work/monitoring',windows]);
    const pending=signals.filter(([, , items])=>items.length);
    const chart = latest ? '<figure class="vector-impact"><div class="vector-section-title"><div><p>Последний замер · '
        +vectorDate(latest.check.asOf)+'</p><h2>'+vectorLink(latest.release.metric||'Визиты с обращением',
            vectorMonitorLink(latest.decisionId),'vector-heading-link')+'</h2></div>'
        +'<strong class="vector-impact-value">'+esc(vectorMeasureValue(latest.check,latest.release))+'</strong></div>'
        +vectorPlot(latest)+'<figcaption>'+vectorLink(latest.title,vectorMonitorLink(latest.decisionId)+'&tab=milestones','vector-heading-link')
        +'</figcaption></figure>' : '';
    return '<div class="vector-overview"><header class="vector-headline"><div><p class="vector-project"><i></i> Проект «'+esc(data.name)+'»</p>'
        +'<h1>Развитие сайта</h1><p class="vector-lead">'+esc(data.strategy?.goal||'')+'</p></div>'
        +vectorLink('Начать развитие','#research/home','btn primary vector-start')+'</header>'
        +'<section class="vector-path"><div class="vector-section-title"><h2>Работа по проекту</h2></div><div class="vector-route-grid">'
        +vectorRouteCard('analytics','Аналитика','отчётов с данными','#analytics/overview',reports)
        +vectorRouteCard('research','Исследования','всего · '+studies.withOutcomes+' с решениями','#research/home',studies.total)
        +vectorRouteCard('work','План мероприятий','в плане','#work/plan',planned)
        +vectorRouteCard('results','Банк решений','всего · '+bank.length+' вне плана','#work/decisions',data.decisions.length)
        +vectorRouteCard('analytics','SEO','в SEO-карте','#seo/overview',data.vectorCatalog.seoMap.length)
        +vectorRouteCard('results','Мониторинг','решений · '+due.length+' к замеру','#work/monitoring',monitors.length)
        +'</div></section>'+vectorAnalyticsSummary(periods)
        +(pending.length?'<section class="vector-metric-section"><div class="vector-section-title"><h2>Что требует внимания</h2></div>'
          +'<div class="vector-widget-grid">'+pending.map(([label,route,items])=>'<section class="panel vector-widget vector-signals"><h3>'
            +vectorHeading(label+' · '+fmt(items.length),route)+'</h3><ul>'+items.slice(0,3).map(([title,href,day])=>'<li>'
            +vectorLink(title,href,'vector-heading-link')+(day?'<small>'+esc(vectorDate(day))+'</small>':'')
            +'</li>').join('')+'</ul>'
            +'</section>').join('')+'</div></section>':'')+chart+'</div>';
}

function vectorWorkspaceSummary() {
    const {tasks,decisions} = vectorWorkData();
    const counts = (items,key) => [...items.reduce((map,item)=>map.set(key(item),(map.get(key(item))||0)+1),new Map())];
    const plan = counts(tasks,item=>item.status);
    const portfolio = counts(decisions,item=>item.lifecycleStage||item.stage);
    return vectorCrumbMarkup([], 'Управление развитием')+heading('Управление развитием','План внедрения и портфель решений.')
        +'<div class="vector-widget-grid"><section class="panel vector-widget"><h2>'+vectorHeading('План мероприятий','work/plan')+'</h2>'
        +'<p>Мероприятия по статусу выполнения.</p>'+vectorChartBars(plan,'мероприятий')+'</section>'
        +'<section class="panel vector-widget"><h2>'+vectorHeading('Банк решений','work/decisions')+'</h2>'
        +'<p>Этап каждого решения от проработки до оценки результата.</p>'+vectorChartBars(portfolio,'решений')+'</section></div>';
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
    if(id==='decision'&&query.get('field')==='snippet'&&query.has('url')){
        history.replaceState(history.state,'',seoHref('page',{...seoPageContext(),url:query.get('url'),tab:'metadata',edit:'snippet'}));
        parseRoute();
        return vectorSeoWorkspace('page');
    }
    if(id==='opportunities' && typeof vectorGrowthFeed==='function') return vectorGrowthFeed();
    return typeof vectorSeoWorkspace === 'function' ? vectorSeoWorkspace(id) : '';
}

overview = vectorOverview;
const vectorPreviousMobileChrome = paMobileChrome;
paMobileChrome = function() {
    vectorPreviousMobileChrome();
    const seoPath=$('#main > .vector-crumbs');
    if((pageRoute.startsWith('seo/')||pageRoute==='research/new')&&seoPath){
        const path=seoPath.cloneNode(true);
        path.firstElementChild.textContent=project().name;
        if(pageRoute==='seo/decision')path.lastElementChild.textContent='SEO-решение';
        $('#breadcrumbs').replaceChildren(path);
    }
    const brand = $('.topbar .pa-mobile-brand');
    if (brand) {
        brand.innerHTML = '<a href="#overview" aria-label="В обзор">Вектор</a>';
        brand.title='В обзор';
    }
};
const vectorPreviousRender = render;
function vectorKitFooter() {
    const footer = $('#snapshot-foot');
    if (footer && !footer.querySelector('.vector-kit-link')) {
        footer.insertAdjacentHTML('beforeend',' <a class="vector-kit-link" href="#system/ui-kit">UI-кит Вектора</a>');
    }
}
function vectorKitButtons() {
    return '<h3>Основное действие</h3><div class="seo-toolbar">'
        +'<button type="button" class="btn primary" data-kit-example>Показать пример</button>'
        +vectorLink('Начать развитие','#research/home','btn primary vector-start')
        +'<button type="button" class="btn primary" disabled>Сохранить</button></div>'
        +'<h3>Дополнительные действия</h3><div class="seo-toolbar">'
        +'<button type="button" class="btn" data-kit-example>Открыть диалог</button>'
        +vectorLink('К SEO-карте','#seo/map','btn small')+'<button type="button" class="btn small" disabled>Скачать</button></div>'
        +'<h3>Выбор режима</h3><div class="pa-view-switch" role="group" aria-label="Вид списка">'
        +['Этапы','Список'].map((name,i)=>'<button type="button" class="btn small'+(i?'':' dark')+'" data-kit-mode aria-pressed="'+(i===0)+'">'+name+'</button>').join('')+'</div>'
        +'<h3>Действия в строке</h3><div class="seo-toolbar">'+seoCoreMenu({query:'Пример запроса'},true)
        +'<button type="button" class="icon-btn" aria-label="Закрыть" data-kit-example>×</button></div>'
        +'<p>Основное действие выделено градиентом. У кнопки с иконкой есть доступное название. При наведении стрелка сдвигается на 4 px. Нажатие смещает кнопку на 1 px.</p>';
}

function vectorKitCards() {
    const page={url:'https://vector.example/catalog',title:'Каталог',actual:{title:'Каталог оборудования',description:'Оборудование для предприятий.'},
        sourceSnippet:{title:'Каталог промышленного оборудования',description:'Оборудование для предприятий.'},queries:[]};
    return '<p>При наведении на интерактивную карточку проявляется красная обводка. Карточка остаётся на месте, стрелка у названия сдвигается вправо. Для информационных блоков используется спокойная граница.</p>'
        +'<h3>Разделы проекта</h3><div class="vector-route-grid">'
        +vectorRouteCard('analytics','Аналитика','отчётов с данными','#analytics/overview',10)
        +vectorRouteCard('research','Исследования','с решениями','#research/home',5)
        +vectorRouteCard('seo','SEO','страниц с запросами','#seo/overview',13)+'</div>'
        +'<h3>Направления развития</h3>'+growthDirectionsMarkup()
        +'<h3>Показатели и отчёты</h3><div class="seo-summary">'
        +[['Запросы',120,'semantics'],['Страницы',18,'map'],['В ТОП-10',34,'statistics'],['Есть отличия',7,'metadata']]
            .map(([label,count,route])=>'<a href="#seo/'+route+'"><span>'+label+'</span><strong>'+count+'</strong></a>').join('')+'</div>'
        +'<div class="vector-widget-grid">'+vectorWidget({title:'Визиты по источникам',href:'analytics/traffic',view:'bars',unit:'визитов',value:720,rows:[['Поиск',500],['Прямые заходы',220]]})
        +vectorWidget({title:'Заявки по месяцам',href:'analytics/overview',view:'line',rows:[['2026-01',6],['2026-02',8],['2026-03',11]]})+'</div>'
        +'<h3>Страница SEO-карты</h3><article class="seo-page-card"><header>'+seoPageName(page)+'</header>'
        +'<p>Запросы пока не назначены.</p><div class="seo-toolbar">'+vectorLink('Выбрать запросы','#seo/map','btn small')+'</div></article>'
        +'<h3>Сравнение версий</h3>'+seoPageMeta(page,'metadata',true)
        +'<h3>Вариант развития</h3><article class="growth-option-card"><h3>'+vectorHeading('Подбор оборудования по типу техники','research/home')+'</h3>'
        +'<p>Добавить фильтр в каталог и показать подходящие модели.</p><div class="growth-option-effect"><strong>Ожидаемый результат</strong> Посетители быстрее найдут нужный товар.</div></article>';
}

function vectorKitCharts() {
    const dates=['2026-01','2026-02','2026-03','2026-04','2026-05'];
    return '<h3>Сравнение рядов</h3>'+vectorLineMarkup(dates,[
        {name:'Поиск',values:[240,310,280,420,480]},{name:'Прямые заходы',values:[120,200,160,190,260]}
    ],'Визиты по источникам')
        +'<div class="vector-widget-grid"><section class="panel vector-widget"><h3>Распределение визитов</h3>'
        +vectorChartBars([['Поиск',65],['Прямые заходы',25],['Переходы по ссылкам',10]],'%',100)
        +'</section><section class="panel vector-widget"><h3>До и после релиза</h3>'
        +vectorPlot({release:{kind:'ratio',baseline:15,visits:500},check:{baseRatio:3,ratio:4.2,fact:21,visits:500}})
        +'</section></div><h3>Сравнение по категориям</h3>'
        +chart({type:'bars',compact:true,title:'Визиты по устройствам',unit:'визитов',labels:['Компьютеры','Смартфоны'],
            series:[{name:'Апрель',values:[380,240]},{name:'Май',values:[410,330]}]})
        +'<h3>Доля запросов в замере</h3><div class="seo-table-wrap"><table class="seo-compact-table seo-stat-table">'
        +'<thead><tr><th>Диапазон</th><th>Запросы</th><th>Доля в замере</th></tr></thead><tbody>'
        +[ ['ТОП-3',28],['ТОП-10',51],['ТОП-100',72] ].map(([label,count])=>'<tr><th scope="row">'+label+'</th><td>'+count
            +'</td><td><meter aria-label="Доля запросов в '+label+'" value="'+count+'" max="100"></meter></td></tr>').join('')
        +'</tbody></table></div><h3>Динамика конверсии</h3>'+vectorWidgetBody({unit:'%',rows:[
            ['Заявка',dates.map((day,i)=>[day,[2,2.1,2.5,2.2,3][i]])],
            ['Звонок',dates.map((day,i)=>[day,[1,1.8,1.4,1.7,2][i]])]
        ]});
}

function vectorUiKit() {
    const colors = [['Кнопка','--accent-fill'],['Обводка','--accent-edge'],['Текст','--ink'],['Шапка таблицы','--table-head'],['Текст шапки','--table-head-text'],['Акцент','--red'],['Фон','--bg'],['Поверхность','--surface'],
        ['Граница','--line'],['Подпись','--muted'],['Строка при наведении','--row-hover']];
    const samples = colors.map(([label,token])=>'<div><i style="background:var('+token+')"></i><b>'+label+'</b><code>'+token+' · '+(token.startsWith('--accent-')?'градиент':getComputedStyle(document.body).getPropertyValue(token).trim())+'</code></div>').join('');
    const sections = [
        ['basis','Основы','<div class="vector-kit-colors">'+samples+'</div><h3>Типографика и отступы</h3><p>Inter. Обычный текст и значения в таблицах — 400. Кнопки, вкладки, подписи и шапки таблиц — 500. Заголовки страниц, разделов и ключевые показатели — 600. Названия карточек разделов и направлений — 700. Подпись поля 12,8 px, значение 14,8 px. Основная кнопка и активная обводка карточки используют градиент на основе #D50000. Между связанными элементами оставляйте 8 px, между группами 16–24 px.</p>'],
        ['navigation','Навигация','<p>Хлебные крошки показывают путь до объекта. В SEO путь включает раздел, страницу и активную вкладку. Из задачи можно вернуться к выбранной редакции. Путь показывается один раз. В широком окне он расположен в верхней панели, в узком — над заголовком. Количество найденных записей указывайте в подзаголовке списка. Вкладки меняют набор данных, ссылка ведёт к объекту, кнопка запускает действие.</p>'+vectorCrumbMarkup([['SEO','#seo/overview'],['СЯ','#seo/semantics']],'Запрос')+'<nav class="seo-core-tabs"><a class="seo-core-tab selected" href="#seo/map">Все страницы</a><a class="seo-core-tab" href="#seo/map?status=empty">Без запросов</a></nav>'],
        ['controls','Поля и действия','<div class="vector-seo-controls"><label>Поиск<input type="search" placeholder="Название или URL"></label>'+seoPicker('demo','Регион',[['Москва','Москва'],['Россия','Россия'],['Екатеринбург','Екатеринбург']],'Москва')+'<button class="btn primary" type="button" data-kit-example>Показать пример</button><button type="button" class="btn" disabled>Сохранить</button></div><p>Фильтры применяются при выборе. Поиск реагирует на ввод. В фильтрах поле поиска и выбранные значения видны без подписей. В формах ввода подписи помогают заполнить поля. Названия доступны для экранного диктора. Флажок в шапке выбирает текущую страницу. Отметки сохраняются при смене поиска. Нижняя панель показывает общее число выбранных строк, включая скрытые фильтром, и действия для них. Главное действие выделяется красным. В диалоге укажите, что изменится после подтверждения.</p>'],
        ['buttons','Кнопки',query.get('section')==='buttons'?vectorKitButtons():''],
        ['tables','Таблицы','<p>Шапка #E9EBEE с текстом #515861. В активном столбце цветной шеврон показывает направление сортировки. Цифры выравниваются вправо. Таблица занимает доступную ширину без общей панели. Повторное нажатие на заголовок меняет направление. Итоги и строка проекта остаются сверху, прочерки идут в конце. Заголовок запроса меняет порядок по алфавиту, дата сортирует по месту. Прочерк обозначает отсутствие позиции или замера. При прокрутке дат запрос остаётся слева и занимает до половины ширины таблицы. Бейдж справа от места показывает рост или снижение к предыдущему замеру. При равных позициях выводится только место. Наведение окрашивает строку данных акцентом с прозрачностью 6%. Цвет шапки постоянный. Собственный сайт выделяется полосой. Длинные таблицы прокручиваются внутри блока.</p>'+seoTrendGrid([{query:'Пример запроса',key:'example'}],{example:[{day:'2026-12-07',rank:4},{day:'2026-12-03',rank:7},{day:'2026-10-15',rank:5}]},['2026-12-07','2026-12-03','2026-10-15'])+'<div class="seo-table-wrap"><table class="seo-compact-table"><thead><tr><th>Страница</th><th>Статус</th><th class="seo-num">Запросы</th></tr></thead><tbody><tr class="seo-own-site"><th scope="row">Главная</th><td>На проверке</td><td class="seo-num">5</td></tr><tr><th scope="row">Каталог</th><td>В работе</td><td class="seo-num">8</td></tr></tbody></table></div>'],
        ['cards','Карточки',query.get('section')==='cards'?vectorKitCards():''],
        ['charts','Графики','<h3>Динамика по месяцам</h3>'
            +vectorChartLine([['2026-01',360],['2026-02',510],['2026-03',440],['2026-04',620],['2026-05',740]],'Пример месячной динамики')
            +(query.get('section')==='charts'?vectorKitCharts():'')
            +'<p>Наведите указатель на дату или коснитесь графика. С клавиатуры выберите график клавишей Tab и меняйте дату стрелками. Home и End открывают первый и последний замер.</p>'
            +'<p>Над графиком видны значение и изменение к предыдущему замеру. Для долей показываем разницу в процентных пунктах. У средней позиции улучшение отмечаем зелёным при уменьшении числа. При пропуске данных линия прерывается. При нулевой базе процент скрыт.</p>'
            +vectorLink('Открыть сводку','#overview','btn small')],
        ['states','Состояния и доступность','<h3>Движение</h3><p>Сначала гаснет предыдущая страница, затем проявляется новая. При прокрутке карточки плавно поднимаются при первом появлении в окне. После ухода курсора обводка задерживается на 55 мс и плавно гаснет. При системной настройке уменьшения движения переходы отключаются.</p><details class="growth-result-details"><summary>Проверить раскрытие</summary><p>Откройте и закройте этот блок. При повторном нажатии движение меняет направление.</p><button class="btn" type="button" data-kit-example>Открыть диалог</button></details><p>Показывайте загрузку, пустой результат и ошибку рядом с действием. Сохраняйте введённые данные при ошибке. У подписей и кнопок должны быть понятные имена. Клавиша Tab перемещает фокус, Enter открывает ссылку, Esc закрывает диалог.</p><p>Для предложения ИИ указывайте исходные данные и изменения. Менеджер подтверждает результат до записи. Для проверки интерфейса используйте ширины 390, 945 и 1440 px, клавиатуру и длинные русские названия.</p>']
    ];
    const active=sections.find(([key])=>key===query.get('section'))||sections[0];
    return vectorCrumbMarkup([['Настройки','#system/connections']],'UI-кит')+heading('UI-кит Вектора','Компоненты и правила интерфейса')
        +'<nav class="seo-core-tabs" aria-label="Разделы UI-кита">'+sections.map(([key,title])=>'<a class="seo-core-tab'+(key===active[0]?' selected':'')+'" href="#system/ui-kit?section='+key+'"'+(key===active[0]?' aria-current="page"':'')+'>'+title+'</a>').join('')+'</nav>'
        +'<section class="panel vector-widget vector-kit"><h2>'+active[1]+'</h2>'+active[2]+'</section>';
}
document.addEventListener('click',event=>{
    const mode=event.target.closest('[data-kit-mode]');
    if(mode)mode.parentElement.querySelectorAll('[data-kit-mode]').forEach(button=>{
        button.classList.toggle('dark',button===mode);
        button.setAttribute('aria-pressed',String(button===mode));
    });
    if(event.target.closest('[data-kit-example]')) openLocalDialog('Пример диалога','<p>Выбранная страница и запросы появятся в SEO-карте после сохранения.</p><button class="btn" type="button" data-close-local>Закрыть</button>');
});

render = function() {
    const screens = {'system/ui-kit':vectorUiKit,'work/monitoring':vectorMonitorList, 'work/monitoring-detail':vectorMonitorDetail,
        'work/overview':vectorWorkspaceSummary};
    if(LIVE&&project().vectorLive){const group=MENU.find(g=>g.id==='work')?.children.find(row=>row[0]==='work/batches');if(group)group[1]='Группы решений';for(const [route,title] of [['work/batches','Группы решений'],['work/batch','Группа решений']])if(ROUTES.has(route))ROUTES.get(route).title=title;}
    if(pageRoute==='work/bank'){
        history.replaceState(history.state,'','#work/decisions'+location.hash.slice('#work/bank'.length));
        parseRoute();
    }
    if(pageRoute==='research/new'&&!location.hash.includes('?')&&LIVE&&project().vectorLive){
        history.replaceState(history.state,'','#research/home');
        parseRoute();
    }
    if(pageRoute==='seo/development'){
        const mode=query.get('kind')==='publication'?'publication':'structure';
        history.replaceState(history.state,'',developmentHref(mode,query.get('group')));
        parseRoute();
    }
    const development=pageRoute==='research/new'&&['publication','structure'].includes(query.get('mode'));
    const screen = (development?()=>vectorSeoWorkspace('development'):screens[pageRoute]) || (pageRoute.startsWith('analytics/') ? vectorReport : null)
        || (pageRoute.startsWith('seo/') ? vectorSeo : null);
    if (LIVE && !window.OSR_BOOTSTRAP_PENDING && project().vectorCatalog && screen) {
        document.body.classList.remove('vector-on-overview');
        const focus = pageRoute.startsWith('seo/') && typeof seoLiveFilterFocus==='function' ? seoLiveFilterFocus() : null;
        nav();
        $('#main').innerHTML = screen();
        paMobileChrome();
        focus?.();
        return;
    }
    if (pageRoute==='work/decisions' && F.vectorBankRoute!==location.hash) {
        F.vectorBankRoute=location.hash;
        F.decisions={q:query.get('q')||'',status:query.get('status')||'all',
            priority:query.get('priority')||'all',direction:query.get('direction')||'all'};
    }else if(pageRoute!=='work/decisions') F.vectorBankRoute='';

    vectorPreviousRender();
    if (!LIVE) return;
    vectorKitFooter();
    if (pageRoute.startsWith('research/')) paMobileChrome();
    document.body.classList.toggle('vector-on-overview',pageRoute === 'overview');
    $('#pa-report-by')?.closest('.toolbar')?.classList.add('vector-report-filters');
    const note = $('#main .local-bar');
    if (note?.querySelector('[data-vector-project-note]')) note.hidden = true;
    if(pageRoute==='work/decisions'&&project().vectorLive){
        const title=$('#main .page-head h1');
        if(title)title.textContent='Банк решений';
        const tab=$('#main .section-nav a[href="#work/decisions"]');
        if(tab)tab.textContent='Банк решений';
    }
    if (pageRoute === 'work/decision') {
        const decision = project().decisions.find(item=>item.id===query.get('id'));
        if (decision && typeof vectorAiPanel==='function') {
            if(!project().vectorLive||query.get('tab')==='materials') $('#main').insertAdjacentHTML('beforeend',vectorAiPanel('material',{target:decision.id}));
            const study=decision.growthOrigin?.id||query.get('study');
            if(project().vectorLive){
                const back=$('#main .back-link'), head=$('#main .page-head');
                $('#main .section-nav')?.remove();
                if(head&&back){
                    const parents=[['Управление развитием','#work/overview'],['Банк решений','#work/decisions']];
                    back.insertAdjacentHTML('beforebegin','<div class="vector-decision-navigation">'+vectorCrumbMarkup(parents,decision.title)+(study&&typeof growthHref==='function'?'<a class="growth-back" href="'+esc(growthHref(study))+'">← К исследованию</a>':'')+'</div>');
                    back.remove();
                }
            }else if(study&&typeof growthHref==='function'){
                $('#main .page-head')?.insertAdjacentHTML('afterend','<p>'+vectorLink('К исследованию',growthHref(study),'btn')+'</p>');
            }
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
            const related=$('#main .research-return');
            if(related)related.insertAdjacentHTML('beforeend',vectorLink('В мониторинг',vectorMonitorLink(decision.id),'btn'));
            else $('#main .wf-tabs')?.insertAdjacentHTML('afterend','<div class="research-return">'+vectorLink('В мониторинг',vectorMonitorLink(decision.id),'btn')+'</div>');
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
    const work=vectorWorkData();
    const decisions=work.monitors.filter(item=>!direction || item.direction===direction);
    const tracked=project().vectorLive?work.decisions.filter(item=>!item.researchDelivery?.release
        && (!direction || item.direction===direction)).flatMap(item=>(item.planTaskIds||[]).flatMap(id=>{
            const task=work.tasks.find(task=>task.id===id);
            if(!task) return [];
            const testing=(item.growthOrigin||item.growthWorkflow?item.testingSummary:null)||project().taskDetails?.[id]?.testing||project().taskTesting?.[id]||{};
            return [{item,task,testing}];
        })):[];
    const planRows=tracked.map(({item,task,testing})=>{
        const forecast=item.plannedForecast?.range||testing.frozenPlan?.forecastRange||item.forecastRange||{};
        const fact=testing.metrics?.find(m=>m.actual!==undefined&&m.actual!=='')?.actual??testing.actual;
        return '<article class="panel vector-monitor-row"><div><p class="research-status">'+esc(testing.state&&testing.state!=='Не начато'?testing.state:task.status)+'</p><h2>'
            +vectorLink(item.title,item.growthOrigin||item.growthWorkflow?'#work/decision?id='+encodeURIComponent(item.id)+'&tab=testing':'#work/task?id='+encodeURIComponent(task.id)+'&tab=testing','vector-heading-link')+'</h2>'
            +'<p>'+esc(forecast.metric||testing.metrics?.[0]?.name||item.kpi||'Показатель ещё не задан')+'</p></div><div><strong>'+esc(forecast.base?'Прогноз: '+forecast.base:'Прогноз')+'</strong><p>'+esc(fact!=null&&String(fact)!==''?'Факт: '+fact:'Факт ожидается')+'</p>'+(forecast.baseline?'<p class="research-note">База: '+esc(forecast.baseline)+'</p>':'')+'</div><div><strong>'+esc(testing.due||testing.endDate||testing.end||forecast.horizon||'Срок уточняется')+'</strong><p>Контрольная дата или горизонт</p></div></article>';
    }).join('');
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
        }).join('')+'</div>' : '')+(planRows?'<div class="vector-monitor-list">'+planRows+'</div>':'')
        +(!decisions.length&&!planRows?empty('Пока нет решений под мониторингом','Решение появится здесь после подтверждения релиза.'):'')+'</div>';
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
    if(!project().vectorLive)return;
    const table=$('#plan-results table');
    if(!table)return;
    const header=table.tHead?.rows[0];
    if(!header)return;
    const headings=[...header.cells];
    const column=label=>headings.findIndex(cell=>cell.textContent.trim()===label);
    const monthIndex=column('Месяц'),sourceIndex=column('Источник'),statusIndex=column('Статус из плана'),estimateIndex=column('Оценка'),actionsIndex=column('Действия');
    if([monthIndex,sourceIndex,statusIndex,estimateIndex,actionsIndex].some(index=>index<0))return;
    table.classList.add('vector-plan-table');
    table.parentElement.classList.add('vector-plan-list');
    headings[statusIndex].textContent='Статус';
    headings[actionsIndex].textContent='';
    headings[actionsIndex].setAttribute('aria-label','Описание');
    for(const row of table.querySelectorAll('tbody tr[id^="plan-"]')){
        const cells=[...row.cells],title=row.querySelector('td.title');
        if(!title)continue;
        const oldMeta=title.querySelector('small');
        const meta=document.createElement('small');meta.className='vector-plan-meta';
        const month=cells[monthIndex].textContent.trim(),source=cells[sourceIndex].textContent.trim();
        meta.textContent=[month,source].filter(Boolean).join(' · ');
        meta.title=oldMeta?.textContent||'';
        if(oldMeta)oldMeta.replaceWith(meta);else title.append(meta);
        const estimate=cells[estimateIndex],data=JSON.parse(row.dataset.wfEstimate||'{}');
        estimate.classList.add('vector-plan-estimate');
        estimate.dataset.sortValue=data.hoursMin??'';
        if(data.hoursMin==null){estimate.textContent='Без оценки';estimate.classList.add('vector-plan-estimate-empty');estimate.title='Оценка не задана';}
        else {
            const [hours,cost]=wfEstimateSummary(data).split(' · ');
            estimate.replaceChildren(document.createTextNode(hours));
            if(cost){const secondary=document.createElement('small');secondary.textContent=cost;estimate.append(secondary);}
        }
        const action=cells[actionsIndex],expand=action.querySelector('[data-plan-expand]');
        action.classList.add('vector-plan-action');
        if(expand){
            expand.className='vector-plan-expand';
            const label=expand.getAttribute('aria-expanded')==='true'?'Свернуть описание':'Развернуть описание';
            expand.setAttribute('aria-label',label);
            expand.setAttribute('aria-controls','expand-'+row.id);
            expand.title=label;
            expand.innerHTML='<span aria-hidden="true" class="vector-plan-chevron"></span>';
        }
        cells[monthIndex].remove();cells[sourceIndex].remove();
    }
    headings[monthIndex].remove();headings[sourceIndex].remove();
    table.querySelectorAll('.row-expand td').forEach(cell=>cell.colSpan=4);
    const labels=['Мероприятие','Статус','Оценка'];
    labels.forEach((label,i)=>header.cells[i].innerHTML=vectorSortButton(label,i,false,false));
    if(F.plan.vectorOrder){
        const {index,desc}=F.plan.vectorOrder;
        vectorApplySort(table,index,desc);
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

function vectorListSummary() {
    const main=$('#main');
    const counter=main.querySelector('p.counter');
    const description=main.querySelector('.page-head .description');
    if(!counter||!description||counter.hidden||counter.children.length)return;
    const section=pageRoute.split('/')[0];
    const label=pageRoute==='work/plan'?'Мероприятия':pageRoute==='work/decisions'?'Решения':
        section==='commercial'?'Документы':section==='materials'||section==='results'?'Файлы':
        pageRoute==='competitors/matrices'?'Наблюдения':pageRoute==='competitors/articles'?'Публикации':null;
    if(!label)return;
    const text=counter.textContent.trim();
    const match=text.match(/^(?:Показано мероприятий: )?([\d\s]+)(?:\s+\S+)?(?: из (\d+))?(?: · (.+))?$/);
    if(!match)return;
    const count=match[1].trim()+(match[2]?' из '+match[2]:'');
    const base=description.dataset.base??description.textContent.trim().replace(/\.$/,'');
    description.dataset.base=base;
    const value=[base,label+': '+count].filter(Boolean).join(' · ');
    if(description.textContent!==value)description.textContent=value;
    counter.hidden=true;
    if(match[3]&&match[3].startsWith('страница')){
        counter.textContent=match[3];
        counter.hidden=false;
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
            if(node.matches('table'))vectorEnableTableSort(node);
            node.querySelectorAll('table').forEach(vectorEnableTableSort);
        }
    }
    cards.forEach(vectorUpgradeCardLinks);
    vectorListSummary();
}).observe($('#main'),{childList:true,subtree:true});

const vectorEffects=new WeakMap();
let vectorTransition=null;

function vectorNavigate(update){
    vectorTransition?.skipTransition();
    if(vectorReducedMotion.matches||!document.startViewTransition||document.hidden||window.OSR_BOOTSTRAP_PENDING){
        update();
        return;
    }
    const target=location.hash;
    const root=document.documentElement;
    root.classList.add('vector-changing');
    root.classList.toggle('vector-switching',target.split('?')[0]===vectorScreen.split('?')[0]);
    const transition=document.startViewTransition(()=>{
        if(target===location.hash)update();
    });
    vectorTransition=transition;
    // Повторная навигация может отменить снимок до его подготовки.
    transition.ready.catch(error=>{
        if(error.name!=='AbortError')console.warn(error);
    });
    transition.finished.finally(()=>{
        if(vectorTransition!==transition)return;
        vectorTransition=null;
        root.classList.remove('vector-changing','vector-switching');
    });
}
function vectorReveal(node,short=false){
    if(!node||vectorReducedMotion.matches)return;
    vectorEffects.get(node)?.cancel();
    const frames=short?[{opacity:.52},{opacity:1}]:[{opacity:0,translate:'0 12px'},{opacity:1,translate:'none'}];
    const effect=node.animate(frames,{duration:short?440:660,easing:'cubic-bezier(.22,.65,.24,1)'});
    vectorEffects.set(node,effect);
}
let vectorScreen=location.hash;
const vectorMain=$('#main');
// Только блоки, которые были ниже окна до первого появления.
const vectorScrollBlocks=[
    'article[class]:not(.growth-publication-text,.vector-kit)', '.vector-route-card', '.research-choice',
    '.seo-summary > a', '.vector-kit > h3', '.vector-metric-section > h2', '.vector-section-title',
    '.panel:not(.vector-kit):not(:has(article,.research-choice,.vector-route-card))',
    '.growth-work-section', '.seo-page-versions > section', '.solution-preview', '.orientation-kpi',
    '.rf-record', '.job-card', '.brief-record', '.pa39-row', '.ap-draft-row', '.growth-relations li'
].join(',');
const vectorBelow=new WeakSet();
const vectorSeen=new WeakSet();
const vectorScrollObserver=new IntersectionObserver(entries=>{
    for(const entry of entries){
        const block=entry.target;
        if(!block.isConnected||vectorReducedMotion.matches){
            vectorScrollObserver.unobserve(block);
            continue;
        }
        if(!entry.isIntersecting){
            if(entry.boundingClientRect.height&&entry.boundingClientRect.top>=entry.rootBounds.bottom)vectorBelow.add(block);
            continue;
        }
        vectorScrollObserver.unobserve(block);
        vectorSeen.add(block);
        if(!vectorBelow.has(block)||vectorTransition||block.contains(document.activeElement))continue;
        vectorReveal(block);
    }
});
function vectorTrackBlocks(node,added){
    const blocks=node.querySelectorAll(vectorScrollBlocks);
    const track=block=>{
        if(!added)vectorScrollObserver.unobserve(block);
        else if(!vectorSeen.has(block)&&!block.parentElement?.closest(vectorScrollBlocks))vectorScrollObserver.observe(block);
    };
    if(node.matches(vectorScrollBlocks))track(node);
    blocks.forEach(track);
}
const vectorResults='.seo-table-wrap,.seo-page-list,.growth-option-list,.growth-history-row,.vector-widget-grid,.pa-board,.table-scroll,.vector-seo-stack';
new MutationObserver(records=>{
    if(vectorReducedMotion.matches)return;
    const nodes=records.flatMap(record=>[...record.addedNodes]).filter(node=>node instanceof Element);
    for(const record of records){
        for(const node of record.removedNodes){
            if(node instanceof Element)vectorTrackBlocks(node,false);
        }
    }
    if(!nodes.length)return;
    nodes.forEach(node=>vectorTrackBlocks(node,true));
    if(vectorScreen!==location.hash){
        const sameScreen=vectorScreen.split('?')[0]===location.hash.split('?')[0];
        vectorScreen=location.hash;
        if(!vectorTransition)vectorReveal(vectorMain,sameScreen);
        return;
    }
    const changed=new Set();
    for(const node of nodes){
        if(node.matches(vectorResults))changed.add(node);
        else if(node.matches('.growth-history-row,.seo-page-card,.pa-board-card,.solution-preview'))changed.add(node.parentElement);
        else if(node.parentElement?.matches('[data-growth-result],[data-growth-list],#decision-results,#browse-results,#plan-results,.growth-work'))changed.add(node.parentElement);
    }
    for(const element of changed){
        if(element?.isConnected&&!element.contains(document.activeElement))vectorReveal(element,true);
    }
}).observe(vectorMain,{childList:true,subtree:true});
vectorReducedMotion.addEventListener('change',()=>{
    if(vectorReducedMotion.matches){
        vectorTransition?.skipTransition();
        vectorScrollObserver.disconnect();
        vectorMain.getAnimations({subtree:true}).forEach(animation=>animation.cancel());
    }else vectorTrackBlocks(vectorMain,true);
});

syncSidebar();
if (LIVE) render();
requestAnimationFrame(()=>requestAnimationFrame(()=>vectorSidebarApp.classList.add('vector-sidebar-ready')));
