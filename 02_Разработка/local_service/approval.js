'use strict';
const apNextBefore=paNext,apReviewsBefore=wfReviewRecords,apRenderBefore=render;
function apDrafts(){return project().approvalDrafts||[];}
paNext=function(d){if(d.workflowStatus==='На согласовании')return '<p class="eyebrow">Следующий шаг</p><h2>На согласовании</h2><p>Ответ по ссылке изменит статус автоматически.</p>'+internal('Ссылки и ответы','work/decision?id='+d.id+'&tab=history','text-link');let html=apNextBefore(d);const draft=apDrafts().find(x=>x.id===d.approvalDraftId);if(draft&&d.workflowStatus==='Согласовано'&&!d.planTaskIds?.length){
        html=html.replace(/<button[^>]*data-pa-advance="В плане"[^>]*>[\s\S]*?<\/button>/,'<button class="btn primary" data-ap-draft="'+draft.id+'"'+(draft.stale?' disabled':'')+'>Поставить в план</button>');
        html=html.replace('Условия этого перехода выполнены',draft.stale?'Согласованная версия изменилась. Требуется согласовать изменения.':'Решение готово к постановке в план');
    }return html;};
wfReviewRecords=function(...args){return apReviewsBefore(...args).replace(/<button[^>]*data-wf-review-poll="[^"]*"[^>]*>[\s\S]*?<\/button>/g,'')+'<p class="tiny muted">'+esc(project().reviewSyncMessage||'Ответы поступают автоматически, пока работает сервис на ноутбуке.')+'</p>';};
function planDeadlineField(value){
    const years=project().plan.years.map(y=>Number(y.year));
    const today=new Date(),current=today.getFullYear();
    const first=Math.min(...years,current),last=Math.max(...years,current+1);
    const date=value||today.toISOString().slice(0,10);
    return '<label>Крайний срок<input name="date" type="date" min="'+first+'-01-01" max="'+last+'-12-31" value="'+esc(date)+'" required></label>';
}
function planAssigneeField(){
    const roles=['Менеджер проекта','SEO-специалист','Дизайнер','Разработчик','Контент-специалист','Аналитик','Команда клиента','Совместно с клиентом'];
    return '<label>Ответственный<select name="assignee" required><option value="">Выберите ответственного</option>'+roles.map(role=>'<option>'+esc(role)+'</option>').join('')+'</select></label>';
}
function apOpen(id){
    const draft=apDrafts().find(x=>x.id===id);if(!draft)return;
    if(paOutbox['decision:'+draft.decisionId]){toast('Дождитесь сохранения изменений решения.');return;}
    if(draft.state==='written'){location.hash='#work/task?id='+draft.taskId;return;}
    if(draft.stale){openLocalDialog('Поставить в план','<p class="notice">Согласованная версия изменилась. Сначала согласуйте новую версию.</p>');return;}
    const fields=project().vectorLive?planDeadlineField()+planAssigneeField()+'<label>Комментарий <span class="research-note">Необязательно</span><textarea name="note" rows="2" maxlength="1000"></textarea></label>'
        :'<div class="local-fields">'+sectionSelect('year','Год',project().plan.years.map(y=>[y.year,y.year]),draft.year)+sectionSelect('month','Месяц',project().plan.months.map((m,i)=>[String(i+1),m]),String(draft.month))+'</div>';
    openLocalDialog('Поставить в план','<form id="ap-preview" data-id="'+esc(id)+'" class="section-form"><h3>'+esc(draft.title)+'</h3>'+fields
        +'<details><summary>Описание мероприятия</summary><p>'+esc(draft.description)+'</p></details><p class="save-feedback" role="status" aria-live="polite"></p><button class="btn primary" type="submit">Подготовить запись</button></form>');
}
render=function(){apRenderBefore();if(pageRoute==='work/plan'){const drafts=apDrafts().filter(x=>x.state==='pending'&&!x.stale);if(drafts.length){const html='<section class="panel section" id="ap-plan-drafts"><h2>Черновики после согласования</h2>'+drafts.map(d=>'<article class="ap-draft-row"><div><strong>'+esc(d.title)+'</strong><p class="tiny muted">'+esc(d.approval.actor)+' · ещё не в XLSM</p></div><button class="btn" data-ap-draft="'+d.id+'">Открыть черновик</button></article>').join('')+'</section>';const anchor=$('#main .toolbar');if(anchor)anchor.insertAdjacentHTML('beforebegin',html);else $('#main').insertAdjacentHTML('beforeend',html);}}};
window.addEventListener('click',e=>{const b=e.target.closest('[data-ap-draft]');if(b){e.preventDefault();e.stopImmediatePropagation();apOpen(b.dataset.apDraft);}},true);
window.addEventListener('submit',async e=>{
    const f=e.target;if(!['ap-preview','ap-commit'].includes(f.id))return;
    e.preventDefault();e.stopImmediatePropagation();
    const feedback=f.querySelector('.save-feedback'),button=f.querySelector('button[type=submit],button'),label=button.textContent;
    button.disabled=true;button.textContent=f.id==='ap-preview'?'Готовим запись…':'Сохраняем…';feedback.textContent='';
    try{
        if(f.id==='ap-preview'){
            const v=Object.fromEntries(new FormData(f));
            const result=await localAPI('approval-plan/preview',{id:f.dataset.id,planHash:project().planHash,year:v.date?v.date.slice(0,4):v.year,month:v.date?Number(v.date.slice(5,7)):Number(v.month),date:v.date,assignee:v.assignee,note:v.note});
            if(result.existing){$('#local-dialog').close();location.hash='#work/task?id='+result.taskId;return;}
            openLocalDialog('Поставить в план','<form id="ap-commit" data-id="'+esc(result.draftId)+'" class="section-form"><h3>'+esc(result.task.title)+'</h3><dl class="ap-preview-summary"><dt>Период</dt><dd>'+esc(result.task.month)+' '+esc(result.task.year)+'</dd>'+(result.task.date?'<dt>Крайний срок</dt><dd>'+esc(result.task.date)+'</dd><dt>Ответственный</dt><dd>'+esc(result.task.assignee)+'</dd>':'')+'</dl>'+(result.forecast?'<details class="growth-result-details"><summary>Принятый прогноз</summary>'+paForecastSummary(result.forecast.range||{},result.forecast.summary,result.forecast.kpi)+'</details>':'')+'<details><summary>Описание мероприятия</summary><p>'+esc(result.task.description)+'</p></details><p class="research-note">'+esc(result.message)+'</p><p class="save-feedback" role="status" aria-live="polite"></p><button class="btn primary" type="submit">Поставить в план</button></form>');
        }else{
            const result=await localAPI('approval-plan/commit',{draftId:f.dataset.id});
            if(result.state==='waiting_drive'){feedback.textContent=result.message;return;}
            await reloadLive(false);$('#local-dialog').close();location.hash='#work/task?id='+result.taskId;toast('Мероприятие записано в план');
        }
    }catch(err){feedback.textContent=err.message;feedback.scrollIntoView({block:'nearest'});}
    finally{if(button.isConnected){button.disabled=false;button.textContent=label;}}
},true);
let apRefreshing=false;
setInterval(async()=>{if(!LIVE||apRefreshing||$('#local-dialog')?.open||document.activeElement?.matches('input,textarea,select')||Object.keys(paOutbox).length)return;apRefreshing=true;try{const b=await localAPI('bootstrap'),before=JSON.stringify([project().externalReviews,project().approvalDrafts,LIVE.status.driveStatus]),after=JSON.stringify([b.project.externalReviews,b.project.approvalDrafts,b.status.driveStatus]);if(before!==after){await reloadLive(false);render();}}catch{}finally{apRefreshing=false;}},15000);
