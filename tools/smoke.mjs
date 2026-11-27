import { chromium } from 'playwright';
const exe=process.env.CHROME||'/Users/<you>/Library/Caches/ms-playwright/chromium-1243/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
const b=await chromium.launch({executablePath:exe});const p=await b.newPage({viewport:{width:390,height:800}});const errs=[];
p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});p.on('pageerror',e=>errs.push('PAGEERR '+e.message));
for(const r of ['','compare','compare/data','compare/data/results','compare/momo/results','compare/bank/results','compare/remit/results','compare/power','providers','provider/pwani','report','community','indicators','indicator/hhi','indicator/disp','indicator/sw','indicator/entry','indicator/comp','methodology','correction','login','states']){await p.goto('http://localhost:4420/prototype/#/'+r);await p.waitForTimeout(80);const h=await p.locator('h1').first().textContent();console.log(r||'/',h)}
console.log('errors',errs);await b.close();
