import { chromium } from 'playwright';
import fs from 'fs';
const exe=process.env.CHROME||'/Users/<you>/Library/Caches/ms-playwright/chromium-1243/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing';
// DSL helpers: low-fi grayscale
const h=(t)=>`<div class="h">${t}</div>`,p=(t)=>`<div class="p">${t}</div>`,bx=(t,x='')=>`<div class="bx ${x}">${t}</div>`,bt=(t,x='')=>`<div class="bt ${x}">${t}</div>`,inp=(l,x='')=>`<div class="in ${x}"><i>${l}</i><b></b></div>`,tag=t=>`<span class="tg">${t}</span>`,note=n=>`<span class="n">${n}</span>`;
const chips=a=>`<div class="chs">${a.map(c=>`<span>${c}</span>`).join('')}</div>`,tabs=a=>`<div class="tabs">${a.map((c,i)=>`<span ${i==0?'class=on':''}>${c}</span>`).join('')}</div>`,top=(m)=>`<div class="top">▣ FairMarket<span>${m?'':'Compare · Providers · Indicators · Report'}</span><span>${m?'☰':'Staff sign in'}</span></div>`;
const ph=(title,body,ann,tb=true)=>`<figure><figcaption>${title}</figcaption><div class="ph">${top(true)}<div class="body">${body}</div>${tb?tabs(['Compare','Providers','Indicators','Report']):''}</div><ul class="an">${ann.map((a,i)=>`<li><b>${i+1}</b> ${a}</li>`).join('')}</ul></figure>`;
const dk=(title,body,ann,side)=>`<figure class="w"><figcaption>${title}</figcaption><div class="dk">${top(false)}<div class="dkb">${side?`<aside>${side.map(s=>`<div>${s}</div>`).join('')}</aside>`:''}<div class="body">${body}</div></div></div><ul class="an">${ann.map((a,i)=>`<li><b>${i+1}</b> ${a}</li>`).join('')}</ul></figure>`;
const price=(n,t,x='')=>bx(`<div class="r"><b>${n}</b><b>${t}</b></div>${tag('✔ Verified · date')} ${tag('Synthetic')}<div class="l"></div>▸ Show the maths`,x);
const sheets={
'01-navigation-onboarding':['Navigation, entry and sign in',[
 ph('Mobile home (no account needed)',h('Compare what you really pay.')+p('Tell us what you use…')+bt('Compare in 30 seconds','pri')+chips(['Mobile data','Mobile money','Bank','Send money'])+bx('How we show prices: source + date + stale flag'),['Primary action above the fold','Four categories as large chips','Trust explainer; no sign-up needed']),
 ph('Mobile bottom tab bar + menu',h('Menu')+bx('Theme: System / Light / Dark')+bx('Staff sign in')+bx('How it works')+bx('Provider: request a correction'),['4 primary tabs; secondary items in ☰','Theme choice persists']),
 dk('Desktop public header',bx('Hero: compare in 30 seconds')+`<div class="g2">${bx('Mobile data')}${bx('Mobile money')}${bx('Bank')}${bx('Remittance')}</div>`,['Top nav replaces tab bar ≥760px','Category cards']),
 ph('Staff sign in + MFA',h('Staff sign in')+inp('Email')+inp('Password')+bt('Continue','pri')+p('Then: 6-digit code')+inp('Code'),['Inline errors under fields','TOTP step for all staff roles'],false)]],
'02-compare-flow':['Compare in 30 seconds (mobile)',[
 ph('Step 1: choose',tabs(['● ○ ○'])+h('What do you want to compare?')+chips(['Mobile data','Mobile money','Bank','Send money','Electricity (info)']),['Progress bar 1/3','Electricity is information only']),
 ph('Step 2: your usage',tabs(['● ● ○'])+h('Mobile data')+inp('GB per month')+inp('Current provider (optional)')+bt('See my monthly costs','pri'),['Plain-language inputs with hints','Current provider enables switching callout']),
 ph('Step 3: results',h('Your monthly cost')+bx('▾ Your assumptions (editable)')+p('Sorted by lowest total under your assumptions — not a recommendation')+price('Provider A','KES 1,200','hl')+price('Provider B','KES 1,350'),['Assumptions visible and editable; recalculates live','Cards: total, badges, show the maths','Stale prices flagged and explained'])]],
'03-results-detail':['Results: maths, switching, sources',[
 ph('Show the maths expanded',bx('Provider B  KES 1,350')+bx('<div class="r"><span>Bundles needed</span><span>1,350</span></div><div class="r"><span>Excise (if excluded)</span><span>0</span></div><div class="r"><b>Total</b><b>1,350</b></div>')+bx('Switching callout: saves KES X/mo, one-off KES Y, payback N months')+bx('▸ Conditions & source'),['Every line item with formula','Payback calculation shown']),
 ph('Community-reported (kept separate)',h('Community-reported prices')+bx('◇ Community-reported — not verified<br>Provider A 10 GB KES 780 (seen date)','dash')+p('Not included in totals'),['Dashed border + label, never merged into totals'],true),
 dk('Desktop results',`<div class="g2">${bx('Assumptions form')}<div>${price('A','1,200','hl')}${price('B','1,350')}${price('C','1,380')}</div></div>`,['Assumptions left, results right','Same components as mobile'])]],
'04-provider-history':['Provider page, history, directory',[
 ph('Provider directory',inp('Search')+inp('Category ▾')+bx('Provider A · services · badges')+bx('Provider B · services · badges'),['Search + filter','Empty state: "No providers match" + clear']),
 ph('Provider detail',h('Provider A')+tag('⚠ Stale · 89 days')+bx('About / coverage')+bx('Price history: line chart + "Show as table"')+bx('Sources: label, retrieved date, method, URL')+bx('Community-reported','dash')+bt('Report a price','pri'),['Chart has accessible table alternative','Source list is first-class','Correction request link for providers'],true),
 dk('Desktop provider',`<div class="g2">${bx('Chart')}${bx('Sources + switching')}</div>`+bx('Community-reported','dash'),['Two-column on desktop'])]],
'05-data-entry-report':['User price report (data entry)',[
 ph('Report form',h('Report a price you saw')+bx('◇ Community-reported — not verified','dash')+inp('Provider')+inp('What did you see?')+inp('Price')+inp('Date seen')+inp('Evidence (png/jpg/pdf ≤3MB)')+bt('☐ Consent notice')+bt('Send report','pri'),['Evidence guidance: hide personal details','Consent checkbox before submit','Honeypot field (hidden) for bots']),
 ph('Success + error states',bx('✔ Report received · FM-R-1006 · Pending')+bx('✖ Date in the future → inline error under field','err')+bx('Network error → "Your text is saved. Try again."'),['Reference number and status','Errors inline and announced to screen readers'],false),
 ph('Community list',h('Community reports')+bx('◇ Not verified card','dash')+bx('✔ Checked by editor card')+bx('Not accepted card + reason'),['Status always visible'],true)]],
'06-verification-queue':['Editor: verification queue and sources',[
 dk('Verification queue',bx('Counts: Pending · Verified · Rejected · Stale sources')+inp('Search')+bx('table: Provider | Report | Evidence | Status | Review'),['Filters: status, search','Review opens dialog'],['Verification queue','Source registry']),
 dk('Review dialog',bx('Report + evidence preview<br>Published source + retrieval date<br>Duplicate hint')+bx('( ) Confirm  ( ) Ask for evidence  ( ) Not accepted<br>Reason (required unless confirm)')+bt('Save decision','pri'),['Decision + reason logged in audit','Reporter sees reason'],['Verification queue','Source registry']),
 dk('Source registry',bx('table: Provider | Source | Method | Retrieved | Status | Re-verify')+bx('Official dataset adapters: NOT CONNECTED (design only)'),['Stale monitor drives work','Adapters shown honestly as unconnected'],['Verification queue','Source registry'])]],
'07-indicators':['Competition indicators',[
 ph('Indicator list',h('Competition indicators')+bx('Provider concentration (HHI)')+bx('Price dispersion')+bx('Switching-cost index')+bx('Entry barriers (documented)')+bx('Complaints per 100k'),['Neutral titles; no verdict words'],true),
 ph('Indicator page',bx('Value 4,534 + bars')+bx('▾ Show the maths')+bx('Method')+bx('WHAT THIS DOES NOT SHOW','err'),['Value, maths, method, then limits','"Does NOT show" always present'],true),
 dk('Desktop indicator',`<div class="g2">${bx('Data table with freshness badges')}${bx('Method + NOT panel','err')}</div>`,['Source + date on every number'])]],
'08-research-reports':['Researcher dashboard and exports',[
 dk('Research dashboard',bx('Tariff snapshot: category filter · Download CSV · History CSV')+bx('Compare history chart + table')+bx('Source-linked reports list'),['CSV includes source_url, retrieved, data class','Reports link to indicator pages'],['Research dashboard','Indicators']),
 ph('Mobile research (read-only)',h('Research')+bx('Downloads')+bx('Reports'),['Desktop-first; mobile for quick download'],false)]],
'09-api-portal':['API key portal (approved developers)',[
 dk('API keys',bx('✔ Application approved · sandbox only')+bx('table: Name | Key prefix | Rate limit | Last used | Revoke')+bt('Create key','pri')+bx('Example request / response (sandbox)'),['Key secret shown once','Revoke requires confirm','Only verified data served'],['API keys']),
 dk('Create key dialog',inp('Key name')+bx('Scopes: comparisons:read, history:read')+bt('Create','pri')+bx('Secret fm_test_… (copy now)'),['Validation inline'],['API keys'])]],
'10-admin-settings-notifications':['Admin, profile, notifications',[
 dk('Users and audit',bx('Users: email | role | MFA')+bx('Audit log: who did what, when'),['Role-based access','Audit entries for decisions and keys'],['Verification queue','Source registry','Research','API keys','Users & audit']),
 ph('Notifications (planned)',h('Alerts')+bx('Price you follow changed')+bx('Your report was checked')+p('Email only; opt-in; low data'),['Opt-in alerts; no push in MVP'],false),
 ph('Settings',h('Settings')+bx('Theme')+bx('Language: English / Kiswahili (planned)')+bx('Data saver: no images'),['Low-data mode default on mobile'],false)]],
'11-states':['Empty, loading, error, success',[
 ph('Loading',bx('▭▭▭▭ skeleton')+bx('▭▭▭'),['Skeleton, no spinner-only'],false),ph('Empty',bx('No community reports yet. [Report a price]','dash'),['Empty state offers next action'],false),
 ph('Error',bx('✖ We couldn\'t load prices. Your assumptions are saved. [Try again]','err'),['Never lose inputs'],false),ph('Stale',bx('⚠ Stale · last verified 89 days ago. Price may have changed.'),['Plain-language stale warning'],false)]]
};
const css=`*{box-sizing:border-box}body{margin:0;background:#eee;font:13px/1.35 Helvetica,Arial,sans-serif;color:#222;padding:20px}h1{font-size:20px}
.row{display:flex;gap:24px;flex-wrap:wrap;align-items:flex-start}figure{margin:0}figcaption{font-weight:700;margin-bottom:6px}figure.w{width:760px}
.ph{width:300px;height:560px;border:3px solid #444;border-radius:22px;background:#fff;display:flex;flex-direction:column;overflow:hidden}.dk{border:3px solid #444;border-radius:8px;background:#fff;min-height:330px}
.top{background:#ddd;padding:8px 10px;display:flex;gap:8px;font-weight:700;align-items:center;border-bottom:1px solid #999}.top span{font-weight:400;margin-left:auto;font-size:11px}
.body{padding:10px;flex:1;overflow:hidden}.dkb{display:flex}.dkb aside{width:150px;background:#f2f2f2;border-right:1px solid #aaa;padding:8px}.dkb aside div{padding:6px;border-bottom:1px solid #ccc}.dkb .body{flex:1}
.h{font-weight:700;font-size:16px;margin:4px 0 8px}.p{color:#555;margin-bottom:8px}.bx{border:1.5px solid #666;background:#f7f7f7;padding:8px;margin-bottom:8px;border-radius:4px}.bx.hl{border-width:3px}.bx.dash{border-style:dashed;background:#eee}.bx.err{border-color:#222;background:#ddd;font-weight:700}
.bt{border:2px solid #444;border-radius:8px;padding:9px;text-align:center;margin:6px 0;font-weight:700}.bt.pri{background:#555;color:#fff}.in{margin-bottom:8px}.in i{display:block;font-style:normal;font-size:11px;font-weight:700}.in b{display:block;height:28px;border:1.5px solid #666;background:#fff;border-radius:4px}
.tg{border:1px solid #666;border-radius:9px;padding:1px 6px;font-size:10px;background:#fff}.chs{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}.chs span{border:1.5px solid #666;border-radius:14px;padding:6px 10px}
.tabs{display:flex;border-top:1px solid #999;background:#eee}.tabs span{flex:1;text-align:center;padding:8px 2px;font-size:11px}.tabs span.on{font-weight:700;border-top:3px solid #444}
.r{display:flex;justify-content:space-between;margin-bottom:4px}.l{height:6px;background:#ccc;margin:6px 0}.g2{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.an{list-style:none;padding:0;margin:8px 0 0;max-width:300px;font-size:11px}figure.w .an{max-width:760px}.an b{display:inline-block;background:#444;color:#fff;border-radius:50%;width:16px;height:16px;text-align:center;font-size:10px;line-height:16px}
.n{font-size:10px}`;
fs.mkdirSync('../design/wireframes',{recursive:true});
const b=await chromium.launch({executablePath:exe});const pg=await b.newPage({viewport:{width:1100,height:800}});
let idx='<!doctype html><meta charset=utf-8><title>FairMarket wireframes</title><style>body{font:16px system-ui;padding:24px}</style><h1>FairMarket wireframes (low-fidelity, grayscale)</h1><p>Annotated sheets. Rendered with a script; PNGs alongside.</p><ul>';
for(const [k,[t,frames]] of Object.entries(sheets)){const html=`<!doctype html><meta charset=utf-8><title>${t}</title><style>${css}</style><h1>${t}</h1><div class="row">${frames.join('')}</div><p style="margin-top:20px;font-size:11px">Low-fi wireframe. Synthetic placeholder content. See hifi/ and prototype/ for the polished version.</p>`;fs.writeFileSync(`../design/wireframes/${k}.html`,html);await pg.setContent(html);await pg.screenshot({path:`../design/wireframes/${k}.png`,fullPage:true});idx+=`<li><a href="${k}.html">${t}</a> (<a href="${k}.png">png</a>)</li>`}
fs.writeFileSync('../design/wireframes/index.html',idx+'</ul>');await b.close();console.log('ok');
