/* SYNTHETIC DEMONSTRATION DATA — all providers, tariffs, shares and reports are fictional. Not real prices of real companies. */
window.FM = (() => {
const TODAY = '2026-11-27', STALE_DAYS = 60;
const daysAgo = d => Math.round((Date.parse(TODAY) - Date.parse(d)) / 864e5);
const SECTORS = {
  data:  {name:'Mobile data', icon:'D', ask:'How much mobile data do you use in a month?', cur:'KES'},
  momo:  {name:'Mobile-money fees', icon:'M', ask:'How do you use mobile money in a month?', cur:'KES'},
  bank:  {name:'Bank account charges', icon:'B', ask:'How do you use your current account?', cur:'KES'},
  remit: {name:'Sending money to Kenya', icon:'R', ask:'How much do you send, and how often?', cur:'GBP'},
  power: {name:'Electricity', icon:'E', ask:'Regulated tariff (information only)', cur:'KES'}
};
const src = (label, path, retrieved, method='manual') => ({label, url:'https://tariffs.example.test/'+path, retrieved, method, kind:'synthetic'});
const P = [
 {id:'kamau', sector:'data', name:'Kamau Mobile', coverage:'Nationwide (synthetic)', site:'kamau.example.test', verified:'2026-11-20',
  services:['Prepaid data bundles','Voice'], sources:[src('Kamau Mobile tariff page (synthetic)','kamau/data','2026-11-20')], taxIncl:true,
  bundles:[{gb:5,kes:450},{gb:10,kes:800},{gb:25,kes:1500}], switching:{oneOff:0,note:'No contract. SIM is free. Number porting is free in this fixture.'}, eligibility:'Prepaid; any adult with ID.', limits:'Bundles valid 30 days. Fair-use throttle after 25 GB (fixture).'},
 {id:'pwani', sector:'data', name:'Pwani Telecom', coverage:'Nationwide, weaker in north (synthetic)', site:'pwani.example.test', verified:'2026-08-30',
  services:['Prepaid data bundles','Home fibre'], sources:[src('Pwani Telecom tariff PDF (synthetic)','pwani/tariff.pdf','2026-08-30')], taxIncl:true,
  bundles:[{gb:3,kes:300},{gb:10,kes:760},{gb:30,kes:1500},{gb:50,kes:2200}], switching:{oneOff:10000,note:'SIM replacement KES 100 (fixture). Porting free.'}, eligibility:'Prepaid; any adult with ID.', limits:'Bundles valid 30 days.'},
 {id:'savanna', sector:'data', name:'Savanna Link', coverage:'Urban areas only (synthetic)', site:'savanna.example.test', verified:'2026-11-12',
  services:['Prepaid data bundles'], sources:[src('Savanna Link price list (synthetic)','savanna/prices','2026-11-12')], taxIncl:false,
  bundles:[{gb:8,kes:600},{gb:20,kes:1200},{gb:40,kes:1900}], switching:{oneOff:0,note:'No contract. Prices listed WITHOUT excise duty.'}, eligibility:'Prepaid.', limits:'Bundles valid 30 days. Coverage varies by location.'},
 {id:'pesapoa', sector:'momo', name:'PesaPoa', coverage:'Nationwide agents (synthetic)', site:'pesapoa.example.test', verified:'2026-11-18',
  services:['Send','Withdraw','USSD menu'], sources:[src('PesaPoa tariff (synthetic)','pesapoa/tariff','2026-11-18')],
  send:[[100,0],[1000,11],[5000,29],[20000,50]], wd:[[100,11],[1000,29],[5000,60],[20000,108]], ussd:100, switching:{oneOff:0,note:'Wallet can be closed free; new wallet requires ID.'}, eligibility:'Registered SIM + ID.', limits:'Daily limit KES 250,000 (fixture).'},
 {id:'haraka', sector:'momo', name:'Haraka Wallet', coverage:'Nationwide agents, fewer rural (synthetic)', site:'haraka.example.test', verified:'2026-11-05',
  services:['Send','Withdraw','USSD menu','App'], sources:[src('Haraka Wallet fee schedule (synthetic)','haraka/fees','2026-11-05')],
  send:[[100,0],[1000,9],[5000,25],[20000,45]], wd:[[100,12],[1000,32],[5000,65],[20000,115]], ussd:50, switching:{oneOff:5000,note:'KES 50 to activate (fixture). Existing balance must be moved.'}, eligibility:'Registered SIM + ID.', limits:'Daily limit KES 150,000.'},
 {id:'dukapay', sector:'momo', name:'DukaPay', coverage:'Urban merchants (synthetic)', site:'dukapay.example.test', verified:'2026-09-10',
  services:['Send','Withdraw','Pay merchant'], sources:[src('DukaPay public fees (synthetic)','dukapay/fees','2026-09-10')],
  send:[[100,2],[1000,10],[5000,27],[20000,48]], wd:[[100,10],[1000,30],[5000,58],[20000,100]], ussd:0, switching:{oneOff:0,note:'App-first; USSD sessions free in this fixture.'}, eligibility:'Smartphone recommended.', limits:'Fewer agents outside towns.'},
 {id:'msingi', sector:'bank', name:'Msingi Bank', coverage:'Branches in 30 towns (synthetic)', site:'msingi.example.test', verified:'2026-11-21',
  services:['Current account','Savings'], sources:[src('Msingi Bank guide to charges (synthetic)','msingi/charges.pdf','2026-11-21')], monthly:30000, atmOwn:0, atmOther:5000, transfer:3500, sms:3000, switching:{oneOff:50000,note:'Account closure fee KES 500 for the old account may apply (fixture).'}, eligibility:'Salary or business proof.', limits:'Minimum balance KES 1,000.'},
 {id:'ziwa', sector:'bank', name:'Ziwa Bank', coverage:'Digital bank + agents (synthetic)', site:'ziwa.example.test', verified:'2026-10-02',
  services:['Current account'], sources:[src('Ziwa Bank tariff booklet (synthetic)','ziwa/booklet','2026-10-02')], monthly:0, atmOwn:2000, atmOther:4500, transfer:5000, sms:5000, switching:{oneOff:0,note:'Account opening free; direct-debit changes are the customer\'s effort.'}, eligibility:'Smartphone + ID.', limits:'Few ATMs of its own.'},
 {id:'tegemeo', sector:'bank', name:'Tegemeo Bank', coverage:'Branches in 12 towns (synthetic)', site:'tegemeo.example.test', verified:'2026-11-03',
  services:['Current account','Member loans'], sources:[src('Tegemeo Bank charges schedule (synthetic)','tegemeo/schedule','2026-11-03')], monthly:15000, atmOwn:1000, atmOther:3500, transfer:2500, sms:0, switching:{oneOff:100000,note:'Membership share KES 1,000 (refundable, fixture).'}, eligibility:'Membership required.', limits:'Limited branch network.'},
 {id:'sendkwa', sector:'remit', name:'SendKwa', coverage:'UK to Kenya (synthetic)', site:'sendkwa.example.test', verified:'2026-11-22',
  services:['To mobile wallet','To bank'], sources:[src('SendKwa pricing page (synthetic)','sendkwa/pricing','2026-11-22')], fee:299, margin:0.012, switching:{oneOff:0,note:'Account in 5 minutes; ID verification once.'}, eligibility:'ID check.', limits:'Limit £5,000 per transfer.'},
 {id:'vuka', sector:'remit', name:'VukaTransfer', coverage:'UK to Kenya (synthetic)', site:'vuka.example.test', verified:'2026-11-24',
  services:['To mobile wallet'], sources:[src('VukaTransfer fees (synthetic)','vuka/fees','2026-11-24')], fee:0, margin:0.026, switching:{oneOff:0,note:'No fee shown, but exchange rate margin applies.'}, eligibility:'ID check.', limits:'Wallet payouts only.'},
 {id:'mtaani', sector:'remit', name:'Mtaani Remit', coverage:'UK to Kenya via agents (synthetic)', site:'mtaani.example.test', verified:'2026-09-01',
  services:['Cash pick-up','To bank'], sources:[src('Mtaani Remit fee table (synthetic)','mtaani/table','2026-09-01')], fee:450, margin:0.008, switching:{oneOff:0,note:'Agent visit may be needed.'}, eligibility:'ID check.', limits:'Cash pick-up hours vary.'},
 {id:'taa', sector:'power', name:'Taa Power (regulated utility)', coverage:'Nationwide grid (synthetic)', site:'taa.example.test', verified:'2026-11-01',
  services:['Domestic tariff'], sources:[src('Regulator tariff schedule (synthetic)','regulator/tariff','2026-11-01')], tiers:[{upTo:30,rate:1200},{upTo:100,rate:1800},{upTo:1e9,rate:2500}], fixed:12000, switching:{oneOff:0,note:'Single regulated supplier in this fixture: no switching available.'}, eligibility:'Domestic customers.', limits:'Information only: compares tariff bands, not providers.'}
];
P.forEach(p => { p.age = daysAgo(p.verified); p.stale = p.age > STALE_DAYS; });
const MID = 16840; // synthetic reference rate, KES per GBP x100
const HIST = { // headline metric per month, Dec 2025 .. Nov 2026 (cents / bp), labelled synthetic
 months:['Dec','Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov'],
 kamau:{label:'10 GB bundle, KES', unit:'KES', v:[850,850,850,850,820,820,820,800,800,800,800,800], ev:{4:'Price cut (fixture)',7:'Price cut (fixture)'}},
 pwani:{label:'10 GB bundle, KES', unit:'KES', v:[700,700,700,720,720,760,760,760,760,760,760,760], ev:{3:'Price rise (fixture)',5:'Price rise (fixture)'}},
 savanna:{label:'20 GB bundle (excl. duty), KES', unit:'KES', v:[1200,1200,1200,1200,1200,1200,1200,1200,1200,1200,1200,1200], ev:{}},
 pesapoa:{label:'Send KES 1,000 fee, KES', unit:'KES', v:[13,13,13,13,13,11,11,11,11,11,11,11], ev:{5:'Fee cut (fixture)'}},
 haraka:{label:'Send KES 1,000 fee, KES', unit:'KES', v:[10,10,10,9,9,9,9,9,9,9,9,9], ev:{3:'Fee cut (fixture)'}},
 dukapay:{label:'Send KES 1,000 fee, KES', unit:'KES', v:[10,10,10,10,10,10,10,10,10,10,10,10], ev:{}},
 msingi:{label:'Monthly account fee, KES', unit:'KES', v:[250,250,250,250,300,300,300,300,300,300,300,300], ev:{4:'Fee rise (fixture)'}},
 ziwa:{label:'Monthly account fee, KES', unit:'KES', v:[0,0,0,0,0,0,0,0,0,0,0,0], ev:{}},
 tegemeo:{label:'Monthly account fee, KES', unit:'KES', v:[150,150,150,150,150,150,150,150,150,150,150,150], ev:{}},
 sendkwa:{label:'Total cost of sending £200 (fee + margin), %', unit:'%', v:[4.1,4.1,3.9,3.9,3.9,3.9,3.9,3.9,3.9,3.9,3.9,3.9], ev:{2:'Fee cut (fixture)'}},
 vuka:{label:'Total cost of sending £200 (fee + margin), %', unit:'%', v:[3.0,3.0,3.0,2.8,2.8,2.6,2.6,2.6,2.6,2.6,2.6,2.6], ev:{3:'Margin cut (fixture)',5:'Margin cut (fixture)'}},
 mtaani:{label:'Total cost of sending £200 (fee + margin), %', unit:'%', v:[3.0,3.0,3.0,3.1,3.1,3.1,3.1,3.1,3.05,3.05,3.05,3.05], ev:{}}
};
const REPORTS = [
 {id:'c1', pid:'pwani', what:'10 GB bundle now KES 780 at a Nairobi kiosk', price:'KES 780', seen:'2026-11-18', place:'Nairobi (CBD)', evidence:'Photo of receipt', status:'pending', by:'Reporter #4821', note:'Kiosk poster showed new price.'},
 {id:'c2', pid:'pesapoa', what:'Withdrawal KES 1,000 charged KES 31', price:'KES 31', seen:'2026-11-15', place:'Kisumu', evidence:'SMS screenshot', status:'pending', by:'Reporter #1190', note:'Official tariff says KES 29.'},
 {id:'c3', pid:'haraka', what:'USSD session fee appears to be KES 100', price:'KES 100', seen:'2026-11-10', place:'Nakuru', evidence:'None attached', status:'pending', by:'Reporter #7342', note:'No evidence provided yet.'},
 {id:'c4', pid:'ziwa', what:'Monthly fee charged KES 50 although tariff says free', price:'KES 50', seen:'2026-11-09', place:'Online', evidence:'Statement excerpt (redacted)', status:'pending', by:'Reporter #2210', note:'Possible promo ended.'},
 {id:'c5', pid:'sendkwa', what:'Rate offered 166.1 KES per GBP', price:'KES 166.10/£', seen:'2026-11-22', place:'App, UK', evidence:'Screenshot', status:'verified', by:'Reporter #3377', note:'Matched against provider page on 2026-11-23.'},
 {id:'c6', pid:'kamau', what:'25 GB bundle KES 1,200', price:'KES 1,200', seen:'2026-11-01', place:'Mombasa', evidence:'Photo', status:'rejected', by:'Reporter #9012', note:'Rejected: promotional offer expired; not a standing tariff.'}
];
const IND = {
 hhi:{title:'Provider concentration (HHI)', blurb:'How the mobile subscription market is split between providers.', shares:[['Kamau Mobile',58],['Pwani Telecom',33],['Savanna Link',9]], source:'Synthetic subscription shares, Q3 2026 (fixture)'},
 disp:{title:'Price dispersion', blurb:'How far apart providers\' prices are for the same amount of data.'},
 sw:{title:'Switching-cost index', blurb:'How much effort and money it takes to change provider.'},
 entry:{title:'Entry barriers (documented)', blurb:'Barriers to a new provider entering, only where documented.'},
 comp:{title:'Complaints per 100,000 subscribers', blurb:'Complaints recorded by a regulator, relative to size.'}
};
const hhi = shares => shares.reduce((a,[,s]) => a + s*s, 0);
const cv = arr => { const m = arr.reduce((a,b)=>a+b,0)/arr.length; return Math.sqrt(arr.reduce((a,b)=>a+(b-m)**2,0)/arr.length)/m; };
// ---------- money (integer minor units) ----------
const fmt = (c, cur='KES') => { const neg=c<0; c=Math.abs(Math.round(c)); const w=Math.floor(c/100), f=c%100; const s=w.toLocaleString('en-GB')+(f?'.'+String(f).padStart(2,'0'):''); return (neg?'-':'')+(cur==='GBP'?'£':'KES ')+s; };
const band = (t, x) => (t.find(([m]) => x <= m) || t[t.length-1])[1] * 100;
// ---------- calculators: return {total, lines:[[label, formula, cents]], notes[]} ----------
function calc(p, a) {
  const L = []; let tot = 0; const N = [];
  const add = (l, f, c) => { L.push([l, f, c]); tot += c; };
  if (p.sector === 'data') {
    let best = null;
    p.bundles.forEach(b => { const n = Math.ceil(a.gb / b.gb), c = n * b.kes * 100; if (!best || c < best.c) best = {b, n, c}; });
    add('Bundles needed', `${best.n} × ${best.b.gb} GB bundle at ${fmt(best.b.kes*100)} (covers ${best.n*best.b.gb} GB for ${a.gb} GB used)`, best.c);
    if (!p.taxIncl) add('Excise duty', `${a.tax}% on ${fmt(best.c)} (price listed without duty)`, Math.round(best.c * a.tax / 100)); else N.push('Listed price already includes tax.');
  } else if (p.sector === 'momo') {
    const s = a.sends * band(p.send, a.sendAmt), w = a.wds * band(p.wd, a.wdAmt), u = a.ussd * p.ussd;
    add('Sending', `${a.sends} × ${fmt(band(p.send, a.sendAmt))} (fee for sending KES ${a.sendAmt.toLocaleString('en-GB')})`, s);
    add('Withdrawing', `${a.wds} × ${fmt(band(p.wd, a.wdAmt))} (fee for withdrawing KES ${a.wdAmt.toLocaleString('en-GB')})`, w);
    add('Menu (USSD) sessions', `${a.ussd} × ${fmt(p.ussd)}`, u);
    add('Excise duty on fees', `${a.tax}% on ${fmt(s+w+u)}`, Math.round((s+w+u) * a.tax / 100));
  } else if (p.sector === 'bank') {
    add('Monthly account fee', fmt(p.monthly), p.monthly);
    add('Own-bank ATM withdrawals', `${a.atmOwn} × ${fmt(p.atmOwn)}`, a.atmOwn * p.atmOwn);
    add('Other-bank ATM withdrawals', `${a.atmOther} × ${fmt(p.atmOther)}`, a.atmOther * p.atmOther);
    add('Transfers', `${a.xfers} × ${fmt(p.transfer)}`, a.xfers * p.transfer);
    if (a.sms) add('SMS alerts', fmt(p.sms), p.sms);
    N.push('Interest, minimum-balance opportunity cost and loan pricing are NOT included.');
  } else if (p.sector === 'remit') {
    const n = a.times, f = p.fee, m = Math.round(a.amt * 100 * p.margin);
    add('Transfer fee', `${n} × ${fmt(f,'GBP')}`, n * f);
    add('Exchange-rate margin', `${n} × ${(p.margin*100).toFixed(1)}% of ${fmt(a.amt*100,'GBP')}`, n * m);
    const recv = Math.round((a.amt*100 - f) * MID/100 * (1 - p.margin));
    N.push(`Recipient gets about ${fmt(recv)} per transfer at the synthetic reference rate of ${(MID/100).toFixed(2)} KES/£ (before payout charges).`);
  }
  return {total: tot, lines: L, notes: N};
}
function calcPower(kwh) { const p = P.find(x => x.sector==='power'); let rem = kwh, prev = 0, tot = p.fixed; const L = [['Fixed monthly charge', fmt(p.fixed), p.fixed]]; for (const t of p.tiers) { const use = Math.min(rem, t.upTo - prev); if (use > 0) { L.push([`${use} kWh in band up to ${t.upTo > 1e6 ? 'above' : t.upTo+' kWh'}`, `${use} × ${fmt(t.rate)}`, use*t.rate]); tot += use*t.rate; rem -= use; } prev = t.upTo; } return {total: tot, lines: L, notes: ['Synthetic bands; shown for understanding, no provider alternatives.']}; }
const DEFAULTS = {
  data:{gb:12, tax:15, cur:'kamau'}, momo:{sends:8, sendAmt:1000, wds:4, wdAmt:5000, ussd:10, tax:20, cur:'pesapoa'},
  bank:{atmOwn:3, atmOther:2, xfers:6, sms:1, cur:'msingi'}, remit:{amt:200, times:1, cur:'sendkwa'}
};
const APIKEYS = [{id:'k1', name:'Demo budgeting app', prefix:'fm_test_7Q2x', created:'2026-10-03', last:'2026-11-26', rate:'60 req/min', status:'active'},{id:'k2', name:'University research notebook', prefix:'fm_test_a91B', created:'2026-09-12', last:'2026-11-02', rate:'30 req/min', status:'active'}];
const QUEUE_EXTRA = [];
return {TODAY, STALE_DAYS, SECTORS, P, HIST, REPORTS, IND, hhi, cv, fmt, calc, calcPower, DEFAULTS, MID, APIKEYS, daysAgo};
})();
