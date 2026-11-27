import { chromium } from 'playwright';
import fs from 'fs';
const exe=process.env.CHROME||'/Users/<you>/Library/Caches/ms-playwright/chromium-1243/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
const U='http://localhost:4420/prototype/';const b=await chromium.launch({executablePath:exe});
const res=[],errs=[];const ok=(n,c,i='')=>{res.push({n,pass:!!c,i:String(i)});if(!c)console.log('FAIL',n,i)};
async function run(vn,vp,mobile){
 const ctx=await b.newContext({viewport:vp,isMobile:mobile,hasTouch:mobile,acceptDownloads:true});const p=await ctx.newPage();
 p.on('console',m=>{if(m.type()==='error')errs.push(vn+': '+m.text())});p.on('pageerror',e=>errs.push(vn+' PAGEERR '+e.message));
 const go=async r=>{await p.goto(U+'#/'+r);await p.waitForTimeout(120)};const T=async s=>(await p.locator(s).first().textContent())||'';const t=s=>vn+': '+s;
 await go('');ok(t('home shows synthetic banner'),(await T('.sim')).includes('Synthetic demonstration data'));
 // compare flow
 await go('compare');await p.click('text=Mobile data');await p.waitForSelector('#gb');
 await p.fill('#gb','0');await p.click('button[type=submit]');ok(t('usage validation error'),(await T('[data-f=gb] .err')).includes('1 to 200'));
 await p.fill('#gb','12');await p.selectOption('#cur','kamau');await p.click('button[type=submit]');await p.waitForSelector('#res article');
 const first=await T('#res article h3');ok(t('results sorted, lowest first'),first.includes('Pwani'),first);
 ok(t('lowest-total label, not "best"'),(await T('#res')).includes('Lowest total under these assumptions')&&!/\bbest\b/i.test(await T('#res')));
 ok(t('stale badge shown'),(await T('#res')).includes('Stale'));
 ok(t('switching callout'),(await T('#res')).includes('Switching callout'));
 await p.click('#res article >> text=Show the maths');ok(t('maths table visible'),await p.locator('#res .maths').first().isVisible());
 const before=await T('#res article .price');await p.fill('#gb','30');await p.waitForTimeout(100);const after=await T('#res article .price');ok(t('assumption edit recalculates'),before!==after,before+'->'+after);
 await p.fill('#gb','999');ok(t('results invalid input error'),(await T('[data-f=gb] .err')).includes('1 to 200'));await p.fill('#gb','12');
 for(const k of ['momo','bank','remit'])await go(`compare/${k}/results`),ok(t(k+' results'),await p.locator('#res article').count()===3);
 await go('compare/power');await p.fill('#kwh','150');ok(t('power maths'),(await T('#pw')).includes('Fixed monthly'));
 // providers + detail
 await go('providers');await p.fill('#pq','zzz');await p.press('#pq','Enter');await p.waitForTimeout(150);ok(t('provider empty state'),(await T('.empty')).includes('No providers match'));
 await go('providers?s=bank&q=');ok(t('provider filter'),await p.locator('article.card').count()===3);
 await go('provider/pwani');ok(t('provider history chart'),await p.locator('svg.chart').count()===1);await p.click('text=Show as table');ok(t('history table'),await p.locator('table tbody tr').count()===12);
 // report form
 await go('report?p=ziwa');await p.click('#rf button[type=submit]');ok(t('report validation'),(await T('[data-f=rw] .err')).includes('at least 10'));
 await p.fill('#rw','Charged KES 50 monthly fee despite free tariff');await p.fill('#rv','50');await p.fill('#rd','2026-11-20');await p.check('#rc');await p.click('#rf button[type=submit]');await p.waitForSelector('#rdone .card');
 ok(t('report success'),(await T('#rdone')).includes('Report received'));
 await go('community');ok(t('community labelled'),(await T('main')).includes('Community-reported — not verified'));
 await go('indicator/hhi');ok(t('HHI 4534'),(await T('main')).includes('4,534'));ok(t('does-not-show panel'),(await T('main')).includes('What this does NOT show'));
 for(const k of ['disp','sw','entry','comp'])await go('indicator/'+k),ok(t(k+' has NOT panel'),(await T('main')).includes('does NOT show'));
 await go('correction');await p.click('#cf button');ok(t('correction validation'),(await T('[data-f=cp] .err')).includes('Choose'));
 // login & staff
 await go('s/queue');ok(t('staff route redirects to login'),p.url().endsWith('#/login'));
 await p.fill('#le','bad');await p.fill('#lp','longenough1');await p.click('#lf button');ok(t('login email error'),(await T('[data-f=le] .err')).includes('valid email'));
 await p.fill('#le','editor@fairmarket.example.test');await p.fill('#lp','wrong-password');await p.click('#lf button');ok(t('login wrong pw'),(await T('[data-f=lp] .err')).includes('don’t match'));
 await p.fill('#lp','correct-horse');await p.click('#lf button');await p.waitForSelector('#mc');await p.fill('#mc','000000');await p.click('#lf button');ok(t('mfa bad'),(await T('[data-f=mc] .err')).includes('isn’t right'));
 await p.fill('#mc','123456');await p.click('#lf button');await p.waitForSelector('h1:has-text("Verification queue")');ok(t('editor lands on queue'),true);
 await p.click('button[data-review="c2"]');await p.click('#rvw button[type=submit]');ok(t('review requires decision'),(await T('[data-f=dec] .err')).includes('Choose'));
 await p.check('input[value=rejected]');await p.click('#rvw button[type=submit]');ok(t('reject needs reason'),(await T('[data-f=why] .err')).includes('required'));
 await p.fill('#why','Does not match the receipt provided.');await p.click('#rvw button[type=submit]');await p.waitForTimeout(150);
 ok(t('decision persists in queue'),!(await T('main')).includes('Withdrawal KES 1,000 charged KES 31'));
 await p.selectOption('#qf','rejected');ok(t('rejected filter shows item'),(await T('main')).includes('KES 31'));
 await go('s/sources');await p.click('button[data-reverify="pwani"]');await p.fill('#rvu','nope');await p.click('#rvf button[type=submit]');ok(t('reverify validation'),(await T('[data-f=rvu] .err')).includes('http'));
 await p.fill('#rvu','https://tariffs.example.test/pwani/tariff.pdf');await p.click('#rvf button[type=submit]');await p.waitForTimeout(150);ok(t('reverified clears stale'),(await T('main')).includes('Verified'));
 await go('s/research');// editor lacks role
 ok(t('RBAC: editor denied research'),(await T('main')).includes('No access'));
 // sign out, researcher
 await p.click('#usr');await p.click('text=Sign out');await go('login');await p.fill('#le','research@fairmarket.example.test');await p.fill('#lp','correct-horse');await p.click('#lf button');await p.fill('#mc','123456');await p.click('#lf button');await p.waitForSelector('#dl1');
 const [d]=await Promise.all([p.waitForEvent('download'),p.click('#dl1')]);const f=await d.path();const txt=fs.readFileSync(f,'utf8');ok(t('CSV download has provenance'),txt.includes('source_url')&&txt.includes('synthetic test data')&&txt.split('\n').length>10,d.suggestedFilename());
 await p.click('#usr');await p.click('text=Sign out');await go('login');await p.fill('#le','dev@fairmarket.example.test');await p.fill('#lp','correct-horse');await p.click('#lf button');await p.fill('#mc','123456');await p.click('#lf button');await p.waitForSelector('#nk');
 await p.click('#nk');await p.click('#kf button[type=submit]');ok(t('key name validation'),(await T('[data-f=kn] .err')).includes('name'));await p.fill('#kn','Test app');await p.click('#kf button[type=submit]');ok(t('key secret shown once'),(await T('#sec')).startsWith('fm_test_'));await p.click('#kc');
 await p.click('button[data-revoke]');await p.click('#kr');await p.waitForTimeout(150);ok(t('revoke key'),(await T('main')).includes('revoked'));
 // theme
 await p.click('#thm');await p.click('text=Dark');await p.waitForTimeout(100);ok(t('dark theme applies'),(await p.getAttribute('html','data-theme'))==='dark');
 await go('states');ok(t('states page'),(await T('main')).includes('Loading'));
 // no horizontal overflow
 for(const r of ['','compare/data/results','provider/kamau','indicator/disp']){await go(r);const ov=await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth);ok(t('no h-scroll '+r),ov<=1,ov)}
 await ctx.close();}
await run('mobile',{width:390,height:800},true);await run('desktop',{width:1280,height:800},false);
await b.close();
const fails=res.filter(r=>!r.pass);console.log(`${res.length-fails.length}/${res.length} checks passed; console errors: ${errs.length}`);if(errs.length)console.log(errs);
fs.writeFileSync('../design/verification-results.md',`# Verification results\n\nRun: \`node tools/clickthrough.mjs\` (Playwright, cached Chromium, desktop 1280x800 and mobile 390x800) against the prototype served on port 4420.\n\n**${res.length-fails.length}/${res.length} checks passed. Console errors: ${errs.length}.**\n\n| Check | Result |\n|---|---|\n${res.map(r=>`| ${r.n} | ${r.pass?'pass':'FAIL '+r.i} |`).join('\n')}\n\nContrast: see contrast-results.md.\n`);
