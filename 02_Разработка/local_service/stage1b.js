'use strict';
// PA01/02/04. One lifecycle, durable local outbox and an explicit external-chat bridge.
const PA_STAGES=['На проработке','Готово к согласованию','На согласовании','Согласовано','В плане','Внедрение','Тест','Подтверждено'];
const PA_STOP=['Отложено','Отклонено','Отменено'];
SECTION_STATUSES.splice(0,SECTION_STATUSES.length,...PA_STAGES,...PA_STOP);
sectionStatus=d=>d.lifecycleStage||d.workflowStatus||'На проработке';
const PA_LABELS={'Готово к согласованию':'Подготовить к согласованию','На согласовании':'Начать согласование','Согласовано':'Зафиксировать согласование','В плане':'Внести в план','Внедрение':'Начать внедрение','Тест':'Начать тест','Подтверждено':'Подтвердить результат','На проработке':'Вернуть в работу'};
function paStepper(d){
    const stage=sectionStatus(d),groups=project().vectorLive?[
        ['Проработка','На проработке'],['Согласование','Готово к согласованию','На согласовании'],['Согласовано','Согласовано'],
        ['В плане','В плане'],['Реализация','Внедрение'],['Тестирование','Тест'],['Результат','Подтверждено']
    ]:PA_STAGES.map(value=>[value,value]);
    const current=groups.findIndex(group=>group.slice(1).includes(stage));
    return '<ol class="pa-stepper'+(project().vectorLive?' pa-vector-stepper':'')+'" aria-label="Этапы решения">'+groups.map(([label],i)=>'<li class="'+(i===current?'current':current>i?'complete':'')+'"'+(i===current?' aria-current="step"':'')+'><span>'+String(i+1)+'</span>'+esc(label)+'</li>').join('')+'</ol>';
}
function paActionLayout(){return query.get('actions')==='sticky'?'sticky':'bottom';}
function paDecisionRoute(d,tab=query.get('tab')||'details',layout=paActionLayout()){
    return '#work/decision?id='+encodeURIComponent(d.id)+'&tab='+encodeURIComponent(tab)+(project().vectorLive?'&actions='+layout:'');
}
function paNextJump(){
    return '<button class="btn pa-next-jump" type="button" data-pa-next-jump>Следующий шаг <span aria-hidden="true">↓</span></button>';
}
function paDockMarkup(){return '<div class="pa-action-dock" id="pa-action-dock" role="region" aria-label="Текущий шаг"><div><small>Текущий этап</small><strong data-pa-dock-stage></strong></div><div class="pa-dock-actions"><button type="button" class="btn primary" data-pa-dock-primary></button><button type="button" class="btn" data-pa-next-jump>Ещё действия</button></div></div>';}
function paSyncDock(){
    const dock=$('#pa-action-dock'),next=$('#pa-next-step'),main=$('#main');if(!dock||!next||!main)return;
    const stage=next.querySelector('h2')?.textContent||'Решение',action=next.querySelector('.btn.primary'),label=action?.textContent||'К действиям';
    const target=dock.querySelector('[data-pa-dock-primary]');if(dock.querySelector('[data-pa-dock-stage]').textContent!==stage)dock.querySelector('[data-pa-dock-stage]').textContent=stage;
    if(target.textContent!==label)target.textContent=label;target.hidden=!action;target.disabled=!!action?.disabled;
    const box=main.getBoundingClientRect();dock.style.left=Math.max(12,box.left+16)+'px';dock.style.right=Math.max(12,innerWidth-box.right+16)+'px';
}
new MutationObserver(records=>{if($('#pa-action-dock')&&records.some(r=>r.target===document.getElementById('main')||r.target.closest?.('#pa-next-step')||[...r.addedNodes].some(n=>n instanceof Element&&(n.id==='pa-action-dock'||n.querySelector('#pa-action-dock')))))paSyncDock();}).observe($('#main'),{childList:true,subtree:true,attributes:true,attributeFilter:['disabled']});
window.addEventListener('resize',paSyncDock);new ResizeObserver(paSyncDock).observe($('#main'));
const paDecision=d=>'<a class="back-link" href="#work/decisions">← Решения и гипотезы</a>'+localHeading(d.title,'Обоснование, прогноз и проверка результата.')+'<div class="pa-save-line"><p class="pa-save-heading" data-pa-save="decision:'+d.id+'" role="status">Сохранено · '+esc(sectionDate(d.updated))+'</p>'+(project().vectorLive?paNextJump():'')+'</div>'+(d.aiDraft?'<p class="pills">'+chip('Черновик ИИ')+'<span class="tiny">'+esc(d.generationMetadata?.model)+' · '+esc(d.generationMetadata?.packageId)+'</span></p>':'')+paStepper(d)+'<div class="pa-decision-layout'+(project().vectorLive?' pa-vector-decision'+(paActionLayout()==='sticky'?' pa-with-dock':''):'')+'"><div class="pa-decision-main"><nav class="pa-entity-tabs" aria-label="Атрибуты решения">'+[['details','Описание'],['forecast','Прогноз'],['testing','Тестирование'],['estimate','Оценка'],['materials','Материалы'],['history','История']].map(([v,n])=>'<a href="'+paDecisionRoute(d,v)+'"'+((query.get('tab')||'details')===v?' aria-current="page"':'')+'>'+n+'</a>').join('')+'</nav><div id="pa-decision-content">'+paDecisionContent(d)+'</div></div><aside class="panel pa-next" id="pa-next-step" tabindex="-1">'+paNext(d)+'</aside>'+(project().vectorLive&&paActionLayout()==='sticky'?paDockMarkup():'')+'</div>';
document.addEventListener('click',event=>{
    if(event.target.closest('[data-pa-next-jump]')){
        const next=$('#pa-next-step');
        if(next){
            next.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
            (next.querySelector('.btn.primary:not(:disabled)')||next).focus({preventScroll:true});
        }
    }
    if(event.target.closest('[data-pa-dock-primary]'))document.querySelector('#pa-next-step .btn.primary')?.click();
});
function paNext(d){const stage=sectionStatus(d),target=PA_STAGES[PA_STAGES.indexOf(stage)+1],next=PA_STOP.includes(stage)?'На проработке':target,missing=d.nextStep?.missing||[],approval=d.lastApproval;return '<p class="eyebrow">Следующий шаг</p><h2>'+esc(stage)+'</h2>'+(PA_STAGES.indexOf(stage)<3?'<p class="tiny muted">Сначала согласование</p>':'')+(next?'<button class="btn primary" data-pa-advance="'+esc(next)+'"'+(missing.length?' disabled':'')+'>'+esc(PA_LABELS[next])+'</button>':'<p>Результат подтверждён</p>')+(missing.length?'<ul class="pa-missing">'+missing.map(x=>'<li>'+esc(x)+'</li>').join(''):'<p class="tiny muted">'+(next?'Условия этого перехода выполнены':'Маршрут завершён')+'</p>')+(approval?'<div class="pa-approval"><strong>Последнее согласование</strong><p>'+esc(approval.answer)+' · '+esc(approval.actor)+'</p><p>'+esc(approval.reason)+'</p><small>'+esc(sectionDate(approval.at))+'</small></div>':'<p class="tiny muted">Согласование пока не зафиксировано</p>')+(PA_STAGES.indexOf(stage)>=0&&PA_STAGES.indexOf(stage)<5?'<details class="pa-optional"><summary>Приостановить или завершить</summary>'+PA_STOP.map(s=>'<button class="btn small" data-pa-advance="'+s+'">'+s+'</button>').join('')+'</details>':'')+(stage==='Тест'?'<button class="btn" data-pa-advance="Не подтверждено">Вернуть на проработку</button>':'');}
function vectorCoreDetails(d){
    const fields=localField('title','Название',d.title,'input')+iterationField('goal','Цель',d.goal||'')
        +iterationField('scope','Описание решения',d.scope||'')+'<div data-growth-competitor-references hidden></div>'+sectionPriority(d.priority);
    const evidence=d.problem||d.rationale;
    const core='<section class="panel"><form id="pa-core-form" data-id="'+esc(d.id)+'" class="section-form vector-core-details">'+fields
        +(d.growthSteps?.length>1?'<section class="growth-decision-evidence"><h2>Этапы реализации</h2><ol class="growth-implementation-steps">'+(d.tasks?d.tasks.split('\n').filter(Boolean):d.growthSteps).map(step=>'<li>'+esc(step)+'</li>').join('')+'</ol></section>':'')
        +'<section class="growth-decision-kpi"><h2>Показатель результата (KPI)</h2>'+(d.kpi?'<p>'+esc(d.kpi)+'</p>':'<p class="research-note">Показатель пока не определён.</p>')+'</section>'
        +(evidence?'<details class="growth-decision-evidence"><summary>Основания решения</summary><p>'+esc(evidence)+'</p></details>':'')
        +'<details class="growth-decision-advanced"><summary>Дополнительные данные решения</summary><div class="section-form">'
        +sectionDirections(d.directions||[d.direction])+iterationField('problem','Наблюдение и основания',d.problem||'')
        +iterationField('tasks','Задачи реализации',d.tasks||'')+iterationField('rationale','Обоснование',d.rationale||'')
        +iterationField('kpi','KPI',d.kpi||'')+iterationField('note','Заметка менеджера',d.note||'')
        +sectionChecks('analyticsSections','Связанные отчёты',project().analytics.sections.map(s=>({id:s.id,title:s.title,group:'Аналитика'})),d.analyticsSections||[])
        +'</div></details>'+paSaveMarker()+'</form></section>';
    const hasOrigins=d.alternatives?.length||d.materialPlan?.length||d.observationIds?.length||d.sourceUrl||d.generationMetadata||d.unknown?.length||d.risks?.length;
    return core+(hasOrigins?paOrigins(d):'');
}
const paForecastFields=[['metric','Показатель и единица'],['baseline','Исходная точка'],['pessimistic','Пессимистичный сценарий'],['base','Базовый сценарий'],['optimistic','Оптимистичный сценарий'],['assumptions','Допущения и основания расчёта'],['horizon','Срок оценки эффекта']];
function paForecastSummary(range={},summary='',kpi=''){
    const scenarios=paForecastFields.slice(2,5).filter(([key])=>range?.[key]);
    const data=(range?.metric||kpi?'<div><strong>Показатель</strong><p>'+esc(range?.metric||kpi)+'</p></div>':'')+(range?.baseline?'<div><strong>Исходная точка</strong><p>'+esc(range.baseline)+'</p></div>':'');
    return (summary?'<p class="pa-preserve forecast-summary">'+esc(summary)+'</p>':'')+(data?'<div class="forecast-context">'+data+'</div>':'')
        +(scenarios.length?'<div class="forecast-scenarios">'+scenarios.map(([key,label])=>'<div class="forecast-scenario" data-scenario="'+key+'"><small>'+esc(label)+'</small><strong>'+esc(range[key])+'</strong></div>').join('')+'</div>':'<p class="research-note">Численный диапазон пока не обоснован.</p>')
        +(range?.horizon?'<p><strong>Горизонт</strong> '+esc(range.horizon)+'</p>':'')+(range?.assumptions?'<details class="growth-result-details"><summary>Допущения и основания</summary><p>'+esc(range.assumptions)+'</p></details>':'');
}
function vectorForecastDetails(d){
    const range=d.forecastRange||{},planned=d.plannedForecast;
    return '<section class="panel growth-forecast-panel"><h2>'+esc(planned?'Прогноз, принятый при постановке в план':'Прогноз результата')+'</h2>'
        +paForecastSummary(planned?.range||range,planned?.summary||d.forecast||'',planned?.kpi||d.kpi||'')
        +(planned?'<p class="research-note">Зафиксирован · '+esc(sectionDate(planned.at))+'</p>'+internal('Перейти к плану проверки','work/decision?id='+d.id+'&tab=testing','btn'):'<p class="research-note">Прогноз формируется ИИ при исследовании и проработке. Менеджер проверяет и уточняет его перед планом.</p><details class="growth-result-details"><summary>Уточнить прогноз и допущения</summary><form id="pa-forecast-form" class="section-form">'+paForecastFields.map(([key,label])=>iterationField(key,label,range[key]||'')).join('')+paSaveMarker()+'</form></details>')+'</section>';
}
function paDecisionContent(d){const tab=query.get('tab')||'details';if(tab==='details'&&project().vectorLive)return vectorCoreDetails(d);if(tab==='details')return '<section class="panel"><form id="pa-core-form" data-id="'+d.id+'" class="section-form">'+localField('title','Название',d.title,'input')+sectionDirections(d.directions||[d.direction])+sectionPriority(d.priority)+['problem','goal','tasks','rationale','scope','kpi','note'].map((k,i)=>iterationField(k,['Проблема','Цель','Задачи','Почему подходит','Что меняем','KPI','Заметка менеджера'][i],d[k]||'')).join('')+sectionChecks('analyticsSections','Связь с аналитикой',project().analytics.sections.map(s=>({id:s.id,title:s.title,group:'Аналитика'})),d.analyticsSections||[])+paSaveMarker()+'</form></section>'+paOrigins(d);if(tab==='forecast'&&project().vectorLive)return vectorForecastDetails(d);if(tab==='forecast')return '<section class="panel"><h2>Прогноз-диапазон</h2><form id="pa-forecast-form" class="section-form">'+['pessimistic','base','optimistic','assumptions','horizon'].map((k,i)=>iterationField(k,['Пессимистичный сценарий','Базовый сценарий','Оптимистичный сценарий','Допущения','Срок оценки эффекта'][i],d.forecastRange?.[k]||'')).join('')+paSaveMarker()+'</form>'+(d.forecast&&!d.forecastRange?'<details><summary>Ранее сохранённый прогноз</summary><p class="pa-preserve">'+esc(d.forecast)+'</p></details>':'')+'</section>';if(tab==='history')return (d.growthRevisions?.length?'<section class="panel"><h2>История доработок</h2>'+[...d.growthRevisions].reverse().map(revision=>'<details class="growth-concept-detail"><summary>'+esc(sectionDate(revision.at))+' · '+esc(revision.before.title||'Предыдущая версия')+'</summary>'+[['goal','Цель'],['scope','Описание'],['kpi','KPI'],['problem','Основания'],['tasks','Этапы реализации']].filter(([key])=>revision.before[key]).map(([key,title])=>'<h3>'+esc(title)+'</h3><p class="pa-preserve">'+esc(revision.before[key])+'</p>').join('')+'</details>').join('')+'</section>':'')+'<section class="panel section"><div class="panel-head"><h2>Внешнее согласование</h2><button class="btn" data-wf-review-single="'+esc(d.id)+'">Согласовать по ссылке</button></div>'+wfReviewRecords(d.id)+'</section><section class="panel"><h2>История этапов</h2>'+(d.lifecycleHistory||[]).map(h=>'<article class="pa-history"><strong>'+esc(h.from||'Начало')+' → '+esc(h.to)+'</strong><p>'+esc(h.reason)+'</p><small>'+esc(h.actor)+' · '+esc(sectionDate(h.at))+'</small></article>').join('')+'</section>';return iterationEntitySlot('decision',d.id);}
function paOrigins(d){return ((d.alternatives?.length||d.materialPlan?.length)?'<section class="panel section"><h2>Альтернативы и материалы к подготовке</h2>'+[...(d.alternatives||[]).map(x=>'<p><strong>Альтернатива:</strong> '+esc(x)+'</p>'),...(d.materialPlan||[]).map(x=>'<p><strong>Подготовить:</strong> '+esc(x)+'</p>')].join('')+'</section>':'')+'<section class="panel section"><h2>Основания</h2><div class="related-work">'+(d.observationIds||[]).map(id=>internal(project().competitorObservations?.find(o=>o.id===id)?.title||id,'competitors/observation?id='+encodeURIComponent(id))).join('')+(d.sourceUrl?external('Исходное исследование',d.sourceUrl,'text-link'):'')+(d.generationMetadata?'<p class="tiny">Пакет '+esc(d.generationMetadata.packageId)+' · '+esc(sectionDate(d.generationMetadata.date))+'</p>':'')+'</div>'+((d.unknown?.length||d.risks?.length)?'<h3>Неизвестное и риски</h3><ul>'+[...(d.unknown||[]),...(d.risks||[])].map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>':'')+'</section>';}
localDecision=function(){const d=project().decisions.find(x=>x.id===query.get('id'));return d?paDecision(d):empty('Решение не найдено');};
function paSaveMarker(){return '<p class="save-feedback pa-autosave" role="status">Изменения сохраняются автоматически</p>';}
const paOldTesting=sectionTestingForm;
sectionTestingForm=function(t){let html=paOldTesting(t);html=html.replace('<div class="local-fields">', '<div class="local-fields">'+cpDateField('releaseDate','Дата релиза',t.releaseDate)).replace('<button class="btn primary">Сохранить проверку</button>',iterationField('baseline','Исходная точка',t.baseline));html=html.replace(/<label>Статус проверки<select[\s\S]*?<\/label>/,'').replace(/<button class="btn" data-wf-new-test>[\s\S]*?<\/button>/,'');return html;};
const paOldEntity=iterationLoadEntity;
iterationLoadEntity=async function(kind,id){if(kind==='decision'){
 const request=++iterationEntityRequest;try{const detail=await localAPI('entity?kind=decision&id='+encodeURIComponent(id));if(request!==iterationEntityRequest||!$('#entity-workspace'))return;iterationEntity=detail;const d=project().decisions.find(x=>x.id===id),tab=query.get('tab');$('#entity-workspace').innerHTML=tab==='testing'?sectionTestingForm(detail.testing):tab==='estimate'?wfEstimateForm(detail.estimate):wfMaterials(d,detail);paPrepareForms();cpUpdateEstimate();paReverseLinks();}catch(e){if($('#entity-workspace'))$('#entity-workspace').textContent=e.message;}
 }else{await paOldEntity(kind,id);paPrepareForms();}
};
// The same bridge is used by analytics, research, the lab and entity material requests.
const paOldBrief=sectionSolutionForm;
sectionSolutionForm=function(section='general'){let html=paOldBrief(section).replace('id="section-solution-form"','id="pa-bridge-build"').replace(/<button class="btn primary">[\s\S]*?<\/button><p class="save-feedback"[\s\S]*?<\/p>/,'<button class="btn primary">Собрать пакет</button><p class="save-feedback" role="status">1. Соберите пакет. 2. Передайте его в свой чат Claude или Codex. 3. Вставьте ответ сюда.</p>');html=html.replace('max="20"','max="20"');return html;};
iterationBrief=function(section){openLocalDialog('Сгенерировать решение',sectionSolutionForm(section));};
localLab=function(){return localHeading('Лаборатория развития','Задание, пакет для внешнего чата и импорт готового ответа.')+'<section class="panel">'+sectionSolutionForm()+'</section>'+paPackages();};
function paPackages(){return '<section class="panel section"><h2>Собранные пакеты</h2><p class="tiny muted">Для повторного открытия используйте ID пакета из скачанного файла.</p><form id="pa-open-package" class="links"><label>ID пакета<input name="id" required placeholder="pkg-…"></label><button class="btn">Открыть пакет</button><p class="save-feedback" role="status"></p></form></section>';}
let paCurrentPackage=null;
function paPackage(p){paCurrentPackage=p;openLocalDialog('Сгенерировать решение','<p>'+fmt(p.characters)+' знаков · '+fmt(p.bytes)+' байт · '+esc(p.id)+'</p><div class="links"><button class="btn primary" data-pa-copy>Скопировать пакет</button><button class="btn" data-pa-download>Скачать .md</button></div><details><summary>Просмотреть пакет</summary><pre class="pa-packet">'+esc(p.text)+'</pre></details><hr><h3>Вставить ответ</h3><p class="tiny muted">Внешний чат должен вернуть JSON по схеме в пакете. Проверьте ответ перед импортом.</p><form id="pa-bridge-import" class="section-form"><label>Модель<input name="model" required placeholder="Например, Claude Sonnet или Codex"></label><label>Вставить ответ<textarea name="response" rows="9" required spellcheck="false" placeholder="JSON из внешнего чата"></textarea></label><button class="btn dark">Проверить и импортировать</button><p class="save-feedback" role="status"></p></form>');}
// A write-ahead journal is synchronous: closing a tab before the debounce cannot discard input.
const PA_OUTBOX='orchestra:gst:autosave:v1';
let paOutbox={};try{paOutbox=JSON.parse(localStorage.getItem(PA_OUTBOX)||'{}')||{};}catch(e){toast('Не удалось прочитать журнал правок браузера');}
// Each mutation has a separate durable record: an acknowledgement in another tab
// must never erase this tab's pending journal entry.
function paDurableWrite(entry){
    try{localStorage.setItem(PA_OUTBOX+':entry:'+entry.mutationId,JSON.stringify(entry));return true;}catch(err){return false;}
}
function paDurableRemove(id){try{localStorage.removeItem(PA_OUTBOX+':entry:'+id);}catch(err){/* Recovery checks the receipt after a reload. */}}
function paWasArchived(entry){
    try{
        const archived=JSON.parse(localStorage.getItem(PA_OUTBOX+':archive:'+entry.mutationId)||'null');
        return archived?.key===entry.key&&JSON.stringify(archived.data)===JSON.stringify(entry.data);
    }catch(err){return false;}
}
let paJournalCleaned=false;
try{
    for(const entry of Object.values(paOutbox))if(paWasArchived(entry)){delete paOutbox[entry.key];paDurableRemove(entry.mutationId);paJournalCleaned=true;}
    for(const k of Object.keys(localStorage)){
        if(!k.startsWith(PA_OUTBOX+':entry:'))continue;
        const entry=JSON.parse(localStorage.getItem(k));
        if(entry?.key&&paWasArchived(entry)){paDurableRemove(entry.mutationId);paJournalCleaned=true;continue;}
        if(entry?.key&&(!paOutbox[entry.key]||entry.at>paOutbox[entry.key].at))paOutbox[entry.key]=entry;
    }
}catch(err){toast('Проверьте журнал восстановления правок');}
const paTimers=new Map(),paSending=new Map(),paErrors=new Map(),paFormSnapshots=new WeakMap();
let paJournalUnsafe=false;
function paPersist(){
    const entries=Object.values(paOutbox);
    const individual=entries.map(paDurableWrite).every(Boolean);
    let aggregate=false;
    try{localStorage.setItem(PA_OUTBOX,JSON.stringify(paOutbox));aggregate=true;}catch(err){/* Individual records can still safely restore edits. */}
    paJournalUnsafe=entries.length>0&&!(individual||aggregate);
    paUpdateJournal();
    return !paJournalUnsafe;
}
function paSchedule(key,delay=1200){
    clearTimeout(paTimers.get(key));
    paTimers.set(key,setTimeout(()=>{paTimers.delete(key);paFlush(key);},delay));
}
function paFinishEntry(key,mutationId){
    if(paOutbox[key]?.mutationId!==mutationId)return false;
    delete paOutbox[key];paErrors.delete(key);
    clearTimeout(paTimers.get(key));paTimers.delete(key);
    paPersist();paDurableRemove(mutationId);
    return true;
}
function paStoredEntries(prefix){
    const entries=[];
    for(const k of Object.keys(localStorage)){
        if(!k.startsWith(PA_OUTBOX+prefix))continue;
        try{const entry=JSON.parse(localStorage.getItem(k));if(entry?.mutationId)entries.push(entry);}catch(err){/* Preserve unreadable records. */}
    }
    return entries;
}
function paArchiveConflicts(key,mutationId){
    const entry=paOutbox[key];if(!entry||entry.mutationId!==mutationId||paSending.has(key))return false;
    // Older per-mutation records of the same editor may remain after an interrupted request.
    // Preserve each copy before removing it from the active journal.
    const related=paStoredEntries(':entry:').filter(e=>e.key===key&&e.at<=entry.at);
    const records=[...new Map([...related,entry].map(e=>[e.mutationId,e])).values()];
    try{
        for(const record of records)localStorage.setItem(PA_OUTBOX+':archive:'+record.mutationId,JSON.stringify(record));
    }catch(err){toast('Не удалось сохранить локальную копию. Правки остались в журнале.');return false;}
    paFinishEntry(key,mutationId);records.forEach(record=>paDurableRemove(record.mutationId));
    paIndicate(key,'Актуальная версия сохранена');paRefreshRecovered(key);
    return true;
}
function paUpdateJournal(){
    const entries=Object.values(paOutbox),attention=entries.filter(e=>e.conflict||paErrors.has(e.key));
    let status=document.getElementById('pa-journal-status');
    if(!paJournalUnsafe&&!attention.length){status?.remove();return;}
    if(!status){
        status=document.createElement('aside');status.id='pa-journal-status';status.className='pa-journal-status';
        status.setAttribute('aria-label','Журнал автосохранения');document.body.append(status);
    }
    const conflict=attention.some(e=>e.conflict);
    const message=paJournalUnsafe?'Не удалось сохранить правки в браузере':conflict?'Правки требуют внимания':'Правки сохранены в браузере';
    const markup='<span role="status">'+esc(message)+'</span><button type="button" class="btn small" data-pa-journal>Открыть журнал'+(entries.length?' · '+entries.length:'')+'</button>';
    if(status.dataset.markup!==markup){status.dataset.markup=markup;status.innerHTML=markup;}
}
function paJournalName(entry){
    if(entry.kind==='decision')return project().decisions.find(d=>d.id===entry.id)?.title||'Решение';
    return ({task:'Мероприятие',passport:'Паспорт проекта',participants:'Конкуренты',account:'Цели и стратегия','result-model':'Модель результата'})[entry.kind]||'Карточка';
}
function paShowJournal(){
    const items=Object.values(paOutbox).map(entry=>'<article class="pa-journal-entry"><strong>'+esc(paJournalName(entry))+'</strong><p>'+esc(entry.conflict?'На сервере появилась другая версия.':paJournalUnsafe?'Нужно восстановить сохранение в браузере.':'Правки ожидают подтверждения сервера.')+'</p><button type="button" class="btn small" '+(entry.conflict?'data-pa-compare':'data-pa-retry')+'="'+esc(entry.key)+'">'+(entry.conflict?'Сравнить версии':'Повторить сохранение')+'</button></article>');
    const saved=paStoredEntries(':archive:').sort((a,b)=>b.at-a.at);
    const archive=saved.length?'<details class="pa-journal-archive"><summary>Локальные версии · '+saved.length+'</summary>'+saved.map(entry=>'<article class="pa-journal-entry"><strong>'+esc(paJournalName(entry))+'</strong><p>'+esc(new Date(entry.at).toLocaleString('ru-RU'))+'</p><button type="button" class="btn small" data-pa-restore-archive="'+esc(entry.mutationId)+'">Вернуть к сравнению</button></article>').join('')+'</details>':'';
    openLocalDialog('Журнал автосохранения',(items.length?items.join(''):'<p>Все изменения сохранены.</p>')+archive);
}
function paEntryMeta(form){const id=form.dataset.id||query.get('id')||iterationEntity?.id;if(['pa-core-form','pa-forecast-form','wf-estimate','cp-test-config','cp-test-results','wf-narrative','cp-implementation','section-task-form'].includes(form.id)){const kind=pageRoute==='work/task'?'task':'decision',d=project().decisions.find(x=>x.id===id);return {key:kind+':'+id,kind,id,version:d?.version,detailVersion:iterationEntity?.id===id?iterationEntity.version:undefined};}if(form.id==='wf-passport')return {key:'passport:'+form.dataset.section,kind:'passport',id:form.dataset.section,version:Number(form.dataset.version)};if(form.id==='rf-participants')return {key:'participants:gst',kind:'participants',id:'gst',version:Number(form.dataset.version)};if(['section-goals-form','section-strategy-form'].includes(form.id))return {key:'account:gst',kind:'account',id:'gst',version:sectionConfig().version};return null;}
function paCapture(form){const fd=new FormData(form),v=Object.fromEntries(fd);if(form.id==='pa-core-form'){for(const name of ['directions','analyticsSections'])if(form.querySelector('[name="'+name+'"]'))v[name]=fd.getAll(name);return {core:v};}if(form.id==='pa-forecast-form')return {core:{forecastRange:v}};if(form.id==='wf-passport')return {section:form.dataset.section,data:v};if(form.id==='rf-participants')return {items:[...form.querySelectorAll('.rf-participant-row')].map(row=>({id:row.dataset.participant||undefined,name:row.querySelector('[name="name"]').value,url:row.querySelector('[name="url"]').value}))};if(form.id==='section-goals-form')return {goal:v.goal,tasks:v.tasks};if(form.id==='section-strategy-form')return {selected:fd.getAll('selected'),customTitle:v.customTitle,customText:v.customText};const section={'wf-estimate':'estimate','cp-test-config':'testing','cp-test-results':'testing','wf-narrative':'narrative','cp-implementation':'implementation','section-task-form':'planDraft'}[form.id];if(form.id==='cp-test-config'){delete v.state;v.method=v.methodKey==='other'?v.customMethod:CP_METHODS.find(([id])=>id===v.methodKey)?.[1]||'';delete v.customMethod;}if(form.id==='cp-test-results')v.metrics=[...form.querySelectorAll('.wf-metric')].map(row=>Object.fromEntries([...row.querySelectorAll('[data-metric]')].map(input=>[input.dataset.metric,input.value])));return {detail:{[section]:v}};}
function paMerge(a,b){const out={...a,...b};if(a.core||b.core)out.core={...a.core,...b.core};if(a.detail||b.detail){out.detail={...a.detail};for(const [k,v]of Object.entries(b.detail||{}))out.detail[k]={...out.detail[k],...v};}return out;}
function paQueue(form){
    const meta=paEntryMeta(form);if(!meta||!meta.id)return;
    const captured=paCapture(form),previous=paFormSnapshots.get(form);
    if(previous&&JSON.stringify(previous)===JSON.stringify(captured))return;
    paFormSnapshots.set(form,structuredClone(captured));
    // The core form can contain hidden fields reflecting a previously rendered version.
    // Send only controls changed by the manager, including deliberate clears.
    let data=captured;
    if(form.id==='pa-core-form'&&previous?.core){
        const core=Object.fromEntries(Object.entries(captured.core).filter(([k,v])=>JSON.stringify(v)!==JSON.stringify(previous.core[k])));
        if(!Object.keys(core).length)return;
        data={core};
    }
    const old=paOutbox[meta.key];
    const entry={...(old||meta),data:paMerge(old?.data||{},data),revision:(old?.revision||0)+1,mutationId:crypto.randomUUID(),at:Date.now()};
    // A real version conflict remains unresolved until the manager compares versions.
    paOutbox[meta.key]=entry;
    const persisted=paPersist();if(persisted&&old&&paSending.get(meta.key)!==old.mutationId)paDurableRemove(old.mutationId);
    if(entry.conflict){paIndicate(meta.key,'Конфликт версий. Правки сохранены в браузере.',true);return;}
    paErrors.delete(meta.key);paIndicate(meta.key,'Ожидает сохранения…');paUpdateJournal();paSchedule(meta.key);
}
function paIndicate(key,message,error=false){for(const form of document.querySelectorAll('form[data-pa-auto]'))if(paEntryMeta(form)?.key===key){const out=form.querySelector('.save-feedback');if(out){out.textContent=message;out.classList.toggle('pa-save-error',error);if(error&&paOutbox[key]?.conflict)out.insertAdjacentHTML('beforeend',' <button type="button" class="btn small" data-pa-compare="'+esc(key)+'">Сравнить версии</button>');}}for(const el of document.querySelectorAll('[data-pa-save]'))if(el.dataset.paSave===key){el.textContent=message;el.classList.toggle('pa-save-error',error);}const panel=$('#pa-next-step');if(key==='decision:'+query.get('id')&&panel){panel.querySelector('[data-pa-advance]')?.toggleAttribute('disabled',!!paOutbox[key]||!!project().decisions.find(x=>x.id===key.slice(9))?.nextStep?.missing?.length);}}
function paAckVersions(key,r){const e=paOutbox[key];if(e){if(r.version!=null)e.version=r.version;if(r.detailVersion!=null)e.detailVersion=r.detailVersion;}const [kind,id]=key.split(':');if(kind==='decision'){const d=project().decisions.find(x=>x.id===id);if(d&&r.version!=null)d.version=r.version;}if(iterationEntity?.kind===kind&&iterationEntity.id===id&&r.detailVersion!=null)iterationEntity.version=r.detailVersion;if(kind==='passport')project().passport.version=r.version;if(kind==='account')project().accountConfig.version=r.version;if(kind==='participants'){project().participantsConfig.version=r.version;if(r.items){project().participantsConfig.items=r.items;document.querySelectorAll('.rf-participant-row').forEach(row=>{const item=r.items.find(i=>i.url===row.querySelector('[name="url"]')?.value);if(item)row.dataset.participant=item.id;});}}document.querySelectorAll('form[data-pa-auto]').forEach(f=>{if(paEntryMeta(f)?.key===key&&r.version!=null)f.dataset.version=r.version;});}
async function paRefreshRecovered(key){
    const visible=[...document.querySelectorAll('form[data-pa-auto]')].some(form=>paEntryMeta(form)?.key===key);
    if(!visible)return;
    const hash=location.hash;
    try{await reloadLive(false);if(location.hash===hash&&!paOutbox[key])render();}catch(err){/* Saved edits remain acknowledged even if refreshing fails. */}
}
async function paFlush(key,recover=false){
    if(paSending.has(key)||!paOutbox[key]||(!recover&&paOutbox[key].conflict))return;
    const current=structuredClone(paOutbox[key]);
    paSending.set(key,current.mutationId);
    try{
        if(recover){
            // Old entries may have a server receipt even if the browser closed before removing them.
            const check=await localAPI('autosave',{action:'check',entry:current});
            if(check.saved){
                if(paFinishEntry(key,current.mutationId)){paIndicate(key,'Сохранено');await paRefreshRecovered(key);}
                else paDurableRemove(current.mutationId);
                return;
            }
            if(current.conflict)return;
            if(paOutbox[key]?.mutationId!==current.mutationId)return;
        }
        if(['decision','task'].includes(current.kind)&&current.detailVersion==null){
            const detail=await localAPI('entity?kind='+current.kind+'&id='+encodeURIComponent(current.id));
            current.detailVersion=detail.version;
            if(paOutbox[key]?.mutationId===current.mutationId){paOutbox[key].detailVersion=detail.version;paPersist();}
        }
        paIndicate(key,'Сохранение…');
        const response=await localAPI('autosave',current);
        paAckVersions(key,response);paErrors.delete(key);
        const complete=paFinishEntry(key,current.mutationId);
        if(!complete){paPersist();paDurableRemove(current.mutationId);paIndicate(key,'Есть новые правки…');return;}
        // Clear the durable journal before additional network requests or rendering.
        const d=project().decisions.find(x=>x.id===current.id);
        if(d&&current.data.core)Object.assign(d,current.data.core);
        if(iterationEntity?.id===current.id&&current.data.detail)for(const [section,patch]of Object.entries(current.data.detail))iterationEntity[section]={...iterationEntity[section],...patch};
        if(current.kind==='passport')Object.assign(project().passport.data,{[current.data.section]:current.data.data});
        if(current.kind==='account'){if('goal'in current.data)project().accountConfig.goal=current.data.goal;if('tasks'in current.data)project().accountConfig.tasks=current.data.tasks;}
        paIndicate(key,'Сохранено · '+new Date(response.savedAt).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'}));
        if(pageRoute==='work/decision'&&query.get('id')===current.id){
            try{
                const fresh=await localAPI('bootstrap'),updated=fresh.project.decisions.find(x=>x.id===current.id);
                if(updated&&d)Object.assign(d,updated);
                if(d&&query.get('id')===current.id&&$('#pa-next-step')){$('#pa-next-step').innerHTML=paNext(d);if(paOutbox[key])paIndicate(key,'Есть новые правки…');}
            }catch(err){/* The save was already confirmed. Refreshing is optional. */}
        }
    }catch(err){
        if(!paOutbox[key])return;
        const conflict=paOutbox[key].conflict||/уже измен|сравните версии|идентификатор/i.test(err.message);
        if(conflict){
            // A stale journal can describe a change already reflected in the current data.
            try{
                const checked=structuredClone(paOutbox[key]);
                if((await localAPI('autosave',{action:'check',entry:checked})).saved&&paFinishEntry(key,checked.mutationId)){
                    paIndicate(key,'Сохранено');await paRefreshRecovered(key);return;
                }
            }catch(checkError){/* Keep the unconfirmed edit. */}
            paOutbox[key].conflict=true;
        }
        const attempts=(paErrors.get(key)||0)+1;paErrors.set(key,attempts);paPersist();
        paIndicate(key,err.message+(conflict?' Правки сохранены в браузере.':' · Правки в браузере, повторим.'),true);
        if(!conflict)paSchedule(key,Math.min(30000,2000*attempts));
    }finally{
        paSending.delete(key);paUpdateJournal();
        if(paOutbox[key]&&!paOutbox[key].conflict&&!paErrors.has(key))paSchedule(key);
    }
}
function paRestoreForm(form,entry){const p=entry.data;let v={};if(form.id==='pa-core-form')v=p.core||{};else if(form.id==='pa-forecast-form')v=p.core?.forecastRange||{};else if(form.id==='wf-passport')v=p.data||{};else if(['section-goals-form','section-strategy-form'].includes(form.id))v=p;else{const s={'wf-estimate':'estimate','cp-test-config':'testing','cp-test-results':'testing','wf-narrative':'narrative','cp-implementation':'implementation','section-task-form':'planDraft'}[form.id];v=p.detail?.[s]||{};}for(const [k,value]of Object.entries(v)){for(const el of form.querySelectorAll('[name]'))if(el.name===k){if(el.type==='checkbox')el.checked=Array.isArray(value)&&value.includes(el.value);else if(typeof value==='string'||typeof value==='number')el.value=value;}}if(form.id==='rf-participants'&&p.items)$('#rf-participant-list').innerHTML=p.items.map(rfParticipantRow).join('');if(form.id==='cp-test-results'&&v.metrics)$('#wf-metrics').innerHTML=v.metrics.map(wfMetricRow).join('');}
function paPrepareForms(){
    for(const form of document.querySelectorAll('form')){
        if(form.dataset.paAuto)continue;
        const meta=paEntryMeta(form);if(!meta||!meta.id)continue;
        form.dataset.paAuto='1';
        if(form.id!=='section-task-form')form.querySelectorAll('button:not([type="button"])').forEach(b=>b.remove());
        if(!form.querySelector('.save-feedback'))form.insertAdjacentHTML('beforeend',paSaveMarker());
        if(form.id==='section-task-form'&&iterationEntity?.planDraft)paRestoreForm(form,{data:{detail:{planDraft:iterationEntity.planDraft}}});
        const pending=paOutbox[meta.key];
        if(pending){
            paRestoreForm(form,pending);
            paIndicate(meta.key,pending.conflict?'Конфликт версий. Правки сохранены в браузере.':'Восстановлены правки из браузера…',!!pending.conflict);
            if(!pending.conflict&&!paTimers.has(meta.key)&&!paSending.has(meta.key))paSchedule(meta.key,400);
        }else if(form.id==='wf-passport')form.querySelector('.save-feedback').textContent='Сохранено · '+new Date().toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'});
        paFormSnapshots.set(form,structuredClone(paCapture(form)));
    }
}
document.addEventListener('input',e=>{const f=e.target.closest('form[data-pa-auto]');if(f)paQueue(f);});
document.addEventListener('change',e=>{const f=e.target.closest('form[data-pa-auto]');if(f)paQueue(f);});
window.addEventListener('beforeunload',e=>{
    // Hash navigation and reload are safe once the journal is durable locally.
    if(Object.keys(paOutbox).length&&!paPersist()){e.preventDefault();e.returnValue='Не удалось сохранить правки в браузере';}
});
window.addEventListener('online',()=>Object.keys(paOutbox).forEach(k=>paFlush(k,true)));
window.addEventListener('hashchange',()=>Object.keys(paOutbox).forEach(k=>paFlush(k)));
window.addEventListener('storage',e=>{
    if(!e.key?.startsWith(PA_OUTBOX+':archive:'))return;
    for(const entry of Object.values(paOutbox))if(!paSending.has(entry.key)&&paWasArchived(entry)){paFinishEntry(entry.key,entry.mutationId);paRefreshRecovered(entry.key);}
});
window.addEventListener('click',e=>{
    if(e.target.closest('[data-pa-journal]'))paShowJournal();
    const retry=e.target.closest('[data-pa-retry]');
    if(retry){$('#local-dialog')?.close();paErrors.delete(retry.dataset.paRetry);paFlush(retry.dataset.paRetry,true);}
    const restore=e.target.closest('[data-pa-restore-archive]');
    if(restore){
        const entry=paStoredEntries(':archive:').find(e=>e.mutationId===restore.dataset.paRestoreArchive);
        if(!entry||paOutbox[entry.key]){toast('Сначала завершите сохранение текущих правок');return;}
        paOutbox[entry.key]={...entry,mutationId:crypto.randomUUID(),at:Date.now(),conflict:true};paPersist();$('#local-dialog')?.close();paShowJournal();
    }
},true);
window.addEventListener('submit',async e=>{const form=e.target;if(form.dataset.paAuto&&form.id!=='section-task-form'){e.preventDefault();e.stopImmediatePropagation();paQueue(form);await paFlush(paEntryMeta(form).key);return;}if(!['pa-bridge-build','pa-bridge-import','pa-open-package','pa-transition-form'].includes(form.id))return;e.preventDefault();e.stopImmediatePropagation();const f=new FormData(form),v=Object.fromEntries(f),feedback=form.querySelector('.save-feedback'),b=form.querySelector('button:not([type="button"])');if(b)b.disabled=true;try{if(form.id==='pa-bridge-build'){feedback.textContent='Собираем пакет…';const data={...v,directions:f.getAll('directions'),basis:f.getAll('basis'),observations:f.getAll('observations'),findings:f.getAll('findings')};paPackage(await localAPI('bridge/build',{data}));}else if(form.id==='pa-bridge-import'){const r=await localAPI('bridge/import',{id:paCurrentPackage.id,...v});await reloadLive(false);$('#local-dialog').close();location.hash=r.batchId?'#work/batch?id='+r.batchId:'#work/decision?id='+r.ids[0];toast('Импортировано: '+r.ids.length);}else if(form.id==='pa-open-package'){paPackage(await localAPI('bridge/package?id='+encodeURIComponent(v.id)));}else{await localAPI('lifecycle',{id:form.dataset.id,version:Number(form.dataset.version),target:form.dataset.target,...v,planHash:project().planHash});await reloadLive(false);$('#local-dialog').close();render();}}catch(err){feedback.textContent=err.message;}finally{if(b?.isConnected)b.disabled=false;}},true);
window.addEventListener('click',async e=>{const advance=e.target.closest('[data-pa-advance]');if(advance){e.preventDefault();e.stopImmediatePropagation();const d=project().decisions.find(x=>x.id===query.get('id'));if(paOutbox['decision:'+d.id]){toast('Дождитесь сохранения правок');return;}const target=advance.dataset.paAdvance;openLocalDialog(PA_LABELS[target]||target,'<form id="pa-transition-form" class="section-form" data-id="'+d.id+'" data-version="'+d.version+'" data-target="'+esc(target)+'"><p>'+esc(sectionStatus(d))+' → '+esc(target)+'</p>'+((target==='В плане')?'<p class="tiny muted">Выберите существующее мероприятие. Этот шаг сохраняет связь в ЛК; файл плана не изменяется.</p><label>Мероприятие<select name="taskId" required><option value="">Выберите</option>'+project().plan.years.flatMap(y=>y.tasks).map(t=>'<option value="'+t.id+'">'+esc(t.month+' '+t.year+' · '+t.title)+'</option>').join('')+'</select></label>':'')+(target==='Согласовано'?localField('participant','Кто согласовал','','input'):'<p class="tiny muted">Переход выполняет: Менеджер проекта</p>')+iterationField('reason',target==='Согласовано'?'Ответ согласующего и основание':'Причина и комментарий','',PA_STOP.includes(target)||target==='Не подтверждено'||target==='Согласовано')+'<button class="btn primary">Подтвердить переход</button><p class="save-feedback" role="status"></p></form>');return;}if(e.target.closest('[data-pa-copy]')){try{await navigator.clipboard.writeText(paCurrentPackage.text);toast('Пакет скопирован');}catch(err){toast('Копирование недоступно. Скачайте файл .md.');}}if(e.target.closest('[data-pa-download]')){const blob=new Blob([paCurrentPackage.text],{type:'text/markdown;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=paCurrentPackage.id+'.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}if(e.target.closest('[data-material-brief],[data-section-material-brief],[data-decision-chat],[data-section-material-generate],[data-wf-material]')){e.preventDefault();e.stopImmediatePropagation();iterationBrief('general');}},true);
const paOldRenderB=render;
render=function(){paOldRenderB();if(!LIVE)return;paPrepareForms();if(pageRoute==='system/history'&&paStoredEntries(':archive:').length)$('#main').insertAdjacentHTML('beforeend','<section class="panel section"><h2>Журнал автосохранения</h2><p>Локальные версии, сохранённые при разрешении конфликтов.</p><button type="button" class="btn" data-pa-journal>Открыть журнал</button></section>');if(pageRoute==='work/decision')paReverseLinks();if(pageRoute==='competitors/observation'){const id=query.get('id'),ds=project().decisions.filter(d=>d.observationIds?.includes(id));$('#main').insertAdjacentHTML('beforeend','<section class="panel section"><h2>Решения на этой основе</h2>'+(ds.length?ds.map(d=>'<p>'+internal(d.title,'work/decision?id='+d.id)+' '+(d.aiDraft?chip('Черновик ИИ'):'')+'</p>').join(''):'<p class="tiny muted">Пока нет связанных решений</p>')+'</section>');}};
new MutationObserver(records=>{
    if(records.some(r=>r.addedNodes.length))paPrepareForms();
    for(const f of document.querySelectorAll('#rf-participants[data-pa-auto],#cp-test-results[data-pa-auto]')){
        // Only row-list changes can represent a structural edit, not unrelated route rendering.
        const list=f.querySelector('#rf-participant-list,#wf-metrics');
        if(list&&records.some(r=>r.target===list))paQueue(f);
    }
}).observe(document.getElementById('main'),{childList:true,subtree:true});
// Recover unacknowledged edits, including old conflicts, without interrupting navigation.
setTimeout(()=>{if(paJournalCleaned)paPersist();else paUpdateJournal();Object.keys(paOutbox).forEach(key=>paFlush(key,true));},1800);

wfObservationBrief=function(ids){if(!ids.length){toast('Выберите наблюдения');return;}openLocalDialog('Сгенерировать решение',sectionSolutionForm('general'));const f=document.getElementById('pa-bridge-build');for(const id of ids){const i=document.createElement('input');i.type='hidden';i.name='observations';i.value=id;f.append(i);}f.elements.goal.value='На основе выбранных наблюдений разработать применимые решения для '+(project().clientLabel||project().name)+'.';};

let paConflictFresh=null;
window.addEventListener('click',async e=>{const compare=e.target.closest('[data-pa-compare]');if(compare){const key=compare.dataset.paCompare;try{const entry=paOutbox[key];if(!entry)return;const b=await localAPI('bootstrap');if(paOutbox[key]?.mutationId!==entry.mutationId){toast('Правки уже обновились');return;}let server,meta;if(entry.kind==='decision'||entry.kind==='task'){const detail=await localAPI('entity?kind='+entry.kind+'&id='+encodeURIComponent(entry.id)),core=b.project.decisions.find(d=>d.id===entry.id);server={core,detail};meta={version:core?.version,detailVersion:detail.version};}else if(entry.kind==='result-model'){server=b.project.resultModel;meta={version:server.version};}else if(entry.kind==='passport'){server=b.project.passport;meta={version:server.version};}else if(entry.kind==='account'){server=b.project.accountConfig;meta={version:server.version};}else{server=b.project.participantsConfig;meta={version:server.version};}paConflictFresh={key,meta,mutationId:entry.mutationId};$('#local-dialog')?.close();openLocalDialog('Сравнить версии','<p>Сначала сопоставьте данные. Применение ваших правок — отдельное подтверждённое действие.</p><h3>На сервере</h3><pre class="pa-packet">'+esc(JSON.stringify(server,null,2))+'</pre><h3>Ваши правки из журнала браузера</h3><pre class="pa-packet">'+esc(JSON.stringify(entry.data,null,2))+'</pre><div class="research-actions"><button type="button" class="btn primary" data-pa-rebase>Применить мои правки к этой версии</button><button type="button" class="btn" data-pa-keep-server>Оставить актуальную версию</button></div><p class="tiny muted">При выборе актуальной версии локальная копия останется в журнале автосохранения (История изменений).</p>');}catch(err){toast(err.message);}}if(e.target.closest('[data-pa-keep-server]')&&paConflictFresh){const {key,mutationId}=paConflictFresh;if(paArchiveConflicts(key,mutationId)){$('#local-dialog')?.close();paConflictFresh=null;toast('Локальные версии сохранены в журнале');}return;}if(e.target.closest('[data-pa-rebase]')&&paConflictFresh){const {key,meta,mutationId}=paConflictFresh;if(paOutbox[key]?.mutationId!==mutationId){toast('Правки уже изменились. Сравните версии повторно.');return;}Object.assign(paOutbox[key],meta,{mutationId:crypto.randomUUID()});delete paOutbox[key].conflict;if(paPersist())paDurableRemove(mutationId);paErrors.delete(key);$('#local-dialog').close();await paFlush(key);}},true);
