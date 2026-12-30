/* Read-only public-page audit. No interaction with live forms or third-party requests. */
const fs = require('node:fs');
const { chromium } = require(process.env.ORCHESTRA_PLAYWRIGHT_MODULE || 'playwright');
const urls = JSON.parse(fs.readFileSync(0,'utf8'));
const viewports = [['Компьютер',1366,768],['Телефон',390,844]];

async function snapshot(browser,url,name,width,height) {
    const host=new URL(url).hostname;
    const hosts=new Set([host,host.startsWith('www.')?host.slice(4):'www.'+host]);
    const context=await browser.newContext({viewport:{width,height},isMobile:name==='Телефон',hasTouch:name==='Телефон',serviceWorkers:'block'});
    try {
        await context.route('**/*',route=>{
            const request=route.request();const address=new URL(request.url());
            if(['http:','https:'].includes(address.protocol)&&hosts.has(address.hostname)&&['GET','HEAD'].includes(request.method()))return route.continue();
            return route.abort();
        });
        const page=await context.newPage();
        const response=await page.goto(url,{waitUntil:'domcontentloaded',timeout:12000});
        if(!response||!response.ok())throw Error('HTTP '+(response?.status()||'без ответа'));
        await page.waitForTimeout(700);
        const observed=await page.evaluate(()=>{
            const compact=(value,limit=110)=>String(value||'').replace(/\s+/g,' ').trim().slice(0,limit);
            const label=el=>compact(el.innerText||el.getAttribute('aria-label')||el.getAttribute('title')||el.getAttribute('placeholder')||el.getAttribute('name')||(['button','submit'].includes(el.type)?el.value:''));
            const visible=el=>{
                const rect=el.getBoundingClientRect();const style=getComputedStyle(el);
                return rect.width>0&&rect.height>0&&style.visibility!=='hidden'&&style.display!=='none'&&style.opacity!=='0';
            };
            const first=el=>{const r=el.getBoundingClientRect();return r.top<innerHeight&&r.bottom>0&&r.left<innerWidth&&r.right>0;};
            const h=[...document.querySelectorAll('h1,h2,h3')].filter(visible).map(el=>({уровень:el.tagName,текст:label(el)})).filter(x=>x.текст).slice(0,10);
            const controls=[...document.querySelectorAll('button,a,[role=button],input[type=submit],input[type=button]')].filter(visible).map(el=>({el,текст:label(el),href:el.getAttribute('href')||''}));
            const cta=controls.filter(row=>row.текст&&/заяв|консульта|связ|заказ|скач|получ|позвон|отправ|контакт|подобр|купить|callback|contact|request|tel:|mailto:/i.test(row.текст+' '+row.href));
            const actions=cta.slice(0,10).map(row=>({название:row.текст,на_первом_экране:first(row.el)}));
            const forms=[...document.querySelectorAll('form')].filter(visible).slice(0,3).map(form=>({название:compact(form.getAttribute('aria-label')||form.id||'Форма'),на_первом_экране:first(form),поля:[...form.querySelectorAll('input,textarea,select')].filter(el=>visible(el)&&!['hidden','button','submit'].includes(el.type)).slice(0,8).map(el=>({название:compact(el.labels?.[0]?.innerText||label(el)||el.type),тип:el.type,обязательное:el.required}))}));
            const navigation=[...document.querySelectorAll('nav a,header a,[role=navigation] a')].filter(visible).map(label).filter(Boolean);
            const fixed=controls.filter(row=>{let el=row.el;while(el&&el!==document.body){if(['fixed','sticky'].includes(getComputedStyle(el).position))return true;el=el.parentElement;}return false;}).map(row=>row.текст).filter(Boolean);
            const style=el=>{if(!el)return null;const c=getComputedStyle(el);return {шрифт:c.fontFamily,размер:c.fontSize,цвет:c.color,фон:c.backgroundColor,скругление:c.borderRadius,граница:c.borderColor,отступ:c.padding};};
            const visual={страница:style(document.body),шапка:style(document.querySelector('header')),заголовок:style(document.querySelector('h1')),CTA:style(cta[0]?.el),поле:style(document.querySelector('form input:not([type=hidden]),form select'))};
            return {заголовок:document.title,заголовки:h,действия:actions,формы:forms,навигация:[...new Set(navigation)].slice(0,8),закреплённые_действия:[...new Set(fixed)].slice(0,6),визуальные_признаки:visual,ширина_страницы:document.documentElement.scrollWidth,ширина_окна:innerWidth,горизонтальное_переполнение:document.documentElement.scrollWidth>innerWidth+2};
        });
        return {экран:name,viewport:width+'×'+height,состояние:'Отрисованный DOM прочитан',...observed};
    } catch (error) {return {экран:name,viewport:width+'×'+height,состояние:'Осмотр недоступен',причина:String(error.message).slice(0,180)};}
    finally {await context.close();}
}

(async()=>{
    let browser;
    try {browser=await chromium.launch({channel:'chrome',headless:true});}
    catch {browser=await chromium.launch({headless:true});}
    try {
        const results=[];
        for(let i=0;i<urls.length;i+=2){
            const batch=urls.slice(i,i+2);
            results.push(...await Promise.all(batch.map(async url=>({URL:url,экраны:await Promise.all(viewports.map(([name,width,height])=>snapshot(browser,url,name,width,height)))}))));
        }
        process.stdout.write(JSON.stringify(results));
    } finally {await browser.close();}
})().catch(error=>{process.stderr.write(String(error.message).slice(0,400));process.exitCode=1;});
