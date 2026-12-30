/* Render generated local HTML without network, scripts, or form submission. */
const fs = require('node:fs');
const { chromium } = require(process.env.ORCHESTRA_PLAYWRIGHT_MODULE || 'playwright');
const {html} = JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{
    let browser;
    try { browser=await chromium.launch({channel:'chrome',headless:true}); }
    catch { browser=await chromium.launch({headless:true}); }
    try {
        const screens=[];
        for(const [label,width,height] of [['Компьютер',1280,800],['Телефон',390,844]]){
            const context=await browser.newContext({viewport:{width,height},javaScriptEnabled:false,serviceWorkers:'block'});
            await context.route('**/*',route=>route.abort());
            const page=await context.newPage();await page.setContent(html,{waitUntil:'domcontentloaded'});
            const info=await page.evaluate(()=>({overflow:document.documentElement.scrollWidth>innerWidth+2,
                height:document.documentElement.scrollHeight,controls:document.querySelectorAll('button,input,select,textarea,details').length}));
            const png=await page.screenshot({fullPage:info.height<=height*1.35,animations:'disabled'});
            screens.push({label,width,height,overflow:info.overflow,controls:info.controls,png:png.toString('base64')});await context.close();
        }
        process.stdout.write(JSON.stringify(screens));
    } finally { await browser.close(); }
})().catch(err=>{process.stderr.write(String(err));process.exit(1);});
