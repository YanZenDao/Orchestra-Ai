// Проверка прямого входа и обновления без переходов из других разделов.
const { chromium } = require(process.env.ORCHESTRA_PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');

async function check(browser, base, route, tab) {
    const page = await browser.newPage({ viewport: { width: 1031, height: 805 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    try {
        for (const action of ['open', 'reload']) {
            if (action === 'open') await page.goto(base + '#' + route);
            else await page.reload();
            await page.waitForFunction(() => !window.OSR_BOOTSTRAP_PENDING &&
                document.querySelector('#main h1, dialog[open]'));
            const screen = await page.evaluate(() => ({
                title: document.querySelector('#main h1')?.innerText,
                section: document.querySelector('.vector-kit h2')?.innerText,
                dialog: document.querySelector('dialog[open]')?.innerText,
            }));
            assert.ok(!screen.dialog, screen.dialog);
            assert.ok(screen.title, route);
            if (tab) {
                assert.equal(screen.title, 'UI-кит Вектора');
                assert.equal(screen.section, tab);
            }
            assert.deepEqual(errors, [], route + ' ' + action);
        }
    } finally {
        await page.close();
    }
}

async function main() {
    const base = 'http://127.0.0.1:' + (process.argv[2] || 8793) + '/';
    const browser = await chromium.launch({ executablePath: process.env.ORCHESTRA_CHROMIUM });
    try {
        const tabs = {
            basis: 'Основы', navigation: 'Навигация', controls: 'Поля и действия',
            buttons: 'Кнопки', tables: 'Таблицы', cards: 'Карточки',
            charts: 'Графики', states: 'Состояния и доступность',
        };
        for (const [section, title] of Object.entries(tabs)) {
            await check(browser, base, 'system/ui-kit?section=' + section, title);
        }
        for (const route of ['competitors/overview', 'competitors/sources', 'seo/page', 'research/flow', 'research/option']) {
            await check(browser, base, route);
        }
        console.log('Прямой вход и обновление проверены для 13 адресов.');
    } finally {
        await browser.close();
    }
}

main().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
