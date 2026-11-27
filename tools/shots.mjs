import { chromium } from 'playwright';
import fs from 'fs';
const exe=process.env.CHROME||'/Users/<you>/Library/Caches/ms-playwright/chromium-1243/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
const b=await chromium.launch({executablePath:exe});
const S=[['home',''],['compare-choose','compare'],['compare-usage','compare/data'],['compare-results','compare/data/results'],['compare-momo','compare/momo/results'],['compare-remit','compare/remit/results'],['provider','provider/pwani'],['providers','providers'],['report','report?p=ziwa'],['community','community'],['indicator-hhi','indicator/hhi'],['indicator-disp','indicator/disp'],['methodology','methodology'],['states','states'],['login','login']];
const STAFF=[['queue','s/queue','editor'],['sources','s/sources','editor'],['research','s/research','research'],['api','s/api','dev'],['admin','s/admin','admin']];
fs.mkdirSync('../design/screenshots',{recursive:true});fs.mkdirSync('../design/hifi/img',{recursive:true});
const only=process.argv[2];
for(const [vn,vp,mob] of [['mobile',{width:390,height:844},true],['desktop',{width:1280,height:860},false]])for(const th of ['light','dark']){
 const ctx=await b.newContext({viewport:vp,isMobile:mob,hasTouch:mob,colorScheme:th});const p=await ctx.newPage();
 await p.addInitScript(t=>{try{localStorage.setItem('fm-theme',t)}catch(e){}},th);
 const shot=async(n)=>{await p.waitForTimeout(150);await p.screenshot({path:`../design/hifi/img/${n}-${vn}-${th}.png`,fullPage:true})};
 for(const [n,r] of S){if(only&&n!==only)continue;await p.goto('http://localhost:4420/prototype/#/'+r);await shot(n)}
 for(const [n,r,role] of STAFF){if(only&&n!==only)continue;await p.goto('http://localhost:4420/prototype/#/login');await p.fill('#le',role+'@fairmarket.example.test');await p.fill('#lp','correct-horse');await p.click('#lf button');await p.fill('#mc','123456');await p.click('#lf button');await p.goto('http://localhost:4420/prototype/#/'+r);await shot(n)}
 await ctx.close();}
await b.close();
