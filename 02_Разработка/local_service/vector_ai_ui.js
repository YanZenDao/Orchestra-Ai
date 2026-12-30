'use strict';

const vectorAiDraftCache = new Map();
const localAiLabels = {
    research:{title:'Диалог с агентом',prompt:'Вопрос по исследованию',placeholder:'Например, какой вывод можно сделать и каких данных не хватает?',button:'Сформировать выводы'},
    decision:{title:'Черновик SEO-решения с Qwen UM',prompt:'Что уточнить в предложении',placeholder:'Например, предложить изменение с измеримым результатом',button:'Подготовить предложение'},
    material:{title:'Дополнительные материалы',prompt:'Что подготовить с Qwen UM?',placeholder:'Например, ТЗ с критериями приёмки или текст для клиента',button:'Подготовить материал'},
    'analysis-report':{title:'Анализ отчёта с Qwen UM',prompt:'Вопрос по этому срезу',placeholder:'Например, что стоит проверить по данным отчёта?',button:'Сформировать выводы'},
    'research-decision':{title:'Решение из исследования с Qwen UM',prompt:'Что уточнить в решении',placeholder:'Например, предложить изменение с понятным способом замера',button:'Сформировать решение'},
    'research-material':{title:'Материал исследования с Qwen UM',prompt:'Уточнение к материалу',placeholder:'Например, для кого готовится материал и какие детали нужны?',button:'Сформировать материал'},
    'task-material':{title:'Материалы мероприятия с Qwen UM',prompt:'Какой материал нужен',placeholder:'Например, ТЗ для исполнителя',button:'Подготовить материал'},
    'seo-text':{title:'SEO-текст и ТЗ с Qwen UM',prompt:'Уточнение к заданию · необязательно',placeholder:'Например, раскрыть отраслевые сценарии или добавить блок FAQ',button:'Сформировать SEO-текст и ТЗ'}
};

function vectorAiPanel(kind, fields={}) {
    const labels = localAiLabels[kind];
    const params = new URLSearchParams(Object.entries({kind,...fields}).filter(([,value])=>value));
    const configured = LIVE?.status.vectorAI?.available;
    return '<section class="panel vector-widget vector-ai-panel" data-vector-ai="'+esc(params.toString())+'">'
        +'<h2>'+esc(labels.title)+'</h2>'
        +(kind==='seo-text' && fields.url?'<p>Страница <code>'+esc(fields.url)+'</code></p>':'')
        +'<form class="section-form" data-vector-ai-form><label>'+esc(labels.prompt)
        +'<textarea name="prompt" rows="3" maxlength="2500" placeholder="'+esc(labels.placeholder)+'"'
        +(configured?'':' disabled')+'></textarea></label>'
        +'<div><button class="btn primary" type="submit"'+(configured?'':' disabled')+'>'
        +esc(labels.button)+'</button></div></form>'
        +'<p role="status">'+(configured?'':'Qwen UM ожидает настройки подключения.')+'</p>'
        +'<div class="vector-ai-drafts"></div></section>';
}

function vectorAiDraftMarkup(item, kind, current) {
    return '<details class="vector-ai-draft"'+(current?' open':'')+'>'
        +'<summary>'+esc(item.title)+'</summary>'
        +(item.request?'<p class="vector-ai-request">'+esc(item.request)+'</p>':'')
        +'<div class="vector-ai-output">'+esc(item.body)+'</div>'
        +(item.basis.length?'<h3>Основания</h3><ul>'+item.basis.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>':'')
        +(item.limits.length?'<h3>Ограничения</h3><ul>'+item.limits.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>':'')
        +(kind==='decision'?'<button type="button" class="btn" data-vector-ai-apply="'+esc(item.id)+'">Перенести в карточку</button>':'')
        +(kind==='research-decision'?'<button type="button" class="btn" data-vector-ai-save="'+esc(item.id)+'">Сохранить черновик решения</button>':'')
        +(kind==='material'||kind==='task-material'?'<button type="button" class="btn" data-vector-ai-attach="'+esc(item.id)+'">Прикрепить к '
            +(kind==='material'?'решению':'мероприятию')+'</button>':'')
        +(kind==='research-material'||kind==='seo-text'?'<button type="button" class="btn" data-vector-ai-download="'+esc(item.id)+'">Скачать Markdown</button>':'')
        +(item.node==='backup'?'<p class="tiny muted">Ответил резервный сервер.</p>':'')
        +'</details>';
}

function vectorAiDraw(panel, data) {
    const key = panel.dataset.vectorAi;
    const kind = new URLSearchParams(key).get('kind');
    const form = panel.querySelector('form');
    form.elements.prompt.disabled = !data.available;
    form.querySelector('button').disabled = !data.available;
    panel.querySelector('[role="status"]').textContent = data.notice || (data.available?'':'Qwen UM ожидает настройки подключения.');
    panel.querySelector('.vector-ai-drafts').innerHTML = data.items.map((row,i)=>vectorAiDraftMarkup(row,kind,kind==='seo-text'&&query.get('draft')?row.id===query.get('draft'):i===0)).join('');
}

function vectorAiLoad(panel) {
    const key=panel.dataset.vectorAi;
    const existing=vectorAiDraftCache.get(key);
    if (existing) { vectorAiDraw(panel,existing); return; }
    localAPI('vector/ai?'+key).then(data=>{
        vectorAiDraftCache.set(key,data);
        if (panel.isConnected && !panel.dataset.pending) vectorAiDraw(panel,data);
    }).catch(error=>{
        if (panel.isConnected) panel.querySelector('[role="status"]').textContent=error.message;
    });
}

const vectorAiObserver = new MutationObserver(records=>{
    for (const record of records) for (const node of record.addedNodes) {
        if (!(node instanceof Element)) continue;
        if (node.matches('[data-vector-ai]')) vectorAiLoad(node);
        for (const panel of node.querySelectorAll('[data-vector-ai]')) vectorAiLoad(panel);
    }
});
vectorAiObserver.observe($('#main'),{childList:true,subtree:true});
if ($('#local-dialog')) vectorAiObserver.observe($('#local-dialog'),{childList:true,subtree:true});

document.addEventListener('submit',async event=>{
    const form=event.target;
    if (!form.matches('[data-vector-ai-form]')) return;
    event.preventDefault();
    const panel=form.closest('[data-vector-ai]');
    const key=panel.dataset.vectorAi;
    const button=form.querySelector('button');
    const message=panel.querySelector('[role="status"]');
    panel.dataset.pending='1';
    button.disabled=true;
    message.textContent='Qwen UM готовит черновик…';
    try {
        const input=Object.fromEntries(new URLSearchParams(key));
        const result=await localAPI('vector/ai',{...input,action:'generate',prompt:form.elements.prompt.value});
        const data=vectorAiDraftCache.get(key);
        const previous=data?.items||[];
        const next={available:true,items:[result,...previous].slice(0,8)};
        vectorAiDraftCache.set(key,next);
        if (panel.isConnected) {
            form.reset();
            vectorAiDraw(panel,next);
            message.textContent='Черновик готов.';
        }
    } catch (error) {
        if (panel.isConnected) message.textContent=error.message;
    } finally { delete panel.dataset.pending; button.disabled=false; }
});

document.addEventListener('click',async event=>{
    const button=event.target.closest('[data-vector-ai-apply],[data-vector-ai-attach],[data-vector-ai-download],[data-vector-ai-save]');
    if (!button) return;
    const panel=button.closest('[data-vector-ai]');
    const key=panel.dataset.vectorAi;
    if (button.dataset.vectorAiDownload) {
        const draft=vectorAiDraftCache.get(key)?.items.find(item=>item.id===button.dataset.vectorAiDownload);
        if (!draft) return;
        const output=['# '+draft.title,draft.body,
            ...((draft.basis||[]).length?['## Основания\n'+draft.basis.map(item=>'- '+item).join('\n')]:[]),
            ...((draft.limits||[]).length?['## Ограничения\n'+draft.limits.map(item=>'- '+item).join('\n')]:[])].join('\n\n');
        const url=URL.createObjectURL(new Blob([output],{type:'text/markdown;charset=utf-8'}));
        const link=document.createElement('a');
        link.href=url;
        link.download=(draft.title.replace(/[^\p{L}\p{N} ()-]+/gu,'').trim().slice(0,100)||'Черновик Qwen UM')+'.md';
        link.click();
        setTimeout(()=>URL.revokeObjectURL(url),2000);
        return;
    }
    if (button.dataset.vectorAiApply) {
        const form=$('#new-local-decision');
        const draft=vectorAiDraftCache.get(key)?.items.find(item=>item.id===button.dataset.vectorAiApply);
        if (!form || !draft) return;
        const field=form.elements.scope;
        if (field.value.trim() && field.value.trim()!==draft.body) {
            panel.querySelector('[role="status"]').textContent='Поле «Что изменить» уже заполнено. Черновик доступен ниже для сверки и копирования.';
            field.focus();
            return;
        }
        if (!form.elements.title.value.trim()) form.elements.title.value=draft.title;
        field.value=draft.body;
        field.focus();
        return;
    }
    button.disabled=true;
    try {
        const input=Object.fromEntries(new URLSearchParams(key));
        if (button.dataset.vectorAiSave) {
            const saved=await localAPI('vector/ai',{...input,action:'save-decision',draft:button.dataset.vectorAiSave});
            await reloadLive(false);
            if (panel.isConnected) goto('work/decision?id='+encodeURIComponent(saved.decision));
            return;
        }
        const result=await localAPI('vector/ai',{...input,action:'attach',draft:button.dataset.vectorAiAttach});
        await reloadLive(false);
        if (query.get('id')===input.target && ['work/decision','work/task'].includes(pageRoute)) {
            if (panel.closest('dialog')?.open) panel.closest('dialog').close();
            render();
        }
        toast(result.existing?'Материал уже прикреплён':'Материал прикреплён');
    } catch (error) {
        if (panel.isConnected) panel.querySelector('[role="status"]').textContent=error.message;
    } finally { button.disabled=false; }
});

const vectorAiSystemBefore=localSystem;
localSystem=function() {
    const html=vectorAiSystemBefore();
    if (pageRoute!=='system/connections' || !LIVE?.status.vectorAI) return html;
    const connections=LIVE.status.vectorAI.available
        ? html.replace('Обсуждения и контекст подготовлены. Генерация выключена по вашему решению.',
            'Помощники разделов отвечают через Qwen UM с учётом контекста проекта.')
        : html;
    return connections+'<section class="panel vector-widget vector-ai-panel"><h2>Qwen UM</h2>'
        +'<p>Основной · '+esc(LIVE.status.vectorAI.model)+'</p><p>Резервный · '+esc(LIVE.status.vectorAI.backupModel||LIVE.status.vectorAI.model)+'</p><div><button class="btn" type="button" data-vector-ai-check>Проверить оба сервера</button></div>'
        +'<div role="status" id="vector-ai-connections"></div></section>';
};

document.addEventListener('click',async event=>{
    const button=event.target.closest('[data-vector-ai-check]');
    if (!button) return;
    const message=$('#vector-ai-connections');
    button.disabled=true;
    message.textContent='Проверяем основной и резервный серверы…';
    try {
        const {nodes}=await localAPI('vector/ai?checkNodes=1');
        message.innerHTML=Object.values(nodes).map(node=>
            '<p>'+esc(node.label)+' · '+esc(node.address)+' · '+esc(node.model||'')+' · '+esc(node.status)+(node.busy?' · выполняется запрос':'')+'</p>').join('');
    } catch (error) {
        message.textContent=error.message;
    } finally { button.disabled=false; }
});

if (LIVE && (pageRoute.startsWith('research/') || pageRoute.startsWith('analytics/') ||
    pageRoute.startsWith('seo/') || ['work/decision','work/task','system/connections'].includes(pageRoute))) render();
