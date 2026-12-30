'use strict';

const gstAnalyticsBaseSummary=vectorAnalyticsSummary;
const gstAnalyticsBaseReport=vectorReport;
const gstAnalyticsBaseBody=vectorWidgetBody;
const gstAnalyticsBaseDay=vectorDayLabel;
let gstAnalyticsCatalog;
let gstReportCache=new Map();

function gstCatalog() {
    if (!gstAnalyticsCatalog) gstAnalyticsCatalog=localAPI('vector/analytics').catch(error=>{
        gstAnalyticsCatalog=null;
        throw error;
    });
    return gstAnalyticsCatalog;
}

vectorDayLabel=day=>day.length===7?day.slice(5)+'.'+day.slice(0,4):gstAnalyticsBaseDay(day);

vectorAnalyticsSummary=function(periods) {
    return project().vectorLive&&!project().vectorDemo
        ?'<section class="vector-metric-section" data-gst-analytics="summary"><h2>Ключевые показатели сайта</h2><p role="status">Загружаем выгрузки…</p></section>'
        :gstAnalyticsBaseSummary(periods);
};

vectorReport=function() {
    const id=pageRoute.split('/')[1];
    if(!project().vectorLive||project().vectorDemo||['overview','operations'].includes(id)) return gstAnalyticsBaseReport();
    return vectorCrumbMarkup([['Аналитика','#analytics/overview']],ROUTES.get(pageRoute).title)
        +heading(ROUTES.get(pageRoute).title,'', ['traffic','pages','goals','queries','positions'].includes(id)
            ?vectorLink('Начать исследование','#research/new?mode='+({traffic:'traffic',goals:'goal',pages:'object'}[id]||'traffic'),'btn primary'):'')
        +'<div class="gst-analytics" data-gst-analytics="'+esc(id)+'"><p role="status">Загружаем выгрузки…</p></div>';
};

vectorWidgetBody=function(widget){
    if(widget.view==='gst-ranks') {
        return '<p class="vector-widget-total">'+fmt(widget.value)+' <small>из '+fmt(widget.measured)
            +' запросов с измеренной позицией</small></p>'
            +(widget.rows.length?'<ol class="gst-position-list">'+widget.rows.map(([phrase,rank])=>'<li>'
                +'<span>'+esc(phrase)+'</span><strong>'+fmt(rank)+'</strong></li>').join('')+'</ol>'
                :'<p>На последнем замере целевых запросов в ТОП-10 нет.</p>');
    }
    if(widget.view!=='gst-history') return gstAnalyticsBaseBody(widget);
    const points=widget.rows.map(([date,value])=>[date.slice(0,7),value]);
    const history=widget.historic.map(([span,total])=>'<p>'+esc(span)+' · '+fmt(total)+' визитов за период</p>').join('');
    return vectorChartLine(points,widget.title)
        +'<details class="gst-source-note"><summary>Значения по месяцам</summary>'
        +vectorTable(['Месяц','Визиты'],points.map(([date,value])=>[vectorDayLabel(date),fmt(value)]))+'</details>'
        +(history?'<div class="gst-history-extra"><p>Более ранние срезы · итоги за период</p>'+history+'</div>':'');
};

function gstChart(metric) {
    const formatted=value=>metric.unit==='с'?Math.floor(value/60)+':'+String(value%60).padStart(2,'0')
        :fmt(value,2)+(metric.unit==='%'?'%':'');
    const max=Math.max(1,...metric.rows.map(row=>row[1]));
    return '<section class="panel vector-widget"><h3>'+esc(metric.title)+'</h3>'
        +(metric.value!=null?'<p class="vector-widget-total">'+esc(formatted(metric.value))+'</p>':'')
        +'<ul class="vector-widget-bars">'+metric.rows.map(([label,value])=>'<li><span>'+esc(label)+'</span>'
            +'<strong>'+esc(formatted(value))+'</strong><span class="vector-bar" aria-hidden="true"><i style="--bar:'
            +Math.max(0,Math.round(value/max*100))+'%"></i></span></li>').join('')+'</ul></section>';
}

function gstLine(title,rows,unit='') {
    const monthly=rows.length>1&&rows.every(([date])=>/^\d{4}-\d{2}-01$/.test(date));
    const points=monthly?rows.map(([date,value])=>[date.slice(0,7),value]):rows;
    return rows.length?'<section class="panel vector-widget"><h3>'+esc(title)+'</h3>'+vectorChartLine(points,title,unit)+'</section>':'';
}

function gstPositionCharts(catalog) {
    return '<section class="vector-metric-section"><div class="vector-section-title"><h2>Позиции в Яндексе</h2>'
        +vectorLink('Семантика, конкуренты и замеры','#seo/positions','btn')+'</div><div class="vector-widget-grid">'
        +catalog.positions.map(series=>gstLine('Запросы в ТОП-10 · '+series.scope,series.rows.map(([day,top])=>[day,top]))).join('')
        +'</div></section>';
}

function gstSummary(node,catalog) {
    node.innerHTML='<div class="vector-section-title"><h2>Ключевые показатели сайта</h2></div>'
        +(catalog.overview.length?'<div class="vector-widget-grid vector-kpi-grid gst-summary-grid">'
        +catalog.overview.map(vectorWidget).join('')+'</div>':'<p>Выгрузки пока недоступны.</p>');
}

function gstReportList(catalog,section) {
    const relevant=catalog.reports.filter(report=>report.section===section||
        section==='goals'&&['traffic','pages','goals'].includes(report.section)||
        section==='positions'&&report.source==='Яндекс Вебмастер'&&report.title==='Мониторинг запросов');
    return relevant.sort((a,b)=>(b.end||b.period).localeCompare(a.end||a.period)||(b.start||'').localeCompare(a.start||''));
}

function gstSourceNotes(report,notes) {
    return '<details class="gst-source-note"><summary>Условия и источник</summary><p>'
        +esc(report.source+' · '+report.file)+'</p>'+notes.map(note=>'<p>'+esc(note)+'</p>').join('')+'</details>';
}

function gstDataRows(data,page=1,order={}) {
    const size=35,start=(page-1)*size;
    const total=data.total?[data.total]:[];
    const records=order.key==null?data.rows:vectorSortedRows(data.rows,row=>row[order.key],order.desc);
    const rows=[...total,...records.slice(start,start+size)].map(row=>row.map((raw,i)=>{
        if(raw===null||raw==='') return '—';
        if(data.labels[i]==='Отказы'&&typeof raw==='number') return fmt(raw*100,2)+'%';
        return raw;
    }));
    return vectorTable(data.labels,rows,false,null,data.report.title,order)
        +(data.count>size?'<div class="gst-data-pager"><button class="btn" type="button" data-gst-row-page="'+(page-1)+'"'
            +(page===1?' disabled':'')+'>Назад</button><span>'+(start+1)+'–'+Math.min(start+size,data.count)+' из '+fmt(data.count)
            +'</span><button class="btn" type="button" data-gst-row-page="'+(page+1)+'"'
            +(start+size>=data.count?' disabled':'')+'>Дальше</button></div>':'');
}

function gstTrend(data,index=0) {
    const picked=data.trend[index];
    if(!picked) return '';
    const labels={shows:'Показы',clicks:'Клики',position:'Средняя позиция',ctr:'CTR',demand:'Спрос'};
    return '<div class="vector-widget-grid">'+Object.entries(labels).map(([key,title])=>gstLine(title,
        picked.points.filter(point=>point[1]===key).map(([month,,value])=>[month,value]).sort((a,b)=>a[0].localeCompare(b[0])),key==='ctr'?'%':'')).join('')+'</div>';
}

function gstReportMarkup(data,section) {
    const baseNames=['Визиты','Посетители','Отказы','Глубина просмотра','Время на сайте'];
    const engagement=data.metrics.filter(m=>baseNames.slice(2).includes(m.id));
    const volume=data.metrics.filter(m=>baseNames.slice(0,2).includes(m.id));
    const events=data.metrics.filter(m=>m.id.startsWith('Достижения цели ('));
    const conversions=data.metrics.filter(m=>m.id.startsWith('Конверсия'));
    const unused=data.metrics.filter(m=>![...volume,...engagement,...events,...conversions].includes(m));
    const group=(title,metrics,note='')=>metrics.length?'<section class="gst-metric-group"><h2>'+esc(title)+'</h2>'
        +(note?'<p>'+esc(note)+'</p>':'')+'<div class="vector-widget-grid">'+metrics.map(gstChart).join('')+'</div></section>':'';
    return '<p class="gst-period-line">'+esc([data.report.source,data.report.title,data.report.period].filter(Boolean).join(' · '))+'</p>'
        +gstSourceNotes(data.report,data.notes)
        +(section==='goals'?'':group('Посещаемость',volume,'Посетители по источникам могут пересекаться. Итог берётся из Метрики.')
            +group('Вовлечённость',engagement,'Сравнение по строкам отчёта с наибольшим числом визитов.'))
        +group('Конверсии',conversions)
        +group('Целевые действия',events,'Это число достижений целей. Для доли визитов с целью нужен соответствующий показатель Метрики.')
        +group('Показатели',unused)
        +(data.series.length?'<section class="gst-metric-group"><h2>Динамика</h2><div class="vector-widget-grid">'
            +data.series.map(series=>gstLine(series.title,series.rows,series.id==='CTR %'?'%':'')).join('')+'</div></section>':'')
        +(data.trend.length?'<section class="gst-metric-group"><label>Запрос <select data-gst-query>'
            +data.trend.map((entry,i)=>'<option value="'+i+'">'+esc(entry.label)+'</option>').join('')+'</select></label>'
            +'<div data-gst-trend>'+gstTrend(data)+'</div></section>':'')
        +'<details class="panel gst-source-table"><summary>Данные выгрузки · '+fmt(data.count)+' строк</summary><div data-gst-rows>'
        +gstDataRows(data)+'</div></details>';
}

async function gstLoadReport(node,id,section){
    const target=node.querySelector('[data-gst-report-body]');
    target.textContent='Загружаем отчёт…';
    target.dataset.request=id;
    try {
        let data=gstReportCache.get(id);
        if(!data){
            data=await localAPI('vector/analytics?id='+encodeURIComponent(id));
            if(gstReportCache.size>=8) gstReportCache.delete(gstReportCache.keys().next().value);
            gstReportCache.set(id,data);
        }
        if(!target.isConnected||target.dataset.request!==id) return;
        target.innerHTML=gstReportMarkup(data,section);
        node.gstReport=data;
        node.gstOrder={};
    } catch (error) {
        if(target.dataset.request===id) target.textContent=error.message;
    }
}

async function gstAnalyticsInit(node) {
    try {
        const catalog=await gstCatalog();
        if(!node.isConnected) return;
        const section=node.dataset.gstAnalytics;
        if(section==='summary'){gstSummary(node,catalog);return;}
        const reports=gstReportList(catalog,section);
        const available=reports.filter(report=>report.status==='Доступен');
        const family=section==='traffic'?'Источники трафика':section==='goals'?'Источники трафика':'';
        const selected=available.find(r=>r.id===query.get('export'))||available.find(r=>r.title===family&&!r.series)||available[0];
        node.innerHTML=(section==='positions'?gstPositionCharts(catalog):'')
            +(selected?'<label class="gst-report-select">Отчёт и период <select data-gst-report>'
                +available.map(r=>'<option value="'+r.id+'"'+(r.id===selected.id?' selected':'')+'>'+esc(r.title+' · '+(r.period||r.file))
                +'</option>').join('')+'</select></label><div data-gst-report-body aria-live="polite"></div>':'')
            +'<details class="panel gst-source-table"><summary>Выгрузки раздела · '+fmt(reports.length)+'</summary>'
            +'<ul>'+reports.map(r=>'<li>'+esc(r.source+' · '+r.file+' · '+r.status)+'</li>').join('')+'</ul></details>';
        if(selected) await gstLoadReport(node,selected.id,section);
    } catch (error){ if(node.isConnected) node.textContent=error.message; }
}

const gstAnalyticsObserver=new MutationObserver(records=>{
    for(const record of records) for(const node of record.addedNodes) {
        if(!(node instanceof Element)) continue;
        if(node.matches('[data-gst-analytics]')) gstAnalyticsInit(node);
        for(const target of node.querySelectorAll('[data-gst-analytics]')) gstAnalyticsInit(target);
    }
});
gstAnalyticsObserver.observe($('#main'),{childList:true,subtree:true});

document.addEventListener('change',async event=>{
    const field=event.target;
    const node=field.closest('[data-gst-analytics]');
    if(!node) return;
    if(field.matches('[data-gst-report]')) await gstLoadReport(node,field.value,node.dataset.gstAnalytics);
    if(field.matches('[data-gst-query]')) node.querySelector('[data-gst-trend]').innerHTML=gstTrend(node.gstReport,Number(field.value));
});

document.addEventListener('click',event=>{
    const sort=event.target.closest('[data-gst-sort]');
    if(sort){
        const node=sort.closest('[data-gst-analytics]');
        const target=sort.closest('[data-gst-rows]');
        const key=Number(sort.dataset.gstSort);
        const left=sort.closest('.table-scroll').scrollLeft;
        node.gstOrder={key,desc:sort.closest('th').getAttribute('aria-sort')==='ascending'};
        target.innerHTML=gstDataRows(node.gstReport,1,node.gstOrder);
        target.querySelector('.table-scroll').scrollLeft=left;
        target.querySelector('[data-gst-sort="'+key+'"]').focus({preventScroll:true});
        return;
    }
    const button=event.target.closest('[data-gst-row-page]');
    if(button){
        const node=button.closest('[data-gst-analytics]');
        const target=button.closest('[data-gst-rows]');
        target.innerHTML=gstDataRows(node.gstReport,Number(button.dataset.gstRowPage),node.gstOrder);
        target.querySelector('[data-gst-row-page]:not([disabled])')?.focus();
    }
});

if(LIVE&&project().vectorLive&&(pageRoute==='overview'||pageRoute.startsWith('analytics/'))) render();
