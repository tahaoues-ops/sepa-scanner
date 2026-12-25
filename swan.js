// ═══════════════════════════════════════════════════════
// واجهة نظام البجعات السوداء (مارك سبيتزناغل)
// البوابات السبع نفسها بمنطق آخر: مقياس التشوّه، والتحوّط بعقود البيع، وشراء شركات عائدها مرتفع وسعرها منخفض.
// تستعمل أدوات العرض من turtle.js: ‏T وB وtCard وtPv وtTable وغيرها. والحساب في swan_engine.py.
// ═══════════════════════════════════════════════════════
const SW={data:null,list:[],scanned:null,missing:[],filter:'all',sort:'rank',scanning:false,prog:0,scanErr:null,stop:false,
  mk:null,risk:null,riskErr:false,mkErr:false,mkBusy:null,tab:'numbers',putv:{},rev:{},rep:{},msg:{},bt:null,btBusy:false,btMsg:'',drop:20};
const SW_LISTS=[['sp100','S&P 100'],['nasdaq50','Nasdaq 50'],['leaders30','Leaders 30'],['broad','S&P 500 (~250)']];

const SW_STATUS={
  pick:['#63e4a6','rgba(0,195,100,.15)',()=>T('مختار','Pick','Retenue')],
  pricey:['#f6a609','rgba(246,166,9,.15)',()=>T('ممتاز لكنه غالٍ','Excellent but pricey','Excellente mais chère')],
  near:['#7fb4f5','rgba(44,123,229,.18)',()=>T('قريب من المعيار','Near the bar','Proche du seuil')],
  low:['#8899bb','rgba(44,123,229,.12)',()=>T('عائده لا يكفي','Return too low','Rendement insuffisant')],
  na:['#8899bb','rgba(44,123,229,.08)',()=>T('لا يُقاس','Not measurable','Non mesurable')],
  unranked:['#7fb4f5','rgba(44,123,229,.18)',()=>T('ينقصه الترتيب','Not ranked yet','Pas encore classée')],
};
const swWhy=w=>({
  bank:T('شركة مالية. يستبعد الكتاب المصارف، وأضفنا التأمين وشركات الدفع، لأن أموال العملاء تُفسد الحساب.','A financial company. The book leaves out banks; we added insurers and payment firms, because clients’ money distorts the sums.','Société financière. Le livre écarte les banques ; nous avons ajouté assureurs et sociétés de paiement, car l’argent des clients fausse le calcul.'),
  networth:T('صافي أصولها الملموسة سالب، غالباً بسبب شراء أسهمها أو الاستحواذ. فلا معنى لنسبة فاوستمان.','Its tangible net worth is negative, often after buybacks or acquisitions, so the Faustmann ratio means nothing.','Son actif net tangible est négatif, souvent après des rachats d’actions ou des acquisitions : le ratio de Faustmann n’a pas de sens.'),
  ic:T('رأس مالها التشغيلي صفر أو أقل، فلا يمكن حساب العائد عليه.','Its operating capital is zero or less, so a return on it cannot be computed.','Son capital d’exploitation est nul ou négatif : le rendement ne se calcule pas.'),
  loss:T('الشركة تخسر في نشاطها.','The company loses money on its operations.','L’entreprise perd de l’argent dans son activité.'),
  currency:T('قوائمها ليست بالدولار، فلا تصح مقارنتها بسعر السهم.','Its accounts are not in dollars, so they cannot be compared with the share price.','Ses comptes ne sont pas en dollars : on ne peut pas les comparer au cours.'),
  nodata:T('لم تصل قوائمها المالية من Yahoo.','Its accounts could not be loaded from Yahoo.','Ses comptes n’ont pas pu être chargés depuis Yahoo.')}[w]||'');

const SW_GLOSS={
  tail:{ar:['البجعة السوداء','حدث نادر وكبير لا يتوقعه أكثر الناس، مثل انهيار البورصة. ويرى سبيتزناغل أن أكثر الانهيارات لم تكن مفاجئة، بل سبقها غلاء شديد.'],
    en:['Black swan','A rare, huge event most people do not expect, such as a market crash. Spitznagel argues that most crashes were no surprise: extreme prices came first.'],
    fr:['Cygne noir','Un événement rare et énorme que presque personne n’attend, comme un krach. Pour Spitznagel, la plupart des krachs n’étaient pas une surprise : des prix extrêmes les précédaient.']},
  ms:{ar:['مقياس التشوّه','نسبة قيمة الأسهم الأمريكية إلى صافي أصول شركاتها (Q لتوبن)، مقسومة على متوسطها التاريخي. فوق 1 يعني أن السوق أغلى من المعتاد.'],
    en:['Distortion gauge','The value of US shares divided by the net worth of their companies (Tobin’s Q), divided by its own past average. Above 1 means dearer than usual.'],
    fr:['Indice de distorsion','La valeur des actions américaines divisée par l’actif net des entreprises (Q de Tobin), rapportée à sa moyenne passée. Au-dessus de 1, le marché est plus cher que d’habitude.']},
  put:{ar:['عقد البيع (Put)','تأمين على المؤشر. يعطيك حق البيع بسعر محدد حتى تاريخ محدد. إذا انهار السوق ارتفع ثمنه كثيراً، وإلا خسرت ما دفعته فقط.'],
    en:['Put option','Insurance on the index. It gives you the right to sell at a set price until a set date. In a crash its value jumps; otherwise you lose only what you paid.'],
    fr:['Option de vente (put)','Une assurance sur l’indice. Elle donne le droit de vendre à un prix fixé jusqu’à une date fixée. En cas de krach, sa valeur bondit ; sinon, vous ne perdez que la prime.']},
  strike:{ar:['سعر التنفيذ','السعر الذي يحق لك أن تبيع به. نختاره أدنى من السوق بنحو 30%، فيكون العقد رخيصاً ولا ينفع إلا في الهبوط الكبير.'],
    en:['Strike price','The price at which you may sell. We take it about 30% below the market, so the contract is cheap and only helps in a big fall.'],
    fr:['Prix d’exercice','Le prix auquel vous pouvez vendre. Nous le prenons environ 30 % sous le marché : le contrat est bon marché et ne sert que dans une forte chute.']},
  roll:{ar:['التجديد الشهري','بعد شهر نبيع العقد القديم ونشتري عقداً جديداً مدته شهران. فلا نترك العقد حتى يموت.'],
    en:['Monthly roll','After one month we sell the old contract and buy a new two-month one, so it is never left to die.'],
    fr:['Renouvellement mensuel','Au bout d’un mois, on vend l’ancien contrat et on en achète un nouveau à deux mois, sans le laisser mourir.']},
  roic:{ar:['العائد على رأس المال المستثمر','ربح التشغيل مقسوماً على المال الذي يحتاجه النشاط. عائد 100% يعني أن كل دولار في النشاط يربح دولاراً في السنة.'],
    en:['Return on invested capital','Operating profit divided by the money the business needs to run. A 100% return means each dollar in the business earns a dollar a year.'],
    fr:['Rendement du capital investi','Le bénéfice d’exploitation divisé par l’argent nécessaire à l’activité. 100 % signifie que chaque dollar investi rapporte un dollar par an.']},
  faust:{ar:['نسبة فاوستمان','قيمة الشركة في البورصة مقسومة على صافي أصولها الملموسة. كلما صغرت دفعت أقل مقابل ما تملكه الشركة.'],
    en:['Faustmann ratio','The company’s market value divided by its tangible net worth. The smaller it is, the less you pay for what the company owns.'],
    fr:['Ratio de Faustmann','La valeur boursière de l’entreprise divisée par son actif net tangible. Plus il est petit, moins vous payez ce que l’entreprise possède.']},
  sieg:{ar:['زيغفريد','اسم رمزي في الكتاب لشركة عالية الكفاءة يهملها السوق. تستثمر أرباحها اليوم لتربح أكثر بعد سنوات، فيبدو ربحها القريب ضعيفاً.'],
    en:['Siegfried','The book’s code name for a highly productive company the market neglects. It invests its profits today to earn more in some years, so near-term profit looks weak.'],
    fr:['Siegfried','Nom de code du livre pour une entreprise très productive que le marché néglige. Elle investit ses bénéfices aujourd’hui pour gagner plus dans quelques années ; ses profits proches semblent donc faibles.']},
  buffett:{ar:['مؤشر بافيت','قيمة الأسهم الأمريكية مقسومة على حجم الاقتصاد في سنة. كلما ارتفع كان السوق أغلى.'],
    en:['Buffett indicator','The value of US shares divided by one year of the economy’s output. The higher it is, the dearer the market.'],
    fr:['Indicateur de Buffett','La valeur des actions américaines divisée par la production annuelle de l’économie. Plus il est élevé, plus le marché est cher.']},
  cape:{ar:['مكرر شيلر (CAPE)','سعر المؤشر مقسوماً على متوسط أرباح شركاته في عشر سنوات، بعد حساب التضخم. فلا تخدعه سنة ربح استثنائية.'],
    en:['Shiller P/E (CAPE)','The index price divided by ten years of average company profit, after inflation. One unusual year cannot fool it.'],
    fr:['PER de Shiller (CAPE)','Le prix de l’indice divisé par dix ans de bénéfices moyens, après inflation. Une année exceptionnelle ne le trompe pas.']},
  curve:{ar:['منحنى العائد','الفرق بين فائدة السندات لعشر سنوات وفائدة ثلاثة أشهر. إذا صار سالباً فالمستثمرون يتوقعون ضعفاً. وكثيراً ما سبق ذلك الركود.'],
    en:['Yield curve','The gap between ten-year and three-month interest rates. When it turns negative, investors expect weakness. That has often come before a recession.'],
    fr:['Courbe des taux','L’écart entre les taux à dix ans et à trois mois. S’il devient négatif, les investisseurs attendent un ralentissement. Cela a souvent précédé une récession.']},
  credit:{ar:['فرق الائتمان','كم تدفع الشركات المتوسطة فوق ما تدفعه الحكومة لتقترض. اتساعه يعني أن المقرضين بدأوا يخافون.'],
    en:['Credit spread','How much more average companies pay to borrow than the government. When it widens, lenders are getting nervous.'],
    fr:['Écart de crédit','Ce que les entreprises moyennes paient en plus de l’État pour emprunter. S’il s’élargit, les prêteurs s’inquiètent.']},
  trend:{ar:['اتجاه المؤشر','هل يغلق S&P 500 فوق متوسطه في عشرة أشهر أم تحته؟ تحته يعني أن الهبوط بدأ فعلاً.'],
    en:['Index trend','Is the S&P 500 above or below its ten-month average? Below means the fall has already begun.'],
    fr:['Tendance de l’indice','Le S&P 500 est-il au-dessus ou au-dessous de sa moyenne de dix mois ? Au-dessous, la baisse a déjà commencé.']},
  cagr:{ar:['النمو المركّب','ما ينمو به مالك في السنة فعلاً بعد جمع الربح والخسارة. الخسارة الكبيرة تضره أكثر مما ينفعه ربح مساوٍ لها.'],
    en:['Compound growth','How fast your money really grows per year once gains and losses are combined. A big loss hurts it more than an equal gain helps.'],
    fr:['Croissance composée','La vitesse réelle de croissance annuelle de votre argent, gains et pertes combinés. Une grosse perte lui nuit plus qu’un gain égal ne l’aide.']},
};
const swGloss=()=>({...SW_GLOSS,...Object.fromEntries(['prob','horizon','agents','balance'].filter(k=>GLOSS[k]).map(k=>[k,GLOSS[k]]))});
const swTip=k=>`<button type="button" class="tip" data-term="${k}" onclick="event.preventDefault();event.stopPropagation();openGloss('${k}')" title="${esc(SW_GLOSS[k][I18N.lang]?.[0]||'')}">${T('؟','?','?')}</button>`;
const sPv=(l,v,s,hl,term)=>`<div class="pv${hl?' hl':''}"><span>${l}${term?swTip(term):''}</span><strong>${B(v)}</strong>${s?`<small>${s}</small>`:''}</div>`;
const swSrc=k=>k==='us'?`<span class="src-tag ours">${T('من عندنا','Our choice','Notre choix')}</span>`:`<span class="src-tag">${{D:'The Dao of Capital',S:'Safe Haven',F:'Felder Report'}[k]}</span>`;
const swRow=(a,b,c='')=>`<div class="sum-row"><span>${a}</span><b${c}>${b}</b></div>`;
const swBig=v=>!Number.isFinite(v)?'—':(v<0?'−':'')+'$'+(Math.abs(v)>=1e12?tN(Math.abs(v)/1e12,2)+'T':Math.abs(v)>=1e9?tN(Math.abs(v)/1e9,1)+'B':tN(Math.abs(v)/1e6,0)+'M');
const swX=v=>Number.isFinite(v)?tN(v,v<10?1:0)+'×':'—';
// تاريخ لا ينكسر على سطرين
const swDay=iso=>`<span style="white-space:nowrap;font-size:.78em">${iso}</span>`;
const swSpin=t=>'⏳ '+(t||T('جارٍ جلب البيانات','Loading data','Chargement des données'));
const swIso=()=>new Date().toLocaleDateString('en-CA');
const swDays=(a,b=swIso())=>Math.round((Date.parse(b)-Date.parse(a))/864e5);
function swMonthLater(iso){const d=new Date(iso+'T12:00:00Z'), day=d.getUTCDate(); d.setUTCMonth(d.getUTCMonth()+1); if(d.getUTCDate()!==day)d.setUTCDate(0); return d.toISOString().slice(0,10);}
const swQ=t=>{const [y,m]=t.split('-'); return T(`الربع ${Math.ceil(+m/3)} من ${y}`,`Q${Math.ceil(+m/3)} ${y}`,`T${Math.ceil(+m/3)} ${y}`);};

// ═══ الإعدادات والحساب ═══
const swSet=()=>({eq:5000,budget:.5,when:'q4',size:'budget',pos:40,...LS.get('swan_set',{})});
const swSave=p=>LS.set('swan_set',{...swSet(),...p});
function swJr(){const j=LS.get('swan_journal',{});return {puts:j.puts||[],stocks:j.stocks||[],closed:j.closed||[]};}
const swJrSave=j=>LS.set('swan_journal',j);
const swMs=()=>SW.mk?.ms, swHedge=()=>SW.mk?.hedge;
const swHedgeOn=(s=swSet())=>s.when==='always'||!!swMs()?.hedge;
const swAt=m=>swHedge()?.scenarios.find(x=>x.move===m);

// عدد العقود: بالميزانية الشهرية، أو بما يعوّض هبوط 20%
function swContracts(s=swSet()){
  const q=swHedge()?.quote; if(!q)return null;
  const one=q.price*100, cash=s.eq*s.budget/100, v20=swAt(-20).value*100;
  const cover=s.eq&&v20>0?Math.ceil(s.eq*.2/v20-1e-9):0, byBudget=Math.floor(cash/one+1e-9), n=s.size==='cover'?cover:byBudget;
  return {q,one,cash,n,cover,byBudget,cost:n*one,minEq:one/(s.budget/100)};
}
// ما يبقى للأسهم يُقسم على عدد المواقع بالتساوي
const swSlice=(s=swSet())=>s.eq*(1-(swHedgeOn(s)?s.budget/100:0))/s.pos;

// ═══ بيانات السوق ═══
function swLoad(force){
  if(SW.mk&&!force)return Promise.resolve(SW.mk);
  if(SW.mkBusy)return SW.mkBusy;
  SW.mkErr=false;
  return SW.mkBusy=fetch('/api/swan/market').then(r=>{if(!r.ok)throw 0;return r.json();}).then(d=>{SW.mk=d;})
    .catch(()=>{SW.mkErr=true;}).then(()=>{SW.mkBusy=null;swLoadRisk();if(swOn()){swTiles();swLevel();swHeader();swRedraw();}return SW.mk;});
}
// مقاييس الغلاء والضعف أبطأ، فتصل بعد بقية الصفحة
let swRiskBusy=false;
function swLoadRisk(){
  if(SW.risk||swRiskBusy)return; swRiskBusy=true; SW.riskErr=false;
  fetch('/api/swan/risk').then(r=>{if(!r.ok)throw 0;return r.json();}).then(d=>{SW.risk=d;}).catch(()=>{SW.riskErr=true;})
    .then(()=>{swRiskBusy=false;if(swOn()&&['scanner','market','forecast'].includes(currentGate))swRedraw();});
}
// لا نعيد الرسم فوق ما يكتبه المستخدم
const swTyping=()=>{const a=document.activeElement;return !!a?.closest?.('.sw-host')&&/INPUT|SELECT/.test(a.tagName);};
const swRedraw=()=>{if(!swTyping())swRender();};
const swWait=()=>SW.mkErr?`${T('تعذّر جلب بيانات السوق.','Market data could not be loaded.','Les données de marché n’ont pas pu être chargées.')} <button class="link-btn" onclick="swLoad(true);swRender()">${T('حاول مرة أخرى','Try again','Réessayer')}</button>`:swSpin();

// ═══ الدخول إلى النظام ═══
function swInit(){
  SW.bt=LS.get('swan_bt_last',null);
  for(const g of ['scanner','analysis','forecast','trade','monitor','market','learn']){
    const h=document.createElement('div'); h.className='sw-host'; h.id='sw-'+g; h.setAttribute('data-no-i18n',''); $t('gate-'+g).append(h);
  }
  const top=document.createElement('div'); top.className='sw-host'; top.id='sw-fctop'; top.setAttribute('data-no-i18n',''); $t('gate-forecast').prepend(top);
  const hdr=document.createElement('div'); hdr.className='stock-hdr sw-hdr'; hdr.id='swHdr'; hdr.setAttribute('data-no-i18n',''); $t('ttHdr').after(hdr);
}
function swEnter(sym){
  const f=$t('forecastForm').elements; f.rule.value='touch'; f.volume.value=0;
  swTiles(); swLoad(); swLevel();
  if(SW.data&&(!sym||SW.data.sym===sym))swShow(SW.data,true);
  else if(sym)swSelect(sym);
}
function swSwapList(){
  const X=[
    T('الحماية من الانهيار · الصبر','Crash protection · Patience','Protection contre les krachs · Patience'),
    T('المختارة','Picks','Retenues'),
    T('التشوّه والمحفظة','Distortion & portfolio','Distorsion et portefeuille'),
    T('📅 ما احتمال هبوط كبير في المؤشر؟','📅 How likely is a big fall in the index?','📅 Quelle probabilité d’une forte chute de l’indice ?'),
    T('مستوى الهبوط على SPY ($)','Drop level on SPY ($)','Niveau de chute sur SPY ($)'),
    T('متى نعدّه هبوطاً؟','What counts as the drop?','Qu’est-ce qui compte comme chute ?'),
    T('ملامسة المستوى أثناء الجلسة','Touching the level during the session','Contact du niveau en séance'),
    T('إغلاق يومي تحت المستوى','Daily close below the level','Clôture sous le niveau'),
    T('إغلاق جلستين متتاليتين تحته','Two closes in a row below it','Deux clôtures de suite en dessous'),
    T('الفترة الأرجح للهبوط','Most likely window for the drop','Période la plus probable de la chute'),
    T('الاحتمال حسب المدة','Chance by horizon','Probabilité selon la durée'),
    '',
    T('↑ ما قد يزيد الخطر','↑ What may raise the risk','↑ Ce qui peut accroître le risque'),
    T('↓ ما قد يخفّفه','↓ What may lower it','↓ Ce qui peut le réduire')];
  return ttSwapList().map(([n],i)=>[n,X[i]]);
}
function swTiles(){
  const n=SW.scanned?SW.list.filter(d=>d.status==='pick').length:'—';
  $t('tileScanned').textContent=SW.scanned??'—'; $t('tileCand').textContent=n;
  $t('sb1').textContent=T('مسح: ','Scan: ','Scan : ')+(SW.scanned??'—');
  $t('sb2').textContent=T('التشوّه: ','Distortion: ','Distorsion : ')+(swMs()?tN(swMs().last.ms,2):'—');
}
function swLang(){sysSwap(swSwapList());swTiles();swHeader();swRender();updateForecastQuestion();renderAlertPanel();}

// ═══ اختيار السهم ═══
async function swSelect(sym){
  let d=SW.list.find(x=>x.sym===sym&&x.full);
  if(!d){
    SW.msg.scan=T(`جارٍ تحليل ${sym}`,`Analysing ${sym}`,`Analyse de ${sym}`); swScanStatus();
    try{
      const r=await fetch(`/api/analyze/${encodeURIComponent(sym)}?system=swan`), a=await r.json();
      if(!r.ok||a.error)throw new Error(a.error||'HTTP '+r.status);
      d=a; d.full=true;
      const i=SW.list.findIndex(x=>x.sym===d.sym);
      // ترتيب المسح الظاهر أمام المستخدم هو المرجع، والطلب المفرد يضيف التفاصيل فقط
      if(i>=0){const o=SW.list[i]; if(d.why!=='currency')Object.assign(d,{status:o.status,rank:o.rank,peers:o.peers,cut:o.cut}); SW.list[i]=d;}
    }catch(e){if(swOn())_alert(T(`تعذّر تحليل ${sym}: `,`Could not analyse ${sym}: `,`Analyse impossible pour ${sym} : `)+i18nT(e.message));return;}
    finally{SW.msg.scan=null;swScanStatus();}
    if(!swOn())return;
    swCheckWatch([d]);
  }
  swShow(d);
}
function swShow(d,silent){
  d.lastDate=d.last_date; SW.data=currentData=d; selectedSym=d.sym; SW.msg.buy=null;
  document.body.classList.add('has-stock');
  swHeader(); $t('sbDate').textContent=T('بيانات حتى: ','Data through: ','Données au : ')+d.last_date;
  if(silent)return;
  swRender();
  if(currentGate==='scanner'&&window.matchMedia('(max-width:860px)').matches)$t('swDetail')?.scrollIntoView({behavior:'smooth',block:'start'});
}
function swHeader(){
  const d=SW.data, h=$t('swHdr'); if(!d){h.innerHTML='';return;}
  const w=!!watchSet()[d.sym], kpi=(l,v,s,c,term)=>`<div class="kpi"><span class="kpi-lbl">${l}${term?swTip(term):''}</span><span class="kpi-val" style="color:${c||'inherit'}">${v}</span>${s?`<span class="kpi-sub">${s}</span>`:''}</div>`;
  h.innerHTML=`<div class="sh-id"><div class="sh-logo">${esc(d.sym.slice(0,2))}</div><div>
      <div class="sh-sym-row"><select class="sym-sel" aria-label="${T('السهم المختار','Selected stock','Action choisie')}" onchange="swSelect(this.value)">${[...new Set([d.sym,...SW.list.map(x=>x.sym)])].map(s=>`<option${s===d.sym?' selected':''}>${esc(s)}</option>`).join('')}</select>
      <button class="star-btn" onclick="toggleWatch()" aria-label="${T('قائمة المراقبة','Watchlist','Liste de suivi')}">${w?'★':'☆'}</button></div>
      <div class="sh-name">${SW_STATUS[d.status][2]()} · ${B(d.last_date)}</div></div></div>
    <div class="kpi-strip">${
      kpi(T('السعر الحالي','Price now','Prix actuel'),usd(d.cur),`<span style="color:${d.change_1y>=0?'#00954e':'var(--red)'}">${B(tP(d.change_1y))} ${T('سنوي','1 year','sur 1 an')}</span>`)+
      kpi(T('العائد على رأس المال','Return on capital','Rendement du capital'),d.roic!=null?tN(d.roic,0)+'%':'—',T('المعيار 100%','The bar: 100%','Seuil : 100 %'),d.roic>=100?'#00954e':'','roic')+
      kpi(T('نسبة فاوستمان','Faustmann ratio','Ratio de Faustmann'),swX(d.faustmann),d.cut?T(`حد الأرخص ${B(swX(d.cut))}`,`Cheapest quarter: ${swX(d.cut)}`,`Quart le moins cher : ${swX(d.cut)}`):'','','faust')+
      kpi(T('الترتيب','Rank','Rang'),d.rank?`${d.rank} / ${d.peers}`:'—',T('الأرخص أولاً','Cheapest first','Du moins cher au plus cher'))+
      kpi(T('القيمة السوقية','Market value','Capitalisation'),swBig(d.cap))}</div>`;
}

// ═══ العرض ═══
function swRender(){
  ({scanner:swScanner,analysis:swAnalysis,forecast:swForecast,trade:swTrade,monitor:swMonitor,market:swMarket,learn:swLearn}[currentGate])();
}

// ─── 1. الماسح ───
function swScanner(){
  // العدد بجانب كل تصفية، حتى يُعرف كم سهماً فيها قبل فتحها
  const n=id=>SW.scanned&&id!=='star'?' '+B(SW.list.filter(d=>id==='all'||d.status===id).length):'';
  const chip=(id,t)=>`<button class="fc${SW.filter===id?' on':''}" onclick="SW.filter='${id}';swScanner()">${t}${n(id)}</button>`;
  const sorts=[['rank',T('المختارة أولاً','Picks first','Retenues d’abord')],['roic',T('أعلى عائد على رأس المال','Highest return on capital','Meilleur rendement du capital')],['faust',T('أصغر نسبة فاوستمان','Lowest Faustmann ratio','Ratio de Faustmann le plus bas')],['chg',T('الأضعف أداءً في سنة','Weakest over 1 year','Moins bonne sur 1 an')]];
  $t('sw-scanner').innerHTML=`<div class="scan-grid">
    <aside class="sidebar">
      <div class="sb-hdr"><div><div class="sb-title">${T('شركات كفؤة بسعر منخفض','Productive companies at a low price','Entreprises productives à bas prix')}</div>
        <div class="sb-sub">${T('عائد فوق 100%، ثم الأرخص بنسبة فاوستمان','Return above 100%, then the lowest Faustmann ratio','Rendement supérieur à 100 %, puis le ratio de Faustmann le plus bas')}</div></div>
        <span class="sb-count">${SW.scanned?T(`${SW.list.length} سهم`,`${SW.list.length} stocks`,`${SW.list.length} actions`):T('لم يبدأ','Not started','Pas lancé')}</span></div>
      <div class="sb-run">
        <button class="scan-btn scan-big" onclick="swScan()" ${SW.scanning?'disabled':''}>▶ ${T('تشغيل الماسح','Run the scanner','Lancer le scanner')}</button>
        <div class="list-tabs">${SW_LISTS.map(([k,t])=>`<button class="lt${activeList===k?' on':''}" onclick="swList('${k}')" ${SW.scanning?'disabled':''}>${t}</button>`).join('')}</div>
        <button class="stop-btn" style="display:${SW.scanning?'block':'none'}" onclick="SW.stop=true">⏹ ${T('إيقاف','Stop','Arrêter')}</button>
        <div class="prog-txt" id="swScanMsg" aria-live="polite"></div>
      </div>
      <div class="sb-tools"><div class="filter-row">${chip('all',T('الكل','All','Tout'))+chip('pick',SW_STATUS.pick[2]())+chip('pricey',SW_STATUS.pricey[2]())+chip('near',SW_STATUS.near[2]())+chip('star','★ '+T('المراقبة','Watchlist','Suivi'))}</div>
        <label class="sort-row">${T('ترتيب','Sort','Tri')} <select onchange="SW.sort=this.value;swRows()">${sorts.map(([k,t])=>`<option value="${k}"${SW.sort===k?' selected':''}>${t}</option>`).join('')}</select></label></div>
      <div class="slist" id="swRows"></div>
      <div class="sb-legend">${['pick','pricey','near'].map(k=>`<span><i style="background:${SW_STATUS[k][0]}"></i>${SW_STATUS[k][2]()}</span>`).join('')}</div>
    </aside>
    <div class="scan-detail" id="swDetail"></div></div>`;
  swScanStatus(); swRows(); swSummary();
}
// القائمة الواسعة موجودة في هذا النظام وحده، فلا نتركها مختارة لغيره
function swList(k){if(k==='broad')activeList='broad';else setList(k);swScanner();}
function swScanStatus(){const e=$t('swScanMsg');if(e)e.textContent=SW.msg.scan?'⏳ '+SW.msg.scan:SW.scanned&&SW.missing.length?T(`لم تصل بيانات ${SW.missing.length} سهم: ${SW.missing.slice(0,8).join('، ')}`,`No data for ${SW.missing.length}: ${SW.missing.slice(0,8).join(', ')}`,`Sans données : ${SW.missing.length} (${SW.missing.slice(0,8).join(', ')})`):'';}
async function swJob(url,body,tick){
  const {job}=await (await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})).json();
  if(!job)throw new Error('start');
  for(let miss=0;;){
    await new Promise(x=>setTimeout(x,1500));
    if(tick()===false)return null;
    const j=await fetch('/api/backtest/status/'+job).then(q=>q.ok?q.json():null).catch(()=>null);
    if(!j){if(++miss>5)throw new Error('lost');continue;}
    if(j.status==='error')throw new Error(j.error||'job');
    if(j.status==='done')return j.result;
    tick(j.progress||0);
  }
}
async function swScan(){
  if(SW.scanning)return;
  Object.assign(SW,{scanning:true,stop:false,scanErr:null,list:[],scanned:null,missing:[]});
  const say=p=>{if(SW.stop)return false;if(p!=null)SW.prog=p;SW.msg.scan=T(`نقرأ ميزانيات الشركات: ${Math.round(SW.prog*100)}%. أول مسح قد يحتاج دقيقتين.`,`Reading company accounts: ${Math.round(SW.prog*100)}%. The first scan may take two minutes.`,`Lecture des comptes : ${Math.round(SW.prog*100)} %. Le premier scan peut prendre deux minutes.`);swScanStatus();};
  say(0); swRender();
  try{
    const r=await swJob('/api/swan/scan/start',{list:activeList},say);
    if(r){SW.list=r.items;SW.scanned=r.scanned;SW.missing=r.missing;swCheckWatch(r.items);
      const d=SW.data&&r.items.find(x=>x.sym===SW.data.sym); if(d)Object.assign(SW.data,{status:SW.data.why==='currency'?'na':d.status,rank:d.rank,peers:d.peers,cut:d.cut});}
  }catch(e){SW.scanErr=e.message;}
  SW.scanning=false; SW.msg.scan=null; $t('sb4').textContent=new Date().toLocaleTimeString(LOC());
  if(swOn()){swTiles();swHeader();if(currentGate==='scanner')swScanner();}
}
function swRows(){
  const el=$t('swRows'); if(!el)return;
  const idle=(i,t,s='')=>{el.innerHTML=`<div class="idle"><div class="idle-icon">${i}</div><div class="idle-t">${t}</div><div class="idle-s">${s}</div></div>`;};
  if(SW.scanning)return idle('📡',T('الماسح يعمل','Scanner running','Scanner en cours'));
  if(SW.scanErr)return idle('❌',T('تعذّر المسح','Scan failed','Échec du scan'),T('حاول مرة أخرى بعد قليل.','Try again in a moment.','Réessayez dans un instant.'));
  if(!SW.scanned)return idle('🦢',T('ماسح البجعات السوداء','Black Swan scanner','Scanner Cygnes noirs'),T('يقرأ ميزانيات الشركات، لا حركة السعر.','It reads company accounts, not price moves.','Il lit les comptes des entreprises, pas les mouvements de prix.'));
  const w=watchSet(), f=SW.filter, by={roic:(a,b)=>(b.roic??-1e9)-(a.roic??-1e9),faust:(a,b)=>(a.faustmann??1e9)-(b.faustmann??1e9),chg:(a,b)=>a.change_1y-b.change_1y}[SW.sort];
  let rows=SW.list.filter(d=>f==='all'||(f==='star'?w[d.sym]:d.status===f)); if(by)rows=rows.slice().sort(by);
  if(!rows.length)return idle('🔎',T('لا نتائج','No results','Aucun résultat'),f==='pick'?T('لا شركة تجاوزت المعيار في هذه القائمة. جرّب قائمة أوسع.','No company passed in this list. Try a wider one.','Aucune entreprise ne passe dans cette liste. Essayez-en une plus large.'):T('جرّب تصفية أخرى.','Try another filter.','Essayez un autre filtre.'));
  el.innerHTML=rows.map((d,i)=>{const st=SW_STATUS[d.status], s=esc(d.sym);
    return `<div class="srow${SW.data?.sym===d.sym?' sel':''}" role="button" tabindex="0" data-sym="${s}" onclick="swSelect('${s}')" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();swSelect('${s}')}">
      <span class="srow-rank">${i+1}</span><div class="srow-info">
      <div class="srow-top"><span class="srow-sym">${s}</span>${w[d.sym]?'<span class="srow-star">★</span>':''}<span class="srow-status" style="color:${st[0]};background:${st[1]}">${st[2]()}</span><span class="srow-price">${B(usd(d.cur))}</span></div>
      <div class="srow-meta"><span>${T('العائد','Return','Rendement')} <b>${B(d.roic!=null?tN(d.roic,0)+'%':'—')}</b></span><span>${T('فاوستمان','Faustmann','Faustmann')} <b>${B(swX(d.faustmann))}</b></span>${d.rank?`<span>${T('الترتيب','Rank','Rang')} <b>${B(d.rank+'/'+d.peers)}</b></span>`:''}</div></div></div>`;}).join('');
}
function swDecision(d){
  const t={
    pick:['go','✅',T('تستوفي شرطي الكتاب','Meets both of the book’s tests','Remplit les deux critères du livre'),T(`عائدها ${B(tN(d.roic,0)+'%')}، وترتيبها ${d.rank} من ${d.peers} في الرخص.`,`Its return is ${tN(d.roic,0)}% and it ranks ${d.rank} of ${d.peers} for cheapness.`,`Son rendement est de ${tN(d.roic,0)} % et elle est ${d.rank}e sur ${d.peers} par le prix.`)],
    pricey:['wait','⏳',d.liquid?T('شركة ممتازة، لكن السعر مرتفع','Excellent company, high price','Excellente entreprise, prix élevé'):T('التداول قليل','Thinly traded','Trop peu échangée'),
      d.liquid?T(`تدفع ${B(swX(d.faustmann))} من صافي أصولها. الكتاب لا يشتري الكفاءة بأي ثمن.`,`You pay ${swX(d.faustmann)} its net worth. The book does not buy quality at any price.`,`Vous payez ${swX(d.faustmann)} son actif net. Le livre n’achète pas la qualité à n’importe quel prix.`):T('متوسط تداولها أقل من 20 مليون دولار يومياً، وهذا الحد من عندنا.','It trades under $20M a day; that floor is our choice.','Elle échange moins de 20 M$ par jour ; ce seuil est notre choix.')],
    near:['wait','👀',T('قريبة من المعيار','Close to the bar','Proche du seuil'),T(`عائدها ${B(tN(d.roic,0)+'%')}، والمعيار 100%.`,`Its return is ${tN(d.roic,0)}%; the bar is 100%.`,`Son rendement est de ${tN(d.roic,0)} % ; le seuil est 100 %.`)],
    low:['no','⛔',T('عائدها على رأس المال لا يكفي','Its return on capital is too low','Son rendement du capital est trop faible'),d.why==='loss'?swWhy('loss'):T('السعر المنخفض وحده لا يكفي. الكتاب يترك الشركة الرخيصة إذا ضعف عائدها.','A low price alone is not enough. The book passes on a cheap company with a weak return.','Un prix bas ne suffit pas. Le livre écarte une entreprise bon marché au rendement faible.')],
    na:['no','⛔',T('لا يمكن قياسها بهذه الطريقة','This method cannot measure it','Cette méthode ne peut pas la mesurer'),swWhy(d.why)],
    unranked:['wait','📋',T('عائدها فوق المعيار، وينقصها الترتيب','Return above the bar, but not ranked yet','Rendement suffisant, mais pas encore classée'),T('شغّل الماسح أولاً. الرخص يُقاس بالمقارنة مع غيرها.','Run the scanner first. Cheapness only means something against others.','Lancez d’abord le scanner : le prix se juge par comparaison.')]}[d.status];
  return {kind:t[0],ico:t[1],t:t[2],s:t[3]};
}
const swDec=(x,small)=>`<div class="decision" data-kind="${x.kind}"${small?' style="padding:10px 12px"':''}><span class="d-ico">${x.ico}</span><div><div class="d-t"${small?' style="font-size:var(--detail-heading)"':''}>${x.t}</div><div class="d-s">${x.s}</div></div></div>`;
function swHedgeDec(){
  const m=swMs(), s=swSet(); if(!m)return null;
  if(m.hedge)return {kind:'go',ico:'🛡️',t:T('وقت التحوّط','Time to hedge','C’est le moment de se couvrir'),s:T(`مقياس التشوّه ${B(tN(m.last.ms,2))}، وهو في الربع الأعلى من تاريخه.`,`The distortion gauge is ${tN(m.last.ms,2)}, in the top quarter of its history.`,`L’indice de distorsion est à ${tN(m.last.ms,2)}, dans le quart supérieur de son histoire.`)};
  return s.when==='always'?{kind:'go',ico:'🛡️',t:T('تحوّط دائم حسب اختيارك','Always hedged, as you chose','Couverture permanente, selon votre choix'),s:T(`المقياس ${B(tN(m.last.ms,2))} ليس في الربع الأعلى، لكنك اخترت التحوّط الدائم.`,`The gauge is ${tN(m.last.ms,2)}, not in the top quarter, but you chose to hedge at all times.`,`L’indice est à ${tN(m.last.ms,2)}, hors du quart supérieur, mais vous avez choisi une couverture permanente.`)}
    :{kind:'wait',ico:'⏸️',t:T('لا حاجة إلى التحوّط الآن','No hedge needed now','Pas de couverture nécessaire'),s:T(`المقياس ${B(tN(m.last.ms,2))}، تحت الربع الأعلى الذي يبدأ عند ${B(tN(m.q_level,2))}.`,`The gauge is ${tN(m.last.ms,2)}, below the top quarter, which starts at ${tN(m.q_level,2)}.`,`L’indice est à ${tN(m.last.ms,2)}, sous le quart supérieur qui commence à ${tN(m.q_level,2)}.`)};
}
// كل الشركات المختارة ظاهرة فوق التفاصيل، مهما كان طول القائمة
function swPicks(){
  if(!SW.scanned)return '';
  const p=SW.list.filter(d=>d.status==='pick'), over=SW.list.find(d=>d.peers)?.peers||0, more=activeList!=='broad';
  return `<div class="card" style="margin-bottom:16px"><div class="card-body"><div class="tt-pick" style="margin:0"><b>${T('الشركات المختارة','The picks','Les retenues')} (${p.length})</b>${
    p.map(d=>`<button class="per-btn${SW.data?.sym===d.sym?' on':''}" onclick="swSelect('${esc(d.sym)}')">${esc(d.sym)}</button>`).join('')}</div>
    <p class="fine" style="margin-bottom:0">${over?T(`من ${SW.scanned} شركة، تجاوزت ${over} عائد 100%. والمختارة أرخص ربع منها.${more?' لمزيد من الشركات اختر قائمة S&P 500.':''}`,`Of ${SW.scanned} companies, ${over} have a return above 100%. The picks are the cheapest quarter of those.${more?' For more, choose the S&P 500 list.':''}`,`Sur ${SW.scanned} entreprises, ${over} dépassent 100 % de rendement. Les retenues sont le quart le moins cher.${more?' Pour en voir plus, choisissez la liste S&P 500.':''}`):T('لم تتجاوز أي شركة عائد 100% في هذه القائمة. جرّب قائمة أوسع.','No company in this list has a return above 100%. Try a wider list.','Aucune entreprise de cette liste ne dépasse 100 %. Essayez une liste plus large.')}</p></div></div>`;
}
function swSummary(){
  const el=$t('swDetail'), d=SW.data, h=swHedgeDec(), c=swContracts();
  const hedge=tCard(T('🛡️ الحماية','🛡️ The protection','🛡️ La protection')+swTip('put'),h?swDec(h,true)+(SW.risk?swRow(T('هل بدأ الضعف؟','Weakness signs','Signaux de faiblesse'),`<bdi>${T(`${SW.risk.weak.filter(x=>x.on).length} من 3`,`${SW.risk.weak.filter(x=>x.on).length} of 3`,`${SW.risk.weak.filter(x=>x.on).length} sur 3`)}</bdi>`):'')+(c?swRow(T('عقد هذا الشهر','This month’s contract','Contrat du mois'),B(`SPY ${usd(c.q.strike)} · ${c.q.expiry}`))+swRow(T('ثمن العقد','Price of one contract','Prix d’un contrat'),B(usd(c.one))):`<p class="fine">${T('لم يصل سعر SPY الآن.','The SPY price is not available now.','Le prix de SPY n’est pas disponible.')}</p>`)+
    `<div class="sum-actions"><button class="trade-btn" onclick="setGate('trade')">🎯 ${T('خطة التحوّط','Hedging plan','Plan de couverture')}</button></div>`:`<p>${swWait()}</p>`);
  if(!d){
    const st=(n,t,s)=>`<li class="step"><div class="step-n">${n}</div><div class="step-t">${t}</div><div class="step-s">${s}</div></li>`;
    el.innerHTML=swPicks()+`<div class="empty-hero"><div style="font-size:44px">🦢</div><h2>${T('البجعات السوداء: احمِ مالك من الانهيار','Black Swans: protect your money from the crash','Cygnes noirs : protégez votre argent du krach')}</h2>
      <p>${T('هذا منهج مارك سبيتزناغل. تبقى مستثمراً، وتدفع كل شهر مبلغاً صغيراً لتأمين المحفظة حين يغلو السوق كثيراً. ثم تشتري شركات كفؤة يهملها السوق وتصبر عليها.','This is Mark Spitznagel’s method. You stay invested and, when the market is very dear, pay a small sum each month to insure the portfolio. Then you buy productive companies the market neglects, and wait.','C’est la méthode de Mark Spitznagel. Vous restez investi et, quand le marché est très cher, vous payez chaque mois une petite somme pour assurer le portefeuille. Puis vous achetez des entreprises productives que le marché néglige, et vous patientez.')}</p>
      <ol class="steps">${st(1,T('التشوّه','Distortion','Distorsion'),T('هل السوق غالٍ جداً؟','Is the market very dear?','Le marché est-il très cher ?'))+st(2,T('التأمين','Insurance','Assurance'),T('0.5% كل شهر','0.5% a month','0,5 % par mois'))+st(3,T('الشركات','Companies','Entreprises'),T('عائد مرتفع وسعر منخفض','High return, low price','Fort rendement, bas prix'))+st(4,T('الصبر','Patience','Patience'),T('مراجعة كل سنة','Review once a year','Révision annuelle'))}</ol></div>
      <div class="sum-grid" style="margin-top:16px">${hedge}${tCard(T('🌡️ مقياس التشوّه','🌡️ Distortion gauge','🌡️ Indice de distorsion')+swTip('ms'),swGauge())}</div>`;return;}
  el.innerHTML=swPicks()+`<div class="sum-grid">
    ${tCard(T('🏭 هل تستحق هذه الشركة؟','🏭 Is this company worth it?','🏭 Cette entreprise vaut-elle le coup ?')+swTip('sieg'),swDec(swDecision(d),true)+swRow(T('العائد على رأس المال','Return on capital','Rendement du capital'),B(d.roic!=null?tN(d.roic,0)+'%':'—'))+swRow(T('نسبة فاوستمان','Faustmann ratio','Ratio de Faustmann'),B(swX(d.faustmann)))+swRow(T('حد أرخص ربع','Cheapest-quarter limit','Limite du quart le moins cher'),B(swX(d.cut))),'',`<button class="link-btn" onclick="setGate('analysis')">${T('التحليل الكامل ←','Full analysis →','Analyse complète →')}</button>`)}
    ${tCard(T('🔎 ما وراء الأرقام','🔎 Behind the numbers','🔎 Derrière les chiffres'),`<ul class="why-list">${swChecks(d)}</ul>`)}
    ${hedge}
    ${tCard(T('🔮 احتمال هبوط كبير','🔮 Chance of a big fall','🔮 Probabilité d’une forte chute'),swFcMini())}</div>`;
}
function swFcMini(){
  const x=fcCurve('SPY').points.at(-1);
  return (x?`<div class="sum-big">${B(x.p+'%')}</div><div>${T(`احتمال أن يبلغ SPY مستوى ${B(usd(x.pivot))} خلال ${x.h} جلسة`,`Chance that SPY reaches ${usd(x.pivot)} within ${x.h} sessions`,`Probabilité que SPY atteigne ${usd(x.pivot)} en ${x.h} séances`)}</div>`
    :`<p class="fine">${T('لم يُشغَّل التنبؤ بعد. الكتاب يقول: لا تتنبأ، تحوّط. فهذه أداة إضافية من المنصة.','No forecast yet. The book says: do not predict, protect. This is an extra tool from the platform.','Pas encore de prévision. Le livre dit : ne prédisez pas, protégez-vous. C’est un outil ajouté par la plateforme.')}</p>`)+
    `<div class="sum-actions"><button class="ai-run-btn big" onclick="setGate('forecast')">🔮 ${T('إلى التنبؤ','Go to forecast','Aller à la prévision')}</button></div>`;
}
function swChecks(d){
  const out=[], h=d.history, g=(v,ar,en,fr)=>v!=null?T(`${ar} ${B(tP(v,0))} في سنة`,`${en} ${tP(v,0)} in a year`,`${fr} ${tP(v,0)} en un an`):null;
  if(['bank','nodata','currency'].includes(d.why))return tLi('f',T('لا قوائم صالحة للقياس','No usable accounts','Pas de comptes exploitables'),swWhy(d.why));
  const ok=d.roic_min>=100, full=d.roic_years===h.length;
  if(d.roic_years>1)out.push(tLi(ok?'':'w',ok&&full?T(`بقي العائد فوق 100% طوال ${d.roic_years} سنوات`,`Return stayed above 100% for ${d.roic_years} years`,`Rendement supérieur à 100 % pendant ${d.roic_years} ans`):T(`أدنى عائد في ${d.roic_years} سنوات: ${B(tN(d.roic_min,0)+'%')}`,`Lowest return over ${d.roic_years} years: ${tN(d.roic_min,0)}%`,`Plus bas rendement sur ${d.roic_years} ans : ${tN(d.roic_min,0)} %`),T('يقول الكتاب إن الشركة الكفؤة تبقى كفؤة في الغالب.','The book finds that productive companies tend to stay productive.','Selon le livre, une entreprise productive le reste le plus souvent.')));
  const e=g(d.ebit_growth,'ربح التشغيل','Operating profit','Bénéfice d’exploitation'), inv=g(d.capex_growth,'الإنفاق الرأسمالي','Capital spending','Investissements')||g(d.ic_growth,'رأس المال المستثمر','Invested capital','Capital investi');
  const up=(d.capex_growth??d.ic_growth)>0;
  if(e)out.push(tLi(d.ebit_growth<0&&!up?'w':'n',[e,inv].filter(Boolean).join(T('، و',', ',', ')),d.ebit_growth<0&&up?T('ربح أقل مع استثمار أكثر: هذا الطريق الملتوي الذي يصفه الكتاب. قد يكون فرصة، وقد يكون ضعفاً حقيقياً.','Less profit with more investment: the roundabout path the book describes. It may be an opportunity or a real weakness.','Moins de bénéfice, plus d’investissement : c’est le détour décrit par le livre. Cela peut être une occasion ou une vraie faiblesse.'):d.ebit_growth<0?T('الربح يتراجع بلا زيادة في الاستثمار. ابحث عن السبب.','Profit is falling without more investment. Find out why.','Le bénéfice recule sans investissement accru. Cherchez pourquoi.'):T('الربح ينمو الآن، والسوق يرى ذلك غالباً في السعر.','Profit is growing now, and the price usually shows it.','Le bénéfice progresse, et le prix en tient souvent compte.')));
  out.push(tLi(d.liquid?'':'f',d.liquid?T('تداول نشِط','Actively traded','Bien échangée'):T('تداول قليل','Thinly traded','Peu échangée'),T(`نحو ${tN(d.dollar_vol/1e6,0)} مليون دولار يومياً.`,`About $${tN(d.dollar_vol/1e6,0)}M a day.`,`Environ ${tN(d.dollar_vol/1e6,0)} M$ par jour.`)));
  out.push(tLi('n',T('اسأل عن السبب قبل الشراء','Ask why before you buy','Cherchez la raison avant d’acheter'),T('قد يكون الرخص مستحقاً، كدعوى قضائية أو قرار رقابي. الأرقام لا تقول ذلك.','It may be cheap for good reason, such as a lawsuit or a ruling. The numbers will not say.','Elle peut être bon marché à raison : procès, décision réglementaire. Les chiffres ne le disent pas.')));
  return out.join('');
}

// ─── 2. التحليل ───
const swYears=h=>h.slice().reverse();
function swAnalysis(){
  const el=$t('sw-analysis'), d=SW.data;
  if(!d&&SW.tab!=='rules'){el.innerHTML=ttNoStock()+`<div style="text-align:center"><button class="link-btn" onclick="SW.tab='rules';swAnalysis()">${T('اقرأ قواعد النظام ومصادرها','Read the rules and their sources','Lire les règles et leurs sources')}</button></div>`;return;}
  const tabs=[['numbers',T('كيف حسبنا؟','How we worked it out','Notre calcul')],['charts',T('السنوات والسعر','Years and price','Années et prix')],['rules',T('القواعد ومصادرها','Rules and sources','Règles et sources')]];
  el.innerHTML=`<div class="tabs">${tabs.map(([k,t])=>`<button class="tab${SW.tab===k?' on':''}" onclick="SW.tab='${k}';swAnalysis()">${t}</button>`).join('')}</div>
    <div class="chart-wrap">${{numbers:()=>swNumbers(d),charts:()=>swCharts(d),rules:swRules}[SW.tab]()}</div>${d?swRepBox('analysis'):''}`;
  if(SW.tab==='charts')swDrawCharts(d);
}
function swNumbers(d){
  const x=d.history[0], r=(a,v,s='')=>`<tr><td>${a}</td><td class="num">${s}${swBig(v)}</td></tr>`;
  if(!x)return `<div class="explain-grid">${tCard(T('النتيجة','Result','Résultat'),swDec(swDecision(d)))}</div>`;
  return `<div style="margin-bottom:14px" class="card">${swDec(swDecision(d))}</div><div class="explain-grid">
    ${tCard(T('1. هل الشركة كفؤة؟','1. Is the company productive?','1. L’entreprise est-elle productive ?')+swTip('roic'),tTable([T(`سنة ${x.year}`,`Year ${x.year}`,`Année ${x.year}`),''],
      r(T('حقوق المساهمين','Shareholders’ equity','Capitaux propres'),x.equity)+r(T('الدين','Debt','Dette'),x.debt,'+ ')+(x.preferred+x.minority?r(T('الأسهم الممتازة وحقوق الأقلية','Preferred and minority stakes','Actions de préférence et minoritaires'),x.preferred+x.minority,'+ '):'')+r(T('النقد','Cash','Trésorerie'),x.cash,'− ')+r(T('الشهرة والأصول غير الملموسة','Goodwill and intangibles','Écarts d’acquisition et incorporels'),x.intangibles,'− ')+
      `<tr class="hl"><td><b>${T('رأس المال المستثمر','Invested capital','Capital investi')}</b></td><td class="num"><b>${swBig(x.ic)}</b></td></tr>`+r(T('ربح التشغيل','Operating profit','Bénéfice d’exploitation'),x.ebit))+
      `<div class="plan-grid" style="margin-top:12px">${sPv(T('العائد = الربح ÷ رأس المال','Return = profit ÷ capital','Rendement = bénéfice ÷ capital'),x.roic!=null?tN(x.roic,0)+'%':'—',T('المعيار 100%','The bar: 100%','Seuil : 100 %'),true)}</div>`)}
    ${tCard(T('2. هل سعرها منخفض؟','2. Is the price low?','2. Le prix est-il bas ?')+swTip('faust'),tTable(['',''],
      r(T('القيمة السوقية','Market value','Capitalisation'),d.cap)+r(T('صافي الأصول الملموسة','Tangible net worth','Actif net tangible'),x.net_worth))+
      `<div class="plan-grid" style="margin-top:12px">${sPv(T('نسبة فاوستمان','Faustmann ratio','Ratio de Faustmann'),swX(d.faustmann),d.rank?T(`الترتيب ${d.rank} من ${d.peers}`,`Rank ${d.rank} of ${d.peers}`,`Rang ${d.rank} sur ${d.peers}`):'',true)+sPv(T('حد أرخص ربع','Cheapest-quarter limit','Limite du quart le moins cher'),swX(d.cut))}</div>
      <p class="fine">${T('نقارن فقط بين من تجاوز 100% في قائمتك. و«أرخص ربع» تحديد من عندنا، فالكتاب يقول «الأقل» دون رقم.','We compare only companies above 100% in your list. “Cheapest quarter” is our cut-off; the book says “lowest” without a number.','Nous comparons seulement les entreprises au-dessus de 100 % dans votre liste. Le « quart le moins cher » est notre seuil ; le livre dit « le plus bas » sans chiffre.')}</p>`)}
    ${tCard(T('3. ما وراء الأرقام','3. Behind the numbers','3. Derrière les chiffres'),`<ul class="why-list">${swChecks(d)}</ul>`,'span-2')}</div>`;
}
function swCharts(d){
  if(!d.history.length)return tCard(T('السعر','Price','Prix'),'<div class="chart-area"><canvas id="swPx"></canvas></div>');
  return `<div class="explain-grid">${tCard(T('ربح التشغيل كل سنة (مليار دولار)','Operating profit per year ($B)','Bénéfice d’exploitation par an (Md$)'),'<div class="mini-chart"><canvas id="swEbit"></canvas></div>')}
    ${tCard(T('العائد على رأس المال كل سنة (%)','Return on capital per year (%)','Rendement du capital par an (%)')+swTip('roic'),'<div class="mini-chart"><canvas id="swRoic"></canvas></div>'+`<p class="fine">${T('الخط المتقطع معيار 100%. وYahoo يعطي أربع سنوات أو خمساً فقط.','The dashed line is the 100% bar. Yahoo gives only four or five years.','La ligne pointillée est le seuil de 100 %. Yahoo ne donne que quatre ou cinq ans.')}</p>`)}
    ${tCard(T('السعر في سنتين','Price over two years','Prix sur deux ans'),'<div class="chart-area"><canvas id="swPx"></canvas></div>','span-2')}</div>`;
}
function swDrawCharts(d){
  const h=swYears(d.history), yrs=h.map(x=>x.year), noLeg={plugins:{legend:{display:false}},scales:{x:{grid:{display:false}},y:{position:'right'}}};
  if(h.length){
    ttDraw('swEbit',{type:'bar',data:{labels:yrs,datasets:[{data:h.map(x=>+(x.ebit/1e9).toFixed(2)),backgroundColor:h.map(x=>x.ebit<0?'#e63757':'#2c7be5'),borderRadius:4,maxBarThickness:46}]},options:noLeg});
    ttDraw('swRoic',{type:'line',data:{labels:yrs,datasets:[{label:T('العائد','Return','Rendement'),data:h.map(x=>x.roic),borderColor:'#00c364',backgroundColor:'#00c364',borderWidth:2,pointRadius:4},{label:'100%',data:yrs.map(()=>100),borderColor:'#6b7a99',borderDash:[6,4],borderWidth:1.5,pointRadius:0}]},options:noLeg});
  }
  ttDraw('swPx',{type:'line',data:{labels:d.closes.map(x=>x[0]),datasets:[{data:d.closes.map(x=>x[1]),borderColor:'#1a2035',borderWidth:2,pointRadius:0}]},options:{...noLeg,scales:{x:{ticks:{maxTicksLimit:7},grid:{display:false}},y:{position:'right',ticks:{callback:v=>'$'+v}}}}});
}
function swRules(){
  const R=[
    ['D',T('اعرف متى يكون السوق مشوّهاً','Know when the market is distorted','Savoir quand le marché est faussé'),T('نقسم قيمة الأسهم على صافي أصول الشركات (Q لتوبن)، ثم على متوسطها السابق. إذا دخل المقياس ربعه الأعلى صار الانهيار حدثاً متوقعاً، لكن توقيته يبقى مجهولاً.','Divide the value of shares by company net worth (Tobin’s Q), then by its past average. In the top quarter of its history, a crash becomes an expected event, though nobody knows when.','On divise la valeur des actions par l’actif net des entreprises (Q de Tobin), puis par sa moyenne passée. Dans le quart supérieur, un krach devient un événement attendu, sans que l’on sache quand.')],
    ['F',T('ادفع 0.5% كل شهر للتأمين','Pay 0.5% a month for insurance','Payer 0,5 % par mois d’assurance'),T('اشترِ عقود بيع على S&P 500 مدتها شهران وسعر تنفيذها أدنى بنحو 30%. ويبقى 99.5% في الأسهم. أسوأ ما تخسره معروف مسبقاً.','Buy S&P 500 puts with two months to run, about 30% below the market. The other 99.5% stays in shares. The most you can lose on the hedge is known in advance.','Achetez des puts S&P 500 à deux mois, environ 30 % sous le marché. Les 99,5 % restants demeurent en actions. La perte maximale de la couverture est connue d’avance.')],
    ['D',T('جدّد كل شهر','Roll every month','Renouveler chaque mois'),T('بع العقد القديم بعد شهر واشترِ جديداً، ربحت أو خسرت. وإذا انهار السوق فضع الربح في الأسهم وهي رخيصة. هذا هو الهدف الحقيقي للتحوّط.','Sell the old contract after a month and buy a new one, win or lose. If the market crashes, put the gain into shares while they are cheap. That is the real aim of the hedge.','Vendez l’ancien contrat après un mois et achetez-en un nouveau, gain ou perte. Si le marché s’effondre, placez le gain en actions bon marché. C’est le vrai but de la couverture.')],
    ['D',T('اشترِ كفاءة بسعر منخفض','Buy productivity at a low price','Acheter la productivité à bas prix'),T('شرطان معاً: عائد على رأس المال فوق 100%، ثم أقل نسبة فاوستمان. أحدهما وحده لا يكفي. ولا مصارف.','Two tests together: return on capital above 100%, then the lowest Faustmann ratio. One alone is not enough. No banks.','Deux critères ensemble : rendement du capital supérieur à 100 %, puis ratio de Faustmann le plus bas. Un seul ne suffit pas. Pas de banques.')],
    ['D',T('وزّع بالتساوي وراجع كل سنة','Equal amounts, yearly review','Parts égales, révision annuelle'),T('استعمل الكتاب نحو 40 موقعاً بأوزان متساوية. وبعد سنة يخرج السهم إذا لم يعد يستوفي الشرطين. ولا وقف خسارة في هذا المنهج.','The book used about 40 equal positions. After a year a stock goes if it no longer passes both tests. There is no stop-loss in this method.','Le livre utilisait environ 40 positions égales. Au bout d’un an, une action sort si elle ne remplit plus les deux critères. Il n’y a pas de stop dans cette méthode.')],
    ['S',T('احكم على المحفظة كلها','Judge the whole portfolio','Juger tout le portefeuille'),T('العقد يخسر في أكثر الشهور، وهذا طبيعي. السؤال الوحيد: هل رفع النمو المركّب للمحفظة كلها؟ بوابة الاختبار تجيب بالأرقام.','The hedge loses in most months, and that is normal. The only question is whether the whole portfolio compounds faster. The test gate answers with numbers.','La couverture perd la plupart des mois, c’est normal. La seule question : le portefeuille entier croît-il plus vite ? La porte de test répond en chiffres.')],
    ['S',T('لا تتنبأ بالتوقيت','Do not predict the timing','Ne pas prédire le moment'),T('هنا يختلف الكتابان. الأقدم يربط التحوّط بارتفاع التشوّه، والأحدث يقول: تحوّط دائماً ولا تختر الوقت. اتبعنا الأقدم، ولك أن تغيّره من بوابة التشوّه.','Here the two books differ. The older one ties the hedge to high distortion; the newer one says hedge always and do not pick the time. We follow the older; you can change it in the distortion gate.','Ici, les deux livres divergent. Le plus ancien lie la couverture à une forte distorsion ; le plus récent dit de se couvrir toujours, sans choisir le moment. Nous suivons le premier ; vous pouvez changer dans la porte Distorsion.')],
    ['us',T('ما أضفناه نحن','What we added','Ce que nous avons ajouté'),T('أرخص ربع حداً للسعر، و20 مليون دولار حداً للتداول، واستبعاد التأمين وشركات الدفع مع المصارف، وتسعير السيناريوهات بمعادلة بلاك-شولز، ومقاييس بافيت وشيلر وعلامات الضعف، وبوابة التنبؤ كلها.','The cheapest quarter as the price cut-off, the $20M trading floor, leaving out insurers and payment firms along with banks, pricing the scenarios with Black-Scholes, the Buffett, Shiller and weakness gauges, and the whole forecast gate.','Le quart le moins cher comme seuil de prix, le plancher de 20 M$, l’exclusion des assureurs et sociétés de paiement en plus des banques, les scénarios calculés avec Black-Scholes, les indicateurs de Buffett, de Shiller et de faiblesse, et toute la porte Prévision.')],
  ];
  return R.map(([k,t,b],i)=>`<div class="rule-card"><div class="rule-num">${i+1}</div><div><div class="rule-t">${t}${swSrc(k)}</div><div class="rule-b">${b}</div></div></div>`).join('')+
    `<p class="fine">${T('المصادر: كتابا مارك سبيتزناغل The Dao of Capital (2013) وSafe Haven (2021)، ومقال The Felder Report (2016).','Sources: Mark Spitznagel, The Dao of Capital (2013) and Safe Haven (2021); The Felder Report (2016).','Sources : Mark Spitznagel, The Dao of Capital (2013) et Safe Haven (2021) ; The Felder Report (2016).')}</p>`;
}

// ─── 3. التنبؤ: هبوط المؤشر ───
function swLevel(p=SW.drop){
  SW.drop=p; const s=swHedge()?.spot, f=$t('forecastForm');
  if(!s){f.dataset.symbol='';return;}
  f.dataset.symbol='SPY'; f.elements.pivot.value=(s*(1-p/100)).toFixed(2); updateForecastQuestion();
}
function swForecast(){
  const s=swHedge()?.spot;
  $t('sw-fctop').innerHTML=`<div class="env-note" data-lvl="50" style="margin-bottom:14px"><span>🦢</span><div>${T('السؤال هنا عن المؤشر SPY، لا عن سهم. الكتاب ينهى عن التنبؤ بالتوقيت، فلا تجعل النتيجة سبباً لإيقاف التحوّط.','The question here is about the index, SPY, not a stock. The book warns against predicting the timing, so never use the result as a reason to stop hedging.','La question porte ici sur l’indice SPY, pas sur une action. Le livre déconseille de prédire le moment : n’utilisez jamais le résultat pour arrêter la couverture.')}</div></div>
    <div class="tt-pick">${s?[10,20,30].map(p=>`<button class="per-btn${SW.drop===p?' on':''}" onclick="swLevel(${p});swForecast()">${T('هبوط','Fall of','Chute de')} ${B(p+'%')} · ${B(usd(+(s*(1-p/100)).toFixed(0)))}</button>`).join('')+`<span class="fine">${T('SPY الآن','SPY now','SPY actuel')} ${B(usd(s))}</span>`:swWait()}</div>`;
  renderForecastGate({sym:'SPY'});
  const x=fcCurve('SPY').points, H=+$t('forecastForm').elements.horizon.value, sel=x.find(p=>p.h===H)||x.at(-1);
  $t('fcProbLbl').textContent=sel?T(`احتمال بلوغ ${usd(sel.pivot)} خلال ${sel.h} جلسة`,`Chance of reaching ${usd(sel.pivot)} within ${sel.h} sessions`,`Probabilité d’atteindre ${usd(sel.pivot)} en ${sel.h} séances`):T('الاحتمال خلال المدة المختارة','Chance within the chosen time','Probabilité sur la durée choisie');
  const none=document.querySelector('#fcDist .fd-row.none span'); if(none)none.textContent=T(`لا هبوط كهذا خلال ${x.at(-1).h} جلسة`,`No such fall within ${x.at(-1).h} sessions`,`Pas de telle chute en ${x.at(-1).h} séances`);
  $t('sw-forecast').innerHTML=swRepBox('forecast');
}
function swQuestion(){
  const f=$t('forecastForm').elements, x=f.pivot.value, h=f.horizon.value, s=swHedge()?.spot, pc=s?tN((1-x/s)*100):'—', rule=f.rule.selectedOptions[0].textContent;
  $t('forecastQuestion').textContent=x&&s?T(`ما احتمال أن ينزل SPY إلى ${x}، أي بنسبة ${pc}%، خلال ${h} جلسة؟ الشرط: ${rule}.`,`What is the chance that SPY falls to ${x}, that is by ${pc}%, within ${h} sessions? Condition: ${rule}.`,`Quelle est la probabilité que SPY tombe à ${x}, soit −${pc} %, en ${h} séances ? Condition : ${rule}.`):'';
}
function swFactors(){
  const up=[],down=[],m=swMs(),v=swHedge()?.vix;
  if(m)(m.hedge?up:down).push(T(`مقياس التشوّه ${tN(m.last.ms,2)}، أعلى من ${tN(m.last.pct,0)}% من القراءات`,`Distortion gauge ${tN(m.last.ms,2)}, above ${tN(m.last.pct,0)}% of readings`,`Distorsion à ${tN(m.last.ms,2)}, au-dessus de ${tN(m.last.pct,0)} % des relevés`));
  if(SW.risk)for(const x of SW.risk.weak)(x.on?up:down).push(SW_GLOSS[x.k][I18N.lang][0]+': '+(x.on?T('علامة ضعف','sign of weakness','signal de faiblesse'):T('لا علامة ضعف','no sign of weakness','aucun signal')));
  if(v)(v>=25?up:down).push(v>=25?T(`VIX مرتفع: ${tN(v)}`,`VIX is high: ${tN(v)}`,`VIX élevé : ${tN(v)}`):T(`VIX هادئ: ${tN(v)}`,`VIX is calm: ${tN(v)}`,`VIX calme : ${tN(v)}`));
  down.push(T('الهبوط الكبير خلال أسابيع نادر في كل الأوقات','A big fall within weeks is rare at any time','Une forte chute en quelques semaines est rare en tout temps'));
  return {up,down};
}

// ─── 4. التداول ───
const swInp=(n,t,v,a)=>`<label>${t}<input name="${n}" type="number" value="${v}" ${a}></label>`;
const swSelc=(n,t,o,v)=>`<label>${t}<select name="${n}">${o.map(([k,x])=>`<option value="${k}"${String(k)===String(v)?' selected':''}>${x}</option>`).join('')}</select></label>`;
function swTrade(){
  const s=swSet(), h=swHedgeDec(), d=SW.data;
  $t('sw-trade').innerHTML=`<div class="trade-grid">
    ${h?`<div class="card span-2">${swDec(h)}</div>`:`<div class="card span-2"><div class="card-body">${swWait()}</div></div>`}
    ${tCard(T('🛡️ كم عقداً أشتري هذا الشهر؟','🛡️ How many contracts this month?','🛡️ Combien de contrats ce mois-ci ?')+swTip('put'),`<form class="calc" oninput="swCalcIn(this)" onsubmit="return false">${swInp('eq',T('قيمة المحفظة ($)','Portfolio value ($)','Valeur du portefeuille ($)'),s.eq,'min="0" step="100"')+swInp('budget',T('ميزانية التأمين شهرياً (%)','Insurance budget per month (%)','Budget d’assurance par mois (%)'),s.budget,'min="0.1" max="3" step="0.1"')+
      swSelc('size',T('طريقة الحساب','How to size','Méthode de calcul'),[['budget',T('مبلغ ثابت كل شهر','Fixed amount each month','Montant fixe par mois')],['cover',T('ما يعوّض هبوط 20%','Enough to offset a 20% fall','De quoi compenser −20 %')]],s.size)}</form><div id="swCalc"></div>`)}
    ${tCard(T('💥 ماذا لو تحرك السوق خلال شهر؟','💥 What if the market moves within a month?','💥 Et si le marché bouge en un mois ?'),'<div id="swScen"></div>')}
    ${tCard(T('🏭 شراء الشركة','🏭 Buying the company','🏭 Acheter l’entreprise')+swTip('sieg'),d?`${swDec(swDecision(d),true)}<form class="calc" oninput="swCalcIn(this)" onsubmit="return false">${swInp('pos',T('عدد المواقع في المحفظة','Positions in the portfolio','Positions dans le portefeuille'),s.pos,'min="5" max="60" step="1"')}</form><div id="swStock"></div>`:ttNoStock(),'span-2')}
    ${tCard(T('📏 قواعد لا تكسرها','📏 Rules not to break','📏 Règles à ne pas enfreindre'),`<ul class="why-list">${[
      T('لا تزد الميزانية لأنك خائف. الزيادة تأكل نموك.','Do not raise the budget because you are afraid. Too much eats your growth.','N’augmentez pas le budget par peur : l’excès mange votre croissance.'),
      T('لا توقف التحوّط لأن العقود خسرت أشهراً متتالية. الخسارة الصغيرة هي ثمن التأمين.','Do not stop because the contracts lost several months in a row. The small loss is the premium.','N’arrêtez pas parce que les contrats ont perdu plusieurs mois de suite : la petite perte est la prime.'),
      T('لا تبع عقوداً لم تشترها. الخسارة عندئذ بلا سقف.','Never sell contracts you do not own. The loss could then be huge.','Ne vendez jamais de contrats que vous ne détenez pas : la perte pourrait être énorme.'),
      T('استعمل أمراً بسعر محدد. الفرق بين سعر البائع والمشتري واسع في العقود الرخيصة.','Use a limit order. The gap between bid and ask is wide on cheap contracts.','Passez un ordre à cours limité : l’écart achat-vente est large sur les contrats bon marché.')].map(t=>tLi('n',t)).join('')}</ul>`,'span-2')}
    </div>${swRepBox('trade')}`;
  swCalc();
}
function swCalcIn(f){
  const p={}, e=f.elements;
  if(e.eq)Object.assign(p,{eq:Math.max(0,+e.eq.value||0),budget:Math.max(.1,Math.min(3,+e.budget.value||.5)),size:e.size.value});
  if(e.pos)p.pos=Math.max(5,Math.min(60,Math.round(+e.pos.value)||40));
  swSave(p); swCalc();
}
const swQuote=q=>({ask:T('سعر البائع الآن','Current asking price','Prix demandé actuel'),last:T('آخر صفقة، فالسوق مغلق أو لا بائع','Last trade; the market is closed or has no seller','Dernier échange ; marché fermé ou sans vendeur'),bid:T('سعر المشتري الآن','Current bid','Prix offert actuel'),model:T('سعر نظري، لأن سوق الخيارات لم يصل','Theoretical price; the options market could not be read','Prix théorique ; le marché des options est indisponible')}[q]);
function swCalc(){
  const s=swSet(), c=swContracts(s), d=SW.data, $c=$t('swCalc'); if(!$c)return;
  if(!c){$c.innerHTML=`<p>${SW.mk?T('لم يصل سعر SPY الآن. حاول بعد قليل.','The SPY price is not available. Try again shortly.','Le prix de SPY est indisponible. Réessayez bientôt.'):swWait()}</p>`;$t('swScen').innerHTML='';}
  else{
    const q=c.q, hg=swHedge(), note=(i,t)=>`<div class="calc-lim">${i} ${t}</div>`;
    $c.innerHTML=`<div class="plan-grid">${sPv(T('عدد العقود','Contracts','Contrats'),c.n,'',true)+sPv(T('التكلفة هذا الشهر','Cost this month','Coût ce mois-ci'),usd(c.cost),s.eq?B(tN(c.cost/s.eq*100,2)+'%'):'')+sPv(T('سعر التنفيذ','Strike','Prix d’exercice'),usd(q.strike),T(`أدنى من SPY بـ${B(tN((1-q.strike/hg.spot)*100,0)+'%')}`,`${tN((1-q.strike/hg.spot)*100,0)}% below SPY`,`${tN((1-q.strike/hg.spot)*100,0)} % sous SPY`),false,'strike')+sPv(T('الاستحقاق','Expiry','Échéance'),swDay(q.expiry),T(`بعد ${swDays(hg.today,q.expiry)} يوماً`,`In ${swDays(hg.today,q.expiry)} days`,`Dans ${swDays(hg.today,q.expiry)} jours`))+sPv(T('ثمن العقد الواحد','Price of one contract','Prix d’un contrat'),usd(c.one),swQuote(q.quote))+sPv(T('موعد التجديد','Roll on','À renouveler le'),swDay(swMonthLater(hg.today)),'',false,'roll')}</div>
      ${s.size==='budget'&&c.n<1&&s.eq?note('⚠️',T(`ميزانيتك ${B(usd(c.cash))} لا تكفي لعقد واحد. تحتاج محفظة قيمتها ${B(usd(Math.ceil(c.minEq)))} تقريباً. لا ترفع النسبة لتشتري عقداً، فقد يأكل التأمين نموك.`,`Your budget of ${usd(c.cash)} does not buy one contract. You need a portfolio of about ${usd(Math.ceil(c.minEq))}. Do not raise the percentage just to afford one; the insurance could eat your growth.`,`Votre budget de ${usd(c.cash)} ne paie pas un contrat. Il faut un portefeuille d’environ ${usd(Math.ceil(c.minEq))}. N’augmentez pas le pourcentage pour en acheter un : l’assurance mangerait votre croissance.`)):''}
      ${s.size==='cover'?note('ℹ️',T(`بالميزانية الشهرية كنت ستشتري ${c.byBudget}. وهذه الطريقة تفترض تقلباً يبلغ 55% بعد الهبوط.`,`The monthly budget alone would buy ${c.byBudget}. This method assumes volatility reaches 55% after the fall.`,`Le budget mensuel seul en paierait ${c.byBudget}. Cette méthode suppose une volatilité de 55 % après la chute.`)):''}
      <div class="jr-form"><button class="jr-btn pri" type="button" onclick="swLogPut()" ${c.n<1?'disabled':''}>📒 ${T('سجّل العقود في محفظتي','Log the contracts in my portfolio','Noter les contrats dans mon portefeuille')}</button><span class="jr-msg" id="swPutMsg" aria-live="polite">${SW.msg.put||''}</span></div>
      <p class="fine">${T('سجل على الورق، ولا يصل أي أمر إلى وسيط. ويحتاج شراء العقود إلى حساب يسمح بالخيارات.','A paper log; no order is sent to a broker. Buying puts needs an account approved for options.','Journal sur papier ; aucun ordre n’est envoyé. Il faut un compte autorisé aux options.')}</p>`;
    $t('swScen').innerHTML=tTable([T('حركة SPY','SPY move','Mouvement de SPY'),T('العقد يساوي','Contract worth','Valeur du contrat'),T('الأسهم','Shares','Actions'),T('العقود','Contracts','Contrats'),T('المحفظة كلها','Whole portfolio','Tout le portefeuille')],
      hg.scenarios.map(x=>{const sh=(s.eq-c.cost)*x.move/100, pt=c.n*x.value*100-c.cost, all=sh+pt, m=v=>`<span class="${tCol(v)}">${v>=0?'+':'−'}${usd(Math.abs(Math.round(v)))}</span>`;
        return `<tr${x.move===-20?' class="hl"':''}><td class="num">${tP(x.move,0)}</td><td class="num">${usd(x.value*100)}<br><small>${B(swX(x.mult))}</small></td><td class="num">${m(sh)}</td><td class="num">${m(pt)}</td><td class="num"><b>${m(all)}</b>${s.eq?`<br><small>${tP(all/s.eq*100)}</small>`:''}</td></tr>`;}).join(''))+
      `<p class="fine">${T('تقدير نظري بعد 30 يوماً. نفترض أن التقلب يقفز إلى 55% مع هبوط 20%، كما في مثال فيلدر، ويزيد أو ينقص مع عمق الهبوط. الواقع قد يكون أقل.','A theoretical estimate after 30 days. We assume volatility jumps to 55% with a 20% fall, as in Felder’s example, and moves with the depth of the fall. Reality may be less kind.','Estimation théorique après 30 jours. On suppose que la volatilité bondit à 55 % pour une chute de 20 %, comme dans l’exemple de Felder, et varie avec l’ampleur. La réalité peut être moins favorable.')}</p>`;
  }
  const st=$t('swStock'); if(!st||!d)return;
  const each=swSlice(s), sh=each/d.cur, picks=SW.list.filter(x=>x.status==='pick').length, ok=d.status==='pick';
  st.innerHTML=`<div class="plan-grid">${sPv(T('المبلغ لكل شركة','Amount per company','Montant par entreprise'),usd(+each.toFixed(0)),T('أوزان متساوية','Equal amounts','Parts égales'),true)+sPv(T('عدد الأسهم','Shares','Actions'),sh>=1?Math.floor(sh):tN(sh,2),sh<1?T('أقل من سهم: يلزم وسيط يبيع أجزاء الأسهم','Under one share: needs a broker with fractional shares','Moins d’une action : il faut un courtier proposant des fractions'):usd(Math.floor(sh)*d.cur))+sPv(T('المراجعة','Review','Révision'),T('بعد سنة','In a year','Dans un an'))+sPv(T('وقف الخسارة','Stop-loss','Stop'),T('لا يوجد','None','Aucun'),T('ليس في هذا المنهج','Not part of this method','Absent de cette méthode'))}</div>
    <p class="fine">${T(`استعمل الكتاب 40 موقعاً. ${SW.scanned?`والماسح وجد ${picks} الآن.`:''} ضع الباقي في صندوق يتبع S&P 500 حتى تجد غيرها، وهذا اقتراحنا.`,`The book used 40 positions. ${SW.scanned?`The scanner found ${picks} now.`:''} Keep the rest in an S&P 500 fund until you find more; that is our suggestion.`,`Le livre utilisait 40 positions. ${SW.scanned?`Le scanner en a trouvé ${picks}.`:''} Gardez le reste dans un fonds S&P 500 en attendant ; c’est notre suggestion.`)}</p>
    <div class="jr-form"><button class="jr-btn pri" type="button" onclick="swLogStock()" ${each>0&&ok?'':'disabled'}>📒 ${T('سجّل الشراء','Log the purchase','Noter l’achat')}</button><span class="jr-msg" aria-live="polite">${SW.msg.buy||(ok?'':T('التسجيل متاح للشركات المختارة فقط.','Logging is open to picks only.','Réservé aux entreprises retenues.'))}</span></div>`;
}
function swLogPut(){
  const c=swContracts(), j=swJr(); if(!c||c.n<1)return;
  j.puts.push({id:Date.now(),strike:c.q.strike,expiry:c.q.expiry,price:c.q.price,n:c.n,spot:swHedge().spot,date:swIso()}); swJrSave(j);
  SW.msg.put=T('سُجّلت العقود. تابعها في بوابة المتابعة.','Contracts logged. Follow them in the monitor gate.','Contrats notés. Suivez-les dans la porte de suivi.'); swCalc();
}
function swLogStock(){
  const d=SW.data, j=swJr(), sh=swSlice()/d.cur;
  if(j.stocks.some(x=>x.sym===d.sym))SW.msg.buy=T('هذه الشركة في محفظتك.','This company is already in your portfolio.','Cette entreprise est déjà dans votre portefeuille.');
  else{j.stocks.push({id:Date.now(),sym:d.sym,price:d.cur,shares:sh>=1?Math.floor(sh):+sh.toFixed(4),date:swIso(),checked:swIso()});swJrSave(j);
    SW.msg.buy=T('سُجّل الشراء.','Purchase logged.','Achat noté.');}
  swCalc();
}

// ─── 5. المتابعة ───
const swPutKey=p=>p.strike+'|'+p.expiry;
function swPutVal(p){
  const k=swPutKey(p), v=SW.putv[k]; if(v)return v;
  SW.putv[k]={loading:true};
  fetch(`/api/swan/put?strike=${p.strike}&expiry=${p.expiry}`).then(r=>r.ok?r.json():{error:true}).catch(()=>({error:true})).then(x=>{SW.putv[k]=x;if(swOn()&&currentGate==='monitor')swRedraw();});
  return SW.putv[k];
}
function swReview(sym){
  const v=SW.rev[sym]; if(v)return v;
  SW.rev[sym]={loading:true};
  fetch(`/api/analyze/${encodeURIComponent(sym)}?system=swan`).then(r=>r.ok?r.json():{error:true}).catch(()=>({error:true})).then(x=>{SW.rev[sym]=x;if(swOn()&&currentGate==='monitor')swRedraw();});
  return SW.rev[sym];
}
const swPutState=(p,v)=>p.expiry<swIso()||v?.quote==='expired'?'dead':swMonthLater(p.date)<=swIso()?'roll':'hold';
// قاعدة المراجعة السنوية: يبقى السهم ما دام مختاراً، ويخرج إذا فقد أحد الشرطين
const swStockState=(p,r)=>{
  const s=SW.list.find(x=>x.sym===p.sym)?.status||r?.status;
  return swDays(p.checked)<365?'hold':!s||r?.loading?'wait':s==='pick'?'keep':s==='unranked'||r?.why==='nodata'?'rescan':'sell';};
function swMonitor(){
  const j=swJr(), tag=(k,t)=>`<span class="jr-tag ${k}">${t}</span>`, px=(id,v)=>`<input id="swPx-${id}" type="number" step="0.01" min="0" value="${v}" aria-label="${T('سعر البيع','Sale price','Prix de vente')}">`;
  const puts=j.puts.map(p=>{const v=swPutVal(p), st=swPutState(p,v), val=v.price, pnl=val!=null?(val-p.price)*100*p.n:null;
    return `<tr><td><b>${B('SPY '+usd(p.strike))}</b><br><small>${p.expiry}</small></td><td class="num">${p.n}</td><td class="num">${usd(p.price*100)}<br><small>${p.date}</small></td><td class="num">${v.loading?'⏳':val!=null?usd(val*100):'—'}${v.quote&&v.quote!=='expired'?`<br><small>${swQuote(v.quote)}</small>`:''}</td><td class="num ${pnl!=null?tCol(pnl):''}">${pnl!=null?(pnl>=0?'+':'−')+usd(Math.abs(pnl)):'—'}</td>
      <td>${{hold:tag('good',T(`احتفظ حتى ${B(swMonthLater(p.date))}`,`Hold until ${swMonthLater(p.date)}`,`Garder jusqu’au ${swMonthLater(p.date)}`)),roll:tag('bad',T('حان التجديد: بع واشترِ جديداً','Time to roll: sell and buy a new one','À renouveler : vendre et racheter')),dead:tag('bad',T('انتهى العقد','Expired','Expiré'))}[st]}</td>
      <td><form class="tt-act" onsubmit="return false">${px(p.id,(val??0).toFixed(2))}<button class="jr-btn" type="button" onclick="this.blur();swClose('puts',${p.id})">${T('بعتُها','Sold','Vendu')}</button></form></td></tr>`;}).join('');
  const stocks=j.stocks.map(p=>{const r=swReview(p.sym), st=swStockState(p,r), g=r.cur?(r.cur/p.price-1)*100:null, next=new Date(Date.parse(p.checked)+365*864e5).toISOString().slice(0,10);
    return `<tr><td><b>${esc(p.sym)}</b><br><small>${p.date}</small></td><td class="num">${p.shares}</td><td class="num">${usd(p.price)}</td><td class="num">${r.loading?'⏳':usd(r.cur)}</td><td class="num ${g!=null?tCol(g):''}">${tP(g)}</td>
      <td>${{hold:tag('good',T(`المراجعة ${B(next)}`,`Review on ${next}`,`Révision le ${next}`)),wait:'⏳',keep:tag('good',T('راجعناها: ما زالت مختارة','Reviewed: still a pick','Révisée : toujours retenue')),rescan:tag('',T('شغّل الماسح لترتيبها','Run the scanner to rank it','Lancez le scanner pour la classer')),sell:tag('bad',T('فقدت أحد الشرطين: بع','Failed a test: sell','Critère perdu : vendre'))}[st]}</td>
      <td><form class="tt-act" onsubmit="return false">${st==='keep'?`<button class="jr-btn" type="button" onclick="swKeep(${p.id})">${T('أبقِها سنة','Keep a year','Garder un an')}</button>`:''}${px(p.id,(r.cur||p.price).toFixed(2))}<button class="jr-btn" type="button" onclick="this.blur();swClose('stocks',${p.id})">${T('بعتُها','Sold','Vendu')}</button></form></td></tr>`;}).join('');
  const m=swMs(), hold=j.puts.some(p=>swPutState(p)!=='dead');
  const alert=m&&swHedgeOn()&&!hold?{kind:'no',ico:'⚠️',t:T('محفظتك بلا حماية الآن','Your portfolio has no protection now','Votre portefeuille est sans protection'),s:T('القاعدة تقول: تحوّط. ولا عقود مسجّلة عندك.','The rule says hedge, and you have no contracts logged.','La règle dit de se couvrir, et aucun contrat n’est noté.')}
    :m&&!swHedgeOn()&&hold?{kind:'wait',ico:'⏸️',t:T('لا تجدّد عند الموعد القادم','Do not renew next time','Ne pas renouveler la prochaine fois'),s:T('خرج مقياس التشوّه من ربعه الأعلى.','The distortion gauge has left its top quarter.','L’indice de distorsion a quitté son quart supérieur.')}:null;
  const total=j.closed.reduce((a,x)=>a+x.pnl,0);
  $t('sw-monitor').innerHTML=`<div class="env-grid">${alert?`<div class="card span-2">${swDec(alert)}</div>`:''}
    ${tCard(T('🛡️ عقود الحماية','🛡️ Protection contracts','🛡️ Contrats de protection')+swTip('roll'),puts?tTable([T('العقد','Contract','Contrat'),T('العدد','Number','Nombre'),T('دفعتَ للعقد','Paid each','Payé l’unité'),T('يساوي الآن','Worth now','Vaut'),T('الربح أو الخسارة','Profit or loss','Gain ou perte'),T('القاعدة تقول','The rule says','La règle dit'),T('سعر البيع للسهم','Sale price per share','Prix de vente par action')],puts)+`<p class="fine">${T('السعر هنا للسهم الواحد، والعقد 100 سهم. وإذا ربح العقد في انهيار فضع الربح في الأسهم عند التجديد.','The price here is per share; one contract covers 100. If a contract gains in a crash, move the gain into shares when you roll.','Le prix est par action ; un contrat en couvre 100. Si un contrat gagne lors d’un krach, placez le gain en actions au renouvellement.')}</p>`:`<p class="fine">${T('لا عقود مسجّلة. سجّلها من بوابة التداول.','No contracts logged. Log them from the trade gate.','Aucun contrat. Notez-les depuis la porte Trading.')}</p>`,'span-2')}
    ${tCard(T('🏭 شركاتي','🏭 My companies','🏭 Mes entreprises'),stocks?tTable([T('الشركة','Company','Entreprise'),T('الأسهم','Shares','Actions'),T('سعر الشراء','Bought at','Prix d’achat'),T('السعر الآن','Price now','Prix actuel'),T('التغير','Change','Variation'),T('القاعدة تقول','The rule says','La règle dit'),T('سعر البيع','Sale price','Prix de vente')],stocks)+`<p class="fine">${T('هبوط السعر وحده ليس سبباً للبيع هنا. نسأل مرة في السنة: هل ما زالت كفؤة ورخيصة؟','A falling price alone is no reason to sell here. Once a year we ask: is it still productive and cheap?','La baisse du prix seule n’est pas une raison de vendre. Une fois par an, on demande : est-elle encore productive et bon marché ?')}</p>`:`<p class="fine">${T('لا شركات مسجّلة بعد.','No companies logged yet.','Aucune entreprise notée.')}</p>`,'span-2')}
    ${j.closed.length?tCard(T('📊 ما أغلقته','📊 What you closed','📊 Positions clôturées'),tTable([T('المركز','Position','Position'),T('المدة','Dates','Dates'),T('الربح أو الخسارة','Profit or loss','Gain ou perte')],j.closed.slice(0,15).map(x=>`<tr><td><b>${esc(x.name)}</b></td><td class="num">${x.from} → ${x.to}</td><td class="num ${tCol(x.pnl)}">${x.pnl>=0?'+':'−'}${usd(Math.abs(x.pnl))}</td></tr>`).join(''))+`<div class="plan-grid" style="margin-top:12px">${sPv(T('المجموع','Total','Total'),(total>=0?'+':'−')+usd(Math.abs(total)),'',true)}</div>`,'span-2'):''}</div>${j.puts.length||j.stocks.length?swRepBox('monitor'):''}`;
}
function swClose(kind,id){
  const j=swJr(), p=j[kind].find(x=>x.id===id), v=+$t('swPx-'+id).value; if(!p||!(v>=0)||$t('swPx-'+id).value==='')return;
  const mult=kind==='puts'?100*p.n:p.shares;
  j[kind]=j[kind].filter(x=>x.id!==id);
  j.closed.unshift({name:kind==='puts'?`SPY ${p.strike} put`:p.sym,from:p.date,to:swIso(),pnl:+((v-p.price)*mult).toFixed(2)}); swJrSave(j); swMonitor();
}
function swKeep(id){const j=swJr(), p=j.stocks.find(x=>x.id===id); p.checked=swIso(); swJrSave(j); swMonitor();}

// ─── 6. التشوّه والمحفظة ───
function swGauge(){
  const m=swMs(); if(!m)return `<p>${swWait()}</p>`;
  const col=['#00c364','#2c7be5','#f6a609','#e63757'], names=[T('رخيص','Cheap','Bon marché'),T('معتاد','Normal','Normal'),T('مرتفع','High','Élevé'),T('مشوّه','Distorted','Faussé')];
  return `<div class="plan-grid">${sPv(T('المقياس الآن','The gauge now','L’indice actuel'),tN(m.last.ms,2),T('1 = المتوسط التاريخي','1 = historical average','1 = moyenne historique'),true)+sPv(T('أعلى من','Above','Au-dessus de'),tN(m.last.pct,0)+'%',T('من القراءات السابقة','of past readings','des relevés passés'))+sPv('Q',tN(m.last.q,2),swQ(m.last.t))}</div>
    <div class="env-steps">${names.map((n,i)=>`<div class="env-step${m.last.quartile===i+1?' on':''}" style="--env-c:${col[i]}"><b>${n}</b>${T(`الربع ${i+1}`,`Quarter ${i+1}`,`Quart ${i+1}`)}</div>`).join('')}</div>
    <p class="fine">${m.source==='stored'?T('تعذّر الاتصال بموقع FRED، فهذه قراءة مخزّنة مع المنصة.','FRED could not be reached, so this is the reading stored with the platform.','FRED est injoignable ; c’est le relevé enregistré avec la plateforme.'):T('من بيانات الاحتياطي الفيدرالي (FRED). تصدر كل ربع سنة، بعد نهايته بأكثر من شهرين.','From Federal Reserve data (FRED), published quarterly, more than two months after the quarter ends.','Données de la Réserve fédérale (FRED), publiées chaque trimestre, plus de deux mois après sa fin.')}</p>`;
}
const SW_LEVEL={
  calm:['go','🟢',()=>T('السوق ليس غالياً ولا ضعيفاً','The market is neither dear nor weak','Le marché n’est ni cher ni faible')],
  weak:['wait','🟡',()=>T('ضعف بلا غلاء','Weak but not dear','Faible mais pas cher')],
  dear:['wait','🟠',()=>T('السوق غالٍ، ولم يظهر الضعف بعد','The market is dear, with no weakness yet','Le marché est cher, sans faiblesse pour l’instant')],
  high:['no','🔴',()=>T('السوق غالٍ وبدأ يضعف','The market is dear and weakening','Le marché est cher et faiblit')]};
const swLvlName=k=>({calm:T('لا غلاء ولا ضعف','Neither','Ni l’un ni l’autre'),weak:T('ضعف فقط','Weak only','Faible seulement'),dear:T('غلاء فقط','Dear only','Cher seulement'),high:T('غلاء وضعف معاً','Dear and weak','Cher et faible')}[k]);
function swRiskDec(){
  const r=SW.risk; if(!r)return null;
  const [kind,ico,t]=SW_LEVEL[r.level], h=r.history.find(x=>x.level===r.level), n=a=>a.filter(x=>x.on).length;
  return {kind,ico,t:t(),s:T(`الغلاء: ${n(r.dear)} من 3. الضعف: ${n(r.weak)} من 3.`,`Dear: ${n(r.dear)} of 3. Weak: ${n(r.weak)} of 3.`,`Cherté : ${n(r.dear)} sur 3. Faiblesse : ${n(r.weak)} sur 3.`)+(h&&r.all?' '+T(`في مثل هذه الحال هبط المؤشر 20% أو أكثر خلال سنة في ${B(h.drop20+'%')} من الشهور. والمعتاد ${B(r.all.drop20+'%')}.`,`In months like this, the index fell 20% or more within a year ${h.drop20}% of the time. The usual figure is ${r.all.drop20}%.`,`Dans une telle situation, l’indice a perdu 20 % ou plus en un an dans ${h.drop20} % des mois. D’ordinaire : ${r.all.drop20} %.`):'')};
}
const swMon=t=>t.slice(0,7);
function swRiskCards(){
  const r=SW.risk;
  if(!r)return tCard(T('🧭 هل اقترب الهبوط؟','🧭 Is a fall near?','🧭 Une chute approche-t-elle ?'),`<p>${SW.riskErr?`${T('تعذّر جلب هذه المقاييس.','These gauges could not be loaded.','Ces indicateurs n’ont pas pu être chargés.')} <button class="link-btn" onclick="swLoadRisk();swMarket()">${T('حاول مرة أخرى','Try again','Réessayer')}</button>`:swSpin()}</p>`,'span-2');
  const tag=(on,a,b)=>`<span class="jr-tag ${on?'bad':'good'}">${on?a:b}</span>`, name=k=>SW_GLOSS[k==='tobin'?'ms':k][I18N.lang][0];
  const val={buffett:v=>tN(v,0)+'%',cape:v=>tN(v),tobin:v=>tN(v,2),curve:v=>tP(v,2),credit:v=>tN(v,2)+'%',trend:v=>tP(v)};
  const nm={buffett:name('buffett'),cape:name('cape'),tobin:T('Q لتوبن','Tobin’s Q','Q de Tobin'),curve:name('curve'),credit:name('credit'),trend:name('trend')};
  const why={curve:x=>T(`أدناه في سنة ${B(tP(x.low,2))}. العلامة: تحت الصفر`,`Low in 12 months ${tP(x.low,2)}. Sign: below zero`,`Plus bas sur 12 mois ${tP(x.low,2)}. Signal : sous zéro`),credit:x=>T(`أدناه في سنة ${B(tN(x.low,2)+'%')}. العلامة: يزيد عنه 0.5`,`Low in 12 months ${tN(x.low,2)}%. Sign: 0.5 above it`,`Plus bas sur 12 mois ${tN(x.low,2)} %. Signal : 0,5 de plus`),trend:()=>T('البعد عن متوسط عشرة أشهر. العلامة: تحته','Distance from the ten-month average. Sign: below it','Écart à la moyenne de dix mois. Signal : au-dessous')};
  const cell=x=>`<td><b>${nm[x.k]}</b>${swTip(x.k==='tobin'?'ms':x.k)}<br><small>${why[x.k]?why[x.k](x)+' · ':''}${B(swMon(x.t))}</small></td><td class="num">${val[x.k](x.value)}</td>`;
  return `<div class="card span-2">${swDec(swRiskDec())}</div>
    ${tCard(T('💰 هل السوق غالٍ؟','💰 Is the market dear?','💰 Le marché est-il cher ?')+swSrc('us'),tTable([T('المقياس','Gauge','Indicateur'),T('الآن','Now','Actuel'),T('أعلى من','Above','Au-dessus de'),''],r.dear.map(x=>`<tr>${cell(x)}<td class="num">${tN(x.pct)}%</td><td>${tag(x.on,T('غالٍ','Dear','Cher'),T('ليس غالياً','Not dear','Pas cher'))}</td></tr>`).join(''))+`<p class="fine">${T('«أعلى من» تعني نسبة القراءات السابقة الأقل. و«غالٍ» تعني الربع الأعلى. ورقم بافيت هنا من الاحتياطي الفيدرالي، ويشمل شركات غير مدرجة. لذلك يزيد عن أرقام المواقع التي تستعمل مؤشر Wilshire.','“Above” is the share of past readings that were lower. “Dear” means the top quarter. The Buffett figure here uses Federal Reserve data, which include unlisted companies, so it is higher than on sites that use the Wilshire index.','« Au-dessus de » : part des relevés passés plus bas. « Cher » : quart supérieur. L’indicateur de Buffett utilise ici les données de la Réserve fédérale, qui incluent des sociétés non cotées ; il dépasse donc celui des sites fondés sur l’indice Wilshire.')}</p>`)}
    ${tCard(T('🚨 هل بدأ الضعف؟','🚨 Has weakness begun?','🚨 La faiblesse a-t-elle commencé ?')+swSrc('us'),tTable([T('العلامة','Sign','Signal'),T('الآن','Now','Actuel'),''],r.weak.map(x=>`<tr>${cell(x)}<td>${tag(x.on,T('ظهرت','Showing','Présent'),T('لم تظهر','Not showing','Absent'))}</td></tr>`).join(''))+`<p class="fine">${T('الضعف قائم إذا ظهرت علامتان من ثلاث.','Weakness counts when two of the three signs show.','La faiblesse est retenue quand deux signaux sur trois apparaissent.')}${r.stored.length?' '+T(`تعذّر تحديث بعض البيانات (${r.stored.join('، ')})، فاستعملنا نسخة مخزّنة.`,`Some data could not be refreshed (${r.stored.join(', ')}), so stored copies were used.`,`Certaines données n’ont pas pu être actualisées (${r.stored.join(', ')}) ; des copies enregistrées ont servi.`):''}</p>`)}
    ${tCard(T('📜 ماذا حدث بعد كل حال؟','📜 What came after each state?','📜 Que s’est-il passé ensuite ?')+swSrc('us'),tTable([T('حال السوق','State','Situation'),T('الشهور','Months','Mois'),T('هبوط 20% خلال سنة','20% fall within a year','Chute de 20 % en un an'),T('هبوط 10% خلال سنة','10% fall within a year','Chute de 10 % en un an'),T('انهيارات مختلفة','Separate crashes','Krachs distincts'),T('متوسط العائد بعد سنة','Average return after a year','Rendement moyen à un an')],
      r.history.map(x=>`<tr${x.level===r.level?' class="hl"':''}><td><b>${swLvlName(x.level)}</b></td><td class="num">${x.months}</td><td class="num">${x.drop20}%</td><td class="num">${x.drop10}%</td><td class="num">${x.crashes}</td><td class="num ${tCol(x.ret)}">${tP(x.ret)}</td></tr>`).join('')+(r.all?`<tr><td>${T('كل الشهور','All months','Tous les mois')}</td><td class="num">${r.all.months}</td><td class="num">${r.all.drop20}%</td><td class="num">${r.all.drop10}%</td><td class="num">${r.all.crashes}</td><td class="num">${tP(r.all.ret)}</td></tr>`:''))+
      `<ul class="why-list">${tLi('w',T('هذا احتمال، لا موعد','A probability, not a date','Une probabilité, pas une date'),T(`حسبنا من ${B(swMon(r.since))}. والانهيارات الكبيرة قليلة، فالنسب تقريبية.`,`Counted since ${swMon(r.since)}. Big crashes are few, so the shares are rough.`,`Calculé depuis ${swMon(r.since)}. Les grands krachs sont rares ; les parts sont approximatives.`))+tLi('w',T('فاتته انهيارات','It missed some crashes','Il a manqué des krachs'),T('لم تظهر أي علامة قبل انهيار أكتوبر/تشرين الأول 1987. وفي 2020 ظهرت العلامة الثانية بعد أن بدأ الهبوط.','No sign showed before October 1987. In 2020 the second sign came after the fall had begun.','Aucun signal avant octobre 1987. En 2020, le deuxième est venu après le début de la chute.'))+(r.high_since_2010?tLi('w',T('وأخطأ التحذير أيضاً','It also gave false alarms','Il a aussi donné de fausses alertes'),T(`منذ 2010 اجتمع الغلاء والضعف في ${r.high_since_2010.months} شهراً. وكان متوسط العائد بعدها ${B(tP(r.high_since_2010.ret))} في سنة.`,`Since 2010, dear and weak came together in ${r.high_since_2010.months} months. The average return a year later was ${tP(r.high_since_2010.ret)}.`,`Depuis 2010, cherté et faiblesse ont coïncidé pendant ${r.high_since_2010.months} mois. Le rendement moyen un an après : ${tP(r.high_since_2010.ret)}.`)):'')}${tLi('n',T('لا يغيّر قاعدة التحوّط','It does not change the hedging rule','Il ne change pas la règle de couverture'),T('قاعدة الكتاب تعتمد مقياس التشوّه وحده. وهذه المقاييس للتنبيه.','The book’s rule uses the distortion gauge alone. These gauges are for warning only.','La règle du livre repose sur le seul indice de distorsion. Ces indicateurs servent d’alerte.'))}</ul>`,'span-2')}`;
}
function swMarket(){
  const s=swSet(), m=swMs(), h=swHedgeDec(), j=swJr(), inStocks=j.stocks.reduce((a,p)=>a+p.shares*(SW.rev[p.sym]?.cur||p.price),0), inPuts=j.puts.reduce((a,p)=>a+p.n*100*(SW.putv[swPutKey(p)]?.price??p.price),0);
  const opt=(k,t,b)=>`<label class="cand" style="cursor:pointer"><input type="radio" name="swWhen" value="${k}" ${s.when===k?'checked':''} onchange="swSave({when:'${k}'});this.blur();swMarket()"><span class="env-reg"><b>${t}</b><br><small>${b}</small></span></label>`;
  $t('sw-market').innerHTML=`<div class="env-grid">${h?`<div class="card span-2">${swDec(h)}</div>`:''}
    ${tCard(T('🌡️ مقياس التشوّه','🌡️ Distortion gauge','🌡️ Indice de distorsion')+swTip('ms'),swGauge())}
    ${tCard(T('⏱️ متى أتحوّط؟','⏱️ When do I hedge?','⏱️ Quand me couvrir ?'),opt('q4',T('في الربع الأعلى فقط','Only in the top quarter','Seulement dans le quart supérieur'),T('رأي The Dao of Capital وFelder Report: لا فائدة تُذكر في غيره.','The view of The Dao of Capital and the Felder Report: little benefit elsewhere.','L’avis de The Dao of Capital et du Felder Report : peu d’intérêt ailleurs.'))+opt('always',T('دائماً','Always','Toujours'),T('رأي Safe Haven: لا أحد يعرف التوقيت، فلا تحاول.','The view of Safe Haven: nobody knows the timing, so do not try.','L’avis de Safe Haven : personne ne connaît le moment, n’essayez pas.')))}
    ${swRiskCards()}
    ${m?tCard(T('📈 مقياس التشوّه منذ 1945','📈 The distortion gauge since 1945','📈 L’indice de distorsion depuis 1945'),`<div class="chart-area"><canvas id="swMs"></canvas></div><p class="fine">${T(`النقاط الحمراء قراءات في الربع الأعلى كما كان معروفاً يومها. وجرّب الكتاب استراتيجية أبسط: بع الأسهم عند 1.6 واشترِ عند 0.7. وبهذا الميزان نحن الآن ${m.last.ms>=1.6?'فوق حد البيع':m.last.ms<=.7?'تحت حد الشراء':'بين الحدين'}. لكنها تبقيك خارج السوق سنوات طويلة.`,`Red points are readings in the top quarter as known at the time. The book also tried a simpler plan: sell shares at 1.6 and buy at 0.7. On that scale we are now ${m.last.ms>=1.6?'above the selling level':m.last.ms<=.7?'below the buying level':'between the two'}. But it keeps you out of the market for many years.`,`Les points rouges sont dans le quart supérieur tel que connu à l’époque. Le livre teste aussi un plan plus simple : vendre à 1,6 et acheter à 0,7. À cette aune, nous sommes ${m.last.ms>=1.6?'au-dessus du niveau de vente':m.last.ms<=.7?'sous le niveau d’achat':'entre les deux'}. Mais il vous tient hors du marché pendant de longues années.`)}</p>`,'span-2'):''}
    ${tCard(T('💼 محفظتي','💼 My portfolio','💼 Mon portefeuille'),`<form class="calc" onsubmit="return false" onchange="swSave({eq:Math.max(0,+this.elements.eq.value||0)});document.activeElement?.blur();swMarket()">${swInp('eq',T('قيمة المحفظة ($)','Portfolio value ($)','Valeur du portefeuille ($)'),s.eq,'min="0" step="100"')}</form>
      <div class="plan-grid">${sPv(T('في الشركات','In companies','En entreprises'),usd(inStocks),s.eq?B(tN(inStocks/s.eq*100,0)+'%'):'')+sPv(T('في عقود الحماية','In protection','En protection'),usd(inPuts),s.eq?B(tN(inPuts/s.eq*100,2)+'%'):'')+sPv(T('الباقي','The rest','Le reste'),usd(Math.max(0,s.eq-inStocks-inPuts)),T('مكانه صندوق يتبع S&P 500','Belongs in an S&P 500 fund','À placer dans un fonds S&P 500'))+sPv(T('ثمن التأمين في السنة','Insurance per year','Assurance par an'),swHedgeOn(s)?usd(s.eq*s.budget/100*12):'$0',swHedgeOn(s)?B(tN(s.budget*12)+'%'):'')}</div>`,'span-2')}</div>`;
  if(m){const r=m.rows; ttDraw('swMs',{type:'line',data:{labels:r.map(x=>x[0].slice(0,7)),datasets:[{label:T('المقياس','Gauge','Indice'),data:r.map(x=>x[1]),borderColor:'#1a2035',borderWidth:2,pointRadius:r.map(x=>x[2]===4?2.5:0),pointBackgroundColor:'#e63757',pointBorderColor:'#e63757'},{label:'1.6',data:r.map(()=>1.6),borderColor:'#e63757',borderDash:[6,4],borderWidth:1,pointRadius:0},{label:'0.7',data:r.map(()=>.7),borderColor:'#00c364',borderDash:[6,4],borderWidth:1,pointRadius:0}]},options:{plugins:{legend:ttLegend},scales:{x:{ticks:{maxTicksLimit:9},grid:{display:false}},y:{position:'right'}}}});}
}

// ─── 7. الاختبار والتعلّم ───
const swName=k=>({spy:T('S&P 500 وحده','S&P 500 alone','S&P 500 seul'),always:T('مع تحوّط دائم','Always hedged','Toujours couvert'),q4:T('تحوّط في الربع الأعلى فقط','Hedged in the top quarter only','Couvert dans le quart supérieur'),gold:T('مع 20% ذهباً','With 20% gold','Avec 20 % d’or'),bonds:T('مع 34% سندات طويلة','With 34% long bonds','Avec 34 % d’obligations longues'),cash:T('مع 50% نقداً (أذون)','With 50% cash (bills)','Avec 50 % de liquidités (bons)')}[k]);
const swWarn=k=>({model_prices:T('أسعار العقود محسوبة بمعادلة، لا أسعار تاريخية فعلية. وهذا أكبر مصدر للخطأ هنا.','Contract prices come from a formula, not from real past quotes. This is the largest source of error here.','Les prix des contrats viennent d’une formule, pas de cotations réelles. C’est la plus grande source d’erreur.'),
  one_path:T('هذا تاريخ واحد فيه انهيارات قليلة، ونتيجته قد تنقلب بانهيار واحد جديد.','This is one history with few crashes; a single new one could reverse the result.','C’est une seule histoire, avec peu de krachs ; un seul de plus pourrait inverser le résultat.'),
  overlap:T('التجديد في آخر يوم من الشهر. فالهبوط الذي يبدأ وينتهي بين موعدين لا يظهر كاملاً.','We roll on the last day of the month, so a fall between two dates does not show in full.','On renouvelle le dernier jour du mois ; une chute entre deux dates n’apparaît pas entièrement.'),
  no_q:T('لم يتوفر مقياس التشوّه لهذه المدة.','The distortion gauge was not available for this period.','L’indice de distorsion manquait sur la période.')}[k]||k);
function swLearn(){
  const r=SW.bt, c=r?.config||{}, ok=r&&!r.error;
  $t('sw-learn').innerHTML=tCard(T('🧪 هل يستحق التأمين ثمنه؟','🧪 Is the insurance worth its price?','🧪 L’assurance vaut-elle son prix ?'),`<form class="bt-form" onsubmit="swBtRun(event)">${
      swInp('budget',T('ميزانية التأمين شهرياً (%)','Insurance budget per month (%)','Budget d’assurance par mois (%)'),c.budget??.5,'min="0.1" max="3" step="0.1"')+swInp('otm',T('بُعد سعر التنفيذ (%)','Strike below market (%)','Distance du prix d’exercice (%)'),c.otm??30,'min="10" max="40" step="5"')+swInp('cost',T('الفرق بين الشراء والبيع (%)','Bid-ask cost (%)','Écart achat-vente (%)'),c.cost??10,'min="0" max="50" step="5"')}
    <button class="scan-btn" type="submit" ${SW.btBusy?'disabled':''}>▶ ${T('تشغيل الاختبار','Run the test','Lancer le test')}</button></form>
    <div class="jr-msg" id="swBtMsg" aria-live="polite">${SW.btMsg}</div>
    <p class="fine">${T('نختبر الحماية وحدها. أما اختيار الشركات فلا نختبره، لأن Yahoo لا يعطي الميزانيات القديمة كما كانت معروفة يومها.','We test the protection only. The company picks are not tested, because Yahoo does not give old accounts as they were known at the time.','Nous testons seulement la protection. Le choix des entreprises n’est pas testé : Yahoo ne donne pas les anciens comptes tels qu’ils étaient connus à l’époque.')}</p>`)+
    `<div style="margin-top:16px">${ok?swBtOut(r):r?`<p class="fine">${T('لم تصل أسعار كافية للاختبار. حاول بعد قليل.','Not enough prices arrived for the test. Try again shortly.','Pas assez de prix pour le test. Réessayez bientôt.')}</p>`:''}</div>${ok?swRepBox('learn'):''}`;
  if(ok){const col={spy:'#6b7a99',always:'#2c7be5',q4:'#00c364'}, k=Object.keys(r.curves);
    ttDraw('swCurve',{type:'line',data:{labels:r.curves.spy.map(x=>x[0].slice(0,7)),datasets:k.map(n=>({label:swName(n),data:r.curves[n].map(x=>x[1]),borderColor:col[n],borderWidth:2,borderDash:n==='spy'?[6,4]:undefined,pointRadius:0}))},options:{plugins:{legend:ttLegend},scales:{x:{ticks:{maxTicksLimit:7},grid:{display:false}},y:{type:'logarithmic',position:'right',ticks:{callback:v=>[1,2,5,10,20,50,100].includes(v)?v+'×':''}}}}});}
}
function swBtOut(r){
  const R=r.results, keys=['always','q4','gold','bonds','cash'].filter(k=>R[k]), b=R.q4||R.always, bn=R.q4?'q4':'always', win=b.cagr>=b.spy.cagr, bin=p=>p.lo==null?T('هبوط فوق 15%','Down over 15%','Baisse de plus de 15 %'):p.hi==null?T('صعود فوق 30%','Up over 30%','Hausse de plus de 30 %'):B(`${p.lo}% → ${p.hi}%`);
  const diff=v=>`<span class="${tCol(v)}">${tP(v,2)}</span>`;
  return `<div class="bt-warn"><b>⚠️ ${T('حدود هذه النتائج','Limits of these results','Limites de ces résultats')}</b><ul>${r.warnings.map(w=>`<li>${swWarn(w)}</li>`).join('')}</ul></div>
    <div class="card" style="margin-bottom:16px">${swDec({kind:win?'go':'no',ico:win?'✅':'⚖️',t:win?T('رفع التأمين نمو المحفظة في هذا الاختبار','The insurance raised growth in this test','L’assurance a augmenté la croissance dans ce test'):T('خفّض التأمين نمو المحفظة في هذا الاختبار','The insurance lowered growth in this test','L’assurance a réduit la croissance dans ce test'),
      s:T(`${swName(bn)}: ${B(tP(b.cagr))} سنوياً. والمؤشر وحده: ${B(tP(b.spy.cagr))}.`,`${swName(bn)}: ${tP(b.cagr)} a year. The index alone: ${tP(b.spy.cagr)}.`,`${swName(bn)} : ${tP(b.cagr)} par an. L’indice seul : ${tP(b.spy.cagr)}.`)})}</div>
    <div class="env-grid">${tCard(T('💰 نمو دولار واحد','💰 Growth of one dollar','💰 Croissance d’un dollar'),'<div class="chart-area"><canvas id="swCurve"></canvas></div>','span-2')}
    ${tCard(T('🏆 لوحة الملاذات','🏆 Safe haven scoreboard','🏆 Tableau des valeurs refuges')+swTip('cagr'),tTable([T('المحفظة','Portfolio','Portefeuille'),T('منذ','Since','Depuis'),T('في السنة','Per year','Par an'),T('المؤشر وحده','Index alone','Indice seul'),T('أكبر تراجع','Worst drop','Pire repli'),T('الأثر في المسار الوسط','Effect on the middle path','Effet sur la trajectoire médiane'),T('الأثر في المسار السيئ','Effect on a bad path','Effet sur une mauvaise trajectoire')],
      keys.map(k=>{const x=R[k], z=x.score;return `<tr><td><b>${swName(k)}</b></td><td class="num">${x.from.slice(0,7)}</td><td class="num">${tP(x.cagr)}</td><td class="num">${tP(x.spy.cagr)}</td><td class="num">${tP(x.max_drawdown)}<br><small>${T('المؤشر','Index','Indice')} ${B(tP(x.spy.max_drawdown))}</small></td><td class="num">${z?diff(z.net):'—'}</td><td class="num">${z?diff(z.p5_net):'—'}</td></tr>`;}).join(''))+
      `<p class="fine">${T('هذه طريقة Safe Haven: نخلط سنوات التاريخ 10,000 مرة، وكل مرة 25 سنة. الملاذ النافع يرفع العمودين الأخيرين معاً. وأوزان الذهب والسندات والنقد من الكتاب.','This is the Safe Haven method: shuffle the years of history 10,000 times, 25 years each. A useful haven raises both of the last two columns. The gold, bond and cash weights are the book’s.','C’est la méthode de Safe Haven : on mélange les années 10 000 fois, 25 ans à chaque fois. Un refuge utile relève les deux dernières colonnes. Les poids de l’or, des obligations et des liquidités viennent du livre.')}</p>`,'span-2')}
    ${tCard(T('💥 أسوأ ستة أشهر','💥 The six worst months','💥 Les six pires mois'),tTable([T('الشهر','Month','Mois'),T('المؤشر','Index','Indice'),T('مع التحوّط','Hedged','Couvert'),T('كل دولار في العقود صار','Each $1 in contracts became','1 $ de contrats est devenu')],r.worst.map(x=>`<tr><td class="num">${x.to}</td><td class="num dn">${tP(x.spy)}</td><td class="num">${tP(x.mix)}</td><td class="num">${x.put!=null?'$'+x.put:'—'}</td></tr>`).join(''))+`<p class="fine">${T(`خسرت العقود في ${B(r.put_loss_months+'%')} من الشهور. وإذا كان السوق خائفاً من قبل، فالعقد غالٍ ولا يحميك كثيراً.`,`The contracts lost in ${r.put_loss_months}% of months. When fear is already high, contracts are dear and protect little.`,`Les contrats ont perdu dans ${r.put_loss_months} % des mois. Quand la peur est déjà forte, ils sont chers et protègent peu.`)}</p>`)}
    ${tCard(T('📊 حسب حال السوق في السنة','📊 By the kind of year','📊 Selon l’année boursière'),tTable([T('سنة المؤشر','Index year','Année de l’indice'),T('المؤشر','Index','Indice'),T('مع التحوّط','Hedged','Couvert')],r.profile.filter(p=>p.n).map(p=>`<tr><td>${bin(p)}</td><td class="num">${tP(p.spy)}</td><td class="num">${tP(p.mix)}</td></tr>`).join('')))}
    ${tCard(T('🎚️ لو كانت العقود أرخص أو أغلى؟','🎚️ What if contracts were cheaper or dearer?','🎚️ Et si les contrats étaient moins ou plus chers ?'),tTable([T('التقلب المفترض','Assumed volatility','Volatilité supposée'),T('في السنة','Per year','Par an'),T('أكبر تراجع','Worst drop','Pire repli'),T('الأثر في المسار الوسط','Effect on the middle path','Effet sur la médiane')],r.sensitivity.map(x=>`<tr><td class="num">${x.shift?(x.shift>0?'+':'−')+Math.abs(x.shift):T('الأساس','Base','Base')}</td><td class="num">${tP(x.cagr)}</td><td class="num">${tP(x.max_drawdown)}</td><td class="num">${diff(x.net)}</td></tr>`).join('')))}
    ${r.book?tCard(T('📖 هل تكررت نتيجة الكتاب؟','📖 Does the book’s result repeat?','📖 Le résultat du livre se répète-t-il ?'),tTable([T('ربع التشوّه','Distortion quarter','Quart de distorsion'),T('الشهور','Months','Mois'),T('فرق التحوّط سنوياً','Hedge effect per year','Effet annuel'),T('بلا أفضل شهر','Without the best month','Sans le meilleur mois')],r.book.quartiles.map(x=>`<tr${x.quartile===4?' class="hl"':''}><td class="num">${x.quartile}</td><td class="num">${x.months}</td><td class="num">${diff(x.edge)}</td><td class="num">${diff(x.without_best)}</td></tr>`).join(''))+`<p class="fine">${T(`وجد الكتاب ربحاً نحو 4% سنوياً في الربع الأعلى بين 1901 و2013. وأعدنا الحساب من ${r.book.period[0].slice(0,4)} بافتراضه أن التقلب 40% عند الشراء. ولا يشمل حسابنا انهيار 1929، ومعادلة التقلب بعد الهبوط من تقريبنا.`,`The book found a gain of about 4% a year in the top quarter from 1901 to 2013. We redid the sum from ${r.book.period[0].slice(0,4)} with its assumption of 40% volatility at purchase. Ours leaves out the 1929 crash, and our rule for volatility after a fall is an approximation.`,`Le livre trouve un gain d’environ 4 % par an dans le quart supérieur de 1901 à 2013. Nous avons refait le calcul depuis ${r.book.period[0].slice(0,4)} avec son hypothèse de 40 % de volatilité à l’achat. Le nôtre n’inclut pas le krach de 1929, et notre règle de volatilité après une chute est une approximation.`)}</p>`):''}</div>
    <p class="fine">${B(`${r.period[0]} → ${r.period[1]}`)} · ${B(r.rules_version)}</p>`;
}
async function swBtRun(e){
  e.preventDefault(); if(SW.btBusy)return;
  const cfg=Object.fromEntries(new FormData(e.target)); SW.btBusy=true; e.target.querySelector('button').disabled=true;
  const say=p=>{SW.btMsg=swSpin(T('جارٍ جلب الأسعار منذ 1945 وحساب العقود','Loading prices since 1945 and pricing the contracts','Chargement des prix depuis 1945 et calcul des contrats'))+(p?` ${Math.round(p*100)}%`:'');const x=$t('swBtMsg');if(x)x.textContent=SW.btMsg;};
  say();
  try{SW.bt=await swJob('/api/backtest/start',{...cfg,system:'swan'},say);LS.set('swan_bt_last',SW.bt);SW.btMsg='';}
  catch(err){SW.btMsg=T('تعذّر الاختبار. حاول مرة أخرى بعد قليل.','The test failed. Try again in a moment.','Le test a échoué. Réessayez dans un instant.');}
  SW.btBusy=false; if(swOn()&&currentGate==='learn')swLearn();
}

// ═══ التقارير المكتوبة ═══
function swRepBox(k){
  const t={analysis:T('ماذا تقول أرقام هذه الشركة؟','What do this company’s numbers say?','Que disent les chiffres de cette entreprise ?'),forecast:T('ماذا تعني نتيجة التنبؤ؟','What does the forecast mean?','Que signifie la prévision ?'),trade:T('ماذا أفعل هذا الشهر؟','What do I do this month?','Que faire ce mois-ci ?'),monitor:T('ما المطلوب مني الآن؟','What needs doing now?','Que dois-je faire maintenant ?'),learn:T('ماذا يقول الاختبار؟','What does the test say?','Que dit le test ?')}[k];
  const miss=(k==='forecast'&&!fcCurve('SPY').points.length)||(k==='trade'&&!swContracts()), L=repL();
  return `<div class="rep card"><div class="rep-head"><button class="rep-btn" ${miss?'disabled':''} onclick="SW.rep['${k}']=!SW.rep['${k}'];swRender()">📝 ${T('تقرير مكتوب: ','Written report: ','Rapport écrit : ')}${t}</button>
    <span class="rep-note">${miss&&k==='forecast'?T('شغّل التنبؤ أولاً.','Run the forecast first.','Lancez d’abord la prévision.'):T('تكتبه المنصة من الأرقام مباشرة، بلا ذكاء اصطناعي ولا كلفة.','Written by the platform straight from the numbers, with no AI and no cost.','Rédigé par la plateforme à partir des chiffres, sans IA ni coût.')}</span></div>
    ${SW.rep[k]&&!miss?`<article class="rep-out" lang="${L}">${repHtml(swReport(k))}</article>`:''}</div>`;
}
function swReport(k){
  const out=[], H=(...a)=>out.push('## '+T(...a)), P=(...a)=>out.push(T(...a)), X=x=>out.push(ttPlain(x));
  ({analysis:swRepAnalysis,forecast:swRepForecast,trade:swRepTrade,monitor:swRepMonitor,learn:swRepLearn}[k])(H,P,X);
  out.push(DISC[repL()]); return out.join('\n\n');
}
function swRepAnalysis(H,P,X){
  const d=SW.data, x=d.history[0], dec=swDecision(d);
  H('الخلاصة','The short version','L’essentiel'); X(`${d.sym}: ${usd(d.cur)}. ${dec.t}. ${dec.s}`);
  if(!x||d.roic==null)return;
  H('كم تربح الشركة من مالها؟','What does it earn on its money?','Que rapporte son argent ?');
  P(`يحتاج نشاطها إلى ${swBig(x.ic)}، وربحت منه ${swBig(x.ebit)} في سنة ${x.year}. فالعائد ${tN(d.roic,0)}%. والمعيار في الكتاب 100%.`,`The business needs ${swBig(x.ic)} and earned ${swBig(x.ebit)} on it in ${x.year}. That is a ${tN(d.roic,0)}% return. The book’s bar is 100%.`,`L’activité demande ${swBig(x.ic)} et a rapporté ${swBig(x.ebit)} en ${x.year}, soit ${tN(d.roic,0)} %. Le seuil du livre est 100 %.`);
  if(d.faustmann!=null){H('كم أدفع مقابل ما تملكه؟','What do I pay for what it owns?','Combien payer ce qu’elle possède ?');
    P(`قيمتها في البورصة ${swBig(d.cap)}، أي ${swX(d.faustmann)} من صافي أصولها الملموسة.${d.cut?` وحد أرخص ربع في قائمتك ${swX(d.cut)}.`:''}`,`The market values it at ${swBig(d.cap)}, or ${swX(d.faustmann)} its tangible net worth.${d.cut?` The cheapest-quarter limit in your list is ${swX(d.cut)}.`:''}`,`La Bourse la valorise ${swBig(d.cap)}, soit ${swX(d.faustmann)} son actif net tangible.${d.cut?` La limite du quart le moins cher de votre liste est ${swX(d.cut)}.`:''}`);}
  H('ما الذي لا تقوله الأرقام؟','What the numbers do not say','Ce que les chiffres ne disent pas');
  P('لا تقول لماذا يهملها السوق. اقرأ أخبارها ودعاواها قبل الشراء، وتوقّع أن تنتظر سنوات.','They do not say why the market neglects it. Read its news and lawsuits before buying, and expect to wait for years.','Ils ne disent pas pourquoi le marché la néglige. Lisez ses actualités et ses litiges avant d’acheter, et attendez-vous à patienter des années.');
}
function swRepTrade(H,P,X){
  const s=swSet(), c=swContracts(s), h=swHedgeDec(), hg=swHedge(), x=swAt(-20), all=c.n*x.value*100-c.cost-(s.eq-c.cost)*.2;
  H('الخلاصة','The short version','L’essentiel'); if(h)X(`${h.t}. ${h.s}`);
  H('ماذا أشتري؟','What do I buy?','Qu’est-ce que j’achète ?');
  if(c.n<1)P(`ميزانية التأمين ${usd(c.cash)}، وثمن العقد الواحد ${usd(c.one)}. فمحفظتك أصغر من أن تتحوّط بهذه الطريقة. وأبسط بديل في الكتاب هو أن تخفف الأسهم حين يعلو التشوّه.`,`The insurance budget is ${usd(c.cash)} and one contract costs ${usd(c.one)}, so your portfolio is too small to hedge this way. The book’s simplest alternative is to hold fewer shares when distortion is high.`,`Le budget d’assurance est de ${usd(c.cash)} et un contrat coûte ${usd(c.one)} : votre portefeuille est trop petit pour cette couverture. L’alternative la plus simple du livre est de réduire les actions quand la distorsion est forte.`);
  else{P(`عدد العقود ${c.n}، على SPY، بسعر تنفيذ ${usd(c.q.strike)} واستحقاق ${c.q.expiry}. والتكلفة ${usd(c.cost)}. بعها في ${swMonthLater(hg.today)} واشترِ غيرها.`,`${c.n} SPY put contract${c.n>1?'s':''}, strike ${usd(c.q.strike)}, expiry ${c.q.expiry}, for ${usd(c.cost)}. Sell on ${swMonthLater(hg.today)} and buy new ones.`,`${c.n} contrat${c.n>1?'s':''} put SPY, prix d’exercice ${usd(c.q.strike)}, échéance ${c.q.expiry}, pour ${usd(c.cost)}. À vendre le ${swMonthLater(hg.today)} et à remplacer.`);
    H('ماذا يحدث لو هبط السوق 20%؟','What if the market falls 20%?','Et si le marché chute de 20 % ?');
    P(`يقدّر الحساب أن العقد يصير ${usd(x.value*100)}. فتنتهي المحفظة كلها ${all>=0?'رابحة':'خاسرة'} نحو ${usd(Math.abs(Math.round(all)))}، بدل خسارة ${usd(Math.round(s.eq*.2))} بلا حماية.`,`The estimate puts each contract at ${usd(x.value*100)}. The whole portfolio would ${all>=0?'gain':'lose'} about ${usd(Math.abs(Math.round(all)))}, against a loss of ${usd(Math.round(s.eq*.2))} with no protection.`,`L’estimation donne ${usd(x.value*100)} par contrat. Le portefeuille entier ${all>=0?'gagnerait':'perdrait'} environ ${usd(Math.abs(Math.round(all)))}, contre une perte de ${usd(Math.round(s.eq*.2))} sans protection.`);}
  H('ما الثمن؟','What does it cost?','Quel est le prix ?');
  P(`إذا لم يقع انهيار ستخسر أكثر ما تدفعه، حتى ${tN(s.budget*12)}% في السنة. راجع بوابة الاختبار قبل أن تقرر.`,`Without a crash you lose most of what you pay, up to ${tN(s.budget*12)}% a year. Look at the test gate before you decide.`,`Sans krach, vous perdez l’essentiel de ce que vous payez, jusqu’à ${tN(s.budget*12)} % par an. Consultez la porte de test avant de décider.`);
}
function swRepForecast(H,P){
  const pts=fcCurve('SPY').points, x=pts.find(p=>p.h===+$t('forecastForm').elements.horizon.value)||pts.at(-1);
  H('ماذا قال التنبؤ؟','What did the forecast say?','Que dit la prévision ?');
  P(`احتمال أن يبلغ SPY مستوى ${usd(x.pivot)} خلال ${x.h} جلسة هو ${x.p}%.${x.partial?' وهو تقدير جزئي، لأن بعض النماذج لم يجب.':''}`,`The chance that SPY reaches ${usd(x.pivot)} within ${x.h} sessions is ${x.p}%.${x.partial?' It is a partial estimate because some models did not answer.':''}`,`La probabilité que SPY atteigne ${usd(x.pivot)} en ${x.h} séances est de ${x.p} %.${x.partial?' Estimation partielle : certains modèles n’ont pas répondu.':''}`);
  H('ماذا أفعل به؟','What do I do with it?','Qu’en faire ?');
  P('لا تغيّر به خطة التحوّط. الاحتمال الصغير لا يعني الأمان، لأن الضرر كبير إذا وقع الحدث. والتأمين يُشترى قبل الحريق.','Do not change the hedge because of it. A small chance is not safety, because the damage is large if it happens. Insurance is bought before the fire.','Ne changez pas la couverture pour autant. Une petite probabilité n’est pas la sécurité, car le dommage est grand si l’événement survient. L’assurance s’achète avant l’incendie.');
}
function swRepMonitor(H,P){
  const j=swJr(), roll=j.puts.filter(p=>swPutState(p,SW.putv[swPutKey(p)])!=='hold'), sell=j.stocks.filter(p=>swStockState(p,SW.rev[p.sym])==='sell').map(p=>p.sym);
  H('العقود','The contracts','Les contrats');
  if(!j.puts.length)P('لا عقود مسجّلة عندك.','You have no contracts logged.','Aucun contrat noté.');
  else if(roll.length)P(`حان موعد ${roll.length===1?'عقد واحد':roll.length+' من المراكز'}. بع القديم واشترِ الجديد في اليوم نفسه، ربحت أو خسرت.`,`${roll.length} position${roll.length>1?'s are':' is'} due. Sell the old and buy the new on the same day, win or lose.`,`${roll.length} position${roll.length>1?'s arrivent':' arrive'} à terme. Vendez l’ancien et achetez le nouveau le même jour, gain ou perte.`);
  else P('لا شيء قبل موعد التجديد.','Nothing to do before the roll date.','Rien à faire avant le renouvellement.');
  if(j.stocks.length){H('الشركات','The companies','Les entreprises');
    sell.length?P(`فقدت أحد الشرطين: ${sell.join('، ')}. القاعدة تقول: بع.`,`Failed one of the tests: ${sell.join(', ')}. The rule says sell.`,`Un critère perdu : ${sell.join(', ')}. La règle dit de vendre.`):P('لا بيع الآن. لا تنظر إلى السعر كل يوم، فالمراجعة مرة في السنة.','Nothing to sell now. Do not watch the price daily; the review is once a year.','Rien à vendre. Ne suivez pas le prix chaque jour ; la révision est annuelle.');}
}
function swRepLearn(H,P,X){
  const r=SW.bt, a=r.results.always, q=r.results.q4, w=r.worst[0];
  H('الخلاصة','The short version','L’essentiel');
  P(`من ${r.period[0]} إلى ${r.period[1]} نما المؤشر وحده ${tP(a.spy.cagr)} سنوياً. ومع تحوّط دائم ${tP(a.cagr)}.${q?` ومع التحوّط في الربع الأعلى فقط ${tP(q.cagr)}.`:''}`,`From ${r.period[0]} to ${r.period[1]} the index alone grew ${tP(a.spy.cagr)} a year; always hedged, ${tP(a.cagr)}.${q?` Hedged only in the top quarter, ${tP(q.cagr)}.`:''}`,`Du ${r.period[0]} au ${r.period[1]}, l’indice seul a crû de ${tP(a.spy.cagr)} par an ; toujours couvert, ${tP(a.cagr)}.${q?` Couvert dans le quart supérieur seulement, ${tP(q.cagr)}.`:''}`);
  H('هل حمى في الانهيار؟','Did it protect in the crash?','A-t-elle protégé lors du krach ?');
  P(`في أسوأ شهر هبط المؤشر ${tP(w.spy)}، وهبطت المحفظة المتحوّطة ${tP(w.mix)}. الحماية تنفع حين يأتي الهبوط فجأة والعقود رخيصة. أما الهبوط البطيء فلا تنفع فيه كثيراً.`,`In the worst month the index moved ${tP(w.spy)} and the hedged portfolio ${tP(w.mix)}. The protection helps when the fall is sudden and contracts are cheap. In a slow decline it helps little.`,`Le pire mois, l’indice a fait ${tP(w.spy)} et le portefeuille couvert ${tP(w.mix)}. La protection aide quand la chute est soudaine et les contrats bon marché. Dans une baisse lente, elle aide peu.`);
  H('الحدود','Limits','Limites'); X(r.warnings.map(swWarn).join(' '));
}

// ═══ قائمة المراقبة والتنبيهات ═══
const swSnap=d=>({status:d.status,roic:d.roic,f:d.faustmann,at:new Date().toISOString()});
function swCheckWatch(list){
  const w=watchSet(), a=LS.get('swan_alerts',[]);
  for(const d of list){
    const e=w[d.sym]; if(!e)continue; const was=e.last?.status;
    if(was&&was!==d.status&&d.status!=='unranked'&&was!=='unranked'&&(was==='pick'||d.status==='pick'))a.unshift({sym:d.sym,k:d.status==='pick'?'in':'out',at:new Date().toISOString(),seen:false});
    e.last=swSnap(d);
  }
  LS.set('swan_watch',w); LS.set('swan_alerts',a.slice(0,50)); renderAlertPanel();
}
function swAlertPanel(){
  const w=watchSet(), a=LS.get('swan_alerts',[]), due=swJr().puts.filter(p=>swPutState(p)!=='hold').length, un=a.filter(x=>!x.seen).length+due, b=$t('alertCount');
  b.hidden=!un; b.textContent=un;
  const t=iso=>iso?new Date(iso).toLocaleString(LOC(),{dateStyle:'short',timeStyle:'short'}):'—';
  $t('watchList').innerHTML=Object.entries(w).map(([s,e])=>`<li><span><b>${esc(s)}</b> · ${e.last?SW_STATUS[e.last.status][2]():'—'}<br><small>${T('آخر فحص','Last check','Dernier contrôle')} ${t(e.last?.at)}</small></span><button class="link-btn" onclick="toggleAlerts(false);swSelect('${esc(s)}')">${T('فتح','Open','Ouvrir')}</button></li>`).join('')||`<li class="empty">${T('أضف سهماً بالنجمة ☆ بجانب اسمه','Add a stock with the ☆ next to its name','Ajoutez une action avec ☆ à côté de son nom')}</li>`;
  $t('alertList').innerHTML=(due?`<li data-kind="near"><span><b>SPY</b>: ${T('حان تجديد عقود الحماية','Protection contracts are due for a roll','Contrats de protection à renouveler')}</span></li>`:'')+a.map(x=>`<li data-kind="${x.k==='in'?'cross':'lost'}"><span><b>${esc(x.sym)}</b>: ${x.k==='in'?T('صارت مختارة','Now a pick','Désormais retenue'):T('لم تعد مختارة','No longer a pick','N’est plus retenue')}<br><small>${t(x.at)}</small></span></li>`).join('')||`<li class="empty">${T('لا تنبيهات بعد','No alerts yet','Aucune alerte')}</li>`;
}
