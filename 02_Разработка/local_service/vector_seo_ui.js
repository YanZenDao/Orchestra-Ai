'use strict';

const seoRoutes = [
    ['overview','Сводка SEO','Семантика, позиции, аудит и решения'],
    ['imports','Выгрузки','СЯ, позиции, снимки выдачи и технические проверки'],
    ['semantics','Семантика','Спрос, группы и запросы на оптимизацию'],
    ['map','SEO-карта','Запросы, назначенные страницам'],
    ['positions','Позиции','Динамика своего сайта и выбранных конкурентов'],
    ['competitors','Карта конкурентов','Выдача, посадочные и сравнение страниц'],
    ['technical','Технический аудит','Наблюдения по URL и даты проверок'],
    ['texts','Тексты и ТЗ','Материалы для посадочных страниц']
];
const seoKind = {core:'Семантика', positions:'Позиции', serp:'Снимки выдачи', technical:'Технический аудит'};
let seoCache = {};
let seoNotice = '';

function seoHref(view, values={}) {
    const params = new URLSearchParams(Object.entries(values).filter(([, value])=>value !== '' && value != null));
    return '#seo/'+view+(params.size?'?'+params:'');
}

function seoPanel(title, body) {
    return '<section class="panel vector-widget vector-seo-panel">'+(title?'<h2>'+esc(title)+'</h2>':'')+body+'</section>';
}

function seoCriteria(data, view) {
    const fields = view === 'positions' || view === 'competitors'
        ? '<label>Поисковый запрос<input type="search" name="keyword" value="'+esc(query.get('keyword') || '')+'"></label>'
            +'<label>Контекст<select name="scope">'+data.scopes.map(item=>'<option'+(data.scope===item?' selected':'')+'>'+esc(item)+'</option>').join('')+'</select></label>'
        : '<label>'+ (view==='technical'?'Адрес страницы':'Запрос или назначенный URL')+'<input type="search" name="q" value="'+esc(query.get('q') || '')+'"></label>';
    return '<form class="vector-seo-controls" data-seo-filter="'+view+'">'+fields
        +(view==='semantics'?'<label class="vector-seo-check"><input type="checkbox" name="assigned" value="1"'+(query.get('assigned')?' checked':'')+'> На оптимизацию</label>':'')
        +'<button class="btn" type="submit">Показать</button></form>';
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

function seoSemantics(data, view) {
    const list = data.rows.map(row=>'<tr><th scope="row">'
        +vectorLink(row.query,seoHref('positions',{keyword:row.query}))+'</th>'
        +'<td>'+esc([row.folder,row.group].filter(Boolean).join(' / ') || '—')+'</td>'
        +'<td>'+esc(row.frequency??'—')+(row.frequency != null && row.frequencySource && row.frequencySource!=='frequency'
            ?'<br><small>'+esc(row.frequencySource)+'</small>':'')+'</td><td>'+seoExternal(row.target)+'</td><td>'
        +'<form data-seo-assignment="'+esc(row.key)+'" class="vector-seo-target"><input aria-label="'+esc('URL на оптимизацию для «'+row.query+'»')+'" name="url" maxlength="2000" placeholder="/путь или полный URL" value="'
        +esc(row.assigned)+'"><button class="btn small" type="submit">Назначить</button></form></td>'
        +(view==='map'?'<td>'+(row.metadata?'<strong>Title</strong> '+esc(row.metadata.title || '—')
            +'<br><strong>H1</strong> '+esc(row.metadata.h1 || '—')
            +'<br><strong>Description</strong> '+esc(row.metadata.description || '—')
            +'<br><small>'+esc(seoDate(row.metadata.day))+'</small>':'—')+'</td>':'')+'<td>'
        +vectorLink('Выдача',seoHref('competitors',{keyword:row.query}))+' · '
        +vectorLink('Решение',seoHref('decision',{keyword:row.query}))+'</td></tr>').join('');
    return seoPanel('',seoCriteria(data,view)+(list
        ?seoRows(seoColumns(['Запрос','Группа','Частотность','URL из СЯ','URL на оптимизацию',...(view==='map'?['Метаданные из аудита']:[]),'Действия'])+'<tbody>'+list+'</tbody>')+seoPagination(data,view)
        : '<p>'+(data.counts.core?'По этим условиям запросов нет.':'Загрузите СЯ или историю позиций.')+'</p>'));
}

function seoImports(data) {
    const samples = {
        core:'name;group_name;group_folder_path;frequency;target_url',
        positions:'query;date;domain;position;url',
        serp:'query;date;position;domain;url;snippet_title;snippet_description',
        technical:'url;date;check;state;detail;page_title;page_description;h1'
    };
    return seoPanel('Добавить выгрузку','<form data-seo-import class="section-form vector-seo-import">'
        +'<label>Вид выгрузки<select name="kind">'+Object.entries(seoKind).map(([id,label])=>'<option value="'+id+'">'+label+'</option>').join('')+'</select></label>'
        +'<div class="vector-seo-controls" data-seo-context hidden><label>Поисковик<select name="engine"><option>Яндекс</option><option>Google</option></select></label>'
        +'<label>Регион<input name="region" placeholder="Например, Москва" maxlength="100"></label>'
        +'<label>Устройство<select name="device"><option value="">Выберите</option><option>Компьютеры</option><option>Смартфоны</option><option>Все устройства</option></select></label>'
        +'<label data-seo-owner>Свой сайт в выгрузке<input name="owner" maxlength="160" placeholder="Домен или имя в шапке"></label></div>'
        +'<label>Файл CSV, TSV или XLSX<input name="upload" type="file" accept=".csv,.tsv,.xlsx" required></label>'
        +'<details><summary>Поддерживаемые форматы</summary><p>Загрузите СЯ из Топвизора, матрицу позиций, XLSX снимка выдачи или таблицу с указанными заголовками. Дата в текстовом файле — ГГГГ-ММ-ДД. Размер файла до 8 МБ.</p>'
        +Object.entries(samples).map(([id,sample])=>'<p><strong>'+seoKind[id]+'</strong><br><code>'+sample+'</code></p>').join('')
        +'</details><div><button class="btn primary" type="submit">Загрузить</button></div><p role="status">'+esc(seoNotice)+'</p></form>')
        +seoPanel('История загрузок',data.imports.length?vectorTable(['Файл','Вид','Контекст','Строки','Загружено'],data.imports.map(item=>
            [item.name,seoKind[item.kind],item.scope || '—',item.amount,seoDate(item.imported)])):'<p>Выгрузок пока нет.</p>');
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

function seoPositionView(data) {
    const ev = data.evidence;
    const positions = ev.positions || [];
    const domains = [...new Set(positions.map(row=>row.domain))];
    const owner = domains.find(label=>seoDomain(label) === seoDomain(data.owner));
    const requested = query.get('domain');
    const chosen = domains.find(label=>seoDomain(label)===seoDomain(requested) && label!==owner) || '';
    const compared = [...new Set([owner, chosen, ...domains.filter(label=>data.favorites.includes(seoDomain(label)))].filter(Boolean))];
    const byDayHost = new Map(positions.map(row=>[row.day+'\n'+row.domain,row]));
    const dates = [...new Set(positions.map(row=>row.day))];
    const compareForm = domains.some(item=>item!==owner)
        ? '<form data-seo-filter="positions" class="vector-seo-controls"><input type="hidden" name="keyword" value="'+esc(query.get('keyword'))+'">'
            +'<input type="hidden" name="scope" value="'+esc(data.scope)+'"><label>Конкурент<select name="domain"><option value="">Избранные</option>'
            +domains.filter(item=>item!==owner).map(item=>'<option'+(chosen===item?' selected':'')+'>'+esc(item)+'</option>').join('')
            +'</select></label><button class="btn">Сравнить</button></form>' : '';
    const monitoring = data.monitoring.length?seoPanel('Назначенные запросы',vectorTable(
        ['Запрос','Целевая страница','Последний замер','Позиция','Предыдущий замер','Предыдущая позиция'],
        data.monitoring.map(row=>[row.query,row.assigned,seoDate(row.day),seoRank(row),seoDate(row.previousDay),
            row.previousDay?(row.previousRank??'Вне диапазона'):'Нет замера']),false,phrase=>
            vectorLink(phrase,seoHref('positions',{keyword:phrase,scope:data.scope})))
        +'<p>До 100 назначенных запросов с замерами в выбранном контексте.</p>'):'';
    return seoPanel('',seoCriteria(data,'positions')+(!positions.length
        ? '<p>'+(query.get('keyword')?'Для запроса в этом контексте пока нет замеров.':'Введите фразу или откройте запрос из семантики.')+'</p>'
        : '<p>Последние '+dates.length+' дат с замерами. «Вне диапазона» обозначает пропуск позиции в исходном отчёте.</p>'+compareForm
            + (chosen?seoFavorite(chosen,data):'')
            + (compared.length?seoRows(seoColumns(['Дата',...compared])+'<tbody>'+dates.map(date=>
                '<tr><th scope="row">'+esc(seoDate(date))+'</th>'+compared.map(label=>{
                    const row = byDayHost.get(date+'\n'+label);
                    return '<td>'+esc(seoRank(row))+(row?.url?'<br>'+seoExternal(row.url):'')+'</td>';
                }).join('')+'</tr>').join('')+'</tbody>'):'<p>Выберите домен для сравнения.</p>')
            + '<div class="vector-seo-controls">'+vectorLink('Снимки выдачи',seoHref('competitors',{keyword:query.get('keyword'),scope:data.scope}),'btn')
            +vectorLink('Подготовить решение',seoHref('decision',{keyword:query.get('keyword'),scope:data.scope}),'btn primary')+'</div>'))+monitoring;
}

function seoFavorite(label,data) {
    const key = seoDomain(label);
    const saved = data.favorites.includes(key);
    return '<button class="btn small" type="button" aria-pressed="'+saved+'" data-seo-favorite="'+esc(key)+'">'
        +(saved?'Убрать из избранных':'В избранные')+'</button>';
}

function seoCompetitors(data) {
    const ev = data.evidence;
    const keywords = query.get('keyword') || '';
    const own = data.owner && ev.serp?.find(item=>seoDomain(item.domain)===seoDomain(data.owner));
    const rows = ev.serp || [];
    const chosen = rows.find(item=>seoDomain(item.domain)===query.get('domain') && item!==own);
    const target = ev.core?.assigned || ev.core?.target || '';
    const siteData = item=>{
        const observations = ev.technical?.[item?.url] || [];
        const latest = observations.find(row=>row.title || row.description);
        return latest ? [latest.title || '—',latest.description || '—',seoDate(latest.day)] : ['—','—','—'];
    };
    const comparison = chosen?seoPanel('Сравнение посадочных',seoRows(seoColumns(['Поле', 'Наш сайт', chosen.domain])+'<tbody>'
        +[['Посадочная', seoExternal(own?.url || target),seoExternal(chosen.url)],
          ['Позиция в снимке',esc(own?.rank??'—'),esc(chosen.rank)],
          ['Заголовок сниппета',esc(own?.snippetTitle || '—'),esc(chosen.snippetTitle || '—')],
          ['Описание сниппета',esc(own?.snippetDescription || '—'),esc(chosen.snippetDescription || '—')],
          ...['Title страницы','Description страницы','Дата проверки страницы'].map((label,i)=>
            [label,esc(siteData({url:own?.url || target})[i]),esc(siteData(chosen)[i])])]
            .map(([label,left,right])=>'<tr><th scope="row">'+label+'</th><td>'+left+'</td><td>'+right+'</td></tr>').join('')+'</tbody>')
        +'<p>«—» означает, что выгрузка или аудит не содержат поле.</p>'):'';
    const map = data.mapRows.length?seoPanel('Домены в выдаче','<p>До 100 доменов по последнему доступному снимку каждой фразы. Даты показывают покрытие этих наблюдений.</p>'
        +seoRows(seoColumns(['Домен','Запросов','Лучшая позиция','Даты наблюдений','Действия'])+'<tbody>'
            +data.mapRows.map(item=>'<tr><th scope="row">'+esc(item.domain)+'</th><td>'+item.coverage+'</td><td>'
                +item.rank+'</td><td>'+esc(seoDate(item.firstDay))+' · '+esc(seoDate(item.lastDay))+'</td><td>'
                +vectorLink('Снимок по запросу',seoHref('competitors',{keyword:item.example,scope:data.scope,domain:seoDomain(item.domain)}))
                +(seoDomain(item.domain)===seoDomain(data.owner)?'':' '+seoFavorite(item.domain,data))+'</td></tr>').join('')+'</tbody>')):'';
    return seoPanel('',seoCriteria(data,'competitors')+(data.favorites.length?'<p>Избранные · '+esc(data.favorites.join(', '))+'</p>':'')
        +(rows.length?'<form data-seo-filter="competitors" class="vector-seo-controls">'
            +'<input type="hidden" name="keyword" value="'+esc(keywords)+'"><input type="hidden" name="scope" value="'+esc(data.scope)+'">'
            +'<label>Дата снимка<select name="day">'+ev.days.map(day=>'<option value="'+esc(day)+'"'+(day===ev.day?' selected':'')+'>'
            +esc(seoDate(day))+'</option>').join('')+'</select></label><button class="btn">Открыть снимок</button></form>'
            +seoRows(seoColumns(['Домен','Позиция','Посадочная','Действия'])+'<tbody>'+rows.map(item=>{
                const params = {keyword:keywords,scope:data.scope,day:ev.day,domain:seoDomain(item.domain)};
                return '<tr><th scope="row">'+esc(item.domain)+(item===own?' · наш сайт':'')+'</th><td>'+esc(item.rank)
                    +'</td><td>'+seoExternal(item.url)+'</td><td>'+(item===own?'—':vectorLink('Сравнить',seoHref('competitors',params))
                    +' '+vectorLink('Динамика',seoHref('positions',params))+' '+seoFavorite(item.domain,data))+'</td></tr>';
            }).join('')+'</tbody>')
            :'<p>'+(keywords?'Для этой фразы в выбранном контексте снимков пока нет.':'Введите фразу или откройте выдачу из семантики.')+'</p>')
        +'<div>'+vectorLink('Подготовить решение',seoHref('decision',{keyword:keywords,scope:data.scope,day:ev.day,domain:query.get('domain')}),'btn primary')+'</div>')+comparison+map;
}

function seoTechnical(data) {
    const list = data.rows.map(row=>'<tr><th scope="row">'+seoExternal(row.url)+'</th><td>'+esc(row.check)
        +'</td><td>'+esc(row.state)+'</td><td>'+esc(row.detail || '—')+'</td><td>'+esc(seoDate(row.day))
        +'</td><td>'+esc(row.source)+'</td><td>'+vectorLink('Решение',seoHref('decision',{url:row.url,
            check:row.check,day:row.day}))+ '</td></tr>').join('');
    return seoPanel('',seoCriteria(data,'technical')+(list
        ?seoRows(seoColumns(['URL','Проверка','Статус','Наблюдение','Дата','Источник','Действия'])+'<tbody>'+list+'</tbody>')+seoPagination(data,'technical')
        : '<p>'+(data.counts.technical?'По этому адресу нет наблюдений.':'Загрузите структурированную выгрузку техаудита.')+'</p>'));
}

function seoDecision(data) {
    const ev = data.evidence;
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
    const title = phrase?'Оптимизация · '+phrase:technical?'Техническая проверка · '+technical:'';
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
        +'<label>Наблюдение и основания<textarea name="problem" maxlength="3000" rows="'+(notes.length?8:3)+'">'+esc(notes.join('\n').slice(0,3000))+'</textarea></label>'
        +(proposal?'<details><summary>Предложение по данным</summary><p>'+esc(proposal)+'</p>'
            +'<button type="button" class="btn small" data-seo-proposal="'+esc(proposal)+'">Перенести в «Что изменить»</button></details>':'')
        +'<label>Что изменить<textarea name="scope" maxlength="3000" required placeholder="Например, уточнить Title и раскрыть характеристики на целевой странице"></textarea></label>'
        +'<label>Как проверим<input name="kpi" maxlength="240" value="'+(phrase?'Позиция запроса в том же поисковом контексте':'')+'"></label>'
        +'<div><button class="btn primary" type="submit">Сохранить черновик</button></div></form>')
        +(typeof vectorAiPanel==='function'?vectorAiPanel('decision',{keyword:phrase,scope:data.scope,
            day:ev.day||query.get('day'),url,check:technical}):'');
}

function vectorSeoWorkspace(view) {
    const labels = Object.fromEntries(seoRoutes.map(([id,label,description])=>[id,[label,description]]));
    const [title, description] = labels[view] || ['Подготовить SEO-решение','Черновик попадёт в общий банк решений.'];
    const crumbs = vectorCrumbMarkup(view==='overview'?[]:[['SEO','#seo/overview']],title);
    const lead = crumbs+heading(title,description,view==='overview'
        ?vectorLink('Загрузить выгрузку','#seo/imports','btn primary'):'');
    if (view === 'overview') {
        return lead+'<div class="vector-route-grid">'+seoRoutes.slice(1).map(([id,label,desc])=>
            vectorRouteCard(id==='competitors'?'competitors':'seo',label,desc,'#seo/'+id)).join('')
            +vectorRouteCard('work','Банк решений SEO','Черновики, согласование и план','#work/decisions?direction=SEO')+'</div>';
    }
    const params = new URLSearchParams(query);
    params.set('view',view==='decision'&&query.has('check')?'technical':view);
    if (view==='map') params.set('assigned','1');
    if (view==='decision' && query.has('check')) params.set('q',query.get('url'));
    const path = 'vector/seo?'+params;
    if (seoCache.path !== path) {
        const pending = {path};
        seoCache = pending;
        localAPI(path).then(data=>{pending.data=data;}).catch(err=>{pending.error=err.message;})
            .finally(()=>{if (seoCache===pending && pageRoute === 'seo/'+view) render();});
        return lead+seoPanel('','<p role="status">Загружаем данные…</p>');
    }
    if (!seoCache.data) return lead+seoPanel('','<p role="status">'+esc(seoCache.error || 'Загружаем данные…')+'</p>');
    const data = seoCache.data;
    const screens = {imports:seoImports,semantics:seoSemantics,map:seoSemantics,positions:seoPositionView,competitors:seoCompetitors,
        technical:seoTechnical,decision:seoDecision};
    return lead+'<div class="vector-seo-stack">'+screens[view](data,view)+'</div>';
}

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
    if (form?.matches('[data-seo-import]') && event.target.name==='kind') seoImportFields(form);
});

document.addEventListener('submit',async event=>{
    const form = event.target;
    if (form.matches('[data-seo-filter]')) {
        event.preventDefault();
        location.hash = seoHref(form.dataset.seoFilter,Object.fromEntries(new FormData(form)));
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
