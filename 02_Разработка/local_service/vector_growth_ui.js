'use strict';

ROUTES.set('research/option',{title:'Вариант развития',group:'research',groupTitle:'Исследования'});
ROUTES.set('research/flow',{title:'Результат исследования',group:'research',groupTitle:'Исследования'});
ROUTES.set('seo/opportunities',{title:'Рекомендации SEO',group:'seo',groupTitle:'SEO'});
const growthStates={queued:'В очереди',running:'Анализируем',ready:'Готово',needs_input:'Требуется внимание'};
const growthHref=id=>'#research/flow?id='+encodeURIComponent(id);
const growthBlock=(title,body)=>researchPanel(title,body,'vector-growth-block');

icons.conversion='M3 4h18l-7 8v5l-4 3v-8z';
icons.uxResearch='M3 4h18v16H3zM3 8h18M7 12h5v5H7zM15 12h3M15 15h3';
icons.marketingResearch='M3 11l13-6v14L3 13v-2zM7 15l2 5h3l-2-4M19 8l2-2M19 12h3M19 16l2 2';
const growthDirections={
    traffic:{title:'Увеличение трафика',glyph:'analytics',description:'Найти, по каким запросам и на какие страницы привлекать посетителей из поиска.'},
    goal:{title:'Рост конверсии',glyph:'conversion',description:'Найти, где посетители теряются до заявки, звонка или скачивания.'},
    ux:{title:'Проработка UX/UI',glyph:'uxResearch',description:'Проверить удобство сайта, навигацию, структуру и пользовательские сценарии.'},
    marketing:{title:'Развитие маркетинга',glyph:'marketingResearch',description:'Проработать позиционирование, преимущества, спецпредложения, условия и лояльность.'},
};

function growthDirectionsMarkup(){
    return '<nav class="research-cards growth-directions" aria-label="Направления исследования">'
        +[['publication','Создание публикаций','Подготовить статью, новость, кейс, проект или исследование.'],
            ['structure','Расширение структуры','Проработать листинг, выдачу или новый раздел.']].map(([kind,title,desc])=>
                '<a class="research-choice" href="'+developmentHref(kind)+'"><span class="research-choice-icon">'+icon('seo')+'</span><strong>'
                +title+vectorArrow+'</strong><small>'+desc+'</small></a>').join('')
        +Object.entries({...growthDirections,custom:{title:'Кастомное исследование',glyph:'research',description:'Задать свой запрос и выбрать источники для анализа.'}}).map(([id,item])=>'<a class="research-choice" href="#research/new?mode='+id+'">'
            +'<span class="research-choice-icon">'+icon(item.glyph)+'</span><strong>'+esc(item.title)+vectorArrow+'</strong>'
            +'<small>'+esc(item.description)+'</small></a>').join('')+'</nav>';
}

function trafficScopeFields(mode='traffic'){
    const choices=['ux','goal'].includes(mode)?[['all','Весь сайт'],['pages','Выбранные страницы']]:[['all','По сайту в целом'],['pages','На выбранные страницы'],['keywords','По выбранным запросам']];
    return '<fieldset class="growth-scope"><legend>'+(mode==='goal'?'На каких страницах повысить конверсию?':mode==='ux'?'Какие страницы хотите исследовать?':'Где хотите увеличить поисковый трафик?')+'</legend>'
        +choices.map(([value,label],i)=>'<label><input type="radio" name="scope" value="'+value+'"'+(i===0?' checked':'')+'>'
            +esc(label)+'</label>').join('')+'</fieldset>'
        +'<div class="growth-target-picker" data-target-picker hidden>'
        +'<label for="growth-target-search" data-target-label></label>'
        +'<div class="growth-target-field"><div data-target-chips></div>'
        +'<input id="growth-target-search" type="search" role="combobox" autocomplete="off" aria-autocomplete="list" aria-expanded="false" aria-controls="growth-target-options">'
        +'</div><div id="growth-target-options" class="growth-target-options" role="listbox" aria-label="Подсказки" hidden></div>'
        +'<small data-target-status role="status"></small></div>';
}

const growthContactGoals=['Клик по email','Переход в мессенджер','Звонок','Заявка'];
function growthGoalList(mode){
    return [...(mode==='goal'?['Все обращения']:[]),'Скачивание документов',...growthContactGoals];
}
function growthTaskExample(mode,scope='all',goals=[]){
    if(mode==='traffic'){
        const target=scope==='pages'?'на выбранные страницы':scope==='keywords'?'по выбранным поисковым запросам':'на сайт';
        return 'Найди решения для увеличения целевого органического трафика '+target+'.'+(goals.length?' Для оценки качества трафика учти действия: '+goals.join(', ')+'.':'');
    }
    if(mode==='ux')return 'Проверь удобство '+(scope==='pages'?'выбранных страниц':'сайта')+', навигацию, понятность интерфейса и мобильные сценарии. Предложи проверяемые улучшения.';
    if(mode==='goal')return 'Найди точки роста конверсии '+(goals.length?'по действиям «'+goals.join('», «')+'»':'')+(scope==='pages'?' на выбранных страницах':' на сайте')+' и предложи решения для повышения её эффективности.';
    return '';
}
function goalPickerMarkup(mode,selected=[]){
    return '<div class="growth-goal-picker" data-goal-picker><div class="growth-selected-goals" data-goal-chips'+(selected.length?'':' hidden')+'>'
        +selected.map(goal=>'<span class="growth-target-chip">'+esc(goal)+'<button type="button" data-remove-goal="'+esc(goal)+'" aria-label="Убрать цель '+esc(goal)+'">×</button></span><input type="hidden" name="goals" value="'+esc(goal)+'">').join('')
        +'</div><div class="growth-available-goals">'+growthGoalList(mode).filter(goal=>!selected.includes(goal)).map(goal=>'<button type="button" data-pick-goal="'+esc(goal)+'"><span class="growth-goal-name">'+esc(goal)+'</span><span class="growth-goal-plus" aria-hidden="true">+</span>'+'</button>').join('')+'</div></div>';
}
function updateGrowthTask(form){
    if(form.dataset.taskEdited) return;
    const mode=form.dataset.growthStart;
    form.elements.task.value=growthTaskExample(mode,form.elements.scope?.value||'all',new FormData(form).getAll('goals'));
}
function pickGoal(picker,goal,remove){
    const form=picker.closest('form'),mode=form.dataset.growthStart;
    let selected=new FormData(form).getAll('goals');
    if(remove) selected=selected.filter(value=>value!==goal);
    else{
        if(goal==='Все обращения')selected=selected.filter(value=>!growthContactGoals.includes(value));
        else if(growthContactGoals.includes(goal))selected=selected.filter(value=>value!=='Все обращения');
        if(!selected.includes(goal))selected.push(goal);
    }
    const holder=document.createElement('div');holder.innerHTML=goalPickerMarkup(mode,selected);
    picker.replaceWith(holder.firstElementChild);
    const replacement=form.querySelector('[data-goal-picker]');
    [...replacement.querySelectorAll('button')].find(button=>button.dataset.removeGoal===goal||button.dataset.pickGoal===goal)?.focus();
    updateGrowthTask(form);
}
const growthMarketingTopics=[['positioning','Позиционирование предложения'],['advantages','Отраслевые и уникальные преимущества'],['special','Спецпредложения'],['terms','Условия работы'],['loyalty','Лояльность и повторные обращения']];
const growthMarketingSources=[['business','Профиль компании'],['site','Текущий сайт'],['competitors','Предложения конкурентов'],['materials','Материалы проекта']];
function growthMarketingForm(){
    const choices=(name,values,selected)=>'<div class="growth-goal-options">'+values.map(([id,label])=>'<label><input type="checkbox" name="'+name+'" value="'+id+'"'+(selected.includes(id)?' checked':'')+'><span>'+esc(label)+'</span></label>').join('')+'</div>';
    return '<form class="section-form vector-growth-form" data-growth-start="marketing" data-growth-marketing><fieldset class="growth-goals"><legend>Что хотите проработать?</legend>'
        +'<p class="research-note">Можно выбрать несколько направлений.</p>'+choices('topics',growthMarketingTopics,['positioning','advantages'])+'</fieldset>'
        +'<label>Предложение или сегмент <span class="research-note">Необязательно</span><input name="offer" maxlength="300" placeholder="Например, пожаротушение для спецтехники"></label>'
        +'<fieldset class="growth-goals"><legend>На чём основывать решения?</legend>'+choices('basis',growthMarketingSources,growthMarketingSources.map(([key])=>key))+'</fieldset>'
        +'<label>Опишите задачу своими словами <span class="research-note">Необязательно</span><textarea name="task" rows="3" maxlength="2000">Найди возможности усилить предложение для клиентов, сопоставь позиционирование с конкурентами и предложи проверяемые маркетинговые решения.</textarea></label>'
        +'<div><button class="btn primary" type="submit">Запустить исследование</button></div><p role="status" class="research-feedback"></p></form>';
}
function growthBriefForm(mode){
    if(mode==='marketing')return growthMarketingForm();
    const traffic=mode==='traffic';
    const conversion=mode==='goal';
    const goalFields=traffic||conversion?'<fieldset class="growth-goals"><legend>'
        +(conversion?'Какие конверсии хотите повысить?':'Целевые действия')+'</legend>'
        +'<p class="research-note">'+(conversion?'Выберите одно или несколько действий. Оркестр оценит потенциал по выбранным действиям и охвату.'
            :'Необязательно. Выбранные действия помогут оценить полезность трафика.')+'</p>'
        +goalPickerMarkup(mode)+'</fieldset>':'';
    return '<form class="section-form vector-growth-form" data-growth-start="'+esc(mode)+'" data-growth-brief>'
        +(traffic||mode==='ux'?trafficScopeFields(mode):'')
        +goalFields+(conversion?trafficScopeFields(mode)+'<fieldset class="growth-goals"><legend>На чём основывать решения?</legend><p class="research-note">Выберите источники. Осмотр сайта на компьютере и телефоне доступен по выбору.</p><div class="growth-goal-options">'+[['site','Текущий сайт'],['metrika','Яндекс Метрика'],['competitors','Конкуренты']].map(([key,label])=>'<label><input type="checkbox" name="basis" value="'+key+'"'+(key==='competitors'?'':' checked')+'><span>'+esc(label)+'</span></label>').join('')+'</div></fieldset>':mode==='ux'?'<div class="growth-audit-required"><span aria-hidden="true">✓</span><span>Текущий сайт проверяется автоматически на компьютере и телефоне.</span></div>':'')+'<label>Опишите задачу своими словами <span class="research-note">Необязательно</span>'
        +'<textarea name="task" rows="3" maxlength="2000" placeholder="Что хотите изменить и что важно учесть?">'+esc(growthTaskExample(mode))+'</textarea></label>'
        +'<div><button class="btn primary" type="submit">Запустить исследование</button></div><p role="status" class="research-feedback"></p></form>';
}

function trafficPicker(form){
    if (!form.growthTargets) form.growthTargets={pages:[],keywords:[]};
    return form.querySelector('[data-target-picker]');
}

function targetScope(picker) {
    return picker.closest('form').elements.scope.value;
}
function selectedTargets(picker) {
    return picker.closest('form').growthTargets[targetScope(picker)]||[];
}
function targetChips(picker) {
    picker.querySelector('[data-target-chips]').innerHTML=selectedTargets(picker).map((item,i)=>
        '<span class="growth-target-chip">'+esc(item.label)+'<button type="button" data-remove-target="'+i+
        '" aria-label="Удалить '+esc(item.label)+'">×</button></span>').join('');
}
function targetClose(picker){
    const input=picker.querySelector('input');
    const list=picker.querySelector('[role=listbox]');
    list.hidden=true;
    input.setAttribute('aria-expanded','false');
    input.removeAttribute('aria-activedescendant');
}
function updateTrafficScope(form){
    const picker=trafficPicker(form);
    const scope=form.elements.scope.value;
    const input=picker.querySelector('input');
    picker.request=(picker.request||0)+1;
    clearTimeout(picker.timer);
    targetClose(picker);
    picker.hidden=scope==='all';
    input.value='';
    picker.querySelector('[data-target-status]').textContent='';
    if(!picker.hidden){
        const page=scope==='pages';
        picker.querySelector('[data-target-label]').textContent=page?'Выберите страницы или разделы':'Выберите поисковые запросы';
        input.placeholder=page?'Название услуги, продукции или URL':'Начните вводить поисковую фразу';
        targetChips(picker);
    }
}
function targetDemand(item) {
    const regions=new Map();
    for(const [key,value] of Object.entries(item.demand||{})){
        const [region,type]=key.split(' · ');
        if(!region||!['широкая','в кавычках'].includes(type))continue;
        if(!regions.has(region))regions.set(region,{});
        regions.get(region)[type]=value;
    }
    const names=[...regions.keys()].sort((a,b)=>a==='Москва'?-1:b==='Москва'?1:a.localeCompare(b,'ru'));
    const number=value=>value==null?'—':fmt(value);
    return (item.group?'<small>'+esc(item.group)+'</small>':'')
        +(names.length?'<span class="growth-demand">'+names.map(region=>{
            const values=regions.get(region);
            return '<span><b>'+esc(region)+'</b><span>Базовая <strong>'+number(values['широкая'])+'</strong></span>'
                +'<span>Фразовая <strong>'+number(values['в кавычках'])+'</strong></span></span>';
        }).join('')+'</span>':'<small>Нет данных о спросе</small>');
}
function targetOptions(picker,items){
    const input=picker.querySelector('input');
    const list=picker.querySelector('[role=listbox]');
    const selected=new Set(selectedTargets(picker).map(row=>row.value));
    const remaining=items.filter(row=>!selected.has(row.value));
    picker.options=remaining;
    picker.active=-1;
    if(!remaining.length){
        targetClose(picker);
        picker.querySelector('[data-target-status]').textContent=items.length?'Найденные варианты уже выбраны.':'Совпадений нет. Попробуйте уточнить поиск.';
        return;
    }
    picker.querySelector('[data-target-status]').textContent='';
    list.innerHTML=remaining.map((item,i)=>'<button type="button" role="option" aria-selected="false" tabindex="-1" id="growth-target-option-'+i
        +'" data-pick-target="'+i+'"><span class="growth-target-label">'+esc(item.label)+'</span>'
        +(item.demand?targetDemand(item):item.breadcrumb?'<small>'+esc(item.breadcrumb)+'</small>':item.detail&&item.detail!==item.label?'<small>'+esc(item.detail)+'</small>':'')+'</button>').join('');
    list.hidden=false;
    input.setAttribute('aria-expanded','true');
    input.removeAttribute('aria-activedescendant');
}
function targetSearch(picker){
    clearTimeout(picker.timer);
    const input=picker.querySelector('input');
    const query=input.value.trim();
    const status=picker.querySelector('[data-target-status]');
    const scope=targetScope(picker);
    const request=picker.request=(picker.request||0)+1;
    targetClose(picker);
    if(query.length<2){status.textContent='';return;}
    status.textContent='Ищем варианты…';
    picker.timer=setTimeout(async()=>{
        try {
            const result=await localAPI('vector/growth?target_kind='+scope+'&q='+encodeURIComponent(query));
            if(picker.isConnected&&picker.request===request) targetOptions(picker,result.items);
        } catch(error) {
            if(picker.isConnected&&picker.request===request) status.textContent=error.message;
        }
    },180);
}
function pickTarget(picker,index){
    const targets=selectedTargets(picker);
    const option=picker.options?.[index];
    if(!option) return;
    if(targets.length>=10){
        picker.querySelector('[data-target-status]').textContent='Можно выбрать до десяти вариантов.';
        return;
    }
    if(!targets.some(item=>item.value===option.value)) targets.push(option);
    targetChips(picker);
    picker.request++;
    targetClose(picker);
    const input=picker.querySelector('input');
    input.value='';
    input.focus();
    picker.querySelector('[data-target-status]').textContent='';
}

document.addEventListener('change',event=>{
    if(event.target.matches('form[data-growth-brief] [name=scope]')){
        updateTrafficScope(event.target.form);updateGrowthTask(event.target.form);
    }
});
document.addEventListener('input',event=>{
    if(event.target.matches('#growth-target-search')) targetSearch(event.target.closest('[data-target-picker]'));
    if(event.target.matches('form[data-growth-brief] textarea[name=task]'))event.target.form.dataset.taskEdited='1';
});
document.addEventListener('click',event=>{
    const button=event.target.closest('[data-pick-goal],[data-remove-goal]');
    if(button)pickGoal(button.closest('[data-goal-picker]'),button.dataset.pickGoal||button.dataset.removeGoal,button.hasAttribute('data-remove-goal'));
});
document.addEventListener('focusout',event=>{
    const picker=event.target.closest('[data-target-picker]');
    if(picker&&event.relatedTarget&&!picker.contains(event.relatedTarget)){
        picker.request=(picker.request||0)+1;
        targetClose(picker);
    }
});
document.addEventListener('keydown',event=>{
    if(!event.target.matches('#growth-target-search')) return;
    const picker=event.target.closest('[data-target-picker]');
    const list=picker.querySelector('[role=listbox]');
    if(event.key==='Escape'){
        event.preventDefault();
        picker.request++;
        targetClose(picker);
    }else if(!list.hidden&&['ArrowDown','ArrowUp','Enter'].includes(event.key)){
        event.preventDefault();
        if(event.key==='Enter'){pickTarget(picker,Math.max(0,picker.active));return;}
        const buttons=[...list.querySelectorAll('[role=option]')];
        picker.active=picker.active<0?(event.key==='ArrowDown'?0:buttons.length-1)
            :(picker.active+(event.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length;
        buttons.forEach((button,i)=>button.setAttribute('aria-selected',String(i===picker.active)));
        event.target.setAttribute('aria-activedescendant',buttons[picker.active].id);
        buttons[picker.active].scrollIntoView({block:'nearest'});
    }else if(event.key==='Enter'){
        event.preventDefault();
    }
});
document.addEventListener('click',event=>{
    const button=event.target.closest('[data-pick-target],[data-remove-target]');
    if(!button) {
        for(const picker of document.querySelectorAll('[data-target-picker]')){
            if(!picker.contains(event.target)){picker.request=(picker.request||0)+1;targetClose(picker);}
        }
        return;
    }
    const picker=button.closest('[data-target-picker]');
    if(button.hasAttribute('data-pick-target')) pickTarget(picker,Number(button.dataset.pickTarget));
    else {
        selectedTargets(picker).splice(Number(button.dataset.removeTarget),1);
        targetChips(picker);
        picker.querySelector('input').focus();
    }
});

function vectorGrowthForm(mode='discovery',preset='') {
    if(project().vectorLive&&Object.hasOwn(growthDirections,mode)) return growthBriefForm(mode);
    return '<form class="section-form vector-growth-form" data-growth-start="'+esc(mode)+'">'
        +'<label>Запрос менеджера<textarea name="task" required rows="3" maxlength="3000" placeholder="Например, что улучшить на странице контактов, чтобы посетители быстрее находили нужного специалиста?">'
        +esc(preset)+'</textarea></label><div><button class="btn primary" type="submit">Начать исследование</button></div>'
        +'<p role="status" class="research-feedback"></p></form>';
}

function vectorGrowthHistory() {
    return '<div data-growth-list="research" aria-live="polite"></div>';
}

function vectorGrowthFeed() {
    return vectorCrumbMarkup([['SEO','#seo/overview']],'Рекомендации')
        +heading('SEO-аудит и рекомендации','Подборки обновляются по мере поступления выгрузок проекта.',typeof seoFlow==='function'?seoFlow('audit','',true):'')
        +'<div data-growth-list="seo" aria-live="polite"></div>';
}

function vectorGrowthPanel() {
    if(!query.get('id')){
        return heading('Результат исследования','Выберите исследование в истории.',vectorLink('К исследованиям','#research/home','btn primary'));
    }
    const option=pageRoute==='research/option'?(query.get('option')??'invalid'):'';
    return '<div data-growth-result="'+esc(query.get('id')||'')+'" data-growth-option="'+esc(option)+'" aria-live="polite"><p>Загружаем результат…</p></div>';
}

function growthListMarkup(data, mode) {
    const options=data.items.filter(item=>mode==='seo'?item.mode==='seo'&&!item.development:item.mode!=='seo'||item.development);
    const rows=mode==='seo'?options.filter((item,index)=>index===0||item.hasHypotheses):options;
    const card=item=>{
        const archived=item.visibility==='archived';
        const date=new Date(item.created);
        const meta=Number.isFinite(date.getTime())?'<time datetime="'+date.toISOString()+'">'+esc(researchDateFormatter.format(date))+'</time>':'';
        const label=item.brief?.developmentStage==='material'?(item.development==='publication'?'Черновик публикации':'ТЗ на страницу'):item.refinement?'Доработка · '+(item.source?.title||item.label):item.parent?'Дополнение · '+item.label:item.label;
        const task=item.refinement?.note||item.brief?.managerTask||growthResultContext(item);
        const management=mode==='seo'?'':researchMenu(
            '<a href="'+esc(growthHref(item.id))+'">Открыть</a><button type="button" data-growth-history-action="'+(archived?'restore':'archive')+'">'+(archived?'Восстановить':'В архив')+'</button>'
            +(item.state==='needs_input'&&!archived?'<button type="button" data-growth-history-action="retry">Повторить анализ</button>':'')
            +'<button type="button" class="growth-delete" data-growth-history-action="delete">Удалить из истории</button>',
            'Действия · '+label,'name="growth-history-menu" data-growth-history-id="'+esc(item.id)+'"');
        return '<article class="research-history-row growth-history-row"><div class="growth-history-copy"><h3>'
            +vectorLink(label,growthHref(item.id),'vector-heading-link')+'</h3><p>'+esc(task.length>300?task.slice(0,297)+'…':task)+'</p>'+meta+'</div>'
            +'<div class="growth-history-meta"><span class="research-status growth-history-status" data-state="'+esc(item.state)+'">'
            +esc(archived?'В архиве':growthStates[item.state])+'</span>'+management+'</div></article>';
    };
    const cards=rows.filter(item=>item.visibility!=='archived').map(card).join('');
    if(mode!=='seo'){
        const archived=rows.filter(item=>item.visibility==='archived');
        if(!cards&&!archived.length) return '';
        const archive=archived.length?'<details class="research-archive growth-archive"><summary class="btn">Архив ('+archived.length+') '
            +'<svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5"><path d="m4 6 4 4 4-4"/></svg></summary>'
            +'<div class="growth-history-list">'+archived.map(card).join('')+'</div></details>':'';
        return growthBlock('Последние запросы','<div class="growth-history-list">'+(cards||'<p class="research-note">В активной истории пока пусто.</p>')+'</div>'+archive);
    }
    const stats=data.seo?.counts;
    const counts=stats?'<ul class="vector-growth-stats"><li>Фразы <strong>'+fmt(stats.core||0)+'</strong></li>'
        +'<li>Замеры позиций <strong>'+fmt(stats.positions||0)+'</strong></li>'
        +'<li>Результаты выдачи <strong>'+fmt(stats.serp||0)+'</strong></li>'
        +'<li>Технические наблюдения <strong>'+fmt(stats.technical||0)+'</strong></li></ul>':'<p>Источники ещё загружаются.</p>';
    const errors=data.seo?.errors||[];
    return growthBlock('Источники',counts+(errors.length?'<details><summary>Часть файлов требует проверки · '
        +errors.length+'</summary><ul>'+errors.map(row=>'<li>'+esc(row.file)+' — '+esc(row.message)+'</li>').join('')+'</ul></details>':''))
        +growthBlock('Подборки',cards||'<p>Первая подборка появится после обработки SEO-данных проекта.</p>')
        +'<p>'+vectorLink('Семантика и назначения','#seo/semantics','btn')+' '+vectorLink('Снимки и конкуренты','#seo/competitors','btn')+'</p>';
}

function growthSourceLinks(ids,sources) {
    const selected=sources.filter(item=>(ids||[]).includes(item.id));
    if (!selected.length) return '';
    return '<ul class="vector-growth-evidence">'+selected.map(item=>'<li>'
        +'<details><summary>'+esc(item.label)+'</summary>'+growthEvidence(item.content,item.label)
        +(item.link?'<p>'+(/^https?:\/\//i.test(item.link)?'<a href="'+esc(item.link)+'" target="_blank" rel="noopener noreferrer">Открыть страницу ↗</a>':vectorLink('Открыть раздел',item.link))+'</p>':'')+'</details></li>').join('')+'</ul>';
}

function growthEvidence(content,label) {
    try {
        const data=JSON.parse(content);
        if(label.startsWith('Публикация · ')&&data.excerpt){
            return '<p>'+esc(data.publisher)+(data.year?' · '+esc(data.year):'')+(data.checked?' · Проверено '+esc(data.checked):'')+'</p><p>'+esc(data.excerpt)+'</p>';
        }
        if(Array.isArray(data.колонки)&&Array.isArray(data.строки)) {
            return '<p>'+esc((data.условия||[]).join(' · '))+'</p>'
                +vectorTable(data.колонки,data.строки.map(row=>row.map(value=>value??'—')),false,null,label)
                +(data.примечание?'<p>'+esc(data.примечание)+'</p>':'');
        }
        if(data.URL&&data.состояние&&Array.isArray(data.экраны)){
            const list=(title,rows,render)=>rows?.length?'<h4>'+esc(title)+'</h4><ul>'+rows.map(value=>'<li>'+esc(render(value))+'</li>').join('')+'</ul>':'';
            const screenMarkup=screen=>{
                const content=screen.причина?'<p>'+esc(screen.причина)+'</p>':'<p>Горизонтальное переполнение: '+(screen.горизонтальное_переполнение?'есть':'не обнаружено')+'. Видимые формы: '+(screen.формы||[]).length+'.</p>'
                    +list('Целевые действия на странице',screen.действия,action=>action.название+' · '+(action.на_первом_экране?'на первом экране':'вне первого экрана'))
                    +list('Формы и поля',screen.формы,form=>form.название+' · '+(form.на_первом_экране?'на первом экране':'вне первого экрана')+' · '+(form.поля||[]).map(field=>field.название+(field.обязательное?' (обязательное)':'')).join(', '))
                    +list('Заголовки',screen.заголовки,h=>h.уровень+' '+h.текст)
                    +list('Навигация',screen.навигация,value=>value)
                    +list('Закреплённые действия',screen.закреплённые_действия,value=>value);
                return '<details><summary>'+esc(screen.экран+' · '+screen.viewport+' · '+screen.состояние)+'</summary>'+content+'</details>';
            };
            return '<p><strong>'+esc(data.состояние)+'</strong> · '+esc(data.дата||'')+'</p>'+data.экраны.map(screenMarkup).join('')+'<p class="research-note">'+esc(data.ограничение||'')+'</p>';
        }
        if(data.URL&&data.состояние){return '<p><strong>'+esc(data.состояние)+'</strong> · '+esc(data.дата||'')+'</p><p>'+esc(data.заголовок||data.причина||'')+'</p>'+Object.entries(data).filter(([key,value])=>Array.isArray(value)&&value.length).map(([key,values])=>'<details><summary>'+esc(key)+'</summary><ul>'+values.map(value=>'<li>'+esc(typeof value==='string'?value:value.поля?('Форма: '+(value.id||'без названия')+' · '+value.поля.map(field=>(field.название||field.тип)+(field.обязательное?' (обязательное)':'')).join(', ')):JSON.stringify(value))+'</li>').join('')+'</ul></details>').join('')+'<p class="research-note">'+esc(data.ограничение||'')+'</p>'; }
        return '<pre>'+esc(JSON.stringify(data,null,2))+'</pre>';
    } catch { return '<p>'+esc(content)+'</p>'; }
}

function growthOptionLink(id,index){
    return '#research/option?id='+encodeURIComponent(id)+'&option='+index;
}

const growthFocusChoices=[['pages','Страницы входа'],['devices','Устройства'],['cities','География'],['channels','Источники трафика'],['ux','UX/UI сайта'],['competitors','Конкуренты'],['seo','Поиск и позиции'],['business','Паспорт проекта']];
const growthFocusName=key=>growthFocusChoices.find(([id])=>id===key)?.[1]||({site:'Сайт и конкуренты',metrika:'Трафик и конверсии'}[key]||key);
function growthRefineFields(){
    return '<label>Что доработать <textarea name="note" rows="3" maxlength="1500" placeholder="Например, учесть мобильных посетителей и ограничения бюджета"></textarea></label>'
        +'<fieldset class="growth-goals"><legend>Что ещё проанализировать</legend><p class="research-note">Выберите нужные разрезы или оставьте пустыми.</p><div class="growth-goal-options">'
        +growthFocusChoices.map(([key,label])=>'<label><input type="checkbox" name="focus" value="'+key+'"><span>'+esc(label)+'</span></label>').join('')+'</div></fieldset>';
}
function growthSegments(value){
    const text=String(value||'').trim();
    if(!text)return [];
    const segments=text.split(/\n+|(?<=[!?])\s+(?=[А-ЯЁA-Z])/u).map(line=>line.trim()).filter(Boolean);
    return segments;
}
function growthEscapePattern(value){return value.replace(/[.*+?^$(){}|[\]\\]/g,'\\$&');}
function growthCompetitorPattern(terms){
    return new RegExp('(?<![\\p{L}\\p{N}])(?:'+terms.map(growthEscapePattern).sort((a,b)=>b.length-a.length).join('|')+')(?![\\p{L}\\p{N}])','giu');
}
function growthRelevantRefs(references=[],basis=[],value=''){
    const selected=new Set(basis||[]),text=String(value||'');
    const chosen=references.filter(ref=>selected.has(ref.source));
    const named=references.filter(ref=>!selected.has(ref.source)&&ref.name&&growthCompetitorPattern([ref.name]).test(text));
    return [...chosen,...named];
}
function growthCompetitorLink(ref,label){
    return '<a class="growth-competitor-link" href="'+esc(ref.url)+'" target="_blank" rel="noopener noreferrer" title="'+esc(ref.title||ref.url)+'">'+esc(label)+'</a>';
}
function growthReferenceText(value,references=[],linked=null){
    const text=String(value??'');if(!references.length)return esc(text);
    const terms=new Map(),sourceUrls=new Map();
    for(const ref of references){
        for(const term of [ref.name,ref.url])if(term&&!terms.has(term.toLowerCase()))terms.set(term.toLowerCase(),ref);
        if(!sourceUrls.has(ref.source))sourceUrls.set(ref.source,new Set());
        sourceUrls.get(ref.source).add(ref.url);
    }
    for(const ref of references)if(ref.source&&sourceUrls.get(ref.source).size===1)terms.set(ref.source.toLowerCase(),ref);
    if(!terms.size)return esc(text);
    let at=0,html='';
    for(const match of text.matchAll(growthCompetitorPattern([...terms.keys()]))){
        const ref=terms.get(match[0].toLowerCase());
        linked?.add(ref.url);
        html+=esc(text.slice(at,match.index))+growthCompetitorLink(ref,match[0]);at=match.index+match[0].length;
    }
    return html+esc(text.slice(at));
}
function growthCompetitorLinks(references=[]){
    const unique=references.filter((ref,index)=>references.findIndex(other=>other.name.toLowerCase()===ref.name.toLowerCase()&&other.url===ref.url)===index);
    if(!unique.length)return '';
    return '<div class="growth-competitor-links"><span>Примеры конкурентов</span><ul>'+unique.map(ref=>{
        const multiple=unique.filter(other=>other.name===ref.name).length>1;
        return '<li>'+growthCompetitorLink(ref,ref.name+(multiple&&ref.title?' · '+ref.title:'')+' ↗')+'</li>';
    }).join('')+'</ul></div>';
}
function growthFormatted(value,references=[],linked=null){
    const lines=growthSegments(value);
    return lines.length>1?'<ul class="growth-readable-list">'+lines.map(line=>'<li>'+growthReferenceText(line.replace(/^[-•]\s+/u,''),references,linked)+'</li>').join('')+'</ul>'
        :'<p>'+growthReferenceText(lines[0]||'',references,linked)+'</p>';
}
function growthSteps(steps,references=[]){
    return steps?.length>1?'<ol class="growth-implementation-steps">'+steps.map(step=>'<li>'+growthReferenceText(step,references)+'</li>').join('')+'</ol>':'';
}
function growthRelatedHref(entry){
    if(entry.kind==='decision')return '#work/decision?id='+encodeURIComponent(entry.id);
    return Number.isInteger(entry.index)?growthOptionLink(entry.id,entry.index):growthHref(entry.id);
}
function growthRelationsMarkup(relations,index=null){
    if(!relations)return '';
    const children=(relations.children||[]).filter(child=>index===null||child.sourceIndex===index);
    const links=[];
    if(relations.decisionParent)links.push(['Исходное решение',relations.decisionParent]);
    for(const child of relations.decisionChildren||[])links.push(['Самостоятельное связанное решение',child]);
    if(relations.origin)links.push(['Исходный вариант',relations.origin]);
    if(relations.source)links.push(['Источник запроса',relations.source]);
    if(relations.previous)links.push(['Запрос, который дополнен',relations.previous]);
    for(const child of children)links.push([child.kind==='refinement'?'Доработанный вариант':'Дополнительное исследование',child]);
    if(!links.length)return '';
    return '<section class="panel growth-relations"><h2>Связанные исследования и решения</h2><ul>'+links.map(([kind,entry])=>'<li><div><span class="growth-relation-type">'+esc(kind)+'</span>'
        +vectorLink(entry.title,growthRelatedHref(entry),'vector-heading-link')+'</div><div class="growth-relation-meta">'+(entry.state?'<span class="research-status">'+esc(growthStates[entry.state]||entry.state)+'</span>':'')
        +(entry.decision?vectorLink('Решение в банке','#work/decision?id='+encodeURIComponent(entry.decision),'text-link'):'')+'</div></li>').join('')+'</ul></section>';
}
function growthRefinementContext(item){
    const ref=item.refinement;if(!ref)return '';
    const notes=ref.note?'<p>'+esc(ref.note)+'</p>':'';
    const focus=ref.focus?.length?'<div class="growth-focus-tags">'+ref.focus.map(key=>'<span>'+esc(growthFocusName(key))+'</span>').join('')+'</div>':'';
        return growthBlock('Запрос на доработку',notes+focus+(item.state==='ready'?'<details class="growth-result-details"><summary>Что было проверено · '+(item.sources||[]).length+' источников</summary>'
        +'<p class="research-note">Список переданных данных. Фактический осмотр страницы подтверждается только прочитанным HTML или наблюдением интерфейса.</p>'
        +growthSourceLinks((item.sources||[]).map(source=>source.id),item.sources)+'</details>':''));
}
function growthProgress(label,detail){return '<div class="growth-progress" role="status" aria-live="polite"><span class="growth-spinner" aria-hidden="true"></span><div><strong>'+esc(label)+'</strong><p>'+esc(detail)+'</p></div></div>';}
function growthOptionMarkup(item,index){
    if(item.state!=='ready')return growthResultMarkup(item);
    const idea=item.result?.hypotheses?.[index];
    if(!idea)return growthResultMarkup(item);
    const saved=item.saved[String(index)];
    const decision=project().decisions.find(d=>d.id===saved);
    const refs=growthRelevantRefs(item.competitorReferences,idea.basis,[idea.change,idea.why,idea.effect,idea.measure,...(idea.steps||[])].join(' '));
    const linked=new Set(),change=growthFormatted(idea.change,refs,linked);
    const actions='<div class="growth-option-actions">'+(saved?vectorLink('Открыть решение','#work/decision?id='+encodeURIComponent(saved),'btn growth-single-line')
        :'<button type="button" class="btn primary" data-growth-action="save" data-growth-index="'+index+'">Сохранить в банк решений</button>'
        +'<button type="button" class="btn" data-growth-quick-plan="'+index+'" data-title="'+esc(idea.title)+'">Поставить в план</button>')
        +'<p class="research-feedback" role="status"></p></div>';
    return (item.refinement?growthBack('К исходному варианту',growthOptionLink(item.refinement.study,item.refinement.index)):growthBack('К результатам исследования',growthHref(item.id)))
        +heading(idea.title,idea.category)+growthRefinementContext(item)
        +(item.refinement?'<p>'+vectorLink('Выводы доработки',growthHref(item.id),'vector-heading-link')+'</p>':'')
        +growthBlock('Что меняем',change+growthCompetitorLinks(refs.filter(ref=>!linked.has(ref.url))))
        +(idea.steps?.length>1?growthBlock('Этапы реализации',growthSteps(idea.steps,refs)):'')
        +growthBlock('На что повлияет',growthFormatted(idea.effect||idea.why,refs)
            +(idea.searchMechanism?'<h3>Как это увеличит поисковый трафик</h3>'+growthFormatted(idea.searchMechanism,refs):'')
            +(idea.effect?'<details class="growth-result-details"><summary>Основания и источники</summary>'+growthFormatted(idea.why,refs)+growthSourceLinks(idea.basis,item.sources)+'</details>':'<details class="growth-result-details"><summary>Источники</summary>'+growthSourceLinks(idea.basis,item.sources)+'</details>'))
        +growthBlock('Как проверим',(idea.primaryKpi?'<p class="growth-primary-kpi"><strong>Основной KPI</strong> '+esc(idea.primaryKpi)+'</p>':'')
            +growthFormatted(idea.measure,refs)+'<h3>Горизонт и прогноз</h3>'+paForecastSummary(idea.forecastRange||{},idea.forecast||'Ожидаемое направление и срок уточняются в проработке.'))
        +(saved?growthBlock('Работа с решением','<p>'+esc(decision?.workflowStatus||'Сохранено в банке')+'</p>')
            :growthBlock('Доработка варианта','<p>Опишите доработку. Qwen проверит доступные данные и подготовит обновлённый вариант.</p>'
                +'<details class="growth-refine"><summary class="btn">Доработать вариант</summary><form class="section-form" data-growth-refine-option="'+index+'">'+growthRefineFields()
                +'<div><button class="btn primary" type="submit">Доработать вариант</button></div><p role="status" class="research-feedback"></p></form></details>'))
        +growthRelationsMarkup(item.relations,index)+actions;
}

function growthBack(label,href){
    return '<a class="growth-back" href="'+esc(href)+'"><span aria-hidden="true">←</span> '+esc(label)+'</a>';
}

function growthSupplement(item){
    return '<form class="section-form growth-supplement" data-growth-upload>'
        +'<h3>Добавить данные</h3><p>Приложите нужный срез Метрики, Вебмастера, Топвизора или обезличенную выгрузку CRM. Дополнение запустит новую версию исследования.</p>'
        +'<label>Выгрузка до 1 МБ <input name="file" type="file" required accept=".csv,.tsv,.xlsx,.txt,.md"></label>'
        +'<div><button class="btn" type="submit">Добавить и запустить анализ</button></div><p class="research-feedback" role="status"></p></form>'
        +(item.attachments?.length?'<p class="research-note">Дополнения · '+esc(item.attachments.join(', '))+'</p>':'');
}
function growthResultContext(item){
    const brief=item.brief||{},goals=brief.goals?.length?brief.goals:brief.goal?[brief.goal]:[];
    if(item.mode==='marketing')return [brief.offer,...(brief.topics||[]).map(key=>growthMarketingTopics.find(([id])=>id===key)?.[1])].filter(Boolean).join(' · ')||'Маркетинговое исследование';
    if(item.mode==='traffic'||item.mode==='ux'){
        const scope=brief.scope||(brief.page?'pages':brief.keyword?'keywords':'all');
        const count=brief.targets?.length||String(scope==='pages'?brief.page||'':brief.keyword||'').split(';').filter(value=>value.trim()).length;
        let coverage=scope==='pages'?'По выбранным страницам'+(count?' ('+count+')':''):scope==='keywords'?'По выбранным запросам'+(count?' ('+count+')':''):'По сайту в целом';
        const labels=(brief.targetLabels||[]).filter(label=>label&&!/^[/]|^https?:/i.test(label));
        if(scope!=='all'&&labels.length===count&&labels.join(', ').length<=120)coverage+=' — '+labels.join(', ');
        return [coverage,item.mode==='ux'?'Удобство сайта':'Органический поиск',...(goals.length?['Целевые действия — '+goals.join(', ')]:[])].join(' · ');
    }
    return item.mode==='goal'?(goals.length?'Целевые действия — '+goals.join(', '):'Конверсия сайта'):item.task;
}

function growthLegacyDeviceEvidence(item){
    if(!/устройств|смартфон|ПК|мобильн/i.test(item.result?.summary||''))return '';
    const notes=[];
    for(const source of item.sources||[]){
        if(!/Целевое действие · .* · Устройства$/.test(source.label))continue;
        try{const data=JSON.parse(source.content);const columns=data.колонки||[],rows=data.строки||[];
            const devices=rows.filter(row=>/ПК|смартфон|планшет/i.test(row[0]));if(!devices.length)continue;
            const lines=columns.map((label,i)=>/Достижения цели/i.test(label)?'<li>'+esc(label)+': '+devices.map(row=>esc(row[0])+' — '+esc(String(row[i]??'нет строки'))).join(', ')+'</li>':'').filter(Boolean);
            if(lines.length)notes.push('<div class="growth-legacy-evidence"><strong>'+esc(source.label)+'</strong><p>'+esc((data.условия||[])[0]||'')+' · Общий срез сайта. '+esc((data.условия||[]).find(value=>value.startsWith('Фильтры:'))||'')+'</p><ul>'+lines.join('')+'</ul><p class="research-note">Это достижения отдельных целей. Они могут пересекаться, число уникальных обращений не установлено.</p></div>');
        }catch{}
    }
    return notes.length?'<h3>Данные по устройствам</h3>'+notes.join(''):'';
}
function growthCurrentAudit(sources){
    const source=(sources||[]).find(item=>item.label==='Аудит текущего сайта · охват');if(!source)return '';
    try{const data=JSON.parse(source.content);const pages=data.страницы||[];
        return '<details class="growth-result-details growth-audit-evidence"><summary>Проверенные страницы сайта · '+pages.length+'</summary><p class="research-note">'+esc(data.охват||'')+' · Страниц: '+pages.length+'</p><div class="growth-audit-pages">'+pages.map(page=>'<article><a class="vector-heading-link" href="'+esc(page.URL)+'" target="_blank" rel="noopener noreferrer">'+esc(page.название)+' ↗</a><p>'+esc(page.HTML)+' · '+esc(page.браузер)+'</p><small>'+esc(String(page.дата||'').slice(0,10))+'</small></article>').join('')+'</div>'
            +(data['URL без сопоставления']?.length?'<p class="growth-job-error">Не удалось сопоставить: '+esc(data['URL без сопоставления'].join(', '))+'</p>':'')
            +'<details class="growth-result-details"><summary>Доказательства осмотра</summary>'+growthSourceLinks(sources.filter(x=>x.label.startsWith('HTML сайта · ')||x.label.startsWith('Браузер сайта · ')).map(x=>x.id),sources)+'</details><p class="research-note">'+esc(data.ограничение||'')+'</p></details>';
    }catch{return '';}
}
function growthResearchModel(result){
    if(!result.model&&!result.node)return '';
    const node=result.node==='backup'?'Резервный сервер':result.node==='primary'?'Основной сервер':'';
    const config=LIVE?.status?.vectorAI;
    const configured=result.node==='backup'?config?.backupModel:config?.model;
    return '<p class="research-note">'+esc(result.model?'Модель: '+result.model:configured?'Текущая модель сервера: '+configured:'Модель не записана в результате')+(node?' · '+esc(node):'')+'</p>';
}
function growthPublication(article,study,index) {
    const inline=text=>esc(text).replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>')
        .replace(/\[([^\]]+)\]\((https?:\/\/[^\s()]+)\)|(https?:\/\/[^\s<]+)/gi,
            (_,label,link,url)=>'<a href="'+(link||url)+'" target="_blank" rel="noopener noreferrer">'+(label||url)+'</a>');
    const parts=[];
    let list=[];
    function flushList(){
        if(list.length)parts.push('<ul>'+list.join('')+'</ul>');
        list=[];
    }
    for(const block of article.blocks){
        const text=inline(block.text);
        if(block.kind==='Список'){list.push('<li>'+text+'</li>');continue;}
        flushList();
        if(/^H[2-6]$/.test(block.kind)){
            const tag=block.kind.toLowerCase();
            parts.push('<'+tag+'><small aria-hidden="true">'+block.kind+'</small>'+text+'</'+tag+'>');
        }else parts.push('<p>'+text+'</p>');
    }
    flushList();
    const url='/api/vector/seo/publication?'+new URLSearchParams({study,index});
    return '<div class="growth-publication"><div class="growth-publication-head"><h2>Текст публикации</h2>'
        +(article.blocks.length?'<a class="btn small" href="'+esc(url)+'" download>Скачать SEO-ТЗ · DOCX</a>':'<span>В черновике пока нет текста</span>')+'</div>'
        +'<article class="growth-publication-text"><h1><small aria-hidden="true">H1</small>'+esc(article.h1)+'</h1>'
        +parts.join('')+'</article><details class="growth-result-details"><summary>Сниппет и микроразметка</summary>'
        +'<dl><dt>Title</dt><dd>'+esc(article.title)+'</dd><dt>Description</dt><dd>'+esc(article.description)+'</dd></dl>'
        +'<h3>JSON-LD</h3><pre>'+esc(article.schema)+'</pre></details></div>';
}

function growthDevelopmentResult(item) {
    const {result,brief,sources}=item;
    const publication=item.development==='publication';
    const ideas=brief.developmentStage==='ideas';
    const options=ideas?result.ideas:result.hypotheses;
    const cards=options.map((idea,index)=>{
        const id=item.saved[String(index)];
        const action=ideas?'<form data-development-choice="'+index+'"><label>Уточнение · необязательно<textarea name="note" rows="2" maxlength="1500" placeholder="Что учесть при подготовке?"></textarea></label>'
            +'<button class="btn primary" type="submit">'+(publication?'Сгенерировать публикацию':'Подготовить ТЗ')+'</button><p role="status"></p></form>'
            :id?vectorLink('Открыть решение и материалы','#work/decision?id='+encodeURIComponent(id)+'&study='+encodeURIComponent(item.id),'btn')
            :'<button type="button" class="btn primary" data-growth-action="save" data-growth-index="'+index+'">В банк решений</button>';
        const info='<div class="seo-dev-description"><small>'+esc(idea.format)+'</small>'
            +(ideas?'<h3>'+esc(idea.title)+'</h3>':'')+(idea.path?'<code>'+esc(idea.path)+'</code>':'')
            +'<p>'+esc(idea.change)+'</p></div>';
        const details='<details class="growth-result-details"><summary>Подробнее</summary><div class="seo-dev-details">'
            +'<p><strong>Обоснование</strong> '+esc(idea.why)+'</p><p><strong>Выгода</strong> '+esc(idea.effect)+'</p>'
            +'<p><strong>Как проверим</strong> '+esc(idea.measure)+'</p>'
            +'<details><summary>Источники · '+idea.basis.length+'</summary>'+growthSourceLinks(idea.basis,sources)+'</details>'
            +(ideas?'<div class="research-actions">'+action+'</div>':'')+'</div></details>';
        const material=idea.article?growthPublication(idea.article,item.id,index)
            :idea.draft?'<div class="vector-ai-output">'+esc(idea.draft)+'</div>':'';
        return '<article class="growth-option-card seo-dev-option">'+info+material+details
            +(ideas?'':'<div class="research-actions">'+action+'</div>')+'<p role="status" class="research-feedback"></p></article>';
    }).join('');
    const gaps=result.gaps?.length?'<details class="growth-result-details"><summary>Что нужно уточнить</summary><ul>'
        +result.gaps.map(gap=>'<li>'+esc(gap)+'</li>').join('')+'</ul></details>':'';
    const context=brief.method==='analysis'?'ИИ-решения':'По брифу';
    const publications=sources.filter(s=>s.type==='publication');
    const literature=publications.length?'<details class="growth-result-details"><summary>Найденные публикации · '+publications.length+'</summary>'
        +growthSourceLinks(publications.map(s=>s.id),publications)+'</details>':'<p class="research-note">Подходящих отраслевых публикаций не найдено.</p>';
    const note=[brief.task,brief.description,brief.clarification].filter(Boolean).map(t=>'<p>'+esc(t)+'</p>').join('');
    const analysis=growthBlock('Анализ', '<p>'+esc(result.summary)+'</p>'+literature+gaps
        +'<details class="growth-result-details"><summary>Условия и данные · '+context+'</summary>'+note
        +growthSourceLinks(sources.map(s=>s.id),sources)+'</details>');
    const content=publication&&!ideas?'<section class="panel research-panel"><div class="growth-option-list">'+cards+'</div></section>':growthBlock(ideas?(publication?'Темы публикаций':'Варианты расширения'):(publication?'Черновик публикации':'ТЗ на страницу'),
        '<div class="growth-option-list">'+cards+'</div>');
    return content+analysis+growthRelationsMarkup(item.relations);
}

document.addEventListener('submit',async event=>{
    const form=event.target;
    if(!form.matches('[data-development-choice]'))return;
    event.preventDefault();
    const container=form.closest('[data-growth-result]');
    const buttons=container.querySelectorAll('[data-development-choice] button');
    const status=form.querySelector('[role=status]');
    buttons.forEach(button=>button.disabled=true);
    status.textContent='Готовим материал…';
    try{
        const response=await localAPI('vector/growth',{action:'development-choice',id:container.dataset.growthResult,
            index:Number(form.dataset.developmentChoice),note:form.elements.note.value});
        if(form.isConnected)location.hash=growthHref(response.id);
    }catch(error){status.textContent=error.message;}
    finally{buttons.forEach(button=>button.disabled=false);}
});

function growthResultMarkup(item) {
    const result=item.result||{};
    const origin=item.mode==='seo'&&!item.development?'#seo/opportunities':'#research/home';
    const title=item.refinement?'Доработка варианта':item.mode==='traffic'?'Рост поискового трафика':item.label;
    const context=item.result?.hypotheses?.some(idea=>idea.article)?'':growthResultContext(item);
    const body=growthBack(origin==='#seo/opportunities'?'К рекомендациям SEO':'К исследованиям',origin)
        +heading(title,item.refinement?'Дополнительная проверка выбранного варианта':context)+growthRefinementContext(item)
        +(item.state==='ready'?'':'<p role="status"><span class="research-status">'+esc(growthStates[item.state])+'</span></p>');
    if (item.state==='needs_input') {
        return body+growthRelationsMarkup(item.relations)+growthBlock('Анализ требует внимания','<p>'+esc(result.error)+'</p><div class="research-actions">'
            +'<button class="btn primary" type="button" data-growth-action="retry">Повторить анализ</button></div><p role="status" class="research-feedback"></p>');
    }
    if (item.state!=='ready') return body+growthRelationsMarkup(item.relations)+growthBlock('Идёт анализ',growthProgress(item.state==='queued'?'Запрос в очереди':'Qwen UM анализирует данные','Результат сохранится в истории. Можно перейти в другой раздел или обновить страницу.'));
    if(item.brief?.developmentStage)return body+growthDevelopmentResult(item);
    const canComplex=item.mode!=='seo'&&!item.refinement&&(result.hypotheses||[]).length>1;
    const cards=(result.hypotheses||[]).map((idea,index)=>{
        const refs=growthRelevantRefs(item.competitorReferences,idea.basis,[idea.change,idea.why,idea.effect,idea.measure].join(' '));
        if(item.mode!=='seo'){
            const savedDecision=project().decisions.find(d=>d.id===item.saved[String(index)]);
            return '<article class="growth-option-card">'+(canComplex&&!savedDecision?.batchId?'<label class="growth-complex-pick"><input type="checkbox" value="'+index+'" data-complex-pick aria-label="Выбрать вариант '+esc(idea.title)+'"> В группу</label>':'')+'<h3>'+vectorLink(idea.title,growthOptionLink(item.id,index),'vector-heading-link')
                +'</h3>'+growthFormatted(idea.change,refs)+(idea.effect?'<div class="growth-option-effect"><strong>Ожидаемый результат</strong> '+growthReferenceText(idea.effect,refs)+'</div>':'')
                +(item.saved[String(index)]?'<div class="growth-option-related">'+vectorLink('Решение в банке','#work/decision?id='+encodeURIComponent(item.saved[String(index)]),'text-link')+'</div>':'')
                +((item.relations?.children||[]).filter(child=>child.sourceIndex===index).map(child=>'<div class="growth-option-related">'+vectorLink('Доработка · '+child.title,growthRelatedHref(child),'text-link')+'</div>').join(''))+'</article>' ;
        }
        const id=item.saved[String(index)];
        const action=id?vectorLink('Открыть решение и материалы','#work/decision?id='+encodeURIComponent(id)+'&study='+encodeURIComponent(item.id),'btn')
            :'<button class="btn primary" type="button" data-growth-action="save" data-growth-index="'+index+'">В банк решений</button>';
        return '<article class="panel vector-growth-hypothesis"><p class="research-note">'+esc(idea.category)+'</p><h3>'+esc(idea.title)
            +'</h3><p>'+growthReferenceText(idea.change,refs)+'</p><p>'+growthReferenceText(idea.why,refs)+'</p><p><strong>Как проверим</strong> '+growthReferenceText(idea.measure,refs)+'</p>'
            +(idea.draft?'<details><summary>Черновик материала</summary><div class="vector-ai-output">'+esc(idea.draft)+'</div></details>':'')
            +growthSourceLinks(idea.basis,item.sources)+'<div class="research-actions">'+action+'</div><p role="status" class="research-feedback"></p></article>';
    }).join('');
    const layout='columns';
    const hasStructured=item.mode!=='seo'&&Array.isArray(result.findings)&&result.findings.length;
    const summaryRefs=growthRelevantRefs(item.competitorReferences,result.basis,result.summary);
    const legacyObservations=String(result.summary||'').trim().split(/\n+/).filter(Boolean).map(value=>'<p>'+growthReferenceText(value.replace(/^[-•]\s+/u,''),summaryRefs)+'</p>').join('');
    const legacyPairs=!hasStructured&&!Array.isArray(result.findings)&&item.mode!=='seo'&&(result.hypotheses||[]).length;
    const findingCard=(fact,meaning,action,forecast,ideaIndex=-1,refs=[])=>{
        const title=ideaIndex>=0?result.hypotheses[ideaIndex].title:'';
        const primary=meaning||fact;
        const links=growthRelevantRefs(item.competitorReferences,refs,[fact,meaning,action,forecast].join(' '));
        const detail=(meaning&&fact?'<div><strong>Фактические данные</strong>'+growthFormatted(fact,links)+'</div>':'')
            +(title&&action?'<div><strong>Что предлагается</strong>'+growthFormatted(action,links)+'</div>':'')
            +(forecast?'<div><strong>Прогноз</strong>'+growthFormatted(forecast,links)+'</div>':'')
            +(refs.length?'<details class="growth-result-details"><summary>Источники</summary>'+growthSourceLinks(refs,item.sources)+'</details>':'');
        return '<article class="growth-finding growth-finding-compact"><div><p class="growth-finding-fact">'+growthReferenceText(primary,links)+'</p></div>'
            +'<div class="growth-finding-right"><strong class="growth-finding-label">Решение</strong><div class="growth-finding-action">'
            +(title?vectorLink(title,growthOptionLink(item.id,ideaIndex),'vector-heading-link'):growthFormatted(action||'Нужна дополнительная проверка.',links))+'</div></div>'
            +(detail?'<details class="growth-finding-detail"><summary>Подробнее</summary><div class="growth-finding-detail-body">'+detail+'</div></details>':'')+'</article>';
    };
    const findings=hasStructured?result.findings.map(finding=>{
        const index=(result.hypotheses||[]).findIndex(idea=>idea.title===finding.solutionTitle);
        const idea=index>=0?result.hypotheses[index]:null;
        return findingCard(finding.fact,finding.meaning,idea?.change||finding.action,idea?.forecast||finding.forecast||idea?.effect,index,finding.basis||[]);
    }).join(''):legacyPairs?result.hypotheses.map((idea,index)=>findingCard(idea.why,'',idea.change,idea.forecast||idea.effect||idea.measure,index,idea.basis||[])).join('')
        :Array.isArray(result.findings)&&item.mode!=='seo'?'<p>Для содержательного вывода по этой цели нужны дополнительные данные.</p>':legacyObservations;
    const originalNotes=(legacyPairs||hasStructured)&&result.summary?'<details class="growth-result-details"><summary>Итоги исследования</summary><div class="growth-findings">'+legacyObservations+'</div>'+(legacyPairs?growthLegacyDeviceEvidence(item):'')+'</details>':'';
    const gaps=result.gaps||[];
    const gapBlock=(gaps.length||item.mode!=='seo')?'<details class="growth-result-details growth-result-gaps"><summary>Не хватает для полного исследования'+(gaps.length?' ('+gaps.length+')':'')+'</summary>'
        +(gaps.length?'<ul>'+gaps.map(value=>'<li>'+esc(value)+'</li>').join('')+'</ul>':'<p class="research-note">Недостающие данные не указаны. При необходимости можно дополнить исследование.</p>')
        +(item.mode==='seo'?'':growthSupplement(item))+'</details>':'';
    const suggested=result.complex;
    const complexControls=canComplex?'<div class="growth-complex-controls">'+(suggested?.indices?.length>1?'<div class="growth-complex-suggestion"><strong>Qwen предлагает объединить решения</strong><p>'+esc(suggested.title)+' — '+esc(suggested.reason)+'</p><button type="button" class="btn" data-complex-suggest="'+esc(JSON.stringify(suggested.indices))+'">Выбрать предложенные решения</button></div>':'')+'<div class="growth-work-actions"><button type="button" class="btn primary" data-complex-open disabled>Объединить решения</button><span data-complex-count>Выбрано 0</span></div><p class="research-note">Выберите несколько решений для общей цели. Каждый вариант можно сохранить отдельно.</p>'+(item.complexes||[]).map(group=>'<p>'+vectorLink(group.title,'#work/batch?id='+encodeURIComponent(group.id),'vector-heading-link')+'</p>').join('')+'</div>':'';
    return body+growthBlock('Выводы','<div class="growth-findings growth-findings-'+layout+'">'+findings+'</div>'+originalNotes
        +(result.basis?.length||result.model||result.node?'<details class="growth-result-details"><summary>Источники и модель'+(result.basis?.length?' ('+result.basis.length+')':'')+'</summary>'+growthResearchModel(result)+growthCurrentAudit(item.sources)+growthSourceLinks(result.basis||[],item.sources)+'</details>':'')+gapBlock)
        +growthRelationsMarkup(item.relations)
        +growthBlock(item.refinement?'Доработанный вариант':'Варианты развития',cards?'<div class="'+(item.mode==='seo'?'vector-widget-grid':'growth-option-list')+'">'+cards+'</div>'+complexControls
            :'<p>Недостаточно оснований, чтобы сформулировать проверяемую гипотезу.</p>');
}

async function growthRead(container) {
    const resultId=container.dataset.growthResult;
    const mode=container.dataset.growthList;
    try {
        const data=await localAPI('vector/growth'+(resultId?'?id='+encodeURIComponent(resultId):''));
        if (!container.isConnected) return;
        const option=container.dataset.growthOption;
        if(resultId)container.growthItem=data.item;
        container.innerHTML=resultId?(option?growthOptionMarkup(data.item,Number(option)):growthResultMarkup(data.item))
            :growthListMarkup(data,mode);
        if(resultId&&query.get('focus')==='plan'&&!container.dataset.planOpened){
            const quick=container.querySelector('[data-growth-quick-plan]');
            if(quick){
                container.dataset.planOpened='true';
                growthPlanDialog({action:'quick-plan',id:resultId,index:Number(quick.dataset.growthQuickPlan),title:quick.dataset.title});
            }
        }
        const active=resultId?['queued','running'].includes(data.item.state)
            : data.items.some(x=>(mode==='seo')===(x.mode==='seo')&&['queued','running'].includes(x.state));
        if (active||(mode==='seo'&&!data.seo?.counts)) setTimeout(()=>{if(container.isConnected)growthRead(container);},2200);
    } catch (error) {
        if (container.isConnected) container.textContent=error.message;
    }
}

const growthObserver=new MutationObserver(records=>{
    for(const record of records) for(const node of record.addedNodes) {
        if(!(node instanceof Element)) continue;
        if(node.matches('[data-growth-result],[data-growth-list]')) growthRead(node);
        for(const target of node.querySelectorAll('[data-growth-result],[data-growth-list]')) growthRead(target);
    }
});
growthObserver.observe($('#main'),{childList:true,subtree:true});

async function vectorGrowthStart(form,mode,task,sources={},title='',period='',brief) {
    const feedback=form.querySelector('.research-feedback[role="status"]');
    const btn=form.querySelector('button[type="submit"]');
    btn.disabled=true;
    feedback.textContent='Подбираем данные по запросу…';
    try {
        const {id}=await localAPI('vector/growth',{action:'start',mode,task,sources,title,period,brief});
        if(form.isConnected) goto(growthHref(id).slice(1));
    } catch(error) {
        if(form.isConnected) feedback.textContent=error.message;
    } finally { btn.disabled=false; }
}

document.addEventListener('submit',event=>{
    const form=event.target;
    if(!form.matches('[data-growth-start]')) return;
    event.preventDefault();
    const fields=new FormData(form);
    let brief=form.hasAttribute('data-growth-brief')
        ?Object.fromEntries(['page','keyword','goal'].map(name=>[name,fields.get(name)||''])):undefined;
    if(form.hasAttribute('data-growth-marketing')){
        brief={topics:fields.getAll('topics'),basis:fields.getAll('basis'),offer:fields.get('offer')||''};
        if(!brief.topics.length||!brief.basis.length){form.querySelector('.research-feedback').textContent='Выберите направления и источники исследования.';return;}
    }
    if(brief&&['traffic','goal'].includes(form.dataset.growthStart)){
        brief.goals=fields.getAll('goals');
        if(form.dataset.growthStart==='goal'&&!brief.goals.length){
            form.querySelector('[role="status"].research-feedback').textContent='Выберите хотя бы одно целевое действие.';
            form.querySelector('[data-pick-goal]')?.focus();
            return;
        }
    }
    if(brief&&form.dataset.growthStart==='goal'){
        brief.basis=[...new Set(fields.getAll('basis'))];
        if(!brief.basis.length){form.querySelector('[role=status].research-feedback').textContent='Выберите хотя бы один источник.';return;}
    }
    if(brief&&['traffic','goal','ux'].includes(form.dataset.growthStart)){
        const picker=trafficPicker(form);
        brief.scope=fields.get('scope');
        brief.targets=selectedTargets(picker).map(item=>item.value);
        brief.targetLabels=selectedTargets(picker).map(item=>item.label);
        if(brief.scope!=='all'&&!brief.targets.length){
            form.querySelector('[role="status"].research-feedback').textContent='Выберите минимум один вариант в подсказках.';
            picker.querySelector('input').focus();
            return;
        }
    }
    vectorGrowthStart(form,form.dataset.growthStart,form.elements.task.value,{},'', '',brief);
});

document.addEventListener('submit',async event=>{
    const form=event.target;
    if(!form.matches('[data-growth-upload]')) return;
    event.preventDefault();
    const file=form.elements.file.files[0];
    const status=form.querySelector('[role="status"]');
    const button=form.querySelector('button');
    if(!file||file.size>1048576){
        status.textContent='Выберите выгрузку до 1 МБ.';
        return;
    }
    button.disabled=true;
    status.textContent='Открываем новую версию исследования…';
    try {
        const content=await new Promise((resolve,reject)=>{
            const reader=new FileReader();
            reader.onload=()=>resolve(reader.result.split(',')[1]);
            reader.onerror=()=>reject(new Error('Файл недоступен.'));
            reader.readAsDataURL(file);
        });
        const {id}=await localAPI('vector/growth',{action:'supplement',id:form.closest('[data-growth-result]').dataset.growthResult,
            name:file.name,content});
        if(form.isConnected) goto(growthHref(id).slice(1));
    } catch (error) {
        status.textContent=error.message;
    } finally {
        button.disabled=false;
    }
});

document.addEventListener('click',async event=>{
    const button=event.target.closest('[data-growth-action]');
    if(!button) return;
    const container=button.closest('[data-growth-result]');
    const feedback=(button.closest('.growth-option-actions,.vector-growth-hypothesis,.vector-growth-block')||container).querySelector('.research-feedback');
    button.disabled=true;
    feedback.textContent=button.dataset.growthAction==='concept'?'Готовим концепт…':'Сохраняем…';
    try {
        const result=await localAPI('vector/growth',{action:button.dataset.growthAction,id:container.dataset.growthResult,
            index:Number(button.dataset.growthIndex),note:undefined});
        if(result.decision) await reloadLive(false);
        if(container.isConnected) await growthRead(container);
    } catch(error) {
        if(container.isConnected) feedback.textContent=error.message;
    } finally { button.disabled=false; }
});

document.addEventListener('click',async event=>{
    const button=event.target.closest('[data-growth-history-action]');
    if(!button) return;
    const menu=button.closest('[data-growth-history-id]');
    const container=button.closest('[data-growth-list]');
    const action=button.dataset.growthHistoryAction;
    if(action==='delete'&&!confirm('Удалить запрос из истории? Его связанные решения останутся доступны.')) return;
    button.disabled=true;
    try{
        const archiveOpen=Boolean(container.querySelector('.growth-archive[open]'));
        await localAPI('vector/growth',{action,id:menu.dataset.growthHistoryId});
        if(container.isConnected){
            await growthRead(container);
            if(archiveOpen&&container.querySelector('.growth-archive')) container.querySelector('.growth-archive').open=true;
        }
        await reloadLive(false);
    }catch(error){toast(error.message);}
    finally{button.disabled=false;}
});

function growthConceptText(body){
    const blocks=[];let current={title:'Концепция',lines:[]};
    for(const line of String(body||'').split('\n')){const heading=line.match(/^#{1,6}\s+(.+)$/);if(heading){if(current.lines.some(x=>x.trim()))blocks.push(current);current={title:heading[1].replace(/^\d+\.\s*/,''),lines:[]};}else current.lines.push(line);}
    if(current.lines.some(x=>x.trim()))blocks.push(current);
    const duplicate=/^(цель|аудитория|предложенное изменение|ожидаемый эффект|kpi|основания)$/i;
    const content=block=>{let html='';const lines=block.lines.filter(line=>line.trim());
        for(let i=0;i<lines.length;i++){
            const line=lines[i].trim();if(/^[-*_]{3,}$/.test(line))continue;
            if(line.startsWith('|')&&/^[| :\-]+$/.test(lines[i+1]?.trim()||'')&&lines[i+1].includes('-')){
                const split=row=>row.trim().replace(/^\||\|$/g,'').split('|').map(cell=>cell.trim().replace(/\*\*/g,''));const headers=split(line),rows=[];i++;
                while(lines[i+1]?.trim().startsWith('|'))rows.push(split(lines[++i]));
                if(rows.every(row=>row.length===headers.length)){html+=vectorTable(headers,rows,false,null,block.title);continue;}
                html+=rows.map(row=>'<p>'+esc(row.join(' · '))+'</p>').join('');continue;
            }
            html+='<p>'+esc(line).replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>').replace(/`([^`]+)`/g,'$1')+'</p>';
        }return html;};
    const render=block=>'<details class="growth-concept-detail"><summary>'+esc(block.title)+'</summary><div class="growth-concept-text">'+content(block)+'</div></details>';
    const main=blocks.filter(block=>!duplicate.test(block.title));const context=blocks.filter(block=>duplicate.test(block.title));
    return main.map(render).join('')+(context.length?'<details class="growth-concept-detail"><summary>Дополнительный контекст</summary>'+context.map(render).join('')+'</details>':'');
}
function growthMaterialFile(id,material,label,format){
    if(!material)return '';
    return '<a class="growth-concept-file" href="/api/material-file?kind=decision&id='+encodeURIComponent(id)+'&material='+encodeURIComponent(material)+'"><span class="growth-file-format">'+format+'</span><span><strong>'+esc(label)+'</strong><small>Скачать документ</small></span><span aria-hidden="true">↓</span></a>';
}
function growthVisualPreview(concept,id){
    return '<article class="growth-concept-preview growth-visual-preview"><div class="growth-concept-header"><h3>'+esc(concept.title)+'</h3><span class="research-status">'+esc(concept.stale?'Требует обновления':concept.reviewed?'Принят':'Готов к просмотру')+'</span></div><p>'+esc(concept.summary)+'</p>'
        +'<div class="growth-prototype-tools"><div class="pa-layout-switch" aria-label="Размер экрана"><button type="button" data-prototype-device="desktop" aria-pressed="true">Компьютер</button><button type="button" data-prototype-device="mobile" aria-pressed="false">Телефон</button></div><small>Интерактивный прототип</small></div>'
        +'<div class="growth-prototype-viewport" data-prototype-viewport data-device="desktop"><iframe title="Дизайн-концепт предлагаемого изменения" sandbox="" srcdoc="'+esc(concept.html)+'"></iframe></div>'
        +'<div class="growth-material-files">'+growthMaterialFile(id,concept.materialId,'HTML-прототип','HTML')+growthMaterialFile(id,concept.pdfId,'Визуальный концепт','PDF')+'</div>'
        +(concept.limits?.length||concept.basis?.length?'<details class="growth-concept-detail"><summary>Основания и ограничения</summary>'+(concept.basis?.length?'<ul>'+concept.basis.map(value=>'<li>'+esc(value)+'</li>').join('')+'</ul>':'')+(concept.limits?.length?'<p>'+esc(concept.limits.join(' · '))+'</p>':'')+'</details>':'')+'</article>';
}
function growthSpecPreview(spec,id){
    return '<article class="growth-concept-preview"><div class="growth-concept-header"><h3>'+esc(spec.title)+'</h3><span class="research-status">'+esc(spec.stale?'Требует обновления':spec.reviewed?'Принято':'Готово к просмотру')+'</span></div>'
        +growthMaterialFile(id,spec.materialId,'Техническое задание','PDF')+growthConceptText(spec.body)
        +(spec.limits?.length?'<details class="growth-concept-detail"><summary>Ограничения</summary><ul>'+spec.limits.map(value=>'<li>'+esc(value)+'</li>').join('')+'</ul></details>':'')+'</article>';
}
function growthMaterialForm(kind,material){
    const spec=kind==='spec';return '<form class="section-form growth-concept-form" data-growth-work-action="'+(spec?'decision-spec':'decision-concept')+'"'+(material?' data-regenerate':'')+'>'
        +(material?'<label>Что доработать <span class="research-note">Необязательно</span><textarea rows="3" name="note" maxlength="900" placeholder="Опишите, что нужно изменить в '+(spec?'ТЗ':'концепте')+'"></textarea></label>'
            :'<details class="growth-concept-detail"><summary>Дополнительные пожелания · необязательно</summary><label>Пожелания<textarea rows="2" name="note" maxlength="900" placeholder="Уточните, что важно учесть"></textarea></label></details>')
        +'<div class="growth-work-actions">'+(material&&!material.stale&&!material.reviewed?'<button type="button" class="btn primary" data-growth-work-button="decision-review" data-material-kind="'+kind+'" data-draft="'+esc(material.id)+'">Принять</button>':'')
        +'<button class="btn '+(material?'':'primary')+'" type="submit">'+(material?'Доработать':spec?'Сформировать ТЗ':'Разработать концепт')+'</button></div><p role="status" class="research-feedback"></p></form>';
}
function growthFitPrototype(viewport){
    const frame=viewport.querySelector('iframe');if(!frame)return;
    const width=viewport.dataset.device==='mobile'?390:1280,height=viewport.dataset.device==='mobile'?844:800;
    const scale=Math.min(1,viewport.clientWidth/width);frame.style.width=width+'px';frame.style.height=height+'px';frame.style.transform='scale('+scale+')';viewport.style.height=Math.round(height*scale)+'px';
}
const growthPreviewObserver=new ResizeObserver(entries=>entries.forEach(entry=>{if(entry.target.isConnected)growthFitPrototype(entry.target);else growthPreviewObserver.unobserve(entry.target);}));
document.addEventListener('click',event=>{
    const button=event.target.closest('[data-prototype-device]');if(!button)return;
    const preview=button.closest('.growth-visual-preview'),viewport=preview.querySelector('[data-prototype-viewport]');
    viewport.dataset.device=button.dataset.prototypeDevice;for(const choice of preview.querySelectorAll('[data-prototype-device]'))choice.setAttribute('aria-pressed',String(choice===button));growthFitPrototype(viewport);
});
function growthWorkMarkup(data,id){
    const draft=data.refinement,concept=data.concept,spec=data.spec,working=data.stage==='На проработке',job=data.job||{},busy=job.state==='running',canGenerate=!!data.canGenerateMaterials&&!busy;
    const refining=busy&&job.action==='decision-refine',generating=busy&&job.action==='decision-concept',writingSpec=busy&&job.action==='decision-spec';
    const sources=draft?.sources||[],idea=draft?.result?.hypotheses?.[0],pending=draft&&idea&&!draft.applied&&!draft.stale&&!draft.branchDecision,independent=draft?.result?.relationship?.kind==='independent';
    const draftRefs=growthRelevantRefs(draft?.competitorReferences,idea?.basis,[draft?.result?.summary,idea?.change,idea?.why,idea?.effect].join(' '));
    const pageLinks=data.pages?.length?'<section class="panel growth-related-pages"><h2>Страницы решения</h2>'+data.pages.map(page=>'<a href="https://vector.example'+esc(page.value)+'" target="_blank" rel="noopener noreferrer"><strong>'+esc(page.label)+'</strong><small>'+esc(page.breadcrumb||page.detail)+' ↗</small></a>').join('')+'</section>':'';
    const refineForm=working&&!busy?'<details class="growth-refine"><summary class="btn">Доработать решение</summary><form class="section-form" data-growth-work-action="decision-refine">'+growthRefineFields()+'<div><button class="btn primary" type="submit">Запустить доработку</button></div><p role="status" class="research-feedback"></p></form></details>':'';
    const errorFor=action=>job.state==='error'&&job.action===action?'<p class="growth-job-error" role="alert">'+esc(job.error)+'</p>':'';
    const refinement=working?'<section class="panel growth-work-section"><h2>Доработка решения</h2>'
        +(refining?growthProgress('Qwen UM дорабатывает решение','Генерация продолжается в фоне. Можно перейти в другой раздел.'):'')+errorFor('decision-refine')
        +(draft&&idea?'<article class="growth-refinement-result"><h3>'+esc(draft.branchDecision?'Связанное решение сохранено':draft.applied?'Доработка принята':draft.stale?'Предыдущая доработка':independent?'Самостоятельная гипотеза':'Результат доработки')+'</h3>'
            +(draft.note?'<details class="growth-concept-detail"><summary>Запрос менеджера</summary><p>'+esc(draft.note)+'</p></details>':'')
            +(draft.branchDecision?'<p>'+vectorLink('Открыть связанное решение','#work/decision?id='+encodeURIComponent(draft.branchDecision),'vector-heading-link')+'</p>':draft.applied?'<p>Изменения внесены в основную карточку. Можно подготовить концепт или поставить решение в план.</p>':'<div class="growth-refinement-summary">'+growthFormatted(draft.result.summary,draftRefs)+'</div>')
            +(pending&&draft.result.relationship?.reason?'<p class="research-note">'+esc(draft.result.relationship.reason)+'</p>':'')
            +(pending?'<details class="growth-concept-detail"><summary>'+(independent?'Новая самостоятельная гипотеза':'Предлагаемые изменения карточки')+'</summary><h4>Название</h4><p>'+esc(idea.title)+'</p><h4>Цель</h4><p>'+esc(idea.effect||'')+'</p><h4>Описание</h4><p>'+growthReferenceText(idea.change,draftRefs)+'</p>'+growthCompetitorLinks(draftRefs)+'<h4>Этапы реализации</h4>'+growthSteps(idea.steps,draftRefs)+'<h4>KPI</h4><p>'+esc(idea.measure)+'</p></details>':'')
            +'<details class="growth-concept-detail"><summary>Использованные данные</summary>'+growthSourceLinks(sources.map(source=>source.id),sources)+'</details>'
            +(draft.result.gaps?.length?'<details class="growth-concept-detail"><summary>Не хватает для полного исследования</summary><ul>'+draft.result.gaps.map(gap=>'<li>'+esc(gap)+'</li>').join('')+'</ul></details>':'')
            +'</article>':'<p>Добавьте своё видение или выберите данные для дополнительной проверки.</p>')
        +'<div class="growth-work-actions">'+(pending&&!busy?(independent?'<button type="button" class="btn primary" data-growth-work-button="decision-branch" data-draft="'+esc(draft.id)+'">Сохранить связанным решением</button>':'<button type="button" class="btn primary" data-growth-work-button="decision-apply" data-draft="'+esc(draft.id)+'">Принять доработку</button>'):'')+refineForm+'</div></section>':'';
    const conceptPanel='<section class="panel growth-work-section growth-material-visual"><h2>Дизайн-концепт</h2>'+errorFor('decision-concept')
        +(generating?growthProgress('Qwen UM разрабатывает концепт','Интерактивный прототип и визуальный PDF появятся в материалах. Можно покинуть страницу.'):'')
        +(concept?growthVisualPreview(concept,id):generating?'':(canGenerate?'<p>Концепт ещё не разработан. Будет сформирован макет для компьютера и телефона.</p>':'<p>Концепт ещё не разработан.</p>'))+(canGenerate?growthMaterialForm('visual',concept):'')+'</section>';
    const specPanel='<section class="panel growth-work-section growth-material-spec"><h2>Техническое задание</h2>'+errorFor('decision-spec')
        +(writingSpec?growthProgress('Qwen UM формирует ТЗ','Документ PDF появится в материалах решения.'):'')
        +(spec?growthSpecPreview(spec,id):writingSpec?'':'<p>Требования к реализации, ограничения и критерии приёмки.</p>')+(canGenerate?growthMaterialForm('spec',spec):'')+'</section>';

    const material=data.developmentMaterial;
    const sourceMaterial=material?'<section class="panel growth-work-section"><h2>'+(material.kind==='publication'?'Черновик публикации':'ТЗ на страницу')+'</h2>'
        +(material.article?growthPublication(material.article,material.study,material.index):'<div class="vector-ai-output">'+esc(material.draft)+'</div>')
        +'<details class="growth-result-details"><summary>Источники</summary>'
        +growthSourceLinks(material.sources.map(s=>s.id),material.sources)+'</details></section>':'';
    return sourceMaterial+pageLinks+(data.batch?'<section class="panel growth-relations"><h2>Группа решений</h2>'+vectorLink(data.batch.title,'#work/batch?id='+encodeURIComponent(data.batch.id),'vector-heading-link')+'</section>':'')+growthRelationsMarkup(data.relations)+refinement+conceptPanel+specPanel+'<p class="research-feedback" data-growth-work-feedback role="status"></p>';
}

async function growthWorkRead(container){
    try{
        const data=await localAPI('vector/growth?decision_id='+encodeURIComponent(container.dataset.growthWork));
        if(container.isConnected){container.querySelectorAll('[data-prototype-viewport]').forEach(node=>growthPreviewObserver.unobserve(node));container.dataset.version=data.version;container.innerHTML=growthWorkMarkup(data,container.dataset.growthWork);container.querySelectorAll('[data-prototype-viewport]').forEach(node=>{growthPreviewObserver.observe(node);growthFitPrototype(node);});const core=document.querySelector('#pa-core-form');const pages=container.querySelector('.growth-related-pages');if(core&&pages){core.querySelector('.growth-related-pages')?.remove();core.prepend(pages);}
            const references=core?.querySelector('[data-growth-competitor-references]');
            if(references){const scope=core.elements.scope?.value||'';const links=growthRelevantRefs(data.competitorReferences,data.competitorBasis,scope);references.innerHTML=growthCompetitorLinks(links);references.hidden=!links.length;}
            if(data.job?.state==='running')setTimeout(()=>{if(container.isConnected)growthWorkRead(container);},1800);
            const focus=query.get('focus');
            if(!container.dataset.revealDone&&['refine','concept','spec','plan','concept-revision','spec-revision'].includes(focus)){
                const selectors={refine:'.growth-refine',concept:'.growth-material-visual',spec:'.growth-material-spec','concept-revision':'.growth-material-visual .growth-concept-form','spec-revision':'.growth-material-spec .growth-concept-form'};
                const target=focus==='plan'?document.querySelector('#pa-next-step'):container.querySelector(selectors[focus])||container.querySelector('.growth-concept-form');
                if(target){
                    container.dataset.revealDone='true';
                    if(focus==='refine')target.open=true;
                    target.scrollIntoView({block:focus==='concept'||focus==='spec'?'start':'center',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
                }
            }}

    }catch(error){if(container.isConnected)container.textContent=error.message;}
}
const growthWorkBefore=paDecisionContent;
paDecisionContent=function(d){
    const markup=growthWorkBefore(d);
    return project().vectorLive&&(d.growthOrigin||d.growthWorkflow||sectionStatus(d)==='На проработке')&&(query.get('tab')||'details')==='details'
        ?markup+'<div class="growth-work" data-growth-work="'+esc(d.id)+'"><p>Загружаем проработку…</p></div>':markup;
};
const growthNextBefore=paNext;
paNext=function(d){
    if(project().vectorLive&&sectionStatus(d)==='На проработке'){
        return '<p class="eyebrow">Следующий шаг</p><h2>Проработка решения</h2><p>Доработайте решение или подготовьте ТЗ и дизайн-концепт для согласования.</p>'
            +'<a class="btn primary" href="#work/decision?id='+encodeURIComponent(d.id)+'" data-growth-scroll-work>К проработке и материалам</a>'
            +'<button class="btn" type="button" data-growth-decision-plan="'+esc(d.id)+'">Поставить в план</button>';
    }
    if(project().vectorLive&&d.growthApprovalConcept&&['Готово к согласованию','На согласовании'].includes(sectionStatus(d))){
        const roles=[['manager','Руководитель'],['client','Клиент']];
        return '<div class="growth-next-main"><div><h2>Согласование</h2><p>Зафиксируйте согласование решения.</p></div><button type="button" class="btn primary" data-growth-approval="roles" data-decision="'+esc(d.id)+'">Согласование</button></div><ul class="growth-approval-roles">'
            +roles.map(([role,label])=>'<li><span>'+label+'</span><span class="research-status">'+(d.growthApprovals?.[role]?'Согласовано':'Ожидает')+'</span></li>').join('')+'</ul>'
            +'<details class="pa-optional"><summary>Дополнительные действия</summary>'+internal('Согласование по ссылке','work/decision?id='+d.id+'&tab=history','text-link')
            +(sectionStatus(d)==='На согласовании'?'<button class="btn" data-pa-advance="На проработке">Вернуть на доработку</button>':'')+'</details>';
    }
    return growthNextBefore(d);
};
const growthWorkObserver=new MutationObserver(records=>{
    for(const record of records)for(const node of record.addedNodes){
        if(!(node instanceof Element))continue;
        if(node.matches('[data-growth-work]'))growthWorkRead(node);
        for(const target of node.querySelectorAll('[data-growth-work]'))growthWorkRead(target);
    }
});
growthWorkObserver.observe($('#main'),{childList:true,subtree:true});

function growthPlanDialog(data){
    openLocalDialog('Поставить в план','<form id="growth-plan-form" class="section-form" data-plan="'+esc(JSON.stringify(data))+'">'
        +'<h3>'+esc(data.title)+'</h3>'+planDeadlineField()+planAssigneeField()
        +'<label>Комментарий <span class="research-note">Необязательно</span><textarea name="note" rows="2" maxlength="1000"></textarea></label>'
        +'<label class="growth-plan-confirm"><input type="checkbox" name="managerApproval" required><span><strong>Согласовываю решение самостоятельно</strong><small>Для небольших доработок, которые менеджер вправе утверждать без руководителя и клиента. В истории сохранится согласование менеджера проекта.</small></span></label>'
        +'<p class="save-feedback" role="status"></p><button class="btn primary" type="submit">Поставить в план</button></form>');
}

document.addEventListener('click',event=>{
    const scroll=event.target.closest('[data-growth-scroll-work]');
    if(scroll&&(!query.get('tab')||query.get('tab')==='details')){event.preventDefault();document.querySelector('[data-growth-work]')?.scrollIntoView({block:'start',behavior:'smooth'});return;}
    const approval=event.target.closest('[data-growth-approval]');
    if(approval){
        const d=project().decisions.find(item=>item.id===approval.dataset.decision);
        if(paOutbox['decision:'+d.id]){toast('Дождитесь сохранения изменений.');return;}
        const roles=[['manager','Руководитель агентства'],['client','Клиент']];
        openLocalDialog('Согласование','<form id="growth-approval-form" class="section-form" data-decision="'+esc(d.id)+'" data-version="'+d.version+'"><fieldset class="growth-goals"><legend>Согласовано с</legend><div class="growth-goal-options">'+roles.map(([role,label])=>'<label><input type="checkbox" name="roles" value="'+role+'"'+(d.growthApprovals?.[role]?' checked disabled':'')+'><span>'+esc(label)+'</span></label>').join('')+'</div></fieldset><label>Комментарий <span class="research-note">Необязательно</span><textarea name="reason" rows="2" maxlength="4000" placeholder="Если есть условия согласования"></textarea></label><p class="save-feedback" role="status"></p><button class="btn primary" type="submit">Сохранить согласование</button></form>');return;
    }
    const quick=event.target.closest('[data-growth-quick-plan]');
    if(quick){growthPlanDialog({action:'quick-plan',id:quick.closest('[data-growth-result]').dataset.growthResult,index:Number(quick.dataset.growthQuickPlan),title:quick.dataset.title});return;}
    const plan=event.target.closest('[data-growth-decision-plan]');
    if(plan){
        const d=project().decisions.find(item=>item.id===plan.dataset.growthDecisionPlan);
        if(paOutbox['decision:'+d.id]){toast('Дождитесь сохранения изменений.');return;}
        growthPlanDialog({action:'decision-plan',decision:d.id,version:d.version,title:d.title});
    }
});

async function growthWorkAction(container,action,fields,button,feedback){
    const id=container.dataset.growthWork;
    if(paOutbox['decision:'+id]){feedback.textContent='Дождитесь сохранения изменений.';return;}
    const d=project().decisions.find(item=>item.id===id);
    button.disabled=true;feedback.textContent=action==='decision-concept'?'Qwen UM разрабатывает дизайн-концепт…':action==='decision-spec'?'Qwen UM формирует ТЗ…':action==='decision-refine'?'Qwen UM прорабатывает решение…':'Сохраняем…';
    try{
        const response=await localAPI('vector/growth',{action,decision:id,version:d.version,...fields,...(['decision-refine','decision-concept','decision-spec'].includes(action)?{background:true}:{})});
        if(!container.isConnected)return;
        if(action==='decision-branch'){await reloadLive(false);goto('work/decision?id='+encodeURIComponent(response.id));toast('Самостоятельное связанное решение сохранено.');return;}
        if(['decision-apply','decision-review'].includes(action)){await reloadLive(false);render();if(action==='decision-apply'){toast('Доработка принята. Основная карточка обновлена.');window.scrollTo({top:0,behavior:'smooth'});}else toast('Материал принят.');}
        else await growthWorkRead(container);
    }catch(error){feedback.textContent=error.message;}
    finally{button.disabled=false;}
}
document.addEventListener('click',event=>{
    const button=event.target.closest('[data-growth-work-button]');
    if(!button)return;
    const container=button.closest('[data-growth-work]');
    growthWorkAction(container,button.dataset.growthWorkButton,{draft:button.dataset.draft,materialKind:button.dataset.materialKind},button,container.querySelector('[data-growth-work-feedback]'));
});
document.addEventListener('submit',async event=>{
    const form=event.target;
    if(!form.matches('[data-growth-refine-option],[data-growth-work-action],#growth-plan-form,#growth-approval-form'))return;
    event.preventDefault();
    const button=event.submitter||form.querySelector('button[type=submit]')||form.querySelector('button'),feedback=form.querySelector('[role=status]');
    const fields=new FormData(form),note=fields.get('note')||'',focus=fields.getAll('focus');
    if(form.matches('[data-growth-work-action]')){
        if(form.dataset.growthWorkAction==='decision-refine'&&!note.trim()&&!focus.length){feedback.textContent='Опишите доработку или выберите данные.';return;}
        growthWorkAction(form.closest('[data-growth-work]'),form.dataset.growthWorkAction,{note,focus,regenerate:form.hasAttribute('data-regenerate')},button,feedback);return;
    }
    button.disabled=true;
    try{
        if(form.id==='growth-approval-form'){
            const roles=fields.getAll('roles');if(!roles.length){feedback.textContent='Выберите, с кем согласовано решение.';return;}
            await localAPI('lifecycle',{id:form.dataset.decision,version:Number(form.dataset.version),target:'Согласовано',approvalRoles:roles,reason:fields.get('reason')||''});
            await reloadLive(false);$('#local-dialog').close();render();
        }else if(form.id==='growth-plan-form'){
            const data=JSON.parse(form.dataset.plan);
            feedback.textContent='Сохраняем решение и записываем мероприятие…';
            const result=await localAPI('vector/growth',{...data,date:fields.get('date'),assignee:fields.get('assignee'),note,managerApproval:fields.has('managerApproval'),planHash:project().planHash});
            if(result.state!=='done')throw new Error(result.message||'Запись пока не завершена. Повторите.');
            await reloadLive(false);$('#local-dialog').close();goto('work/task?id='+encodeURIComponent(result.taskId));toast('Мероприятие записано в план');
        }else{
            if(!note.trim()&&!focus.length){feedback.textContent='Опишите доработку или выберите данные.';return;}
            feedback.textContent='Подбираем данные для доработки…';
            const result=await localAPI('vector/growth',{action:'refine',id:form.closest('[data-growth-result]').dataset.growthResult,index:Number(form.dataset.growthRefineOption),note,focus});
            if(form.isConnected)goto(growthOptionLink(result.id,0).slice(1));
        }
    }catch(error){feedback.textContent=error.message;feedback.scrollIntoView({block:'nearest'});}
    finally{button.disabled=false;}
});

if(LIVE && (pageRoute.startsWith('research/')||pageRoute.startsWith('seo/')||pageRoute==='work/decision')) render();

// Context actions reuse the established handlers and remain available as a compact list on touch screens.
const pieGlyphs={open:'M13 5h6v6M19 5l-8 8M19 14v5H5V5h5',refine:'M3 17l-1 5 5-1 14-14-4-4zM14 6l4 4',concept:'M5 3h10l4 4v14H5zM14 3v5h5M8 12h8M8 16h6',plan:'M4 5h16v16H4zM4 9h16M8 3v4M16 3v4M8 14l2 2 5-5',archive:'M3 4h18v5H3zM5 9v11h14V9M9 13h6',delete:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7',retry:'M20 5v6h-6M20 11a8 8 0 1 0-2 7',restore:'M4 7h16v13H4zM12 16V4M7 9l5-5 5 5',materials:'M3 7V4h7l2 3h9v13H3z',source:'M10 7H7a4 4 0 0 0 0 8h3M14 7h3a4 4 0 0 1 0 8h-3M8 11h8'};
function pieIcon(kind){return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+(pieGlyphs[kind]||pieGlyphs.open)+'"/></svg>';}
function pieKind(label){const s=label.toLowerCase();return s.includes('удал')?'delete':s.includes('архив')?'archive':s.includes('восстанов')?'restore':s.includes('повтор')||s.includes('начать')?'retry':s.includes('уточн')||s.includes('доработ')||s.includes('проработ')?'refine':s.includes('концепт')?'concept':s.includes('план')?'plan':s.includes('материал')?'materials':s.includes('источн')?'source':'open';}
let pieActive=null;
function closePie(restore=false){
    if(!pieActive)return;
    const {menu,trigger}=pieActive;
    pieActive=null;
    menu.inert=true;
    menu.classList.add('is-closing');
    const exit=menu.getAnimations().find(animation=>animation.animationName==='vector-pie-out');
    if(exit)exit.finished.then(()=>menu.remove(),()=>menu.remove());
    else menu.remove();
    if(trigger?.isConnected){trigger.setAttribute('aria-expanded','false');if(restore)trigger.focus();}
}
function piePoint(radius,angle){return [50+radius*Math.cos(angle)*50,50+radius*Math.sin(angle)*50];}
function piePolygon(index,count){
    const step=Math.PI*2/count,center=-Math.PI/2+index*step;
    const start=center-step/2+.015,end=center+step/2-.015,points=[];
    for(let i=0;i<=24;i++)points.push(piePoint(.985,start+(end-start)*i/24));
    for(let i=24;i>=0;i--)points.push(piePoint(.265,start+(end-start)*i/24));
    return 'polygon('+points.map(([x,y])=>x.toFixed(2)+'% '+y.toFixed(2)+'%').join(',')+')';
}
function openPie(commands,trigger,x,y,title){
    if(!commands.length)return;closePie();
    const wheel=commands.length>=3&&innerWidth>=620&&!matchMedia('(pointer:coarse)').matches;
    const menu=document.createElement('div');menu.className='context-pie '+(wheel?'context-pie-wheel':'context-pie-list');menu.setAttribute('role','menu');menu.setAttribute('aria-label',title);
    menu.innerHTML=commands.map((command,i)=>{
        const angle=(-Math.PI/2)+i*Math.PI*2/commands.length,center=piePoint(.63,angle);
        const style=wheel?' style="--sector:'+piePolygon(i,commands.length)+';--x:'+center[0]+'%;--y:'+center[1]+'%"':'';
        return '<button type="button" class="context-pie-item" role="menuitem" tabindex="-1" data-index="'+i+'" data-kind="'+command.kind+'"'+style+'>'
            +'<span class="context-pie-label">'+pieIcon(command.kind)+'<span>'+esc(command.label)+'</span></span></button>';
    }).join('')+'<button type="button" class="context-pie-close" aria-label="Закрыть меню">'+(wheel?'×':'Закрыть')+'</button>';
    document.body.append(menu);if(trigger)trigger.setAttribute('aria-expanded','true');
    pieActive={menu,trigger};
    const bounds={width:menu.offsetWidth,height:menu.offsetHeight};const margin=12;
    if(wheel){menu.style.left=Math.max(margin,Math.min(innerWidth-bounds.width-margin,x-bounds.width/2))+'px';menu.style.top=Math.max(margin,Math.min(innerHeight-bounds.height-margin,y-bounds.height/2))+'px';}
    else{menu.style.left=Math.max(margin,(innerWidth-bounds.width)/2)+'px';menu.style.top=Math.max(margin,Math.min(innerHeight-bounds.height-margin,y+12))+'px';}
    const buttons=[...menu.querySelectorAll('[role=menuitem]')];buttons[0].tabIndex=0;buttons[0].focus({preventScroll:true});
    menu.addEventListener('click',event=>{
        const item=event.target.closest('[data-index]');
        if(event.target.closest('.context-pie-close')){closePie(true);return;}
        if(item){const command=commands[Number(item.dataset.index)];closePie();command.run();}
    });
    menu.addEventListener('keydown',event=>{
        const current=buttons.indexOf(document.activeElement);let next;
        if(['ArrowRight','ArrowDown'].includes(event.key))next=(current+1)%buttons.length;
        else if(['ArrowLeft','ArrowUp'].includes(event.key))next=(current-1+buttons.length)%buttons.length;
        else if(event.key==='Home')next=0;else if(event.key==='End')next=buttons.length-1;
        else if(event.key==='Escape'){event.preventDefault();closePie(true);return;}
        else if(event.key==='Tab'){closePie(true);return;}
        if(next!==undefined){event.preventDefault();buttons.forEach((button,i)=>button.tabIndex=i===next?0:-1);buttons[next].focus({preventScroll:true});}
    });
}
function researchPieCommands(details,card){
    const commands=[...details.querySelectorAll('.research-management-actions > button,.research-management-actions > a')].filter(el=>!el.disabled).map(el=>{
        const label=el.textContent.trim();return {label,kind:pieKind(label),run:()=>el.click()};
    });
    const heading=card?.querySelector('h3 a');if(heading&&!commands.some(command=>command.kind==='open'))commands.unshift({label:'Открыть',kind:'open',run:()=>heading.click()});
    return commands;
}
function bankPieCommands(d){
    const root='#work/decision?id='+encodeURIComponent(d.id),stage=sectionStatus(d);
    const open=href=>()=>location.hash=href;
    const commands=[{label:'Открыть',kind:'open',run:open(root)},{label:'Материалы',kind:'materials',run:open(root+'&tab=materials')}];
    if(stage==='На проработке'){
        commands.push({label:'Доработать',kind:'refine',run:open(root+'&focus=refine')},{label:'Концепт',kind:'concept',run:open(root+'&focus=concept')},
            {label:'В план',kind:'plan',run:()=>growthPlanDialog({action:'decision-plan',decision:d.id,version:d.version,title:d.title})});
    }else if(d.planTaskIds?.length)commands.push({label:'Мероприятие',kind:'plan',run:open('#work/task?id='+encodeURIComponent(d.planTaskIds[0]))});
    else if(stage==='Согласовано'&&d.approvalDraftId)commands.push({label:'В план',kind:'plan',run:()=>apOpen(d.approvalDraftId)});
    else commands.push({label:'Статус и согласование',kind:'concept',run:open(root+'&tab=history')});
    if(commands.length<5&&d.growthOrigin)commands.push({label:'Исследование',kind:'source',run:open(growthOptionLink(d.growthOrigin.id,d.growthOrigin.hypothesis))});
    return commands;
}
function pieForEvent(event){
    if(!LIVE||!project().vectorLive)return;
    const bank=event.target.closest('.solution-preview,.pa-board-card');
    const bankTrigger=event.target.closest('[data-pie-bank]');
    if(bank&&(event.type==='contextmenu'||bankTrigger)){
        const d=project().decisions.find(value=>value.id===(bank.dataset.decision||bank.id));if(!d)return;
        const trigger=bank.querySelector('[data-pie-bank]');if(!trigger)return;event.preventDefault();event.stopPropagation();
        const rect=trigger.getBoundingClientRect();openPie(bankPieCommands(d),trigger,event.type==='contextmenu'?event.clientX:rect.left+rect.width/2,event.type==='contextmenu'?event.clientY:rect.top+rect.height/2,'Действия решения');return;
    }
    const row=event.target.closest('.research-history-row');
    const summary=event.target.closest('.research-management > summary');
    if(!row&&!summary)return;
    if(event.type==='click'&&!summary)return;
    const details=summary?.closest('details')||row?.querySelector('.research-management');if(!details)return;
    if(event.type==='contextmenu'&&event.target.closest('input,textarea,select'))return;
    const trigger=details.querySelector('summary'),rect=trigger.getBoundingClientRect();
    event.preventDefault();event.stopPropagation();details.open=false;
    openPie(researchPieCommands(details,row),trigger,event.type==='contextmenu'?event.clientX:rect.left+rect.width/2,event.type==='contextmenu'?event.clientY:rect.top+rect.height/2,'Действия исследования');
}
document.addEventListener('click',pieForEvent,true);
document.addEventListener('contextmenu',pieForEvent,true);
document.addEventListener('pointerdown',event=>{if(pieActive&&!pieActive.menu.contains(event.target)&&!pieActive.trigger?.contains(event.target))closePie();});
window.addEventListener('hashchange',()=>closePie());
window.addEventListener('resize',()=>closePie());
window.addEventListener('scroll',event=>{if(pieActive&&(!(event.target instanceof Node)||!pieActive.menu.contains(event.target)))closePie();},true);
const pieDecisionRowsBefore=decisionRows;
decisionRows=function(){
    pieDecisionRowsBefore();if(!LIVE||!project().vectorLive)return;
    for(const card of document.querySelectorAll('#decision-results :is(.solution-preview,.pa-board-card)')){
        const top=card.querySelector('.decision-top,.cp-solution-top,.pa-board-meta');if(!top||top.querySelector('[data-pie-bank]'))continue;
        top.insertAdjacentHTML('beforeend','<button type="button" class="decision-pie-trigger" data-pie-bank aria-haspopup="menu" aria-expanded="false" aria-label="Действия решения"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="5" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/><circle cx="19" cy="12" r="1.7"/></svg></button>');
    }
};
if(LIVE&&pageRoute==='work/decisions')decisionRows();

function growthComplexSelection(container){
    const selected=[...container.querySelectorAll('[data-complex-pick]:checked')].map(input=>Number(input.value));
    const button=container.querySelector('[data-complex-open]');if(button)button.disabled=selected.length<2;
    const count=container.querySelector('[data-complex-count]');if(count)count.textContent='Выбрано '+selected.length;
    return selected;
}
document.addEventListener('change',event=>{if(event.target.matches('[data-complex-pick]'))growthComplexSelection(event.target.closest('[data-growth-result]'));});
document.addEventListener('click',event=>{
    const suggest=event.target.closest('[data-complex-suggest]'),open=event.target.closest('[data-complex-open]');
    if(!suggest&&!open)return;
    const container=(suggest||open).closest('[data-growth-result]');const item=container.growthItem;
    if(suggest){const indices=JSON.parse(suggest.dataset.complexSuggest);container.querySelectorAll('[data-complex-pick]').forEach(input=>input.checked=indices.includes(Number(input.value)));growthComplexSelection(container);return;}
    const indices=growthComplexSelection(container);if(indices.length<2)return;
    const proposed=item.result.complex,defaultTitle=proposed?.title||'Группа · '+item.label;
    openLocalDialog('Объединить решения','<form id="growth-complex-form" class="section-form" data-study="'+esc(item.id)+'" data-indices="'+esc(JSON.stringify(indices))+'"><label>Название <input name="title" required maxlength="160" value="'+esc(defaultTitle)+'"></label><label>Общая цель <textarea name="goal" required maxlength="650" rows="3">'+esc(item.brief?.managerTask||growthResultContext(item))+'</textarea></label><h3>Состав</h3><ol>'+indices.map(i=>'<li>'+esc(item.result.hypotheses[i].title)+'</li>').join('')+'</ol><div><button class="btn primary" type="submit">Создать группу</button></div><p role="status" class="research-feedback"></p></form>');
});
document.addEventListener('submit',async event=>{
    if(event.target.id!=='growth-complex-form')return;event.preventDefault();const form=event.target,fields=new FormData(form),button=form.querySelector('button'),feedback=form.querySelector('[role=status]');button.disabled=true;
    try{const result=await localAPI('vector/growth',{action:'create-complex',id:form.dataset.study,indices:JSON.parse(form.dataset.indices),title:fields.get('title'),goal:fields.get('goal')});await reloadLive(false);$('#local-dialog').close();goto('work/batch?id='+encodeURIComponent(result.id));}
    catch(error){feedback.textContent=error.message;}finally{button.disabled=false;}
});

async function growthBatchRead(container){
    const id=container.dataset.growthBatch;
    try{const data=await localAPI('vector/growth?batch_id='+encodeURIComponent(id));if(!container.isConnected)return;
        const concept=data.concept,busy=data.job?.state==='running';
        container.innerHTML='<section class="panel growth-work-section"><h2>Общий концепт группы</h2>'+(busy?growthProgress('Qwen UM готовит общий концепт','Документ сохранится в группе. Можно перейти в другой раздел.'):'')
            +(data.job?.state==='error'?'<p class="growth-job-error">'+esc(data.job.error)+'</p>':'')
            +(concept?'<article class="growth-concept-preview"><h3>'+esc(concept.title)+'</h3>'+(concept.stale?'<p class="research-note">Состав или решения изменились. Доработайте концепт.</p>':'')+'<a class="growth-concept-file" href="/api/material-file?kind=batch&id='+encodeURIComponent(id)+'&material='+encodeURIComponent(concept.materialId)+'"><span class="growth-file-format">PDF</span><strong>Текстовый документ группы</strong><span>↓</span></a>'+growthConceptText(concept.body)+'</article>':'')
            +(busy?'':'<form class="section-form" data-growth-batch-concept data-version="'+data.batch.version+'"><label>Пожелания к концепту <span class="research-note">Необязательно</span><textarea name="note" rows="2" maxlength="900"></textarea></label><div><button class="btn primary" type="submit">'+(concept?'Доработать концепт':'Сгенерировать общий концепт')+'</button></div><p role="status" class="research-feedback"></p></form>')+'</section>';
        if(busy)setTimeout(()=>{if(container.isConnected)growthBatchRead(container);},1800);
    }catch(error){if(container.isConnected)container.textContent=error.message;}
}
const growthBatchObserver=new MutationObserver(records=>{for(const record of records)for(const node of record.addedNodes){if(!(node instanceof Element))continue;if(node.matches('[data-growth-batch]'))growthBatchRead(node);for(const target of node.querySelectorAll('[data-growth-batch]'))growthBatchRead(target);}});
growthBatchObserver.observe($('#main'),{childList:true,subtree:true});
document.addEventListener('submit',async event=>{const form=event.target;if(!form.matches('[data-growth-batch-concept]'))return;event.preventDefault();const container=form.closest('[data-growth-batch]'),button=form.querySelector('button'),feedback=form.querySelector('[role=status]');button.disabled=true;
    try{await localAPI('vector/growth',{action:'complex-concept',batch:container.dataset.growthBatch,version:Number(form.dataset.version),note:form.elements.note.value});if(container.isConnected)growthBatchRead(container);}catch(error){feedback.textContent=error.message;}finally{button.disabled=false;}
});
