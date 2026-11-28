(() => {
const F = FM, $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const S = { role: null, step: null, a: JSON.parse(JSON.stringify(F.DEFAULTS)), reports: F.REPORTS.map(r => ({...r})), keys: F.APIKEYS.map(k => ({...k})), audit: [], qf: 'pending', qs: '', theme: 'system', mfa: null, err: false };
const ROLES = { editor: 'Editor', research: 'Researcher', dev: 'Developer', admin: 'Admin' };
const ic = {
 scale: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 8h16M4 16h16"/></svg>',
 list: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h10"/></svg>',
 flag: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M5 21V4h11l-2 4 2 4H5"/></svg>',
 chart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 20V4M4 20h16M8 15l4-4 3 3 5-6"/></svg>',
 book: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M5 4h10a4 4 0 014 4v12H9a4 4 0 01-4-4z"/></svg>'
};
const logo = '<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M3 9a3 3 0 013-3h12l11 10-11 10H6a3 3 0 01-3-3z" fill="var(--tag)" stroke="var(--ink)" stroke-width="2"/><circle cx="8" cy="16" r="1.8" fill="var(--ink)"/><path d="M13 13h9M13 19h9" stroke="var(--ink)" stroke-width="2.4" stroke-linecap="round"/></svg>';
const say = m => { $('#live').textContent = m; };
const toast = m => { const t = document.createElement('div'); t.className = 'toast'; t.setAttribute('role', 'status'); t.textContent = m; document.body.append(t); setTimeout(() => t.remove(), 3200); say(m); };
const prov = id => F.P.find(p => p.id === id);
const date = d => new Date(d + 'T00:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
const syn = '<span class="badge b-syn">Synthetic demonstration data</span>';
const vbadge = p => p.stale ? `<span class="badge b-stale">⚠ Stale · last verified ${p.age} days ago</span>` : `<span class="badge b-verified">✔ Verified · ${date(p.verified)}</span>`;
const cbadge = '<span class="badge b-community">◇ Community-reported — not verified</span>';
const savePref = v => { try { localStorage.setItem('fm-theme', v); } catch (e) {} };
function applyTheme() { document.documentElement.setAttribute('data-theme', S.theme === 'system' ? (matchMedia('(prefers-color-scheme:dark)').matches ? 'dark' : 'light') : S.theme); }
try { const t = localStorage.getItem('fm-theme'); if (t) S.theme = t; } catch (e) {}
applyTheme();

// ---------- layout ----------
const CNAV = [['#/compare', 'Compare', ic.scale], ['#/providers', 'Providers', ic.list], ['#/indicators', 'Indicators', ic.chart], ['#/report', 'Report a price', ic.flag], ['#/methodology', 'How it works', ic.book]];
const SNAV = { editor: [['#/s/queue', 'Verification queue'], ['#/s/sources', 'Source registry']], research: [['#/s/research', 'Research dashboard'], ['#/indicators', 'Indicators']], dev: [['#/s/api', 'API keys']], admin: [['#/s/queue', 'Verification queue'], ['#/s/sources', 'Source registry'], ['#/s/research', 'Research dashboard'], ['#/s/api', 'API keys'], ['#/s/admin', 'Users & audit']] };
function shell(body, cur, staff) {
  const nav = staff ? SNAV[S.role] : CNAV;
  const link = ([h, t]) => `<a href="${h}" ${h === cur ? 'aria-current="page"' : ''}>${t}</a>`;
  return `<header class="top"><div class="top-in"><a class="logo" href="#/">${logo}FairMarket</a>
  <nav aria-label="Main">${(staff ? SNAV[S.role] : CNAV).slice(0, staff ? 0 : 5).map(link).join('')}</nav><span class="spacer"></span>
  <button class="btn sec sm" id="thm" aria-haspopup="menu" aria-expanded="false">Theme</button>
  ${S.role ? `<button class="btn sec sm" id="usr" aria-haspopup="menu" aria-expanded="false">${ROLES[S.role]} ▾</button>` : '<a class="btn sec sm" href="#/login">Staff sign in</a>'}</div></header>
  <main id="main" tabindex="-1">${staff ? `<div class="layout"><nav class="sidebar" aria-label="Staff">${nav.map(link).join('')}</nav><div>${body}</div></div>
   <div class="row mnav" style="margin-bottom:12px">${nav.map(([h, t]) => `<a class="chip" href="${h}" ${h === cur ? 'aria-current="page"' : ''}>${t}</a>`).join('')}</div>` : body}
  <footer class="muted" style="margin-top:32px;font-size:.85rem">FairMarket compares published and reported prices. It does not rate providers or allege wrongdoing. <a href="#/methodology">Methodology</a> · <a href="#/states">Design states</a> · <a href="#/correction">Providers: request a correction</a></footer></main>
  ${staff ? '' : `<nav class="tabbar" aria-label="Primary">${CNAV.slice(0, 4).map(([h, t, i]) => `<a href="${h}" ${h === cur ? 'aria-current="page"' : ''}>${i}${t.replace('Report a price', 'Report')}</a>`).join('')}</nav>`}`;
}
// ---------- charts ----------
function lineChart(series, months, unit, title) {
  const W = 420, H = 260, m = { l: 48, r: 16, t: 16, b: 28 };
  const all = series.flatMap(s => s.data), lo = Math.min(...all) * 0.9, hi = Math.max(...all) * 1.08 || 1, rng = hi - lo || 1;
  const x = i => m.l + i * (W - m.l - m.r) / (months.length - 1), y = v => H - m.b - (v - lo) / rng * (H - m.t - m.b);
  const cols = ['var(--chart-1)', 'var(--chart-2)', 'var(--chart-3)', 'var(--chart-4)'], dash = ['', '6 4', '2 3', '10 3 2 3'];
  let g = '';
  for (let i = 0; i <= 4; i++) { const v = lo + rng * i / 4, yy = y(v); g += `<line class="gr" x1="${m.l}" x2="${W - m.r}" y1="${yy}" y2="${yy}"/><text x="${m.l - 6}" y="${yy + 4}" text-anchor="end">${unit === '%' ? v.toFixed(1) : Math.round(v)}</text>`; }
  months.forEach((mo, i) => { if (i % 3 === 0 || months.length < 8) g += `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${mo}</text>`; });
  const lines = series.map((s, k) => `<polyline fill="none" stroke="${cols[k % 4]}" stroke-width="3" stroke-dasharray="${dash[k % 4]}" points="${s.data.map((v, i) => x(i) + ',' + y(v)).join(' ')}"/>${s.data.map((v, i) => i && v !== s.data[i - 1] ? `<circle cx="${x(i)}" cy="${y(v)}" r="5" fill="${cols[k % 4]}" stroke="var(--surface)" stroke-width="2"/>` : '').join('')}`).join('');
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(title)}: line chart, table below"><line class="ax" x1="${m.l}" x2="${m.l}" y1="${m.t}" y2="${H - m.b}"/><line class="ax" x1="${m.l}" x2="${W - m.r}" y1="${H - m.b}" y2="${H - m.b}"/>${g}${lines}</svg>
  <div class="row" style="margin:6px 0">${series.map((s, k) => `<span class="row" style="gap:4px"><svg width="28" height="10" aria-hidden="true"><line x1="0" x2="28" y1="5" y2="5" stroke="${cols[k % 4]}" stroke-width="3" stroke-dasharray="${dash[k % 4]}"/></svg>${esc(s.label)}</span>`).join('')}</div>`;
}
// ---------- views ----------
const views = {};
views.home = () => shell(`
 <section class="hero"><p class="badge b-syn" style="margin-bottom:12px">Prototype with synthetic data</p><h1>Compare what you really pay.</h1>
 <p>Tell us what you use. We add up the monthly cost for each provider, show the maths, and tell you how recent the price is.</p>
 <a class="btn tag" href="#/compare">Compare in 30 seconds</a></section>
 <h2>Pick what you want to compare</h2>
 <div class="grid c2">${['data', 'momo', 'bank', 'remit'].map(k => `<a class="card" style="text-decoration:none;color:inherit" href="#/compare/${k}"><h3>${F.SECTORS[k].name}</h3><p class="muted">${F.P.filter(p => p.sector === k).length} providers · ${F.SECTORS[k].ask}</p></a>`).join('')}</div>
 <div class="callout"><strong>How we show prices.</strong> Every price has a source and a date. Prices we have not re-checked for ${F.STALE_DAYS} days are marked <em>Stale</em>. Prices reported by people like you are shown separately and are never mixed into totals.</div>
 <div class="grid c2"><div class="card"><h3>Seen a different price?</h3><p>Tell us what you were charged, with a receipt or screenshot if you have one.</p><a class="btn sec" href="#/report">Report a price</a></div>
 <div class="card"><h3>Market indicators</h3><p>How concentrated is a market? How far apart are prices? Each page explains the method and what it does <em>not</em> show.</p><a class="btn sec" href="#/indicators">See indicators</a></div></div>`, '#/');

views.compare = () => shell(`<div class="stepper" aria-label="Step 1 of 3"><span class="on"></span><span></span><span></span></div><h1>What do you want to compare?</h1><p class="muted">Step 1 of 3. Pick one.</p>
 <div class="chips" role="group" aria-label="Choose a category">${['data', 'momo', 'bank', 'remit'].map(k => `<a class="chip" href="#/compare/${k}">${F.SECTORS[k].name}</a>`).join('')}<a class="chip" href="#/compare/power">Electricity (info only)</a></div>
 <div class="callout">Not seeing what you use? Insurance and more tariffs come later; we only add a category when we can source its prices.</div>`, '#/compare');

function inputField(id, label, hint, val, min, max, step = 1) { return `<div class="field" data-f="${id}"><label for="${id}">${label}</label>${hint ? `<div class="hint" id="${id}h">${hint}</div>` : ''}<input id="${id}" type="number" inputmode="decimal" min="${min}" max="${max}" step="${step}" value="${val}" ${hint ? `aria-describedby="${id}h ${id}e"` : `aria-describedby="${id}e"`}><div class="err" id="${id}e" role="alert"></div></div>`; }
const IN = {
 data: a => inputField('gb', 'Data you use per month (GB)', 'Check Settings → Data usage on your phone.', a.gb, 1, 200),
 momo: a => `<div class="assume">${inputField('sends', 'Sends per month', '', a.sends, 0, 200)}${inputField('sendAmt', 'Typical send (KES)', '', a.sendAmt, 10, 250000)}${inputField('wds', 'Withdrawals per month', '', a.wds, 0, 200)}${inputField('wdAmt', 'Typical withdrawal (KES)', '', a.wdAmt, 10, 250000)}${inputField('ussd', 'Menu (USSD) sessions per month', '', a.ussd, 0, 500)}</div>`,
 bank: a => `<div class="assume">${inputField('atmOwn', 'Own-bank ATM withdrawals', '', a.atmOwn, 0, 60)}${inputField('atmOther', 'Other-bank ATM withdrawals', '', a.atmOther, 0, 60)}${inputField('xfers', 'Transfers per month', '', a.xfers, 0, 100)}</div><div class="field"><label><input type="checkbox" id="sms" ${a.sms ? 'checked' : ''}> I want SMS alerts</label></div>`,
 remit: a => `<div class="assume">${inputField('amt', 'Amount sent (£)', 'Sent from the UK to Kenya.', a.amt, 10, 5000)}${inputField('times', 'Transfers per month', '', a.times, 1, 20)}</div>`
};
views.usage = k => {
  if (k === 'power') return shell(powerView(), '#/compare');
  const s = F.SECTORS[k];
  return shell(`<div class="stepper"><span class="on"></span><span class="on"></span><span></span></div><h1>${s.name}</h1><p class="muted">Step 2 of 3. ${s.ask} Rough numbers are fine; you can change them later.</p>
 <form id="uf" novalidate>${IN[k](S.a[k])}
 <div class="field"><label for="cur">Who do you use now? (optional)</label><div class="hint">Lets us show what switching would cost.</div><select id="cur"><option value="">Not sure / none</option>${F.P.filter(p => p.sector === k).map(p => `<option value="${p.id}" ${S.a[k].cur === p.id ? 'selected' : ''}>${esc(p.name)}</option>`).join('')}</select></div>
 <button class="btn block" type="submit">See my monthly costs</button></form>`, '#/compare');
};
function powerView() {
  return `<h1>Electricity tariff bands</h1><p>${syn} Grid electricity is supplied by one regulated utility, so there is nothing to switch to. We show the bands so you can understand your bill.</p>
  <div class="field"><label for="kwh">Units used per month (kWh)</label><input id="kwh" type="number" min="0" max="2000" value="80"></div><div id="pw"></div>`;
}
function renderPower() { const k = +($('#kwh').value || 0), r = F.calcPower(k); $('#pw').innerHTML = `<div class="card"><div class="price">${F.fmt(r.total)}<small> / month</small></div><table class="maths"><tbody>${r.lines.map(l => `<tr><td>${esc(l[0])}<br><small>${esc(l[1])}</small></td><td>${F.fmt(l[2])}</td></tr>`).join('')}<tr class="tot"><td>Total</td><td>${F.fmt(r.total)}</td></tr></tbody></table></div>`; }

function results(k) {
  const a = S.a[k], rows = F.P.filter(p => p.sector === k).map(p => ({ p, r: F.calc(p, a) })).sort((x, y) => x.r.total - y.r.total);
  const cur = rows.find(x => x.p.id === a.cur), cc = k === 'remit' ? 'GBP' : 'KES';
  const stale = rows.filter(x => x.p.stale);
  return `${stale.length ? `<div class="callout warn" role="note"><strong>Heads up:</strong> ${stale.map(x => esc(x.p.name)).join(', ')} ${stale.length > 1 ? 'have' : 'has'} a price we have not re-checked in over ${F.STALE_DAYS} days. It may have changed.</div>` : ''}
  <p class="muted">Sorted by lowest total <strong>under your assumptions</strong>. This is a calculation, not a recommendation: coverage, speed and service also matter.</p>
  <div class="result">${rows.map(({ p, r }, i) => {
    const diff = cur && cur.p.id !== p.id ? cur.r.total - r.total : null, sw = p.switching.oneOff;
    return `<article class="card ${i === 0 ? 'hl' : ''}" aria-labelledby="t-${p.id}">
    ${i === 0 ? '<span class="badge b-info" style="margin-bottom:6px">Lowest total under these assumptions</span>' : ''}
    <div class="row between"><h3 id="t-${p.id}"><a href="#/provider/${p.id}">${esc(p.name)}</a></h3><div class="price">${F.fmt(r.total, cc)}<small> / month</small></div></div>
    <div class="row">${vbadge(p)}<span class="badge b-syn">Synthetic</span></div>
    ${diff !== null ? (diff > 0 ? `<div class="callout"><strong>Switching callout.</strong> About ${F.fmt(diff, cc)} less per month than ${esc(cur.p.name)}. One-off cost to switch: ${F.fmt(sw, cc)}${sw ? ` — pays back in ${Math.ceil(sw / diff)} month${Math.ceil(sw / diff) > 1 ? 's' : ''}` : ''}. ${esc(p.switching.note)}</div>` : `<p class="muted">About ${F.fmt(-diff, cc)} more per month than ${esc(cur.p.name)} for this usage.</p>`) : ''}
    ${p.stale ? `<div class="callout warn" role="note"><strong>Stale price.</strong> Last checked ${p.age} days ago (limit ${F.STALE_DAYS}). Check before relying on this total.</div>` : ''}<details open><summary>Cost breakdown (always shown) and formulas</summary><table class="maths"><tbody>${r.lines.map(l => `<tr><td>${esc(l[0])}<br><small>${esc(l[1])}</small></td><td>${F.fmt(l[2], cc)}</td></tr>`).join('')}<tr class="tot"><td>Total per month</td><td>${F.fmt(r.total, cc)}</td></tr></tbody></table>
    ${r.notes.map(n => `<p class="muted">${esc(n)}</p>`).join('')}</details>
    <details><summary>Conditions &amp; source</summary><p><strong>Eligibility:</strong> ${esc(p.eligibility)}<br><strong>Limits:</strong> ${esc(p.limits)}<br><strong>Switching:</strong> ${esc(p.switching.note)}</p><p><strong>Source:</strong> ${esc(p.sources[0].label)} · retrieved ${date(p.sources[0].retrieved)} · ${p.sources[0].method} entry · <span class="muted">${esc(p.sources[0].url)}</span></p></details></article>`;
  }).join('')}</div>
  ${(() => { const cm = S.reports.filter(r => prov(r.pid).sector === k && r.status !== 'rejected' && r.status !== 'verified'); return cm.length ? `<h2>Community-reported prices</h2><div class="card community"><p>${cbadge} These are not included in the totals above.</p>${cm.map(r => `<p><strong>${esc(prov(r.pid).name)}:</strong> ${esc(r.what)} <small>(seen ${date(r.seen)}, ${esc(r.place)})</small></p>`).join('')}</div>` : ''; })()}`;
}
views.results = k => {
  const s = F.SECTORS[k];
  return shell(`<div class="stepper"><span class="on"></span><span class="on"></span><span class="on"></span></div><h1>Your monthly cost: ${s.name}</h1>
  <details class="card" open><summary>Your assumptions (change any)</summary><form id="uf" novalidate>${IN[k](S.a[k])}
  ${k === 'data' || k === 'momo' ? inputField('tax', 'Excise duty rate applied where prices exclude it (%)', 'Prototype value; check the current official rate.', S.a[k].tax, 0, 40) : ''}
  <div class="field"><label for="cur">Current provider</label><select id="cur"><option value="">None</option>${F.P.filter(p => p.sector === k).map(p => `<option value="${p.id}" ${S.a[k].cur === p.id ? 'selected' : ''}>${esc(p.name)}</option>`).join('')}</select></div></form></details>
  <div id="res" aria-live="polite">${results(k)}</div><a class="btn sec" href="#/compare/${k}">Back</a>`, '#/compare');
};
views.providers = q => {
  const f = q.get('s') || 'all', t = (q.get('q') || '').toLowerCase();
  const list = F.P.filter(p => (f === 'all' || p.sector === f) && p.name.toLowerCase().includes(t));
  return shell(`<h1>Provider directory</h1><p>${syn}</p><form class="row" id="pf" role="search"><label class="sr" for="pq">Search providers</label><input id="pq" style="flex:1;min-width:180px" type="search" placeholder="Search by name" value="${esc(q.get('q') || '')}"><label class="sr" for="ps">Category</label><select id="ps" style="width:auto"><option value="all">All categories</option>${Object.entries(F.SECTORS).map(([k, s]) => `<option value="${k}" ${f === k ? 'selected' : ''}>${s.name}</option>`).join('')}</select></form>
  <p class="muted" role="status">${list.length} provider${list.length === 1 ? '' : 's'}</p>
  ${list.length ? list.map(p => `<article class="card"><div class="row between"><h2 style="margin:0"><a href="#/provider/${p.id}">${esc(p.name)}</a></h2><span class="muted">${F.SECTORS[p.sector].name}</span></div><p>${esc(p.services.join(' · '))}<br><small>${esc(p.coverage)}</small></p><div class="row">${vbadge(p)}</div></article>`).join('') : '<div class="empty"><h2>No providers match</h2><p>Try a different name or category.</p><a class="btn sec" href="#/providers">Clear filters</a></div>'}`, '#/providers');
};
views.provider = id => {
  const p = prov(id); if (!p) return shell('<div class="empty"><h1>Provider not found</h1><a class="btn" href="#/providers">Back to directory</a></div>', '#/providers');
  const h = F.HIST[id], rep = S.reports.filter(r => r.pid === id && r.status !== 'rejected');
  return shell(`<p><a href="#/providers">← Providers</a></p><h1>${esc(p.name)}</h1><div class="row">${vbadge(p)}<span class="badge b-syn">Synthetic</span></div>
  <div class="card"><h2>About</h2><p>${esc(p.services.join(' · '))}</p><p>Coverage: ${esc(p.coverage)}<br>Website: <span class="muted">${esc(p.site)} (fictional)</span></p></div>
  ${h ? `<div class="card"><h2>Price history</h2><p class="muted">${esc(h.label)}. Dots mark months when the price changed.</p>${lineChart([{ label: p.name, data: h.v }], F.HIST.months, h.unit, 'Price history for ' + p.name)}
   <details><summary>Show as table</summary><div class="tw"><table><thead><tr><th>Month</th><th class="r">${esc(h.unit)}</th><th>Change note</th></tr></thead><tbody>${F.HIST.months.map((m, i) => `<tr><td>${m}</td><td class="r num">${h.v[i]}</td><td>${esc(h.ev[i] || '')}</td></tr>`).join('')}</tbody></table></div></details></div>` : ''}
  <div class="card"><h2>Sources</h2>${p.sources.map(s => `<p><strong>${esc(s.label)}</strong><br>Retrieved ${date(s.retrieved)} · ${s.method} entry · classification: synthetic test data<br><span class="muted">${esc(s.url)}</span></p>`).join('')}<p class="muted">Staleness rule: marked stale after ${F.STALE_DAYS} days without verification.</p><a href="#/correction">Is something here wrong? Request a correction.</a></div>
  <div class="card"><h2>Switching</h2><p>${esc(p.switching.note)}</p></div>
  <h2>Community-reported</h2>${rep.length ? `<div class="card community">${rep.map(r => `<p>${cbadge}<br><strong>${esc(r.what)}</strong><br><small>${r.status === 'verified' ? 'Checked by an editor against the provider\'s published price.' : 'Not yet checked.'} Seen ${date(r.seen)}, ${esc(r.place)}.</small></p>`).join('')}</div>` : '<div class="empty">No community reports for this provider.</div>'}
  <a class="btn" href="#/report?p=${p.id}">Report a price for ${esc(p.name)}</a>`, '#/providers');
};
views.report = q => {
  return shell(`<h1>Report a price you saw</h1><div class="card community"><p>${cbadge}</p><p>Reports are shown separately and checked by editors before any status change. They never change totals on the compare pages.</p></div>
  <form id="rf" novalidate><input type="text" name="website" tabindex="-1" autocomplete="off" aria-hidden="true" style="position:absolute;left:-9999px">
  <div class="field" data-f="rp"><label for="rp">Provider</label><select id="rp"><option value="">Choose…</option>${F.P.filter(p => p.sector !== 'power').map(p => `<option value="${p.id}" ${q.get('p') === p.id ? 'selected' : ''}>${esc(p.name)}</option>`).join('')}</select><div class="err" role="alert"></div></div>
  <div class="field" data-f="rw"><label for="rw">What did you see or get charged?</label><textarea id="rw" maxlength="300"></textarea><div class="err" role="alert"></div></div>
  <div class="field" data-f="rv"><label for="rv">Price (KES or £ as shown)</label><input id="rv" type="number" min="0" step="0.01" inputmode="decimal"><div class="err" role="alert"></div></div>
  <div class="field" data-f="rd"><label for="rd">Date you saw it</label><input id="rd" type="date" max="${F.TODAY}"><div class="err" role="alert"></div></div>
  <div class="field"><label for="rl">Where (town or online)</label><input id="rl" type="text" maxlength="60"></div>
  <div class="field" data-f="re"><label for="re">Evidence (photo, screenshot or PDF; optional but speeds up checking)</label><div class="hint">PNG, JPG or PDF, up to 3 MB. Hide names, phone numbers and account numbers first.</div><input id="re" type="file" accept=".png,.jpg,.jpeg,.pdf"><div class="err" role="alert"></div></div>
  <div class="field" data-f="rc"><label><input type="checkbox" id="rc"> I understand FairMarket stores this report and my evidence to check it, and may publish the price (not my details). <a href="#/methodology">Privacy summary</a></label><div class="err" role="alert"></div></div>
  <button class="btn block" type="submit">Send report</button></form><div id="rdone"></div>`, '#/report');
};
views.community = () => shell(`<h1>Community reports</h1><div class="callout warn">${cbadge}<br>These are people's own observations. They are not our verified prices.</div>
 ${S.reports.map(r => `<article class="card community"><div class="row between"><strong>${esc(prov(r.pid).name)}</strong>${r.status === 'verified' ? '<span class="badge b-verified">✔ Checked by editor</span>' : r.status === 'rejected' ? '<span class="badge b-danger">Not accepted</span>' : cbadge}</div><p>${esc(r.what)} · <span class="num">${esc(r.price)}</span></p><small>Seen ${date(r.seen)} · ${esc(r.place)} · Evidence: ${esc(r.evidence)}${r.status === 'rejected' ? '<br>' + esc(r.note) : ''}</small></article>`).join('')}`, '#/report');

views.indicators = () => shell(`<h1>Competition indicators</h1><p>${syn} Each indicator describes a market feature using a published method. None of them says a provider has done anything wrong.</p>
 <div class="grid c2">${Object.entries(F.IND).map(([k, i]) => `<a class="card" style="text-decoration:none;color:inherit" href="#/indicator/${k}"><h2>${i.title}</h2><p>${i.blurb}</p><span class="badge b-info">Method + limits inside</span></a>`).join('')}</div>`, '#/indicators');
function notShow(items) { return `<div class="callout not"><h3>What this does NOT show</h3><ul>${items.map(i => `<li>${i}</li>`).join('')}</ul></div>`; }
views.indicator = k => {
  const i = F.IND[k]; if (!i) return shell('<div class="empty"><h1>Indicator not found</h1><a class="btn" href="#/indicators">Back</a></div>', '#/indicators');
  let body = '';
  if (k === 'hhi') { const H = F.hhi(i.shares); body = `<div class="card"><div class="price">${H.toLocaleString('en-GB')}<small> HHI (0–10,000)</small></div><p class="muted">${esc(i.source)}</p>${i.shares.map(([n, s]) => `<div class="row between"><span>${n}</span><span class="num">${s}%</span></div><div class="bar" aria-hidden="true"><i style="width:${s}%"></i></div>`).join('')}
  <details open><summary>Show the maths</summary><p class="num">${i.shares.map(([, s]) => s + '²').join(' + ')} = ${i.shares.map(([, s]) => s * s).join(' + ')} = ${H}</p></details></div>
  <h2>Method</h2><p>The Herfindahl-Hirschman Index sums the squared market shares (in percent) of all providers. It runs from near 0 (many tiny providers) to 10,000 (one provider). Agencies in different jurisdictions use different threshold bands, so we show the number and not a verdict. We only compute it where share data is published; here the shares are synthetic.</p>${notShow(['Whether any provider has market power or has behaved anticompetitively. Concentration is a starting fact, not a finding.', 'How easily customers can switch, or whether adjacent markets (such as mobile money) matter.', 'Anything about the real mobile market: these shares are fictional.'])}`; }
  else if (k === 'disp') { const d = F.P.filter(p => p.sector === 'data').map(p => [p, F.calc(p, { gb: 10, tax: 15 }).total]); const v = d.map(x => x[1]), c = F.cv(v); body = `<div class="card"><div class="price">${(c * 100).toFixed(1)}%<small> coefficient of variation</small></div><div class="tw"><table><thead><tr><th>Provider</th><th class="r">Cost of 10 GB, incl. tax</th><th>Freshness</th></tr></thead><tbody>${d.map(([p, t]) => `<tr><td>${esc(p.name)}</td><td class="r num">${F.fmt(t)}</td><td>${vbadge(p)}</td></tr>`).join('')}</tbody></table></div><details open><summary>Show the maths</summary><p class="num">mean = ${F.fmt(v.reduce((a, b) => a + b, 0) / v.length)}; standard deviation ÷ mean = ${(c * 100).toFixed(1)}%</p></details></div>
  <h2>Method</h2><p>Price dispersion is the standard deviation of comparable prices divided by their mean. We compare a like-for-like basket (10 GB per month, tax included) and only include providers with a source.</p>${notShow(['That a high spread is unfair: differences can reflect coverage, speed or service quality.', 'Prices people actually pay after promotions, which we do not capture.', 'Anything beyond three fictional providers: very small samples make this number unstable.'])}`; }
  else if (k === 'sw') { const rows = [['Kamau Mobile', 0, 0, 0, 1], ['Pwani Telecom', 1, 0, 0, 1], ['Savanna Link', 0, 0, 0, 2]]; body = `<div class="card tw"><table><thead><tr><th>Provider</th><th class="r">One-off cost</th><th class="r">Contract</th><th class="r">Number porting</th><th class="r">Effort</th><th class="r">Index (0–12)</th></tr></thead><tbody>${rows.map(r => `<tr><td>${r[0]}</td><td class="r num">${r[1]}</td><td class="r num">${r[2]}</td><td class="r num">${r[3]}</td><td class="r num">${r[4]}</td><td class="r num"><strong>${r[1] + r[2] + r[3] + r[4]}</strong></td></tr>`).join('')}</tbody></table></div>
  <h2>Method</h2><p>Four components scored 0–3 from documented terms: one-off cost, contract lock-in, ability to keep your number or account details, and practical effort. A lower number means easier switching. Scores are editorial and every score links to the source text.</p>${notShow(['Whether anyone has deliberately made switching hard.', 'Customer behaviour: many people stay for reasons unrelated to cost.', 'Real providers: all scores are fictional.'])}`; }
  else if (k === 'entry') body = `<div class="card"><h3>Documented barriers (synthetic examples)</h3><ul><li>Licence fee schedule published by the regulator (source linked) — <span class="badge b-syn">Synthetic</span></li><li>Interconnection terms published in a reference offer (source linked)</li></ul><p class="muted">We list barriers only when a public document describes them, with its link and date.</p></div><h2>Method</h2><p>Each entry cites a regulator or company document. No scoring is attempted because barriers are not comparable on one scale.</p>${notShow(['Whether a barrier is justified or excessive.', 'Barriers that are not written down publicly.', 'Any conclusion about conduct.'])}`;
  else body = `<div class="card tw"><table><thead><tr><th>Provider</th><th class="r">Complaints</th><th class="r">Subscribers (m)</th><th class="r">Per 100,000</th></tr></thead><tbody>${[['Kamau Mobile', 1900, 13.0], ['Pwani Telecom', 1400, 7.4], ['Savanna Link', 150, 2.0]].map(r => `<tr><td>${r[0]}</td><td class="r num">${r[1]}</td><td class="r num">${r[2]}</td><td class="r num">${(r[1] / r[2] / 10).toFixed(1)}</td></tr>`).join('')}</tbody></table></div><p>${syn}</p><h2>Method</h2><p>Complaints recorded by a regulator in a period divided by subscribers, per 100,000. We show the source quarter and never combine it with other measures into a ranking.</p>${notShow(['Complaint seriousness or whether a complaint was upheld.', 'Differences in how easily customers can complain to each provider.', 'Real complaint figures.'])}`;
  return shell(`<p><a href="#/indicators">← Indicators</a></p><h1>${i.title}</h1>${body}<p class="muted">Sources and retrieval dates are listed in the data table above or the methodology page.</p>`, '#/indicators');
};
views.methodology = () => shell(`<h1>How FairMarket works</h1>
 <div class="card"><h2>Where prices come from</h2><p>Prices are entered by editors from published sources and recorded with the source link and the date retrieved. We read pages manually unless a publisher offers an official dataset or permits automated access.</p></div>
 <div class="card"><h2>Labels you will see</h2><p><span class="badge b-verified">✔ Verified</span> Editor checked against the source on the date shown.</p><p><span class="badge b-stale">⚠ Stale</span> Not re-checked within ${F.STALE_DAYS} days.</p><p>${cbadge}</p><p><span class="badge b-syn">Synthetic</span> Fictional data used in this prototype.</p></div>
 <div class="card"><h2>How totals are calculated</h2><p>Total = fixed charges + usage × rate + tax where the source lists prices without tax. Every line is shown under “Show the maths” and every assumption can be changed.</p></div>
 <div class="card"><h2>Fair to providers</h2><p>Providers can <a href="#/correction">request a correction</a> with evidence. We publish the correction note beside the price. We do not call any provider the best or the worst.</p></div>
 <div class="card"><h2>Your data</h2><p>Reports collect only what you type and any evidence you attach. Please hide personal details. See the privacy summary in the build phase.</p></div>`, '#/methodology');
views.correction = () => shell(`<h1>Request a correction</h1><p>For provider staff or anyone who spots an error. We review within the stated time and publish a correction note.</p><form id="cf" novalidate><div class="field" data-f="cp"><label for="cp">Provider</label><select id="cp"><option value="">Choose…</option>${F.P.map(p => `<option value="${p.id}">${esc(p.name)}</option>`).join('')}</select><div class="err" role="alert"></div></div><div class="field" data-f="ct"><label for="ct">What is wrong, and the correct published source</label><textarea id="ct"></textarea><div class="err" role="alert"></div></div><button class="btn" type="submit">Send correction request</button></form>`, '#/methodology');

views.login = () => shell(`<h1>Staff sign in</h1><p class="muted">Editors, researchers, developers and admins. Use a prototype email starting with editor@, research@, dev@ or admin@ and the password shown below.</p>
 <div class="card"><form id="lf" novalidate>${S.mfa ? `<div class="field" data-f="mc"><label for="mc">6-digit code from your authenticator app</label><input id="mc" inputmode="numeric" autocomplete="one-time-code" maxlength="6"><div class="err" role="alert"></div></div><button class="btn block" type="submit">Verify</button>` : `<div class="field" data-f="le"><label for="le">Email</label><input id="le" type="email" autocomplete="username"><div class="err" role="alert"></div></div><div class="field" data-f="lp"><label for="lp">Password</label><input id="lp" type="password" autocomplete="current-password"><div class="err" role="alert"></div></div><button class="btn block" type="submit">Continue</button>`}</form></div><p class="muted">Simulated — prototype password: correct-horse, code: 123456.</p>`, '#/login');

function needRole(roles, fn) { if (!S.role) { location.hash = '#/login'; return ''; } if (!roles.includes(S.role)) return shell('<div class="empty"><h1>No access</h1><p>Your role does not include this page.</p><a class="btn" href="#/">Home</a></div>', '', true); return fn(); }
views.queue = () => needRole(['editor', 'admin'], () => {
  const L = S.reports.filter(r => (S.qf === 'all' || r.status === S.qf) && (prov(r.pid).name + r.what).toLowerCase().includes(S.qs.toLowerCase()));
  return shell(`<h1>Verification queue</h1><div class="kpi"><div class="card"><div class="price">${S.reports.filter(r => r.status === 'pending').length}</div>Pending</div><div class="card"><div class="price">${S.reports.filter(r => r.status === 'verified').length}</div>Verified</div><div class="card"><div class="price">${S.reports.filter(r => r.status === 'rejected').length}</div>Rejected</div><div class="card"><div class="price">${F.P.filter(p => p.stale).length}</div>Stale sources</div></div>
  <div class="row" style="margin:12px 0"><label class="sr" for="qs">Search</label><input id="qs" style="flex:1;min-width:160px" type="search" placeholder="Search reports" value="${esc(S.qs)}"><label class="sr" for="qf">Status</label><select id="qf" style="width:auto">${['pending', 'verified', 'rejected', 'all'].map(s => `<option ${S.qf === s ? 'selected' : ''}>${s}</option>`).join('')}</select></div>
  ${L.length ? `<div class="tw"><table><thead><tr><th>Provider</th><th>Report</th><th>Evidence</th><th>Status</th><th></th></tr></thead><tbody>${L.map(r => `<tr><td>${esc(prov(r.pid).name)}</td><td>${esc(r.what)}<br><small>${esc(r.by)} · seen ${date(r.seen)}</small></td><td>${esc(r.evidence)}</td><td>${r.status === 'pending' ? cbadge : `<span class="badge ${r.status === 'verified' ? 'b-verified' : 'b-danger'}">${r.status}</span>`}</td><td><button class="btn sm sec" data-review="${r.id}">Review</button></td></tr>`).join('')}</tbody></table></div>` : '<div class="empty"><h2>Queue is clear</h2><p>No reports match this filter.</p></div>'}
  <dialog id="rd" aria-labelledby="rdt"></dialog>`, '#/s/queue', true);
});
views.sources = () => needRole(['editor', 'admin'], () => shell(`<h1>Source registry</h1><p>Every price points to a source. Sources are read manually unless a publisher permits otherwise.</p>
 <div class="tw"><table><thead><tr><th>Provider</th><th>Source</th><th>Method</th><th>Retrieved</th><th>Status</th><th></th></tr></thead><tbody>${F.P.map(p => `<tr><td>${esc(p.name)}</td><td>${esc(p.sources[0].label)}<br><small class="muted">${esc(p.sources[0].url)}</small></td><td>manual</td><td>${date(p.sources[0].retrieved)}</td><td>${vbadge(p)}</td><td><button class="btn sm sec" data-reverify="${p.id}">Re-verify</button></td></tr>`).join('')}</tbody></table></div>
 <h2>Official dataset adapters</h2><div class="callout warn">Design only. None of these is connected; no live data is claimed.</div>
 <table><tbody><tr><td>World Bank Remittance Prices Worldwide</td><td>Not connected · licence to be confirmed before use</td></tr><tr><td>Communications Authority statistics (PDF import)</td><td>Not connected · manual import planned</td></tr><tr><td>Regulator tariff schedules</td><td>Not connected</td></tr></tbody></table><dialog id="rv" aria-labelledby="rvt"></dialog>`, '#/s/sources', true));
function csv(rows) { return rows.map(r => r.map(c => '"' + String(c).replace(/"/g, '""') + '"').join(',')).join('\n'); }
views.research = () => needRole(['research', 'admin'], () => shell(`<h1>Research dashboard</h1><p>${syn} Downloads include source links, retrieval dates and classification.</p>
 <div class="card"><h2>Tariff snapshot</h2><div class="row"><label for="rs" class="sr">Category</label><select id="rs" style="width:auto"><option value="all">All categories</option>${Object.entries(F.SECTORS).map(([k, s]) => `<option value="${k}">${s.name}</option>`).join('')}</select><button class="btn" id="dl1">Download CSV</button><button class="btn sec" id="dl2">Download price history CSV</button></div></div>
 <div class="card"><h2>Compare history</h2>${lineChart(['kamau', 'pwani'].map(i => ({ label: prov(i).name, data: F.HIST[i].v })), F.HIST.months, 'KES', 'Price history of 10 GB bundle for two providers')}<details><summary>Show as table</summary><div class="tw"><table><thead><tr><th>Month</th><th class="r">Kamau</th><th class="r">Pwani</th></tr></thead><tbody>${F.HIST.months.map((m, i) => `<tr><td>${m}</td><td class="r num">${F.HIST.kamau.v[i]}</td><td class="r num">${F.HIST.pwani.v[i]}</td></tr>`).join('')}</tbody></table></div></details></div>
 <div class="card"><h2>Source-linked reports</h2><ul><li>Mobile data price movements, Dec 2025–Nov 2026 <span class="badge b-syn">Synthetic</span> — <a href="#/indicator/disp">indicator page</a></li><li>Concentration of mobile subscriptions Q3 2026 <span class="badge b-syn">Synthetic</span> — <a href="#/indicator/hhi">indicator page</a></li></ul><button class="btn sec" id="dl3">Download methodology note (text)</button></div>`, '#/s/research', true));
views.api = () => needRole(['dev', 'admin'], () => shell(`<h1>API keys</h1><div class="callout"><span class="badge b-verified">✔ Developer application approved</span> Sandbox only: no live API exists in this prototype. Keys are labelled test keys.</div>
 <div class="row between"><h2>Your keys</h2><button class="btn" id="nk">Create key</button></div>
 ${S.keys.length ? `<div class="tw"><table><thead><tr><th>Name</th><th>Key</th><th>Rate limit</th><th>Last used</th><th>Status</th><th></th></tr></thead><tbody>${S.keys.map(k => `<tr><td>${esc(k.name)}</td><td class="num">${esc(k.prefix)}…</td><td>${esc(k.rate)}</td><td>${date(k.last)}</td><td><span class="badge ${k.status === 'active' ? 'b-verified' : 'b-danger'}">${k.status}</span></td><td>${k.status === 'active' ? `<button class="btn sm danger" data-revoke="${k.id}">Revoke</button>` : ''}</td></tr>`).join('')}</tbody></table></div>` : '<div class="empty">No keys yet.</div>'}
 <h2>Example request (sandbox)</h2><pre>GET /v1/comparisons?sector=data&amp;usage_gb=12
Authorization: Bearer fm_test_…</pre><pre>{ "data_class": "synthetic", "assumptions": {"gb": 12},
  "results": [{ "provider": "kamau", "total_minor": 135000, "currency": "KES",
  "verified_at": "2026-11-20", "stale": false, "source_url": "…" }] }</pre>
 <p class="muted">Only verified data is served. Community reports are never included.</p><dialog id="kd" aria-labelledby="kdt"></dialog>`, '#/s/api', true));
views.admin = () => needRole(['admin'], () => shell(`<h1>Users and audit log</h1><div class="tw"><table><thead><tr><th>User</th><th>Role</th><th>MFA</th></tr></thead><tbody>${[['editor@fairmarket.example.test', 'Editor'], ['research@fairmarket.example.test', 'Researcher'], ['dev@fairmarket.example.test', 'Developer'], ['admin@fairmarket.example.test', 'Admin']].map(u => `<tr><td>${u[0]}</td><td>${u[1]}</td><td><span class="badge b-verified">✔ enrolled</span></td></tr>`).join('')}</tbody></table></div>
 <h2>Audit log (this session)</h2>${S.audit.length ? `<ul>${S.audit.map(a => `<li>${esc(a)}</li>`).join('')}</ul>` : '<div class="empty">No actions yet in this session.</div>'}`, '#/s/admin', true));
views.states = () => shell(`<h1>Design states</h1><p class="muted">Reference for loading, empty, error and success.</p><div class="grid c2">
 <div class="card"><h3>Loading</h3><div class="skel" style="width:60%"></div><div class="skel"></div><div class="skel" style="width:80%"></div></div>
 <div class="empty"><h3>Empty</h3><p>No community reports yet for this provider.</p><a class="btn sec" href="#/report">Report a price</a></div>
 <div class="card" style="border-color:var(--danger)"><h3>Error</h3><p class="err" role="alert">We couldn't load prices. Your assumptions are saved.</p><button class="btn sec" id="retry">Try again</button></div>
 <div class="card" style="border-color:var(--verified)"><h3>Success</h3><p><span class="badge b-verified">✔ Report received</span></p></div>
 <div class="card"><h3>Stale source</h3>${vbadge(prov('pwani'))}</div><div class="card community"><h3>Community-reported</h3>${cbadge}</div></div>`, '');

// ---------- router ----------
function route() {
  const [path, qs] = (location.hash.slice(1) || '/').split('?'), q = new URLSearchParams(qs || ''), seg = path.split('/').filter(Boolean);
  let h;
  const [a, b, c] = seg;
  if (!a) h = views.home(); else if (a === 'compare') h = !b ? views.compare() : c === 'results' ? views.results(b) : views.usage(b);
  else if (a === 'provider') h = views.provider(b); else if (a === 's') h = (views[{ queue: 'queue', sources: 'sources', research: 'research', api: 'api', admin: 'admin' }[b]] || views.home)();
  else h = (views[a] || views.home)(a === 'indicator' ? b : q);
  if (a === 'indicator') h = views.indicator(b);
  $('#app').innerHTML = h || ''; window.scrollTo(0, 0); document.title = ($('h1') ? $('h1').textContent + ' — ' : '') + 'FairMarket prototype'; wire(a, b, c);
}
function fieldErr(id, msg) { const f = $(`[data-f=${id}]`) || $('#' + id).closest('.field'); f.classList.toggle('bad', !!msg); const e = $('.err', f); if (e) e.textContent = msg || ''; return !msg; }
function numFields(k) { const a = S.a[k]; let ok = true; $$('#uf input[type=number]').forEach(i => { const v = +i.value, bad = i.value === '' || v < +i.min || v > +i.max; fieldErr(i.id, bad ? `Enter a number from ${i.min} to ${i.max}.` : ''); if (bad) ok = false; else a[i.id] = v; }); const s = $('#sms'); if (s) a.sms = s.checked ? 1 : 0; const c = $('#cur'); if (c) a.cur = c.value; return ok; }
function wire(a, b, c) {
  $('#thm')?.addEventListener('click', e => menu(e.target, [['System', 'system'], ['Light', 'light'], ['Dark', 'dark']].map(([l, v]) => [l, () => { S.theme = v; savePref(v); applyTheme(); }, S.theme === v])));
  $('#usr')?.addEventListener('click', e => menu(e.target, [['Sign out', () => { S.role = null; location.hash = '#/'; }]]));
  if (a === 'compare' && b && b !== 'power') {
    if (c === 'results') { const upd = () => { if (numFields(b)) $('#res').innerHTML = results(b); }; $('#uf').addEventListener('input', upd); $('#uf').addEventListener('change', upd); }
    else $('#uf').addEventListener('submit', e => { e.preventDefault(); if (numFields(b)) location.hash = `#/compare/${b}/results`; else $('.field.bad input')?.focus(); });
  }
  if (a === 'compare' && b === 'power') { renderPower(); $('#kwh').addEventListener('input', renderPower); }
  if (a === 'providers') { const go = () => { location.hash = `#/providers?s=${$('#ps').value}&q=${encodeURIComponent($('#pq').value)}`; }; $('#ps').addEventListener('change', go); $('#pf').addEventListener('submit', e => { e.preventDefault(); go(); }); }
  if (a === 'report') $('#rf').addEventListener('submit', e => { e.preventDefault();
    const v = id => $('#' + id).value.trim(); let ok = true; const chk = (id, bad, m) => { if (!fieldErr(id, bad ? m : '')) ok = false; };
    chk('rp', !v('rp'), 'Choose a provider.'); chk('rw', v('rw').length < 10, 'Describe what you saw (at least 10 characters).'); chk('rv', v('rv') === '' || +v('rv') < 0, 'Enter the price as a number.');
    chk('rd', !v('rd') || v('rd') > F.TODAY, 'Choose a date that is not in the future.');
    const f = $('#re').files[0]; chk('re', f && (!/\.(png|jpe?g|pdf)$/i.test(f.name) || f.size > 3e6), 'Use a PNG, JPG or PDF up to 3 MB.'); chk('rc', !$('#rc').checked, 'Please confirm to continue.');
    if ($('[name=website]').value) return;
    if (!ok) { $('.field.bad input,.field.bad select,.field.bad textarea').focus(); return; }
    const id = 'FM-R-' + (1000 + S.reports.length); S.reports.unshift({ id, pid: v('rp'), what: v('rw'), price: v('rv'), seen: v('rd'), place: v('rl') || 'not given', evidence: f ? f.name : 'None attached', status: 'pending', by: 'You', note: '' });
    $('#rf').hidden = true; $('#rdone').innerHTML = `<div class="card" style="border-color:var(--verified)" role="status"><h2>Report received</h2><p>Reference <span class="num">${id}</span>. ${cbadge}</p><p>An editor will check it against the provider's published price. You can see its status on the community page.</p><a class="btn" href="#/community">View community reports</a></div>`; toast('Report received (simulated)'); });
  if (a === 'correction') $('#cf').addEventListener('submit', e => { e.preventDefault(); let ok = true; if (!fieldErr('cp', $('#cp').value ? '' : 'Choose a provider.')) ok = false; if (!fieldErr('ct', $('#ct').value.trim().length > 15 ? '' : 'Tell us what is wrong (at least 15 characters).')) ok = false; if (ok) { toast('Correction request sent (simulated)'); location.hash = '#/methodology'; } });
  if (a === 'login') $('#lf').addEventListener('submit', e => { e.preventDefault();
    if (S.mfa) { if ($('#mc').value !== '123456') return fieldErr('mc', 'That code isn’t right. Try again.'); S.role = S.mfa; S.mfa = null; toast('Signed in (simulated)'); location.hash = '#' + { editor: '/s/queue', research: '/s/research', dev: '/s/api', admin: '/s/admin' }[S.role]; return; }
    const em = $('#le').value.trim().toLowerCase(), pw = $('#lp').value; let ok = true;
    if (!fieldErr('le', /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(em) ? '' : 'Enter a valid email address.')) ok = false; if (!fieldErr('lp', pw.length >= 8 ? '' : 'Password must be at least 8 characters.')) ok = false; if (!ok) return;
    const role = Object.keys(ROLES).find(r => em.startsWith(r + '@')); if (!role || pw !== 'correct-horse') return fieldErr('lp', 'Email and password don’t match.');
    S.mfa = role; route(); $('#mc').focus(); });
  if (a === 's' && (!S.role || $('h1')?.textContent === 'No access')) return;
  if (a === 's' && b === 'queue') {
    $('#qf').addEventListener('change', e => { S.qf = e.target.value; route(); }); $('#qs').addEventListener('input', e => { S.qs = e.target.value; const p = e.target.selectionStart; route(); const n = $('#qs'); n.focus(); n.setSelectionRange(p, p); });
    $$('[data-review]').forEach(btn => btn.addEventListener('click', () => reviewDlg(btn.dataset.review)));
  }
  if (a === 's' && b === 'sources') $$('[data-reverify]').forEach(btn => btn.addEventListener('click', () => { const p = prov(btn.dataset.reverify), d = $('#rv'); d.innerHTML = `<h2 id="rvt">Re-verify ${esc(p.name)}</h2><form method="dialog" id="rvf"><div class="field" data-f="rvu"><label for="rvu">Source page you checked (URL)</label><input id="rvu" value="${esc(p.sources[0].url)}"><div class="err" role="alert"></div></div><div class="row"><button class="btn" type="submit">Mark verified today</button><button class="btn sec" type="button" id="rvx">Cancel</button></div></form>`; d.showModal(); $('#rvx').onclick = () => d.close(); $('#rvf').addEventListener('submit', ev => { if (!/^https?:\/\//.test($('#rvu').value)) { ev.preventDefault(); fieldErr('rvu', 'Enter the full source URL starting with http.'); return; } p.verified = F.TODAY; p.age = 0; p.stale = false; p.sources[0].retrieved = F.TODAY; S.audit.push(`Re-verified ${p.name} on ${F.TODAY}`); d.close(); route(); toast('Marked verified (simulated)'); }); }));
  if (a === 's' && b === 'research') {
    const dl = (name, rows) => { const u = URL.createObjectURL(new Blob([csv(rows)], { type: 'text/csv' })), l = document.createElement('a'); l.href = u; l.download = name; document.body.append(l); l.click(); l.remove(); URL.revokeObjectURL(u); toast('Downloaded ' + name); };
    $('#dl1').onclick = () => { const s = $('#rs').value; dl('fairmarket-tariffs-SYNTHETIC.csv', [['provider', 'category', 'last_verified', 'stale', 'source_url', 'retrieved', 'data_class']].concat(F.P.filter(p => s === 'all' || p.sector === s).map(p => [p.name, p.sector, p.verified, p.stale, p.sources[0].url, p.sources[0].retrieved, 'synthetic test data']))); };
    $('#dl2').onclick = () => dl('fairmarket-history-SYNTHETIC.csv', [['provider', 'metric', 'month', 'value', 'data_class']].concat(Object.keys(F.HIST).filter(k => k !== 'months').flatMap(k => F.HIST.months.map((m, i) => [prov(k).name, F.HIST[k].label, m, F.HIST[k].v[i], 'synthetic test data']))));
    $('#dl3').onclick = () => { const u = URL.createObjectURL(new Blob(['FairMarket methodology note (synthetic prototype).\nTotals = fixed + usage x rate + tax where excluded.\n'], { type: 'text/plain' })), l = document.createElement('a'); l.href = u; l.download = 'methodology-note.txt'; document.body.append(l); l.click(); l.remove(); toast('Downloaded methodology-note.txt'); };
  }
  if (a === 's' && b === 'api') {
    $('#nk').onclick = () => { const d = $('#kd'); d.innerHTML = `<h2 id="kdt">Create a sandbox key</h2><form method="dialog" id="kf" novalidate><div class="field" data-f="kn"><label for="kn">Key name</label><input id="kn" maxlength="40"><div class="err" role="alert"></div></div><fieldset class="field"><legend class="lbl">Scopes</legend><label><input type="checkbox" checked disabled> comparisons:read</label><label><input type="checkbox" id="ks"> history:read</label></fieldset><div class="row"><button class="btn" type="submit">Create key</button><button class="btn sec" type="button" id="kx">Cancel</button></div></form>`; d.showModal(); $('#kx').onclick = () => d.close();
      $('#kf').addEventListener('submit', ev => { ev.preventDefault(); const n = $('#kn').value.trim(); if (!fieldErr('kn', n.length >= 3 ? '' : 'Give the key a name (3+ characters).')) return; const sec = 'fm_test_' + Math.random().toString(36).slice(2, 12); S.keys.push({ id: 'k' + Date.now(), name: n, prefix: sec.slice(0, 12), created: F.TODAY, last: F.TODAY, rate: '60 req/min', status: 'active' }); S.audit.push('Created sandbox key ' + n); d.innerHTML = `<h2 id="kdt">Key created</h2><p>Copy it now; it is shown once. Sandbox key, no live API.</p><pre id="sec">${sec}</pre><button class="btn" id="kc">Done</button>`; $('#kc').onclick = () => { d.close(); route(); }; }); };
    $$('[data-revoke]').forEach(btn => btn.onclick = () => { const k = S.keys.find(x => x.id === btn.dataset.revoke), d = $('#kd'); d.innerHTML = `<h2 id="kdt">Revoke ${esc(k.name)}?</h2><p>Apps using this key will stop working immediately.</p><div class="row"><button class="btn danger" id="kr">Revoke key</button><button class="btn sec" id="kx">Keep it</button></div>`; d.showModal(); $('#kx').onclick = () => d.close(); $('#kr').onclick = () => { k.status = 'revoked'; S.audit.push('Revoked key ' + k.name); d.close(); route(); toast('Key revoked'); }; });
  }
  if (a === 'states') $('#retry').onclick = () => toast('Retried (simulated)');
}
function reviewDlg(id) {
  const r = S.reports.find(x => x.id === id), p = prov(r.pid), d = $('#rd');
  d.innerHTML = `<h2 id="rdt">Review ${esc(r.id)}</h2><p>${cbadge}</p><p><strong>${esc(p.name)}:</strong> ${esc(r.what)}</p><p>Reported price <span class="num">${esc(r.price)}</span> · Evidence: ${esc(r.evidence)}${r.evidence === 'None attached' ? ' <span class="badge b-stale">⚠ no evidence</span>' : ''}</p>
  <p class="muted">Published source for ${esc(p.name)}: ${esc(p.sources[0].label)}, retrieved ${date(p.sources[0].retrieved)}.${r.id === 'c1' || r.id === 'c3' ? ' Possible duplicate of an earlier report.' : ''}</p>
  <form method="dialog" id="rvw" novalidate><fieldset class="field" data-f="dec"><legend class="lbl">Decision</legend>${[['verified', 'Confirmed against the source'], ['info', 'Ask for more evidence'], ['rejected', 'Not accepted']].map(([v, l]) => `<label><input type="radio" name="dec" value="${v}"> ${l}</label>`).join('<br>')}<div class="err" role="alert"></div></fieldset>
  <div class="field" data-f="why"><label for="why">Reason (shown to the reporter)</label><textarea id="why"></textarea><div class="err" role="alert"></div></div><div class="row"><button class="btn" type="submit">Save decision</button><button type="button" class="btn sec" id="rx">Cancel</button></div></form>`;
  d.showModal(); $('#rx').onclick = () => d.close();
  $('#rvw').addEventListener('submit', ev => { const dec = $('[name=dec]:checked')?.value, why = $('#why').value.trim(); let ok = true; if (!fieldErr('dec', dec ? '' : 'Choose a decision.')) ok = false; if (dec && dec !== 'verified' && !fieldErr('why', why.length >= 5 ? '' : 'A reason is required.')) ok = false; if (!ok) { ev.preventDefault(); return; }
    r.status = dec === 'info' ? 'pending' : dec; if (why) r.note = why; S.audit.push(`${dec} ${r.id} (${p.name})`); d.close(); route(); toast(dec === 'info' ? 'Evidence requested (simulated)' : 'Decision saved (simulated)'); });
}
function menu(btn, items) {
  $$('.menu').forEach(m => m.remove()); const m = document.createElement('div'); m.className = 'menu'; m.setAttribute('role', 'menu'); btn.setAttribute('aria-expanded', 'true');
  items.forEach(([l, fn, on]) => { const b = document.createElement('button'); b.setAttribute('role', 'menuitem'); if (on !== undefined) b.setAttribute('aria-checked', on); b.textContent = l; b.onclick = () => { fn(); m.remove(); btn.setAttribute('aria-expanded', 'false'); route(); }; m.append(b); });
  document.body.append(m); m.firstChild.focus();
  const close = e => { if (e.key === 'Escape' || (e.type === 'click' && !m.contains(e.target) && e.target !== btn)) { m.remove(); btn.setAttribute('aria-expanded', 'false'); btn.focus(); document.removeEventListener('keydown', close); document.removeEventListener('click', close); } };
  setTimeout(() => { document.addEventListener('click', close); document.addEventListener('keydown', close); });
}
addEventListener('hashchange', route); route();
})();
