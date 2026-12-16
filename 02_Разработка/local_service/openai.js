// Explicit server-side generation. The browser never receives an API credential.
const oaProvider = () => LIVE?.status?.vectorAI?.available ? 'qwen'
    : LIVE?.status?.codexCli?.available ? 'codex-cli'
    : LIVE?.status?.openai?.available ? 'openai' : null;
const oaAvailable = () => !!oaProvider();
const oaName = provider => ({'qwen':'Qwen UM','codex-cli':'Codex CLI',openai:'OpenAI'})[provider];
const oaBriefBefore = sectionSolutionForm;
sectionSolutionForm = function(section='general') {
    const html = oaBriefBefore(section);
    return oaAvailable() ? html.replace('>Собрать пакет</button>', '>Подготовить задание</button>')
        .replace('1. Соберите пакет. 2. Передайте его в свой чат Claude или Codex. 3. Вставьте ответ сюда.',
            'После подготовки можно запустить генерацию или использовать ручной режим. Импорт результата — отдельным действием.') : html;
};
localLab = function() {
    return localHeading('Лаборатория развития', oaAvailable()
        ? 'Выберите данные и подготовьте задание для генерации решений.'
        : 'Задание, пакет для внешнего чата и импорт готового ответа.')
        + '<section class="panel">' + sectionSolutionForm() + '</section>' + paPackages();
};

function oaShowResult(result, provider) {
    const form = $('#pa-bridge-import') || $('#af-import');
    if (!form) return;
    $('#oa-feedback').textContent = result.diagnostic;
    $('#oa-usage').textContent = 'Токены: ' + fmt(result.usage.inputTokens) + ' вход / '
        + fmt(result.usage.outputTokens) + ' выход. ' + (provider === 'codex-cli' ? 'Использование учитывается в лимитах Codex.'
            : provider === 'qwen' ? 'Вызов локальной модели.' : 'Расчёт: $' + result.usage.estimatedUsd.toFixed(4) + '.');
    const button = $('[data-oa-generate]');
    if (button) { button.disabled = true; button.textContent = 'Ответ получен'; }
    if (!result.count) {
        form.style.display = 'none';
        return;
    }
    form.elements.model.value = result.model;
    form.elements.model.readOnly = true;
    form.elements.response.value = result.response;
    const payload = JSON.parse(result.response);
    $('#oa-preview').innerHTML = payload.findings
        ? '<h3>Предпросмотр выводов</h3>'+payload.findings.map(item=>'<article class="section"><h4>'
            +esc(item.statement)+'</h4><p>'+esc(item.importance)+'</p></article>').join('')
        : '<h3>Предпросмотр решений</h3>' + payload.decisions.map(decision =>
            '<article class="section"><h4>' + esc(decision.title) + '</h4><p>' + esc(decision.rationale)
            + '</p><p><strong>Что сделать.</strong> ' + esc(decision.tasks) + '</p></article>').join('');
    if (result.node==='backup') $('#oa-usage').textContent += ' Ответил резервный сервер.';
}

const oaPackageBefore = paPackage;
paPackage = function(packageData) {
    oaPackageBefore(packageData);
    const provider = oaProvider();
    if (!provider || (packageData.kind === 'analysis' && provider!=='qwen')) return;
    const viaCodex = provider === 'codex-cli';
    const name = oaName(provider);
    const viaQwen = provider==='qwen';
    const info = viaQwen ? LIVE.status.vectorAI : viaCodex ? LIVE.status.codexCli : LIVE.status.openai;
    $('#local-dialog .dialog-head').insertAdjacentHTML('afterend',
        '<section class="section"><p>' + esc(info.model) + '</p>'
        + '<p class="tiny muted">В модель отправятся задание и выбранные данные. Сайты по ссылкам автоматически не обновляются. '
        + 'Ответ сначала показывается для проверки и не меняет план.</p>'
        + (viaQwen ? '<p class="tiny muted">Используется внутренняя модель в локальной сети.</p>' : viaCodex ? '<p class="tiny muted">Используется вход ChatGPT на этом Маке и лимиты Codex.</p>'
            : '<p class="tiny muted">До $' + info.requestLimitUsd.toFixed(2) + ' за запуск, дневной предел $'
            + info.dailyLimitUsd.toFixed(2) + '. Расход считается по токенам; итоговый счёт — в OpenAI.</p>')
        + '<button class="btn primary" data-oa-generate="' + provider + '">Сгенерировать через ' + name + '</button>'
        + '<p id="oa-feedback" class="save-feedback" role="status"></p>'
        + '<p id="oa-usage" class="tiny muted"></p><div id="oa-preview"></div></section>');
    $('[data-pa-copy]')?.classList.remove('primary');
    const previous = viaQwen ? packageData.qwenGeneration : viaCodex ? packageData.codexCliGeneration : packageData.openaiGeneration;
    if (previous?.result) oaShowResult(previous.result, provider);
    else if (previous) {
        $('[data-oa-generate]').disabled = true;
        $('#oa-feedback').textContent = previous.state === 'running'
            ? 'Запуск уже зарегистрирован. Автоматического повтора не будет.'
            : 'У этого пакета уже был запуск. Для нового запроса подготовьте новое задание.';
    }
};

document.addEventListener('click', async event => {
    const button = event.target.closest('[data-oa-generate]');
    if (!button) return;
    event.preventDefault();
    if (button.disabled || !paCurrentPackage) return;
    const packageId = paCurrentPackage.id;
    const provider = button.dataset.oaGenerate;
    button.disabled = true;
    $('#oa-feedback').textContent = oaName(provider) + ' готовит ответ. Это может занять до двух минут.';
    try {
        const endpoint = {'qwen':'bridge/generate-qwen','codex-cli':'bridge/generate-codex',openai:'bridge/generate'}[provider];
        const result = await localAPI(endpoint, {id: packageId});
        if (paCurrentPackage?.id === packageId && $('#oa-feedback')) oaShowResult(result, provider);
        const fresh = await localAPI('bootstrap');
        LIVE.status = fresh.status;
    } catch (error) {
        if (paCurrentPackage?.id === packageId && $('#oa-feedback')) { $('#oa-feedback').textContent = error.message; if(provider==='qwen')button.disabled=false; }
    }
});

const oaSystemBefore = localSystem;
localSystem = function() {
    const html = oaSystemBefore();
    if (pageRoute !== 'system/connections') return html;
    const info = LIVE?.status?.openai;
    const codex = LIVE?.status?.codexCli;
    if (!info) return html;
    const codexSummary = codex?.available
        ? '<section class="panel section"><h2>Генерация решений · Codex CLI</h2><p>Запуск из Лаборатории через вход ChatGPT на этом Маке.</p><p>Запусков: '
          + fmt(codex.calls) + '. Токенов: ' + fmt(codex.tokens) + '.</p></section>' : '';
    return html + codexSummary + '<section class="panel section"><h2>Генерация решений · OpenAI</h2><p>'
        + (info.available ? 'Ключ доступен. Запуск из Лаборатории — по кнопке.'
            : info.configured ? 'Ключ сохранён и доступен сервису. Генерация выключена по вашему решению.'
            : 'Ключ недоступен. Ручной режим работает.')
        + '</p><p>Модель: ' + esc(info.model) + '. Запусков: ' + fmt(info.calls) + '. Токенов: ' + fmt(info.tokens)
        + '. Расчёт расходов: $' + info.estimatedUsd.toFixed(4) + '.</p>'
        + '<p class="tiny muted">Дневной предел $' + info.dailyLimitUsd.toFixed(2) + '. Для запросов без полученной статистики сохраняется резерв расходов. Итоговый счёт проверяется в OpenAI. '
        + 'Помощники разделов и генерация материалов этим подключением не включаются.</p></section>';
};
const oaRenderBefore = render;
render = function() {
    oaRenderBefore();
    if (oaAvailable() && $('#snapshot-foot')) $('#snapshot-foot').textContent = $('#snapshot-foot').textContent
        .replace('Генерация ИИ выключена.', 'Генерация решений: ' + oaName(oaProvider()) + '. Поиск и синхронизация работают без ИИ.');
    else if (LIVE?.status?.openai?.configured && $('#snapshot-foot')) $('#snapshot-foot').textContent = $('#snapshot-foot').textContent
        .replace('Генерация ИИ выключена.', 'OpenAI: ключ сохранён. Генерация выключена.');
};
