// ═══════════════════════════════════════════════════════
// واجهة نظام السلاحف
// البوابات السبع نفسها، لكن بمنطق السلاحف: الكسر وN والوحدات والوقف المتحرك.
// لكل بوابة حاوية .tt-host مستقلة، فتبقى عناصر مينرفيني كما هي.
// النصوص بثلاث لغات في مكانها عبر T(عربي، إنجليزي، فرنسي).
// ═══════════════════════════════════════════════════════
const TT={data:null,list:[],filter:'all',sort:'rank',tab:'chart',days:65,sys:null,scanning:false,scanMsg:null,scanErr:null,
  abort:null,scanned:null,mini:null,mon:{},bt:(()=>{try{return JSON.parse(localStorage.getItem('turtle_bt_last'));}catch(e){return null;}})(),
  btMsg:'',btBusy:false,charts:{},rep:{},msg:{},swaps:null};
const T=(ar,en,fr)=>I18N.lang==='en'?en:I18N.lang==='fr'?fr:ar;
const $t=id=>document.getElementById(id);
const B=x=>`<bdi dir="ltr">${x}</bdi>`;
const tN=(v,k=1)=>Number.isFinite(v)?(+v).toFixed(k).replace(/\.0+$/,''):'—';
const tR=v=>Number.isFinite(v)?(v>=0?'+':'−')+Math.abs(v).toFixed(2)+'R':'—';
const tP=(v,k=1)=>Number.isFinite(v)?(v>=0?'+':'−')+Math.abs(v).toFixed(k)+'%':'—';
const tCol=v=>v>=0?'up':'dn';
const tPv=(l,v,s,hl,term)=>`<div class="pv${hl?' hl':''}"><span>${l}${term?tTip(term):''}</span><strong>${B(v)}</strong>${s?`<small>${s}</small>`:''}</div>`;
const tCard=(title,body,cls='',extra='')=>`<div class="card ${cls}"><div class="card-hdr"><span class="card-title">${title}</span>${extra}</div><div class="card-body">${body}</div></div>`;
const tLi=(k,t,s)=>`<li class="${k}"><span>${t}${s?`<br><small>${s}</small>`:''}</span></li>`;
const tHead=a=>`<thead><tr>${a.map(x=>`<th>${x}</th>`).join('')}</tr></thead>`;
const tTable=(head,rows)=>`<div class="jr-scroll"><table class="jr-tbl">${tHead(head)}<tbody>${rows}</tbody></table></div>`;
const tTip=k=>`<button type="button" class="tip" data-term="${k}" onclick="event.preventDefault();event.stopPropagation();openGloss('${k}')" title="${esc(TT_GLOSS[k][I18N.lang]?.[0]||'')}">${T('؟','?','?')}</button>`;
const tDir=d=>d>0?T('شراء','Long','Achat'):T('بيع على المكشوف','Short','Vente à découvert');
const tSys=k=>k===1?T('النظام الأول (20 يوماً)','System 1 (20 days)','Système 1 (20 jours)'):T('النظام الثاني (55 يوماً)','System 2 (55 days)','Système 2 (55 jours)');
const tSince=(n,ar,en,fr)=>n?T(`${ar} منذ ${n} جلسة`,`${en} for ${n} session${n>1?'s':''}`,`${fr} depuis ${n} séance${n>1?'s':''}`):T(`${ar} منذ آخر جلسة`,`${en} since the last session`,`${fr} depuis la dernière séance`);
const tDays=n=>n<=10?`${n} أيام`:`${n} يوماً`;
const tLvl=(d,n)=>d>0?T(`قمة ${tDays(n)}`,`${n}-day high`,`plus haut de ${n} jours`):T(`قاع ${tDays(n)}`,`${n}-day low`,`plus bas de ${n} jours`);

const TT_STATUS={
  signal:['#63e4a6','rgba(0,195,100,.15)',()=>T('إشارة اليوم','Signal today','Signal du jour')],
  near:['#f6a609','rgba(246,166,9,.15)',()=>T('قريب من الكسر','Near breakout','Proche de la cassure')],
  trend:['#7fb4f5','rgba(44,123,229,.18)',()=>T('اتجاه قائم','Trend running','Tendance en cours')],
  watch:['#8899bb','rgba(44,123,229,.12)',()=>T('للمراقبة','Watch','À surveiller')],
  none:['#8899bb','rgba(44,123,229,.08)',()=>T('لا شيء الآن','Nothing now','Rien pour l’instant')],
};

const TT_GLOSS={
  n:{ar:['N (الحركة اليومية المعتادة)','كم يتحرك السهم في اليوم عادةً. نحسبه من متوسط حركة آخر 20 يوماً، ومنها القفزات بين يوم ويوم. كل شيء عند السلاحف يُقاس به: الوقف والتعزيز وحجم الصفقة.'],
    en:['N (usual daily move)','How far the stock usually moves in a day: the average over the last 20 days, overnight gaps included. The Turtles measured everything with it: stop, adds and position size.'],
    fr:['N (mouvement quotidien habituel)','De combien l’action bouge d’habitude en un jour : la moyenne des 20 derniers jours, écarts d’ouverture compris. Les Tortues mesuraient tout avec : stop, renforcements et taille.']},
  breakout:{ar:['الكسر','أن يتجاوز السعر أعلى سعر في آخر 20 أو 55 يوماً، أو ينزل تحت أدناه. يكفي أن يحدث أثناء الجلسة، ولا ننتظر الإغلاق.'],
    en:['Breakout','The price goes above its highest price of the last 20 or 55 days, or below its lowest. It counts during the session; there is no wait for the close.'],
    fr:['Cassure','Le prix dépasse son plus haut des 20 ou 55 derniers jours, ou passe sous son plus bas. Cela compte en séance ; on n’attend pas la clôture.']},
  s1:{ar:['النظام الأول','النظام السريع. ندخل عند كسر 20 يوماً، ونخرج عند كسر 10 أيام في الاتجاه المعاكس.'],
    en:['System 1','The fast system. Enter on a 20-day breakout, exit on a 10-day breakout the other way.'],
    fr:['Système 1','Le système rapide. Entrée sur une cassure de 20 jours, sortie sur une cassure de 10 jours dans l’autre sens.']},
  s2:{ar:['النظام الثاني','النظام الأبطأ. ندخل عند كسر 55 يوماً، ونخرج عند كسر 20 يوماً في الاتجاه المعاكس. ونأخذ كل إشاراته.'],
    en:['System 2','The slower system. Enter on a 55-day breakout, exit on a 20-day breakout the other way. Every signal is taken.'],
    fr:['Système 2','Le système plus lent. Entrée sur une cassure de 55 jours, sortie sur une cassure de 20 jours dans l’autre sens. Tous les signaux sont pris.']},
  filter:{ar:['مرشّح النظام الأول','إذا ربحت إشارة الـ20 يوماً السابقة نتجاهل الإشارة التالية. فإن استمر الصعود ندخل عند كسر 55 يوماً، حتى لا يفوتنا الاتجاه الكبير.'],
    en:['System 1 filter','If the previous 20-day signal made money, skip the next one. If the move goes on, enter at the 55-day breakout so the big trend is not missed.'],
    fr:['Filtre du système 1','Si le signal de 20 jours précédent a été gagnant, on ignore le suivant. Si le mouvement continue, on entre à la cassure de 55 jours pour ne pas rater la grande tendance.']},
  stop:{ar:['وقف 2N','نخرج إذا تحرك السعر ضدنا ضعف حركته اليومية المعتادة. هذه المسافة هي خسارة الوحدة الواحدة، ونسميها 1R.'],
    en:['2N stop','Get out if the price moves against you by twice its usual daily move. That distance is the loss on one unit; we call it 1R.'],
    fr:['Stop 2N','On sort si le prix va contre nous de deux fois son mouvement quotidien habituel. Cette distance est la perte d’une unité ; on l’appelle 1R.']},
  unit:{ar:['الوحدة','عدد الأسهم الذي يجعل خسارتك عند الوقف نسبة ثابتة من رأس المال، وهي 2% في الكتاب. السهم الهادئ يأخذ أسهماً أكثر، والمتقلب أقل.'],
    en:['Unit','The number of shares that makes your loss at the stop a fixed share of capital, 2% in the book. A calm stock gets more shares, a wild one fewer.'],
    fr:['Unité','Le nombre d’actions qui fixe votre perte au stop à une part constante du capital, 2 % dans le livre. Une action calme en reçoit plus, une action agitée moins.']},
  add:{ar:['التعزيز','إضافة وحدة جديدة كلما تحرك السعر 1N لصالحك، حتى 5 وحدات. ومع كل إضافة يتحرك وقف الوحدات كلها.'],
    en:['Pyramiding','Adding a new unit each time the price moves 1N your way, up to 5 units. With each add, the stop of all units moves too.'],
    fr:['Renforcement','Ajouter une unité chaque fois que le prix avance de 1N en votre faveur, jusqu’à 5 unités. À chaque ajout, le stop de toutes les unités suit.']},
  r:{ar:['R','وحدة قياس النتيجة. 1R هي خسارة وحدة واحدة عند وقف 2N. فربح 3R يعني ثلاثة أضعاف ما خاطرت به.'],
    en:['R','A yardstick for results. 1R is the loss of one unit at the 2N stop. A 3R gain is three times what you risked.'],
    fr:['R','Une unité de mesure des résultats. 1R est la perte d’une unité au stop 2N. Un gain de 3R vaut trois fois le risque pris.']},
  short:{ar:['البيع على المكشوف','أن تبيع سهماً تستعيره، ثم تشتريه لاحقاً. تربح إذا هبط السعر وتخسر إذا صعد. يحتاج حساباً بالهامش، وخسارته قد تكون كبيرة.'],
    en:['Short selling','Selling a borrowed stock and buying it back later. You gain if the price falls and lose if it rises. It needs a margin account and losses can be large.'],
    fr:['Vente à découvert','Vendre une action empruntée puis la racheter plus tard. On gagne si le prix baisse, on perd s’il monte. Il faut un compte sur marge et les pertes peuvent être fortes.']},
  exp:{ar:['العائد المتوقع','ما تربحه أو تخسره في الصفقة الواحدة في المتوسط، بعد صفقات كثيرة. السلاحف تخسر أكثر صفقاتها، وتعوّضها صفقات قليلة كبيرة.'],
    en:['Expectancy','What you make or lose per trade on average over many trades. The Turtles lost most trades and lived off a few big ones.'],
    fr:['Espérance','Ce que vous gagnez ou perdez en moyenne par trade, sur un grand nombre. Les Tortues perdaient la plupart des trades et vivaient de quelques très gros gains.']},
  dd:{ar:['التراجع','المسافة بين أعلى قيمة بلغها حسابك وقيمته الآن. كل تراجع 10% يخفّض مخاطرة الوحدة بمقدار الخُمس.'],
    en:['Drawdown','The gap between the highest value your account reached and its value now. Every 10% of drawdown cuts unit risk by a fifth.'],
    fr:['Repli','L’écart entre le plus haut atteint par votre compte et sa valeur actuelle. Chaque repli de 10 % réduit d’un cinquième le risque par unité.']},
  basso:{ar:['توم باسو','مدير أموال يتبع الاتجاه، وليس من السلاحف. نعرض أفكاره عن حجم الصفقة فحصاً إضافياً، ولا نخلطها بقواعد السلاحف.'],
    en:['Tom Basso','A trend-following money manager, not a Turtle. His sizing ideas are shown as an extra check, kept apart from the Turtle rules.'],
    fr:['Tom Basso','Un gérant suiveur de tendance, qui n’était pas une Tortue. Ses idées sur la taille servent de contrôle en plus, séparées des règles des Tortues.']},
};
// قاموس وضع السلاحف: مصطلحاته، ومعها المصطلحات المشتركة في بوابة التنبؤ
const ttGloss=()=>({...TT_GLOSS,...Object.fromEntries(['prob','horizon','volume','agents','balance'].filter(k=>GLOSS[k]).map(k=>[k,GLOSS[k]]))});

// ═══ الإعدادات والحساب ═══
const TT_MAX_UNITS=5, TT_TOTAL_CAP=12;
const tSet=()=>({eq:5000,peak:5000,risk:2,lev:1,short:false,...LS.get('turtle_set',{})});
function tSetSave(p){
  const s={...tSet(),...p};
  if(s.eq>s.peak)s.peak=s.eq;
  LS.set('turtle_set',s); return s;
}
// كل تراجع 10% من القمة يخفّض المخاطرة 20%: مثل drawdown_risk في الخادم
const tDrop=s=>s.peak>0&&s.eq<s.peak?Math.floor((1-s.eq/s.peak)*10+1e-9):0;
const tRisk=s=>s.risk*Math.pow(.8,tDrop(s));
const tShort=()=>tSet().short;

function tJr(){const j=LS.get('turtle_journal',{});return {open:j.open||[],closed:j.closed||[]};}
function tJrSave(j){LS.set('turtle_journal',j);TT.mon={};}
const tPos=p=>{const sh=p.units.reduce((a,u)=>a+u.shares,0);return {sh,avg:p.units.reduce((a,u)=>a+u.shares*u.price,0)/sh};};
const tGross=()=>tJr().open.reduce((a,p)=>{const x=tPos(p);return a+x.sh*x.avg;},0);

// حجم الوحدة: المخاطرة ÷ 2N، ثم سقف المال المتاح
function tUnit(price,n,s=tSet()){
  const risk=tRisk(s), raw=Math.floor(s.eq*risk/100/(2*n)+1e-9);
  const room=Math.floor(Math.max(0,s.eq*s.lev-tGross())/price+1e-9);
  return {risk,raw,shares:Math.min(raw,room),capped:room<raw};
}
// سلّم التعزيز: مثل ladder في الخادم، لكن من السعر الذي يدخله المستخدم
const tLadder=(entry,n,d)=>Array.from({length:TT_MAX_UNITS},(_,k)=>{
  const price=entry+d*k*n, stop=price-d*2*n;
  let r=0; for(let j=0;j<=k;j++)r+=d*(entry+d*j*n-stop)/(2*n);
  return {unit:k+1,price,stop,r};});

// خطة السهم حسب النظام المختار
function tPlan(d){
  const k=TT.sys||d.system, side=d['s'+k], dir=d.dir, open=side.open&&side.open.dir===dir?side.open:null;
  const level=dir>0?side.long_level:side.short_level;
  const entry=open?d.cur:level, managed=open?.managed||k;
  return {k,side,dir,open,level,entry,managed,stop:entry-dir*2*d.n,
    today:!!open&&open.entry_date===d.last_date, dist:dir*(level-d.cur)/d.n,
    exit:dir>0?d['s'+managed].exit_long:d['s'+managed].exit_short,
    far:dir>0?d.s2.long_level:d.s2.short_level,
    liquid:d.checks.find(c=>c.key==='liquid').pass, blocked:k===1&&!open&&side.blocked};
}
function tDecision(d,p=tPlan(d)){
  const len=p.managed===2?55:20;
  if(!p.liquid)return {kind:'no',ico:'⛔',t:T('استبعاد: التداول قليل','Skip: thinly traded','À écarter : trop peu échangée'),
    s:T('السلاحف تتداول الأسواق النشطة فقط. متوسط تداول هذا السهم أقل من 20 مليون دولار يومياً.','The Turtles only traded active markets. This stock trades under $20M a day on average.','Les Tortues ne traitaient que des marchés actifs. Cette action échange moins de 20 M$ par jour en moyenne.')};
  if(p.today)return {kind:'go',ico:'✅',t:T('إشارة دخول اليوم','Entry signal today','Signal d’entrée aujourd’hui'),
    s:T(`كسر السعر ${tLvl(p.dir,len)} في آخر جلسة. القاعدة: ادخل بوحدة واحدة، وضع الوقف فوراً.`,`The price broke its ${tLvl(p.dir,len)} in the last session. The rule: enter one unit and set the stop at once.`,`Le prix a franchi son ${tLvl(p.dir,len)} à la dernière séance. La règle : entrer avec une unité et poser le stop aussitôt.`)};
  if(p.open)return {kind:'wait',ico:'➡️',t:T('اتجاه قائم: الدخول الآن متأخر','Trend already running: entry is late','Tendance déjà en cours : entrée tardive'),
    s:T(`بدأت الإشارة في ${B(p.open.entry_date)} عند ${B(usd(p.open.entry))}. قاعدة السلاحف تسمح بالدخول المتأخر بوحدة واحدة، ووقفها 2N من سعرك أنت.`,`The signal came on ${p.open.entry_date} at ${usd(p.open.entry)}. The Turtle rule allows a late entry with one unit, with a 2N stop from your own price.`,`Le signal date du ${p.open.entry_date} à ${usd(p.open.entry)}. La règle des Tortues autorise une entrée tardive d’une unité, avec un stop à 2N de votre prix.`)};
  if(p.blocked)return {kind:'no',ico:'⏭️',t:T('تجاهل كسر 20 يوماً هذه المرة','Skip the 20-day breakout this time','Ignorer la cassure de 20 jours cette fois'),
    s:T(`الإشارة السابقة ربحت، فيمنعنا المرشّح من التالية. ادخل فقط إذا بلغ السعر ${B(usd(p.far))}، وهو ${tLvl(p.dir,55)}.`,`The previous signal won, so the filter skips the next one. Enter only at ${usd(p.far)}, the ${tLvl(p.dir,55)}.`,`Le signal précédent a gagné : le filtre écarte le suivant. N’entrez qu’à ${usd(p.far)}, le ${tLvl(p.dir,55)}.`)};
  return {kind:'wait',ico:'⏳',t:T('انتظر الكسر','Wait for the breakout','Attendre la cassure'),
    s:T(`لا دخول قبل أن يبلغ السعر ${B(usd(p.level))}. تفصله عنه ${B(tN(p.dist)+'N')}، أي ${B(tN(p.dist))} من حركة يوم معتاد.`,`No entry before the price reaches ${usd(p.level)}. It is ${tN(p.dist)}N away, or ${tN(p.dist)} usual daily moves.`,`Pas d’entrée avant ${usd(p.level)}. Il reste ${tN(p.dist)}N, soit ${tN(p.dist)} mouvements quotidiens habituels.`)};
}

// ═══ التبديل بين النظامين ═══
function ttInit(){
  for(const g of ['scanner','analysis','forecast','trade','monitor','market','learn']){
    const h=document.createElement('div'); h.className='tt-host'; h.id='tt-'+g; h.setAttribute('data-no-i18n','');
    $t('gate-'+g).append(h);
  }
  const hdr=document.createElement('div'); hdr.className='stock-hdr tt-hdr'; hdr.id='ttHdr'; hdr.setAttribute('data-no-i18n','');
  $t('stockHdr').after(hdr);
}
function sysStart(){const s=localStorage.getItem('sepa_system'); if(s==='turtle'||s==='swan')sysSwitch(s);}
function sysSwitch(to){
  const from=sysName();
  if(to===from)return;
  if(scanRunning||TT.scanning||SW.scanning||$t('aiBtn').disabled||$t('aiResumeBtn').disabled){
    _alert(T('انتظر حتى ينتهي المسح أو التنبؤ الجاري، ثم بدّل النظام.','Wait for the running scan or forecast to finish, then switch.','Attendez la fin du scan ou de la prévision en cours, puis changez de système.'));return;}
  localStorage.setItem('sepa_system',to);
  const sym=currentData?.sym;
  if(from==='minervini')TT.mini=currentData;
  document.body.classList.toggle('sys-turtle',to==='turtle');
  document.body.classList.toggle('sys-swan',to==='swan');
  document.querySelectorAll('.sys-btn').forEach(b=>{const x=b.dataset.sys===to;b.classList.toggle('on',x);b.setAttribute('aria-pressed',x);});
  if(to!=='swan'&&!LISTS[activeList])setList('sp100');   // القائمة الواسعة خاصة بالبجعات
  toggleAlerts(false);
  const form=$t('forecastForm');
  form.dataset.symbol=''; $t('aiResult').replaceChildren(); agentsLive=false;
  const rb=$t('aiResumeBtn'); rb.style.display=(rb.dataset.runId||rb.dataset.jobId)&&(rb.dataset.sys||'')===ttSys()?'':'none';
  sysSwap(to==='swan'?swSwapList():to==='turtle'?ttSwapList():null);
  currentData=null; document.body.classList.remove('has-stock');
  if(to==='turtle'){
    ttTiles();
    if(TT.data&&(!sym||TT.data.sym===sym))ttShow(TT.data,true);
    else if(sym)ttSelect(sym);
  }else if(to==='swan'){
    swEnter(sym);
  }else{
    form.elements.rule.value='close';
    $t('tileScanned').textContent=scanResults.length?new Set(LISTS[activeList]).size:'—';
    $t('tileCand').textContent=scanResults.length?scanResults.filter(d=>d.qualified).length:'—';
    $t('sb1').textContent='مسح: '+(scanResults.length||'—');
    $t('sb2').textContent='مؤهل 8/8: '+(scanResults.length?scanResults.filter(d=>d.qualified).length:'—');
    if(TT.mini&&(!sym||TT.mini.sym===sym)){selectedSym=TT.mini.sym;currentData=TT.mini;showDetail(TT.mini);}
    else if(sym)selectStock(sym);
    if(scanResults.length)renderList();
  }
  setGate(currentGate); renderAlertPanel();
}
// كلمات مشتركة في الرأس وبوابة التنبؤ: نبدّل نصها ثم نعيد الأصل العربي
function ttSwapList(){
  const s=TT.data?.dir<0, q=x=>document.querySelector(x), opt=v=>q(`#forecastForm [name=rule] option[value=${v}]`);
  return [
    [q('.logo-sub'),T('السلاحف · الكسر · N · الوحدات','Turtles · Breakout · N · Units','Tortues · Cassure · N · Unités')],
    [$t('tileCand').previousElementSibling,T('إشارات اليوم','Signals today','Signaux du jour')],
    [q('.gate-btn[data-gate=market]').lastChild,T('المحفظة والمخاطرة','Portfolio & risk','Portefeuille et risque')],
    [q('.fc-hero .card-title'),s?T('📅 متى قد يكسر السهم القاع؟','📅 When might the low break?','📅 Quand le plus bas pourrait-il céder ?'):T('📅 متى قد يحدث الكسر؟','📅 When might the breakout come?','📅 Quand la cassure pourrait-elle venir ?')],
    [q('#forecastForm label').firstChild,T('مستوى الكسر ($)','Breakout level ($)','Niveau de cassure ($)')],
    [q('#forecastForm [name=rule]').parentElement.firstChild,T('متى نعدّه كسراً؟','What counts as a breakout?','Qu’est-ce qui compte comme cassure ?')],
    [opt('touch'),T('ملامسة المستوى أثناء الجلسة (قاعدة السلاحف)','Touching the level during the session (Turtle rule)','Contact du niveau en séance (règle des Tortues)')],
    [opt('close'),s?T('إغلاق يومي تحت المستوى','Daily close below the level','Clôture sous le niveau'):T('إغلاق يومي فوق المستوى','Daily close above the level','Clôture au-dessus du niveau')],
    [opt('two_closes'),s?T('إغلاق جلستين متتاليتين تحته','Two closes in a row below it','Deux clôtures de suite en dessous'):T('إغلاق جلستين متتاليتين فوقه','Two closes in a row above it','Deux clôtures de suite au-dessus')],
    [q('.fc-best-lbl').firstChild,T('الفترة الأرجح للكسر','Most likely window for the breakout','Période la plus probable de la cassure')],
    [q('.fc-two .sub-h').firstChild,T('متى قد يحدث الكسر؟ الفرصة حسب المدة','When might it break out? Chance by horizon','Quand la cassure ? Probabilité selon la durée')],
    [$t('fcSuccess').previousElementSibling.firstChild,s?T('فرصة استمرار الهبوط بعد الكسر','Chance the fall continues after the breakout','Probabilité que la baisse continue après la cassure'):T('فرصة استمرار الصعود بعد الكسر','Chance the rise continues after the breakout','Probabilité que la hausse continue après la cassure')],
    [q('.factors .up').firstChild,T('↑ ما قد يعجّل بالكسر','↑ What may speed up the breakout','↑ Ce qui peut accélérer la cassure')],
    [q('.factors .down').firstChild,T('↓ ما قد يؤخّر الكسر','↓ What may delay the breakout','↓ Ce qui peut retarder la cassure')],
  ];
}
// list: كلمات النظام المختار، أو null لإعادة الأصل. القوائم كلها على العناصر نفسها وبالترتيب نفسه
function sysSwap(list){
  const nodes=ttSwapList().map(([n])=>n);
  if(!TT.swaps)TT.swaps=nodes.map(n=>{const t=n.nodeType===3?n:n.firstChild;return t?.__ar??t?.nodeValue??'';});
  nodes.forEach((n,i)=>{n.textContent=list?list[i][1]:TT.swaps[i];});
}
function ttTiles(){
  const sig=TT.scanned?TT.list.filter(d=>d.status==='signal').length:'—';
  $t('tileScanned').textContent=TT.scanned??'—'; $t('tileCand').textContent=sig;
  $t('sb1').textContent=T('مسح: ','Scan: ','Scan : ')+(TT.scanned?TT.list.length:'—');
  $t('sb2').textContent=T('إشارات اليوم: ','Signals today: ','Signaux du jour : ')+sig;
}
// تغيّرت اللغة
function ttLang(){sysSwap(ttSwapList());ttTiles();ttHeader();ttRender();updateForecastQuestion();renderAlertPanel();}

// ═══ جلب البيانات واختيار السهم ═══
async function ttFetch(sym){
  const r=await fetch(`/api/analyze/${encodeURIComponent(sym)}?system=turtle${tShort()?'&short=1':''}`);
  const a=await r.json().catch(()=>({error:'HTTP '+r.status}));
  if(!r.ok||a.error)throw new Error(a.error||'HTTP '+r.status);
  return a;
}
async function ttSelect(sym){
  let d=TT.list.find(x=>x.sym===sym&&x.allow_short===tShort());
  if(!d){
    TT.scanMsg=T(`جارٍ تحليل ${sym}`,`Analysing ${sym}`,`Analyse de ${sym}`); ttScanStatus();
    try{d=await ttFetch(sym);}
    catch(e){if(ttOn())_alert(T(`تعذّر تحليل ${sym}: `,`Could not analyse ${sym}: `,`Analyse impossible pour ${sym} : `)+i18nT(e.message));return;}
    finally{TT.scanMsg=null;ttScanStatus();}
    if(!ttOn())return;
    ttCheckWatch([d]);
  }
  ttShow(d);
}
function ttShow(d,silent){
  d.lastDate=d.last_date;
  if(TT.data?.sym!==d.sym){TT.sys=null;TT.msg={};}
  TT.data=currentData=d; selectedSym=d.sym;
  document.body.classList.add('has-stock');
  const form=$t('forecastForm');
  if(form.dataset.symbol!==d.sym||form.dataset.dir!==String(d.dir)){
    form.dataset.symbol=d.sym; form.dataset.dir=d.dir;
    form.elements.pivot.value=d.fc_level; form.elements.rule.value='touch';
    $t('aiResult').replaceChildren(); agentsLive=false;
  }
  sysSwap(ttSwapList()); ttTiles(); updateForecastQuestion(); ttHeader();
  $t('sbDate').textContent=T('بيانات حتى: ','Data through: ','Données au : ')+d.last_date;
  if(silent)return;
  ttRender();
  if(currentGate==='scanner'&&window.matchMedia('(max-width:860px)').matches)$t('ttDetail')?.scrollIntoView({behavior:'smooth',block:'start'});
}
function ttHeader(){
  const d=TT.data, h=$t('ttHdr'); if(!d){h.innerHTML='';return;}
  const p=tPlan(d), w=!!watchSet()[d.sym];
  const kpi=(l,v,s,c,term)=>`<div class="kpi"><span class="kpi-lbl">${l}${term?tTip(term):''}</span><span class="kpi-val" style="color:${c||'inherit'}">${v}</span>${s?`<span class="kpi-sub">${s}</span>`:''}</div>`;
  const syms=[...new Set([d.sym,...TT.list.map(x=>x.sym)])];
  h.innerHTML=`<div class="sh-id"><div class="sh-logo">${esc(d.sym.slice(0,2))}</div><div>
      <div class="sh-sym-row"><select class="sym-sel" aria-label="${T('السهم المختار','Selected stock','Action choisie')}" onchange="ttSelect(this.value)">${syms.map(s=>`<option${s===d.sym?' selected':''}>${esc(s)}</option>`).join('')}</select>
      <button class="star-btn" onclick="toggleWatch()" aria-label="${T('قائمة المراقبة','Watchlist','Liste de suivi')}">${w?'★':'☆'}</button></div>
      <div class="sh-name">${TT_STATUS[d.status][2]()} · ${tDir(d.dir)} · ${B(d.last_date)}</div></div></div>
    <div class="kpi-strip">${
      kpi(T('السعر الحالي','Price now','Prix actuel'),usd(d.cur),`<span style="color:${d.change_1y>=0?'#00954e':'var(--red)'}">${B(tP(d.change_1y))} ${T('سنوي','1 year','sur 1 an')}</span>`)+
      kpi(p.open?T('سعر الإشارة','Signal price','Prix du signal'):T('مستوى الدخول','Entry level','Niveau d’entrée'),usd(p.open?p.open.entry:p.level),tSys(p.k),'var(--amber)','breakout')+
      (p.open?kpi(T('منذ الإشارة','Since signal','Depuis le signal'),tR(p.open.r),p.open.days?T(`${p.open.days} جلسة`,`${p.open.days} sessions`,`${p.open.days} séances`):T('آخر جلسة','Last session','Dernière séance'),'','r')
        :kpi(T('المسافة إلى الكسر','Distance to breakout','Distance à la cassure'),tN(p.dist)+'N','','','n'))+
      kpi(p.open?T('الوقف إن دخلت الآن','Stop if you enter now','Stop si entrée maintenant'):T('وقف الخسارة','Stop','Stop'),usd(p.stop),B(tP(-200*d.n/p.entry)),'var(--red)','stop')+
      kpi('N',usd(d.n),T(`${B(tN(d.n_pct)+'%')} من السعر`,`${tN(d.n_pct)}% of price`,`${tN(d.n_pct)} % du prix`),'','n')}</div>`;
}

// ═══ العرض ═══
function ttRender(){
  ({scanner:ttScanner,analysis:ttAnalysis,forecast:ttForecast,trade:ttTrade,monitor:ttMonitor,market:ttPortfolio,learn:ttLearn}[currentGate])();
}
const ttNoStock=()=>`<div class="gate-empty">${T('اختر سهماً من الماسح أو اكتب رمزه في خانة البحث.','Pick a stock in the scanner or type its symbol in the search box.','Choisissez une action dans le scanner ou tapez son symbole dans la recherche.')}</div>`;
const ttPick=(k,after)=>[1,2].map(x=>`<button class="per-btn${k===x?' on':''}" onclick="TT.sys=${x};TT.msg.price=undefined;ttRender();ttHeader()">${tSys(x)}</button>`).join('')+(after||'');

// ─── 1. الماسح ───
function ttScanner(){
  const s=tSet(), chip=(id,t)=>`<button class="fc${TT.filter===id?' on':''}" onclick="TT.filter='${id}';ttScanner()">${t}</button>`;
  const lists=[['sp100','S&P 100'],['nasdaq50','Nasdaq 50'],['leaders30','Leaders 30']];
  const sorts=[['rank',T('الإشارات أولاً ثم الأقرب','Signals first, then nearest','Signaux d’abord, puis les plus proches')],['dist',T('الأقرب إلى الكسر','Nearest to breakout','Plus proches de la cassure')],['calm',T('الأهدأ حركةً (N أصغر)','Calmest (smallest N)','Plus calmes (N le plus petit)')],['fc',T('أعلى احتمال كسر (إن حُسب)','Highest breakout chance (if run)','Plus forte probabilité (si calculée)')],['chg',T('أعلى أداء سنوي','Best 1-year performance','Meilleure performance sur 1 an')]];
  $t('tt-scanner').innerHTML=`<div class="scan-grid">
    <aside class="sidebar">
      <div class="sb-hdr"><div><div class="sb-title">${T('الفرص حسب قواعد السلاحف','Opportunities by the Turtle rules','Occasions selon les règles des Tortues')}</div>
        <div class="sb-sub">${T('إشارات اليوم أولاً، ثم الأقرب إلى الكسر','Today’s signals first, then the nearest to a breakout','Signaux du jour d’abord, puis les plus proches d’une cassure')}</div></div>
        <span class="sb-count">${TT.scanned?T(`${TT.list.length} سهم`,`${TT.list.length} stocks`,`${TT.list.length} actions`):T('لم يبدأ','Not started','Pas lancé')}</span></div>
      <div class="sb-run">
        <button class="scan-btn scan-big" onclick="ttScan()" ${TT.scanning?'disabled':''}>▶ ${T('تشغيل الماسح','Run the scanner','Lancer le scanner')}</button>
        <div class="list-tabs">${lists.map(([k,t])=>`<button class="lt${activeList===k?' on':''}" onclick="setList('${k}');ttScanner()">${t}</button>`).join('')}</div>
        <div class="list-tabs tt-side">${[[false,T('شراء فقط','Long only','Achat seul')],[true,T('شراء وبيع على المكشوف','Long and short','Achat et découvert')]].map(([v,t])=>
          `<button class="lt${s.short===v?' on':''}" onclick="ttSetShort(${v})" ${TT.scanning?'disabled':''}>${t}</button>`).join('')}</div>
        <button class="stop-btn" style="display:${TT.scanning?'block':'none'}" onclick="TT.abort?.abort('user')">⏹ ${T('إيقاف','Stop','Arrêter')}</button>
        <div class="prog-txt" id="ttScanMsg" aria-live="polite"></div>
      </div>
      <div class="sb-tools"><div class="filter-row">${chip('all',T('الكل','All','Tout'))+chip('signal',T('إشارات اليوم','Today’s signals','Signaux du jour'))+chip('near',T('قريب من الكسر','Near breakout','Proches'))+chip('trend',T('اتجاه قائم','Trend running','Tendance'))+chip('star','★ '+T('المراقبة','Watchlist','Suivi'))}</div>
        <label class="sort-row">${T('ترتيب','Sort','Tri')} <select onchange="TT.sort=this.value;ttRows()">${sorts.map(([k,t])=>`<option value="${k}"${TT.sort===k?' selected':''}>${t}</option>`).join('')}</select></label></div>
      <div class="slist" id="ttRows"></div>
      <div class="sb-legend">${['signal','near','trend'].map(k=>`<span><i style="background:${TT_STATUS[k][0]}"></i>${TT_STATUS[k][2]()}</span>`).join('')}</div>
    </aside>
    <div class="scan-detail" id="ttDetail"></div></div>`;
  ttScanStatus(); ttRows(); ttSummary();
}
function ttScanStatus(){const e=$t('ttScanMsg');if(e)e.textContent=TT.scanMsg?'⏳ '+TT.scanMsg:'';}
function ttSetShort(v){
  if(tShort()===v)return;
  tSetSave({short:v}); TT.list=[]; TT.scanned=null; ttTiles(); ttScanner();
  if(TT.data)ttSelect(TT.data.sym);
}
async function ttScan(){
  if(TT.scanning)return;
  Object.assign(TT,{scanning:true,scanErr:null,list:[],scanned:null,mon:{}});
  const list=activeList, t0=Date.now(); let user=false;
  const say=()=>{const s=Math.round((Date.now()-t0)/1000);TT.scanMsg=T(`جارٍ فحص الأسهم، ${s} ث. قد يحتاج الخادم دقيقة ليستيقظ.`,`Checking stocks, ${s} s. The server may need a minute to wake up.`,`Analyse des actions, ${s} s. Le serveur peut mettre une minute à se réveiller.`);ttScanStatus();};
  say(); const timer=setInterval(say,1000); ttScanner();
  for(let k=1;k<=3&&!user;k++){
    TT.abort=new AbortController(); const sig=TT.abort.signal, kill=setTimeout(()=>TT.abort.abort('timeout'),180000);
    try{
      const r=await fetch(`/api/scan?system=turtle&list=${list}${tShort()?'&short=1':''}`,{signal:sig});
      if(!r.ok)throw new Error('HTTP '+r.status);
      const a=await r.json(); if(!Array.isArray(a))throw new Error('bad reply');
      TT.list=a; TT.scanned=new Set(LISTS[list]).size; TT.scanErr=null; ttCheckWatch(a); break;
    }catch(e){
      user=sig.aborted&&sig.reason==='user';
      TT.scanErr=user?null:sig.aborted?'timeout':e.message;
      if(k<3&&!user)await new Promise(x=>setTimeout(x,4000));
    }finally{clearTimeout(kill);}
  }
  clearInterval(timer); TT.scanning=false; TT.scanMsg=null;
  $t('sb4').textContent=new Date().toLocaleTimeString(LOC());
  ttTiles(); if(currentGate==='scanner')ttScanner(); ttHeader();
}
function ttFiltered(){
  const w=watchSet(), f=TT.filter;
  const a=TT.list.filter(d=>f==='all'||(f==='star'?w[d.sym]:d.status===f));
  const best=d=>Math.max(-1,...fcCurve(d.sym).points.map(p=>p.p));
  const by={dist:(x,y)=>Math.abs(x.dist_n)-Math.abs(y.dist_n),calm:(x,y)=>x.n_pct-y.n_pct,chg:(x,y)=>y.change_1y-x.change_1y,fc:(x,y)=>best(y)-best(x)}[TT.sort];
  return by?a.slice().sort(by):a;
}
function ttRows(){
  const el=$t('ttRows'); if(!el)return;
  const idle=(i,t,s='')=>{el.innerHTML=`<div class="idle"><div class="idle-icon">${i}</div><div class="idle-t">${t}</div><div class="idle-s">${s}</div></div>`;};
  if(TT.scanning)return idle('📡',T('الماسح يعمل','Scanner running','Scanner en cours'));
  if(TT.scanErr)return idle('❌',T('تعذّر المسح','Scan failed','Échec du scan'),esc(TT.scanErr)+'<br>'+T('حاول مرة أخرى بعد قليل.','Try again in a moment.','Réessayez dans un instant.'));
  if(!TT.scanned)return idle('🐢',T('ماسح السلاحف','Turtle scanner','Scanner Tortues'),T('يبحث عن الأسهم التي تكسر قمة 20 أو 55 يوماً، أو تقترب منها.','Looks for stocks breaking their 20-day or 55-day high, or close to it.','Cherche les actions qui franchissent leur plus haut de 20 ou 55 jours, ou s’en approchent.'));
  const rows=ttFiltered(), w=watchSet();
  if(!rows.length)return idle('🔎',T('لا نتائج','No results','Aucun résultat'),TT.list.length?T('جرّب تصفية أخرى.','Try another filter.','Essayez un autre filtre.'):T('لا سهم قريب من الكسر الآن، أو تعذّر جلب الأسعار.','No stock is near a breakout now, or prices could not be loaded.','Aucune action n’est proche d’une cassure, ou les prix n’ont pas pu être chargés.'));
  el.innerHTML=rows.map((d,i)=>{const st=TT_STATUS[d.status], o=d['s'+d.system].open, s=esc(d.sym);
    return `<div class="srow${TT.data?.sym===d.sym?' sel':''}" role="button" tabindex="0" data-sym="${s}" onclick="ttSelect('${s}')" onkeydown="ttKey(event)">
      <span class="srow-rank">${i+1}</span><div class="srow-info">
      <div class="srow-top"><span class="srow-sym">${s}</span>${w[d.sym]?'<span class="srow-star">★</span>':''}<span class="srow-status" style="color:${st[0]};background:${st[1]}">${st[2]()}</span><span class="srow-price">${B(usd(d.cur))}</span></div>
      <div class="srow-meta"><span>${d.dir>0?'▲':'▼'} <b>${tDir(d.dir)}</b></span><span>${T('النظام','System','Système')} <b>${d.system}</b></span>
        ${o&&(d.status==='trend'||d.status==='signal')?`<span>${T('منذ الإشارة','Since signal','Depuis le signal')} <b>${B(tR(o.r))}</b></span>`:`<span>${T('إلى الكسر','To breakout','Avant cassure')} <b>${B(tN(d.dist_n)+'N')}</b></span>`}
        <span>N <b>${B(tN(d.n_pct)+'%')}</b></span></div></div></div>`;}).join('');
}
function ttKey(e){
  const row=e.currentTarget;
  if(e.key==='Enter'||e.key===' '){e.preventDefault();ttSelect(row.dataset.sym);return;}
  if(e.key!=='ArrowDown'&&e.key!=='ArrowUp')return;
  e.preventDefault();
  const sym=(e.key==='ArrowDown'?row.nextElementSibling:row.previousElementSibling)?.dataset.sym;
  if(sym)ttSelect(sym).then(()=>document.querySelector(`#ttRows [data-sym="${CSS.escape(sym)}"]`)?.focus());
}
function ttSummary(){
  const el=$t('ttDetail'), d=TT.data;
  if(!d){
    const st=(n,t,s)=>`<li class="step"><div class="step-n">${n}</div><div class="step-t">${t}</div><div class="step-s">${s}</div></li>`;
    el.innerHTML=`<div class="empty-hero"><div style="font-size:44px">🐢</div><h2>${T('نظام السلاحف: اتبع الاتجاه','The Turtle system: follow the trend','Le système des Tortues : suivre la tendance')}</h2>
      <p>${T('لا رأي هنا ولا أخبار. ندخل حين يكسر السعر قمته، ونخرج بخسارة صغيرة إذا أخطأنا، ونترك الربح يكبر إذا أصبنا. أكثر الصفقات تخسر قليلاً، وصفقات قليلة تربح كثيراً.','No opinions and no news. We enter when the price breaks its high, leave with a small loss when wrong, and let the gain grow when right. Most trades lose a little; a few win a lot.','Ni opinion ni actualité. On entre quand le prix franchit son plus haut, on sort avec une petite perte si l’on a tort, et on laisse courir le gain si l’on a raison. La plupart des trades perdent un peu ; quelques-uns gagnent beaucoup.')}</p>
      <ol class="steps">${st(1,T('الكسر','Breakout','Cassure'),T('20 أو 55 يوماً','20 or 55 days','20 ou 55 jours'))+st(2,T('الوحدة','Unit','Unité'),T('حجم حسب N','Sized by N','Taille selon N'))+st(3,T('التعزيز','Adding','Renforcer'),T('كل 1N لصالحك','Every 1N your way','Tous les 1N gagnés'))+st(4,T('الخروج','Exit','Sortie'),T('وقف 2N أو كسر معاكس','2N stop or opposite breakout','Stop 2N ou cassure inverse'))}</ol></div>`;return;}
  const dec=tDecision(d), p=tPlan(d), last=fcCurve(d.sym).points.at(-1), row=(a,b,c='')=>`<div class="sum-row"><span>${a}</span><b${c}>${b}</b></div>`;
  el.innerHTML=`<div class="sum-grid">
    ${tCard(T('📈 السعر ومستويات الكسر','📈 Price and breakout levels','📈 Prix et niveaux de cassure'),`<div class="mini-chart"><canvas id="ttMini"></canvas></div>`,'',`<button class="link-btn" onclick="setGate('analysis')">${T('التحليل الكامل ←','Full analysis →','Analyse complète →')}</button>`)}
    ${tCard(T('✅ لماذا ظهر هذا السهم؟','✅ Why is this stock listed?','✅ Pourquoi cette action ?'),`<ul class="why-list">${ttChecks(d)}</ul>`)}
    ${tCard(T('🔮 توقيت الكسر','🔮 Breakout timing','🔮 Moment de la cassure'),(last?`<div class="sum-big" style="color:#00954e">${B(last.p+'%')}</div><div>${T(`احتمال الكسر خلال ${last.h} جلسة`,`Chance of a breakout within ${last.h} sessions`,`Probabilité de cassure en ${last.h} séances`)}</div>`
      :`<p class="fine">${T('لم يُشغَّل التنبؤ لهذا السهم بعد. السلاحف أنفسهم لم يتنبؤوا، فهذه أداة إضافية من المنصة.','No forecast has been run for this stock yet. The Turtles themselves did not forecast; this is an extra tool from the platform.','Aucune prévision lancée pour cette action. Les Tortues ne prévoyaient pas ; c’est un outil ajouté par la plateforme.')}</p>`)+`<div class="sum-actions"><button class="ai-run-btn big" onclick="setGate('forecast')">🔮 ${T('إلى التنبؤ','Go to forecast','Aller à la prévision')}</button></div>`)}
    ${tCard(T('🎯 الخطة','🎯 The plan','🎯 Le plan'),`<div class="decision" data-kind="${dec.kind}" style="padding:10px 12px"><span class="d-ico">${dec.ico}</span><div><div class="d-t" style="font-size:var(--detail-heading)">${dec.t}</div></div></div>
      ${row(p.open?T('الدخول بسعر الآن','Entry at today’s price','Entrée au prix actuel'):T('سعر الدخول','Entry price','Prix d’entrée'),usd(p.entry))+row(T('الوقف (2N)','Stop (2N)','Stop (2N)'),usd(p.stop),' style="color:var(--red)"')+row(T('أول تعزيز','First add','Premier renforcement'),usd(p.entry+p.dir*d.n))+row(T('الهدف','Target','Objectif'),T('لا هدف: دع الربح يجري','None: let it run','Aucun : laisser courir'),' style="direction:inherit"')}
      <div class="sum-actions"><button class="trade-btn" onclick="setGate('trade')">🎯 ${T('خطة التداول','Trading plan','Plan de trading')}</button></div>`)}</div>`;
  ttChart('ttMini',d,60,true);
}
function ttChecks(d){
  const C={
    breakout:c=>[c.pass?'':'w',c.pass?T(`كسر ${tLvl(d.dir,c.len)}`,`Broke its ${tLvl(d.dir,c.len)}`,`A franchi son ${tLvl(d.dir,c.len)}`):T(`لم يكسر ${tLvl(d.dir,c.len)} بعد`,`Has not broken its ${tLvl(d.dir,c.len)} yet`,`N’a pas encore franchi son ${tLvl(d.dir,c.len)}`),B(usd(c.level))],
    filter:c=>[c.pass?'':'w',c.pass?T('إشارة 20 يوماً القادمة مسموحة','The next 20-day signal is allowed','Le prochain signal de 20 jours est permis'):T('إشارة 20 يوماً القادمة ممنوعة','The next 20-day signal is skipped','Le prochain signal de 20 jours est écarté'),
      c.pass?T('الإشارة السابقة لم تربح.','The previous signal did not win.','Le signal précédent n’a pas gagné.'):T('لأن الإشارة السابقة ربحت. يبقى كسر 55 يوماً متاحاً.','Because the previous signal won. The 55-day breakout stays open.','Car le signal précédent a gagné. La cassure de 55 jours reste valable.')],
    calm:c=>[c.pass?'':'w',c.pass?T('حركته اليومية أهدأ من المعتاد','Its daily moves are calmer than usual','Ses mouvements sont plus calmes que d’habitude'):T('حركته اليومية أعنف من المعتاد','Its daily moves are wilder than usual','Ses mouvements sont plus agités que d’habitude'),
      T(`${B(tN(c.ratio*100,0)+'%')} من متوسط السنة. يفضّل جيري باركر، أحد السلاحف، الدخول في الهدوء.`,`${tN(c.ratio*100,0)}% of its 1-year average. Jerry Parker, one of the Turtles, prefers calm entries.`,`${tN(c.ratio*100,0)} % de sa moyenne annuelle. Jerry Parker, l’une des Tortues, préfère entrer dans le calme.`)],
    liquid:c=>[c.pass?'':'f',c.pass?T('تداول نشِط','Actively traded','Bien échangée'):T('تداول قليل','Thinly traded','Peu échangée'),T(`نحو ${tN(c.dollar_vol/1e6,0)} مليون دولار يومياً. الحد 20 مليوناً، وهو اختيارنا.`,`About $${tN(c.dollar_vol/1e6,0)}M a day. The $20M floor is our choice.`,`Environ ${tN(c.dollar_vol/1e6,0)} M$ par jour. Le seuil de 20 M$ est notre choix.`)],
  };
  return d.checks.filter(c=>C[c.key]).map(c=>tLi(...C[c.key](c))).join('');
}
function ttDraw(id,cfg){
  TT.charts[id]?.destroy(); delete TT.charts[id];
  const cv=$t(id); if(typeof Chart==='undefined'||!cv)return;
  cfg.options={responsive:true,maintainAspectRatio:false,animation:false,interaction:{mode:'index',intersect:false},...cfg.options};
  TT.charts[id]=new Chart(cv,cfg);
}
const ttLegend={position:'bottom',labels:{boxWidth:18,font:{family:'IBM Plex Sans Arabic, Inter'}}};
function ttChart(id,d,days,mini){
  const bars=d.bars_60.slice(-days), cut=a=>a.slice(-bars.length), L=d.dir>0;
  const line=(label,data,c,dash,w=1.5)=>({label,data,borderColor:c,borderWidth:w,borderDash:dash,pointRadius:0,stepped:!!dash});
  const ds=[line(T('السعر','Price','Prix'),bars.map(b=>b.c),'#1a2035',undefined,2),
    line(tLvl(d.dir,55),cut(L?d.hi55:d.lo55),'#00c364',[6,4]),
    line(tLvl(d.dir,20),cut(L?d.hi20:d.lo20),'#f6a609',[6,4]),
    line(T('خروج النظام الأول','System 1 exit','Sortie système 1'),cut(L?d.lo10:d.hi10),'#e63757',[3,3],1)];
  if(!mini)ds.push(line(T('خروج النظام الثاني','System 2 exit','Sortie système 2'),cut(L?d.lo20:d.hi20),'#7c5cfc',[3,3],1));
  const at=Object.fromEntries(bars.map((b,i)=>[b.t,i])), pts=bars.map(()=>null), col=bars.map(()=>'#00954e');
  for(const h of [...d.history,d.s1.open,d.s2.open]){const i=h&&at[h.entry_date];if(i!=null){pts[i]=h.entry;if(h.dir<0)col[i]='#e63757';}}
  ds.push({label:T('دخول','Entry','Entrée'),data:pts,showLine:false,pointStyle:'triangle',pointRadius:mini?5:7,pointBackgroundColor:col,backgroundColor:'#00954e',borderColor:'#fff'});
  ttDraw(id,{type:'line',data:{labels:bars.map(b=>new Date(b.t+'T12:00:00').toLocaleDateString(LOC(),{month:'short',day:'numeric'})),datasets:ds},
    options:{plugins:{legend:mini?{display:false}:ttLegend},scales:{x:{ticks:{maxTicksLimit:mini?5:9},grid:{display:false}},y:{position:'right',ticks:{callback:v=>'$'+v}}}}});
}

// ─── 2. التحليل ───
function ttAnalysis(){
  const el=$t('tt-analysis'), d=TT.data;
  if(!d){el.innerHTML=ttNoStock();return;}
  const tabs=[['chart',T('الرسم والشروط','Chart and checks','Graphique et contrôles')],['systems',T('النظامان','The two systems','Les deux systèmes')],['history',T('الإشارات السابقة','Past signals','Signaux passés')],['rules',T('قواعد السلاحف','The Turtle rules','Les règles des Tortues')]];
  const body={chart:()=>`<div class="card"><div class="period-row">${[[22,'1M'],[65,'3M'],[130,'6M']].map(([n,t])=>`<button class="per-btn${TT.days===n?' on':''}" onclick="TT.days=${n};ttAnalysis()">${t}</button>`).join('')}</div><div class="chart-area"><canvas id="ttMain"></canvas></div></div>
      <div class="explain-grid">${tCard(T('ما الذي نراه الآن؟','What do we see now?','Que voit-on maintenant ?'),`<ul class="why-list">${ttChecks(d)}</ul>`)}
      ${tCard(T('أرقام السهم','Key numbers','Chiffres clés'),`<div class="plan-grid">${tPv('N',usd(d.n),B(tN(d.n_pct)+'%'),false,'n')+[[T('قمة 55 يوماً','55-day high','Plus haut 55 j'),d.s2.long_level],[T('قمة 20 يوماً','20-day high','Plus haut 20 j'),d.s1.long_level],[T('قاع 10 أيام','10-day low','Plus bas 10 j'),d.s1.exit_long],[T('قاع 20 يوماً','20-day low','Plus bas 20 j'),d.s1.short_level],[T('قاع 55 يوماً','55-day low','Plus bas 55 j'),d.s2.short_level],[T('قمة السنة','1-year high','Plus haut 1 an'),d.hi52],[T('قاع السنة','1-year low','Plus bas 1 an'),d.lo52]].map(([a,b])=>tPv(a,usd(b))).join('')}</div>`)}</div>`,
    systems:()=>`<div class="explain-grid">${[1,2].map(k=>ttSystem(d,k)).join('')}</div>`,
    history:()=>ttHistory(d), rules:ttRules}[TT.tab];
  el.innerHTML=`<div class="tabs">${tabs.map(([k,t])=>`<button class="tab${TT.tab===k?' on':''}" onclick="TT.tab='${k}';ttAnalysis()">${t}</button>`).join('')}</div><div class="chart-wrap">${body()}</div>${ttRepBox('analysis')}`;
  if(TT.tab==='chart')ttChart('ttMain',d,TT.days);
}
function ttSystem(d,k){
  const s=d['s'+k], o=s.open;
  const row=(a,b)=>`<div class="sum-row"><span>${a}</span><b>${b}</b></div>`;
  const state=o?tSince(o.days,'مركز على الورق مفتوح','Paper position open','Position sur papier ouverte'):s.blocked?T('الإشارة القادمة ممنوعة بالمرشّح','Next signal skipped by the filter','Prochain signal écarté par le filtre'):T('ينتظر الكسر','Waiting for a breakout','En attente d’une cassure');
  return tCard(tSys(k)+tTip('s'+k),`<div class="decision" data-kind="${o?'go':s.blocked?'no':'wait'}" style="padding:10px 12px"><div class="d-t" style="font-size:var(--detail-heading)">${state}</div></div>
    ${row(T('دخول شراء','Long entry','Entrée à l’achat'),usd(s.long_level))}${d.allow_short?row(T('دخول بيع على المكشوف','Short entry','Entrée à découvert'),usd(s.short_level)):''}
    ${row(T(`الخروج: كسر معاكس، ${tDays(s.exit_len)}`,`Exit: ${s.exit_len}-day breakout the other way`,`Sortie : cassure inverse de ${s.exit_len} jours`),usd(d.dir>0?s.exit_long:s.exit_short))}
    ${o?row(T('سعر الإشارة','Signal price','Prix du signal'),usd(o.entry)+' · '+o.entry_date)+row(T('الوحدات على الورق','Units on paper','Unités sur papier'),o.units.length+' / 5')+row(T('الوقف الحالي','Current stop','Stop actuel'),usd(o.stop))+row(T('النتيجة حتى الآن','Result so far','Résultat à ce jour'),tR(o.r)):''}
    ${o&&k===1&&o.managed===2?`<p class="fine">${T('دخلت هذه الصفقة عند كسر 55 يوماً لأن المرشّح منع كسر 20 يوماً، فتُدار بخروج 20 يوماً.','This trade entered at the 55-day breakout because the filter skipped the 20-day one, so it uses the 20-day exit.','Ce trade est entré à la cassure de 55 jours car le filtre a écarté celle de 20 jours ; il suit donc la sortie de 20 jours.')}</p>`:''}`);
}
const ttWhy=r=>r==='stop'?T('الوقف','Stop','Stop'):T('كسر معاكس','Opposite breakout','Cassure inverse');
function ttHistory(d){
  const h=d.history, wins=h.filter(x=>x.r>0).length, title=T('الإشارات المغلقة في آخر سنتين','Closed signals over the last two years','Signaux clôturés sur deux ans');
  if(!h.length)return tCard(title,`<p>${T('لا إشارات مغلقة في هذه المدة.','No closed signals in this period.','Aucun signal clôturé sur la période.')}</p>`);
  return tCard(title,`<p>${T(`آخر ${h.length} إشارات من أصل ${d.history_n}: ربحت ${wins} وخسرت ${h.length-wins}. ومجموع الإشارات كلها ${B(tR(d.history_r))}.`,`Last ${h.length} of ${d.history_n} signals: ${wins} won, ${h.length-wins} lost. All signals together: ${tR(d.history_r)}.`,`${h.length} derniers signaux sur ${d.history_n} : ${wins} gagnants, ${h.length-wins} perdants. Total de tous les signaux : ${tR(d.history_r)}.`)}${tTip('r')}</p>
    ${tTable([T('النظام','System','Système'),T('الاتجاه','Side','Sens'),T('الدخول','Entry','Entrée'),T('الخروج','Exit','Sortie'),T('السبب','Reason','Motif'),T('الوحدات','Units','Unités'),T('النتيجة','Result','Résultat')],
      h.map(x=>`<tr><td>${x.system}</td><td>${tDir(x.dir)}</td><td class="num">${x.entry_date}<br><small>${usd(x.entry)}</small></td><td class="num">${x.exit_date}<br><small>${usd(x.exit)}</small></td><td>${ttWhy(x.reason)}</td><td class="num">${x.units.length}</td><td class="num ${tCol(x.r)}">${tR(x.r)}</td></tr>`).join(''))}
    <p class="fine">${T('حساب على الورق قبل التكاليف. الخسارة المتكررة جزء من النظام، والربح يأتي من صفقات قليلة. سهم واحد لا يكفي للحكم.','Paper results before costs. Frequent losses are part of the system; the gain comes from a few trades. One stock is not enough to judge.','Résultats sur papier avant coûts. Les pertes fréquentes font partie du système ; le gain vient de quelques trades. Une seule action ne suffit pas pour juger.')}</p>`);
}
function ttRules(){
  const R=[
    [T('اتبع السعر وحده','Follow the price only','Suivre le prix, rien d’autre'),T('لا أخبار ولا أرباح شركات ولا توقعات. السعر حين يكسر قمته أو قاعه هو الإشارة.','No news, no earnings, no predictions. The price breaking its high or low is the signal.','Ni actualités, ni résultats, ni prévisions. Le signal est le prix qui franchit son plus haut ou son plus bas.')],
    [T('الدخول','Entry','Entrée'),T('النظام الأول عند كسر 20 يوماً، والثاني عند كسر 55 يوماً. الدخول لحظة الكسر، ولا ننتظر الإغلاق ولا التراجع.','System 1 on a 20-day breakout, System 2 on a 55-day one. Enter at the break; no wait for the close or a pullback.','Système 1 sur une cassure de 20 jours, système 2 sur 55 jours. On entre à la cassure, sans attendre la clôture ni un repli.')],
    [T('مرشّح النظام الأول','System 1 filter','Filtre du système 1'),T('إذا ربحت الإشارة السابقة نتجاهل التالية. وكسر 55 يوماً يبقى باباً مفتوحاً حتى لا يفوتنا اتجاه كبير.','If the previous signal won, skip the next. The 55-day breakout stays as a safety net so no big trend is missed.','Si le signal précédent a gagné, on ignore le suivant. La cassure de 55 jours sert de filet pour ne rater aucune grande tendance.')],
    [T('حجم الوحدة','Unit size','Taille de l’unité'),T('عدد الأسهم = 2% من رأس المال ÷ ضعف N. فكل سهم يحمل المخاطرة نفسها، هادئاً كان أو متقلباً.','Shares = 2% of capital ÷ twice N. Every stock then carries the same risk, calm or wild.','Actions = 2 % du capital ÷ deux fois N. Chaque action porte ainsi le même risque, calme ou agitée.')],
    [T('الوقف','Stop','Stop'),T('2N من سعر الدخول، ويوضع فوراً. لا يُنقل إلا في اتجاه الربح.','2N from the entry price, set at once. It only ever moves in the direction of profit.','À 2N du prix d’entrée, posé aussitôt. Il ne bouge que dans le sens du gain.')],
    [T('التعزيز','Adding','Renforcer'),T('وحدة جديدة كل 1N لصالحك، حتى 5 وحدات. ومع كل إضافة يتحرك وقف الجميع.','A new unit for each 1N your way, up to 5. With every add, the stop of all units moves.','Une unité de plus à chaque 1N gagné, jusqu’à 5. À chaque ajout, le stop de toutes les unités suit.')],
    [T('الخروج','Exit','Sortie'),T('كسر 10 أيام معاكس في النظام الأول، و20 يوماً في الثاني. لا هدف للربح، وهذا أصعب ما في النظام.','A 10-day opposite breakout for System 1, 20-day for System 2. There is no profit target, and that is the hardest part.','Cassure inverse de 10 jours pour le système 1, de 20 jours pour le système 2. Pas d’objectif de gain, et c’est le plus dur.')],
    [T('عند الخسارة صغّر','Shrink when losing','Réduire quand on perd'),T('كل تراجع 10% في الحساب يخفّض مخاطرة الوحدة 20%.','Every 10% drop in the account cuts unit risk by 20%.','Chaque baisse de 10 % du compte réduit de 20 % le risque par unité.')],
  ];
  return R.map(([t,b],i)=>`<div class="rule-card"><div class="rule-num">${i+1}</div><div><div class="rule-t">${t}</div><div class="rule-b">${b}</div></div></div>`).join('')+
    `<p class="fine">${T('المصدر: مايكل كوفل، The Complete TurtleTrader، الفصل الخامس. أما حد السيولة (20 مليون دولار)، وسقف 12 وحدة للمحفظة، وتقديم الوقف على التعزيز في اليوم نفسه، فاختيارنا. ويذكر الكتاب كذلك وقفاً أضيق (½N) في يوم الدخول، لكن مثاله المحسوب يستعمل 2N فاتبعناه.','Source: Michael Covel, The Complete TurtleTrader, chapter 5. The $20M liquidity floor, the 12-unit portfolio cap and stop-before-add on the same day are our choices. The book also mentions a tighter ½N stop on the entry day, but its worked example uses 2N, so we follow that.','Source : Michael Covel, The Complete TurtleTrader, chapitre 5. Le seuil de 20 M$, le plafond de 12 unités et le stop avant l’ajout le même jour sont nos choix. Le livre cite aussi un stop plus serré (½N) le jour de l’entrée, mais son exemple chiffré utilise 2N ; nous le suivons.')}</p>`;
}

// ─── 3. التنبؤ: الخط نفسه، بمستوى السلاحف ───
function ttForecast(){
  if(TT.data)renderForecastGate(TT.data);
  $t('tt-forecast').innerHTML=TT.data?ttRepBox('forecast'):'';
}
function ttQuestion(){
  const form=$t('forecastForm'), f=form.elements, sym=form.dataset.symbol, s=TT.data?.dir<0, h=f.horizon.value, v=Number(f.volume.value), x=f.pivot.value;
  const rule=f.rule.selectedOptions[0].textContent;
  $t('forecastQuestion').textContent=sym&&x?T(
    `ما احتمال أن ${s?'ينزل':'يصعد'} ${sym} إلى ${x} خلال ${h} جلسة؟ الشرط: ${rule}${v>0?`، بتداول أعلى من المعتاد بـ${v}%`:''}.`,
    `What is the chance that ${sym} ${s?'falls':'rises'} to ${x} within ${h} sessions? Condition: ${rule}${v>0?`, with volume ${v}% above usual`:''}.`,
    `Quelle est la probabilité que ${sym} ${s?'descende':'monte'} à ${x} en ${h} séances ? Condition : ${rule}${v>0?`, avec un volume supérieur de ${v} % à l’habitude`:''}.`):'';
}
function ttFactors(d){
  const up=[],down=[],p=tPlan(d), dist=d.dir*(d.fc_level-d.cur)/d.n;
  (dist<=1?up:down).push(T(`المسافة إلى المستوى: ${tN(dist)}N`,`Distance to the level: ${tN(dist)}N`,`Distance au niveau : ${tN(dist)}N`));
  if(p.open)up.push(tSince(p.open.days,'اتجاه قائم','Trend running','Tendance en cours'));
  if(d.dir*d.change_1y>0)up.push(T(`السنة في الاتجاه نفسه: ${tP(d.change_1y)}`,`1-year move in the same direction: ${tP(d.change_1y)}`,`Sur un an, même sens : ${tP(d.change_1y)}`));
  else down.push(T(`السنة في الاتجاه المعاكس: ${tP(d.change_1y)}`,`1-year move is the other way: ${tP(d.change_1y)}`,`Sur un an, sens contraire : ${tP(d.change_1y)}`));
  if(d.n_ratio>1.2)up.push(T('حركة يومية واسعة، فيبلغ السعر المستوى أسرع','Wide daily moves, so the level is reached sooner','Grands mouvements : le niveau est atteint plus vite'));
  if(d.n_ratio<.8)down.push(T('حركة يومية ضيقة، فيحتاج السعر وقتاً أطول','Narrow daily moves, so it takes longer','Petits mouvements : il faut plus de temps'));
  return {up,down};
}

// ─── 4. التداول ───
function ttTrade(){
  const el=$t('tt-trade'), d=TT.data;
  if(!d){el.innerHTML=ttNoStock();return;}
  const p=tPlan(d), dec=tDecision(d,p), s=tSet(), pos=tJr().open.find(x=>x.sym===d.sym), ex=p.managed===2?20:10;
  const inp=(n,t,v,a)=>`<label>${t}<input name="${n}" type="number" value="${v}" ${a}></label>`;
  el.innerHTML=`${pos?`<div class="env-note" data-lvl="50"><span>📒</span><div>${T(`لديك مركز مفتوح في ${d.sym}، وعدد وحداته ${pos.units.length}. تابعه في بوابة المتابعة.`,`You already hold ${d.sym}: ${pos.units.length} unit(s). Follow it in the monitor gate.`,`Vous détenez déjà ${d.sym} : ${pos.units.length} unité(s). Suivez-la dans la porte de suivi.`)}</div></div>`:''}
    <div class="tt-pick">${ttPick(p.k,d.dir<0?`<span class="jr-tag bad">${tDir(-1)}</span>${tTip('short')}`:'')}</div>
    <div class="trade-grid">
    <div class="card span-2"><div class="decision" data-kind="${dec.kind}"><span class="d-ico">${dec.ico}</span><div><div class="d-t">${dec.t}</div><div class="d-s">${dec.s}</div></div></div></div>
    ${tCard(T('📋 الخطة','📋 The plan','📋 Le plan'),`<div class="plan-grid">${
      tPv(p.open?T('الدخول بسعر الآن','Entry at today’s price','Entrée au prix actuel'):T('الدخول عند الكسر','Entry at the breakout','Entrée à la cassure'),usd(p.entry),p.open?'':tLvl(p.dir,p.k===2?55:20),true,'breakout')+
      tPv(T('وقف الخسارة','Stop','Stop'),`<span style="color:var(--red)">${usd(p.stop)}</span>`,B(`2N · ${tP(-200*d.n/p.entry)}`),false,'stop')+
      tPv(T('أول تعزيز','First add','Premier renforcement'),usd(p.entry+p.dir*d.n),T('بعد 1N لصالحك','After 1N your way','Après 1N gagné'),false,'add')+
      tPv(T('مستوى الخروج الآن','Exit level now','Niveau de sortie actuel'),usd(p.exit),tLvl(-p.dir,ex))}</div>
      <ul class="why-list" style="margin-top:12px">${tLi('w',T('ادخل لحظة بلوغ المستوى، ولا تنتظر تراجعاً.','Enter when the level is reached; do not wait for a pullback.','Entrez dès que le niveau est atteint, sans attendre un repli.'))+tLi('n',T('لا هدف للربح. نخرج عند الوقف أو الكسر المعاكس فقط.','No profit target. Exit only at the stop or the opposite breakout.','Pas d’objectif de gain. Sortie seulement au stop ou à la cassure inverse.'))+tLi('n',T('توقّع أن تخسر أكثر الصفقات. في الكتاب يربح النظام نحو 35% منها.','Expect most trades to lose. In the book the system wins about 35% of them.','Attendez-vous à perdre la plupart des trades. Dans le livre, le système en gagne environ 35 %.'))}</ul>`)}
    ${tCard(T('🧮 حجم الوحدة','🧮 Unit size','🧮 Taille de l’unité')+tTip('unit'),`<form class="calc" oninput="ttCalcIn(this)" onsubmit="return false">${
        inp('eq',T('رأس المال الآن ($)','Capital now ($)','Capital actuel ($)'),s.eq,'min="0" step="100"')+inp('peak',T('أعلى رأس مال بلغته ($)','Highest capital reached ($)','Plus haut capital atteint ($)'),s.peak,'min="0" step="100"')+inp('risk',T('مخاطرة الوحدة (%)','Risk per unit (%)','Risque par unité (%)'),s.risk,'min="0.25" max="2" step="0.25"')}
        <label>${T('المال المتاح','Buying power','Pouvoir d’achat')}<select name="lev">${[[1,T('نقد فقط','Cash only','Au comptant')],[2,T('هامش ×2','Margin ×2','Marge ×2')]].map(([v,t])=>`<option value="${v}"${s.lev===v?' selected':''}>${t}</option>`).join('')}</select></label>
        ${inp('price',T('سعر الدخول ($)','Entry price ($)','Prix d’entrée ($)'),(TT.msg.price??p.entry).toFixed(2),'min="0.01" step="0.01"')}</form><div id="ttCalc"></div>`)}
    ${tCard(T('🪜 سلّم التعزيز','🪜 The adding ladder','🪜 L’échelle de renforcement')+tTip('add'),'<div id="ttLadder"></div>','span-2')}
    ${tCard(T('🧭 فحص إضافي من توم باسو','🧭 Extra check from Tom Basso','🧭 Contrôle en plus, d’après Tom Basso')+tTip('basso'),'<div id="ttBasso"></div>','span-2',`<span class="card-count">${T('اختياري، وليس من قواعد السلاحف','Optional, not a Turtle rule','Facultatif, hors règles des Tortues')}</span>`)}
    ${tCard(T('⛔ متى تنتهي الصفقة؟','⛔ When does the trade end?','⛔ Quand le trade s’arrête-t-il ?'),`<ul class="why-list">${[
      T('إذا بلغ السعر الوقف فاخرج بكل الوحدات، بلا انتظار الإغلاق.','If the price hits the stop, exit every unit without waiting for the close.','Si le prix touche le stop, sortez toutes les unités sans attendre la clôture.'),
      T('إذا كسر السعر مستوى الخروج المعاكس فاخرج، ولو كنت رابحاً.','If the price breaks the opposite exit level, get out, even in profit.','Si le prix casse le niveau de sortie inverse, sortez, même en gain.'),
      T('لا تضف وحدة إلى صفقة خاسرة، ولا تتجاوز 5 وحدات في السهم.','Never add to a losing trade, and never exceed 5 units in one stock.','Ne renforcez jamais une position perdante, et pas plus de 5 unités par action.'),
      T('تجنّب أسهماً كثيرة من قطاع واحد، لأنها تتحرك معاً وكأنها صفقة واحدة.','Avoid many stocks from one sector; they move together like a single trade.','Évitez trop d’actions d’un même secteur : elles bougent ensemble comme un seul trade.')].map(t=>tLi('f',t)).join('')}</ul>`,'span-2')}
    </div>${ttRepBox('trade')}`;
  ttCalc();
}
function ttCalcIn(f){
  const v=k=>+f.elements[k].value;
  TT.msg.price=v('price')>0?v('price'):undefined;
  tSetSave({eq:Math.max(0,v('eq')),peak:Math.max(v('peak'),v('eq'),0),risk:Math.max(.25,Math.min(2,v('risk')||2)),lev:v('lev')});
  ttCalc();
}
function ttCalc(){
  const d=TT.data, p=tPlan(d), s=tSet(), price=TT.msg.price??p.entry, u=tUnit(price,d.n,s), down=tN((1-s.eq/s.peak)*100);
  const val=u.shares*price, loss=u.shares*2*d.n, of=x=>s.eq?x/s.eq*100:NaN, note=(i,t)=>`<div class="calc-lim">${i} ${t}</div>`;
  $t('ttCalc').innerHTML=`<div class="plan-grid">${
    tPv(T('عدد الأسهم في الوحدة','Shares per unit','Actions par unité'),u.shares,u.capped?T(`حسب المخاطرة: ${u.raw}`,`By risk alone: ${u.raw}`,`Selon le risque : ${u.raw}`):'',true)+
    tPv(T('قيمة الوحدة','Unit value','Valeur de l’unité'),usd(val),`${B(tN(of(val),0)+'%')} ${T('من رأس المال','of capital','du capital')}`)+
    tPv(T('الوقف','Stop','Stop'),usd(price-p.dir*2*d.n))+
    tPv(T('الخسارة عند الوقف','Loss at the stop','Perte au stop'),usd(loss),B(tN(of(loss),2)+'%'))}</div>
    ${tDrop(s)?note('📉',T(`حسابك أقل من قمته بـ${B(down+'%')}. فخفّضنا مخاطرة الوحدة من ${B(s.risk+'%')} إلى ${B(tN(u.risk,2)+'%')}.`,`Your account is ${down}% below its peak, so unit risk drops from ${s.risk}% to ${tN(u.risk,2)}%.`,`Votre compte est ${down} % sous son plus haut : le risque par unité passe de ${s.risk} % à ${tN(u.risk,2)} %.`)):''}
    ${u.capped?note('💵',T('المال المتاح أقل من الوحدة الكاملة، فقلّلنا عدد الأسهم.','Your buying power is less than a full unit, so we reduced the shares.','Votre pouvoir d’achat ne couvre pas l’unité entière ; nous avons réduit le nombre d’actions.')):''}
    ${u.shares<1?note('⚠️',T('المال لا يكفي لسهم واحد بهذه المخاطرة. هذا السهم لا يناسب حسابك الآن.','The money does not allow even one share at this risk. This stock does not fit your account now.','L’argent disponible ne permet pas une seule action à ce risque. Cette action ne convient pas à votre compte.')):''}
    <div class="jr-form"><button class="jr-btn pri" type="button" onclick="ttJrFromPlan()" ${u.shares<1?'disabled':''}>📒 ${T('سجّل الوحدة الأولى في محفظتي','Log the first unit in my portfolio','Noter la première unité dans mon portefeuille')}</button><span class="jr-msg" id="ttCalcMsg" aria-live="polite"></span></div>
    <p class="fine">${T('هذا سجل على الورق ولا يرسل أمراً إلى وسيط. القفزة المفاجئة في السعر قد تجعل الخسارة أكبر من المحسوبة.','This is a paper log; no order is sent to a broker. A sudden price gap can make the loss larger than shown.','C’est un journal sur papier ; aucun ordre n’est envoyé. Un écart brutal peut rendre la perte plus grande que prévu.')}</p>`;
  const L=tLadder(price,d.n,p.dir), need=L.reduce((a,x)=>a+x.price*u.shares,0), over=need>s.eq*s.lev;
  $t('ttLadder').innerHTML=tTable([T('الوحدة','Unit','Unité'),T('سعر الإضافة','Add at','Ajout à'),T('وقف كل الوحدات','Stop for all units','Stop de toutes les unités'),T('الأسهم','Shares','Actions'),T('خسارتك إن ضُرب الوقف','Loss if the stop is hit','Perte si le stop est touché')],
    L.map(x=>`<tr><td>${x.unit}</td><td class="num">${usd(x.price)}</td><td class="num">${usd(x.stop)}</td><td class="num">${u.shares*x.unit}</td><td class="num">${x.r<1e-9?'$0':usd(x.r*loss)}</td></tr>`).join(''))+
    `<p class="fine">${T(`الوحدات الخمس تحتاج ${B(usd(need))}، أي ${B(tN(of(need),0)+'%')} من رأس مالك.${over?' وهذا فوق المتاح لك، فتوقف حيث ينتهي المال.':''} الجدول يفترض أن N ثابت، والمنصة تعيد حسابه عند كل إضافة.`,`All five units need ${usd(need)}, or ${tN(need/s.eq,1)}× your capital.${over?' That is more than you have, so stop where the money ends.':''} The table assumes N stays the same; the platform recalculates it at each add.`,`Les cinq unités demandent ${usd(need)}, soit ${tN(need/s.eq,1)} fois votre capital.${over?' C’est plus que vos moyens : arrêtez-vous où l’argent s’arrête.':''} Le tableau suppose N constant ; la plateforme le recalcule à chaque ajout.`)}</p>`;
  const r1=of(loss), worst=Math.max(...L.map(x=>x.r))*r1, vol=of(u.shares*d.n);
  $t('ttBasso').innerHTML=`<ul class="why-list">${
    tLi(r1<=1.005?'':'w',T(`مخاطرة البداية: ${B(tN(r1,2)+'%')} من رأس المال`,`Starting risk: ${tN(r1,2)}% of capital`,`Risque de départ : ${tN(r1,2)} % du capital`),T('كان باسو يبقى عند 1% أو أقل، ونادراً ما تجاوزها.','Basso stayed at 1% or less and very rarely went above it.','Basso restait à 1 % ou moins et dépassait très rarement ce seuil.'))+
    tLi(worst<=2.005?'':'w',T(`أكبر مخاطرة مع التعزيز: ${B(tN(worst,2)+'%')}`,`Largest risk while adding: ${tN(worst,2)}%`,`Risque maximal en renforçant : ${tN(worst,2)} %`),T('كان يسمح للصفقة القائمة بنحو 2%، ثم يبيع جزءاً إذا زادت.','He let a running trade reach about 2%, then sold part of it above that.','Il laissait un trade en cours aller vers 2 %, puis en vendait une partie au-delà.'))+
    tLi('n',T(`اليوم المعتاد يحرّك حسابك نحو ${B(tN(vol,2)+'%')}`,`A usual day moves your account by about ${tN(vol,2)}%`,`Une journée habituelle fait bouger votre compte d’environ ${tN(vol,2)} %`),T('كان يحدد سقفاً لها في كل سوق، حتى لا يطغى سهم واحد على المحفظة.','He capped this for every market so that no single one dominates.','Il plafonnait ce chiffre pour chaque marché afin qu’aucun ne domine.'))+
    tLi('n',T('كان حذراً من التعزيز','He was wary of adding','Il se méfiait du renforcement'),T('وجد أن أفضل عائد مقابل المخاطرة يكون يوم الدخول الأول. لذلك أضاف كميات صغيرة جداً.','He found the best return for the risk is on the first entry day, so he added only very small amounts.','Il a constaté que le meilleur rapport gain/risque est au jour d’entrée ; il n’ajoutait donc que de très petites quantités.'))}</ul>
    ${s.risk>1?`<button class="jr-btn" type="button" onclick="tSetSave({risk:1});ttTrade()">${T('استعمل مخاطرة 1%','Use 1% risk','Utiliser un risque de 1 %')}</button>`:''}
    <p class="fine">${T('المصدر: مايكل كوفل، Trend Following Mindset. وينصح باسو نفسه بأن يختبر كل متداول النسبة التي تناسبه.','Source: Michael Covel, Trend Following Mindset. Basso himself says each trader should test which percentage suits them.','Source : Michael Covel, Trend Following Mindset. Basso lui-même conseille à chacun de tester le pourcentage qui lui convient.')}</p>`;
}

// ═══ السجل ═══
const ttToday=()=>new Date().toLocaleDateString('en-CA',{timeZone:'America/New_York'});
const ttUnits=j=>j.open.reduce((a,p)=>a+p.units.length,0);
const ttCapMsg=()=>T(`بلغت سقف ${TT_TOTAL_CAP} وحدة في المحفظة.`,`You reached the cap of ${TT_TOTAL_CAP} units.`,`Vous avez atteint le plafond de ${TT_TOTAL_CAP} unités.`);
function ttOpenPos({sym,dir,sys,price,n,shares}){
  const j=tJr();
  if(j.open.some(p=>p.sym===sym))return T('لهذا السهم مركز مفتوح. أضف إليه وحدة من جدول المحفظة.','This stock already has an open position. Add a unit from the portfolio table.','Cette action a déjà une position ouverte. Ajoutez une unité depuis le portefeuille.');
  if(ttUnits(j)>=TT_TOTAL_CAP)return ttCapMsg();
  j.open.push({id:Date.now(),sym,dir,sys,units:[{price,n,shares,date:ttToday()}],stop:price-dir*2*n});
  tJrSave(j); return null;
}
function ttJrFromPlan(){
  const d=TT.data, p=tPlan(d), price=TT.msg.price??p.entry, u=tUnit(price,d.n);
  const err=ttOpenPos({sym:d.sym,dir:p.dir,sys:p.managed,price,n:d.n,shares:u.shares});
  const m=$t('ttCalcMsg'); m.className='jr-msg '+(err?'bad':'ok');
  m.textContent=err||T('سُجّلت الوحدة. تجدها في بوابة المحفظة.','Unit logged. See the portfolio gate.','Unité notée. Voir la porte Portefeuille.')+(p.open?'':' '+T('تنبيه: الإشارة لم تقع بعد حسب القواعد.','Note: by the rules, the signal has not come yet.','Attention : selon les règles, le signal n’est pas encore venu.'));
}
function ttAct(id,what){
  const j=tJr(), p=j.open.find(x=>x.id===id), price=+$t('ttPx-'+id).value, m=TT.mon[ttMonKey(p.sym,p)]?.monitor;
  const say=t=>{TT.msg.jr=t;ttPortfolio();};
  if(!(price>0))return say(T('أدخل سعراً صحيحاً.','Enter a valid price.','Entrez un prix valide.'));
  if(what==='add'){
    const last=p.units.at(-1), next=last.price+p.dir*last.n, n=m?.n||last.n;
    if(p.units.length>=TT_MAX_UNITS)return say(T('بلغت 5 وحدات، وهو الحد في السهم الواحد.','You hold 5 units, the limit for one stock.','Vous avez 5 unités, la limite par action.'));
    if(ttUnits(j)>=TT_TOTAL_CAP)return say(ttCapMsg());
    if(p.dir*(price-next)<-.005)return say(T(`لا تعزيز قبل ${usd(next)}. القاعدة: 1N لصالحك أولاً.`,`No add before ${usd(next)}. The rule: 1N your way first.`,`Pas d’ajout avant ${usd(next)}. La règle : d’abord 1N en votre faveur.`));
    const u=tUnit(price,n);
    if(u.shares<1)return say(T('المال المتاح لا يكفي لوحدة جديدة.','Not enough buying power for another unit.','Pouvoir d’achat insuffisant pour une autre unité.'));
    p.units.push({price,n,shares:u.shares,date:ttToday()});
    const st=price-p.dir*2*n; p.stop=p.dir>0?Math.max(p.stop,st):Math.min(p.stop,st);
    tJrSave(j); return say(T(`أُضيفت وحدة إلى ${p.sym}، ووقف الكل الآن ${usd(p.stop)}.`,`Unit added to ${p.sym}; the stop for all is now ${usd(p.stop)}.`,`Unité ajoutée à ${p.sym} ; le stop de toutes est à ${usd(p.stop)}.`));
  }
  const pnl=p.units.reduce((a,u)=>a+p.dir*(price-u.price)*u.shares,0), r=p.units.reduce((a,u)=>a+p.dir*(price-u.price)/(2*u.n),0);
  j.open=j.open.filter(x=>x.id!==id);
  j.closed.unshift({sym:p.sym,at:p.id,lots:p.units,dir:p.dir,sys:p.sys,from:p.units[0].date,to:ttToday(),entry:p.units[0].price,exit:price,units:p.units.length,pnl,r});
  tJrSave(j); tSetSave({eq:Math.max(0,Math.round((tSet().eq+pnl)*100)/100)});
  say(T(`أُغلق ${p.sym} بنتيجة ${tR(r)}. وعدّلنا رأس المال بالربح أو الخسارة.`,`${p.sym} closed at ${tR(r)}. Capital updated with the result.`,`${p.sym} clôturée à ${tR(r)}. Capital mis à jour.`));
}

// ─── 5. المتابعة والخروج ───
function ttMonKey(sym,p,sys,dir){
  const q=p?{sys:p.sys,dir:p.dir,date:p.units[0].date,entry:p.units[0].price,n:p.units[0].n.toFixed(4),units:p.units.map(u=>u.price+':'+u.n.toFixed(4)).join(','),stop:p.stop.toFixed(4),last_date:p.units.at(-1).date}:{sys,dir};
  return `${encodeURIComponent(sym)}?${new URLSearchParams({system:'turtle',...q})}`;
}
function ttLoadMon(key){
  if(TT.mon[key])return TT.mon[key];
  const box=TT.mon[key]={loading:true};
  fetch('/api/monitor/'+key).then(r=>r.json()).then(j=>{TT.mon[key]=j;}).catch(()=>{TT.mon[key]={error:'net'};})
    .finally(()=>{if(ttOn()&&(currentGate==='monitor'||currentGate==='market'))ttRender();});
  return box;
}
function ttMonitor(){
  const el=$t('tt-monitor'), d=TT.data;
  if(!d){el.innerHTML=ttNoStock();return;}
  const pos=tJr().open.find(x=>x.sym===d.sym), k=TT.sys||d.system, r=ttLoadMon(ttMonKey(d.sym,pos,k,d.dir)), m=r.monitor, title=T('🛰️ أين تقف الصفقة؟','🛰️ Where does the trade stand?','🛰️ Où en est le trade ?');
  const pick=pos?`<div class="mon-src">📒 ${T('نتابع مركزك المسجّل.','Following your logged position.','Suivi de votre position notée.')}</div>`
    :`<div class="tt-pick">${ttPick(k,`<span class="fine" style="margin:0">${T('لا مركز لك في هذا السهم، فنتابع آخر إشارة على الورق.','You hold no position here, so we follow the last signal on paper.','Vous n’avez pas de position ici ; nous suivons le dernier signal sur papier.')}</span>`)}</div>`;
  let main;
  if(r.loading)main=tCard(title,'⏳ '+T('جارٍ جلب الأسعار','Loading prices','Chargement des prix'),'span-2');
  else if(!m)main=tCard(title,r.error==='date_out_of_range'?T('سُجّل المركز بعد آخر جلسة متاحة. تبدأ المتابعة مع الجلسة القادمة.','The position was logged after the last available session. Monitoring starts with the next one.','La position a été notée après la dernière séance disponible. Le suivi commence à la prochaine.')
    :r.error?T('تعذّر جلب بيانات المتابعة الآن.','Could not load monitoring data now.','Impossible de charger le suivi pour l’instant.'):T('لا إشارة سابقة لهذا النظام في آخر سنتين.','No past signal for this system in the last two years.','Aucun signal pour ce système sur deux ans.'),'span-2');
  else{
    const st={hold:['healthy',T('✓ احتفظ: الاتجاه قائم','✓ Hold: the trend is on','✓ Garder : la tendance tient')],add:['warning',T('＋ بلغ السعر مستوى التعزيز','＋ The add level was reached','＋ Niveau de renforcement atteint')],exit:['exit',T('✗ اخرج: القاعدة تحققت','✗ Exit: the rule was hit','✗ Sortir : la règle est déclenchée')]}[m.status];
    if(m.exited)st.splice(0,2,'exit',T('انتهت هذه الصفقة','This trade is over','Ce trade est terminé'));
    main=tCard(title,`<div class="plan-grid">${tPv(T('النتيجة','Result','Résultat'),tR(m.r),T(`الوحدات: ${m.units}`,`Units: ${m.units}`,`Unités : ${m.units}`),false,'r')+tPv(T('الدخول','Entry','Entrée'),usd(m.entry),B(m.entry_date))+tPv(T('السعر الآن','Price now','Prix actuel'),usd(m.last),T(`بعد ${m.days} جلسة`,`After ${m.days} sessions`,`Après ${m.days} séances`))+tPv(T('أفضل حركة لصالحك','Best move your way','Meilleur mouvement'),tN(m.mfe_n)+'N')}</div>
      <ul class="why-list" style="margin-top:12px">${
        tLi(m.stop_hit?'f':'',T(`الوقف ${B(usd(m.stop))}`,`Stop ${usd(m.stop)}`,`Stop ${usd(m.stop)}`),m.stop_hit?T('ضُرب الوقف. اخرج بكل الوحدات.','The stop was hit. Exit every unit.','Le stop a été touché. Sortez toutes les unités.'):T('لم يُضرب.','Not hit.','Pas touché.'))+
        tLi(m.chan_hit?'f':'',T(`مستوى الخروج: ${tLvl(-m.dir,r.exit_len)}، ${B(usd(m.exit_level))}`,`Exit level: ${tLvl(-m.dir,r.exit_len)}, ${usd(m.exit_level)}`,`Niveau de sortie : ${tLvl(-m.dir,r.exit_len)}, ${usd(m.exit_level)}`),m.chan_hit?T('كُسر المستوى. انتهى الاتجاه حسب القاعدة.','The level was broken. By the rule the trend is over.','Le niveau a cédé. Selon la règle, la tendance est finie.'):T('هذا المستوى يُحسب من جديد كل يوم.','This level is recalculated every day.','Ce niveau est recalculé chaque jour.'))+
        (m.status==='exit'?'':tLi(m.add_hit?'w':'n',m.next_add?T(`التعزيز القادم ${B(usd(m.next_add))}`,`Next add ${usd(m.next_add)}`,`Prochain ajout ${usd(m.next_add)}`):T('اكتملت الوحدات الخمس','All five units are in','Les cinq unités sont en place'),m.add_hit?T('بلغه السعر. تسمح القاعدة بوحدة جديدة.','The price reached it. The rule allows one more unit.','Le prix l’a atteint. La règle autorise une unité de plus.'):''))}</ul>
      ${m.exited?`<p class="fine">${T(`انتهت الصفقة على الورق في ${B(m.exited.date)} عند ${B(usd(m.exited.price))}.`,`The paper trade ended on ${m.exited.date} at ${usd(m.exited.price)}.`,`Le trade sur papier s’est terminé le ${m.exited.date} à ${usd(m.exited.price)}.`)}</p>`:''}`,'',`<span class="mon-badge" data-s="${st[0]}">${st[1]}</span>`)+
      tCard(T('🚪 مقارنة طرق الخروج','🚪 Comparing exits','🚪 Comparaison des sorties'),ttPlans(r.plans));
  }
  const tri=[['p',T('نسبة الصفقات الرابحة','Winning trades','Trades gagnants'),40,10,90,1],['w',T('متوسط الربح ($)','Average win ($)','Gain moyen ($)'),1000,50,3000,50],['l',T('متوسط الخسارة ($)','Average loss ($)','Perte moyenne ($)'),350,50,1500,10],['c',T('تكلفة الصفقة ($)','Cost per trade ($)','Coût par trade ($)'),0,0,100,1]];
  el.innerHTML=`${pick}<div class="env-grid">${main}
    ${tCard(T('🔺 لماذا تكفي صفقات رابحة قليلة؟','🔺 Why a few winners are enough','🔺 Pourquoi peu de gagnants suffisent')+tTip('exp'),`<form class="tri" oninput="ttTri(this)" onsubmit="return false" id="ttTriF">${tri.map(([n,t,v,a,b,s])=>`<label>${t} <output></output><input name="${n}" type="range" min="${a}" max="${b}" step="${s}" value="${TT.tri?.[n]??v}"></label>`).join('')}</form><div class="plan-grid" id="ttTriO" style="margin-top:12px"></div>
      <p class="fine">${T('القيم الأولى هي مثال الكتاب: 40% رابحة، ومتوسط ربح 1000$ مقابل خسارة 350$. حرّك المؤشرات لترى الأثر.','The starting values are the book’s example: 40% winners, average win $1,000 against a $350 loss. Move the sliders to see the effect.','Les valeurs de départ sont l’exemple du livre : 40 % de gagnants, gain moyen de 1 000 $ contre 350 $ de perte. Bougez les curseurs pour voir l’effet.')}</p>`,'span-2')}</div>${m?ttRepBox('monitor'):''}`;
  ttTri($t('ttTriF'));
}
const ttPlanName=k=>({exit10:T('5 وحدات، وخروج 10 أيام','5 units, 10-day exit','5 unités, sortie 10 jours'),exit20:T('5 وحدات، وخروج 20 يوماً','5 units, 20-day exit','5 unités, sortie 20 jours'),single:T('وحدة واحدة بلا تعزيز','One unit, no adds','Une unité, sans ajout')}[k]);
function ttPlans(P){
  return tTable([T('الطريقة','Method','Méthode'),T('الوحدات','Units','Unités'),T('النتيجة','Result','Résultat'),T('الحالة','State','État')],
    Object.entries(P).map(([k,v])=>`<tr><td><b>${ttPlanName(k)}</b></td><td class="num">${v.units}</td><td class="num ${tCol(v.r)}">${tR(v.r)}</td><td>${v.open?T('مفتوحة','Open','Ouverte'):`${ttWhy(v.reason)}<br><small>${B(v.exit_date)}</small>`}${v.ambiguous?`<br><small>${T('يوم ملتبس: قدّمنا الوقف','Unclear day: stop first','Jour ambigu : stop d’abord')}</small>`:''}</td></tr>`).join(''))+
    `<p class="fine">${T('الطرق الثلاث على الجلسات نفسها، قبل التكاليف. صفقة واحدة لا تكفي لتفضيل طريقة، فانظر الاختبار التاريخي.','All three on the same sessions, before costs. One trade cannot settle it; see the backtest.','Les trois sur les mêmes séances, avant coûts. Un seul trade ne tranche pas ; voyez le test historique.')}</p>`;
}
function ttTri(f){
  const v=TT.tri=Object.fromEntries(['p','w','l','c'].map(k=>[k,+f.elements[k].value]));
  f.querySelectorAll('label').forEach(l=>{const i=l.querySelector('input');l.querySelector('output').textContent=i.name==='p'?i.value+'%':'$'+i.value;});
  const e=v.p/100*v.w-(1-v.p/100)*v.l-v.c, be=(v.l+v.c)/(v.w+v.l)*100, $=x=>(x>=0?'+$':'−$')+Math.abs(x).toLocaleString('en-US',{maximumFractionDigits:0});
  $t('ttTriO').innerHTML=tPv(T('المتوقع في الصفقة الواحدة','Expected per trade','Attendu par trade'),$(e),e>=0?T('رابح إذا طالت التجربة','Profitable over many trades','Gagnant sur la durée'):T('خاسر إذا طالت التجربة','Loses over many trades','Perdant sur la durée'),e>=0)+
    tPv(T('بعد 100 صفقة','After 100 trades','Après 100 trades'),$(e*100))+tPv(T('نسبة التعادل','Break-even rate','Seuil d’équilibre'),tN(be)+'%',T('أقل نسبة ربح تغطي الخسائر','Lowest win rate that covers losses','Taux minimal pour couvrir les pertes'));
}

// ─── 6. المحفظة والمخاطرة ───
function ttPortfolio(){
  if(document.activeElement?.closest?.('#tt-market form'))return;   // لا نعيد الرسم أثناء الكتابة
  const s=tSet(), j=tJr(), dr=Math.min(tDrop(s),3), risk=tRisk(s), gross=tGross();
  const cnt=d=>j.open.filter(p=>p.dir===d).reduce((a,p)=>a+p.units.length,0), lo=cnt(1), sh=cnt(-1), all=lo+sh;
  const inp=(n,t,v,a)=>`<label>${t}<input name="${n}" type="number" value="${v}" ${a}></label>`;
  const c=j.closed, w=c.filter(t=>t.r>0), l=c.filter(t=>t.r<=0), av=a=>a.reduce((x,t)=>x+t.r,0)/a.length;
  $t('tt-market').innerHTML=`<div class="env-grid">
    ${tCard(T('💼 الحساب ومخاطرة الوحدة','💼 Account and unit risk','💼 Compte et risque par unité')+tTip('dd'),`<form class="calc" onchange="ttAcc(this)" onsubmit="return false">${inp('eq',T('رأس المال الآن ($)','Capital now ($)','Capital actuel ($)'),s.eq,'min="0" step="100"')+inp('peak',T('أعلى رأس مال بلغته ($)','Highest capital reached ($)','Plus haut capital atteint ($)'),s.peak,'min="0" step="100"')+inp('risk',T('المخاطرة الأساسية (%)','Base risk (%)','Risque de base (%)'),s.risk,'min="0.25" max="2" step="0.25"')}</form>
      <div class="plan-grid">${tPv(T('التراجع عن القمة','Below the peak','Sous le plus haut'),tN(s.peak?(1-s.eq/s.peak)*100:0)+'%')+tPv(T('مخاطرة الوحدة الآن','Unit risk now','Risque par unité'),tN(risk,2)+'%',B(usd(s.eq*risk/100)),true)}</div>
      <div class="env-steps">${[0,1,2,3].map(k=>`<div class="env-step${dr===k?' on':''}" style="--env-c:${['var(--green)','var(--blue)','var(--amber)','var(--red)'][k]}"><b>${tN(s.risk*Math.pow(.8,k),2)}%</b>${k?T(`تراجع ${k*10}%${k===3?' فأكثر':''}`,`${k*10}%${k===3?'+':''} down`,`−${k*10} %${k===3?' et plus':''}`):T('عند القمة','At peak','Au plus haut')}</div>`).join('')}</div>
      <p class="fine">${T('قاعدة الكتاب: كلما تراجع الحساب 10% خفّض المخاطرة الخُمس. وعندما يعود إلى قمته ترجع المخاطرة كاملة.','The book’s rule: each 10% drop cuts risk by a fifth. Back at the peak, full risk returns.','La règle du livre : chaque repli de 10 % réduit le risque d’un cinquième. De retour au plus haut, le risque redevient entier.')}</p>`)}
    ${tCard(T('📦 كم وحدة أحمل؟','📦 How many units do I hold?','📦 Combien d’unités ?')+tTip('unit'),`<div class="plan-grid">${tPv(T('وحدات الشراء','Long units','Unités à l’achat'),lo)+tPv(T('وحدات البيع','Short units','Unités à découvert'),sh)+tPv(T('المخاطرة الصافية','Net units','Unités nettes'),tN(Math.max(lo,sh)-Math.min(lo,sh)/2),T('الأكبر ناقص نصف الأصغر','larger minus half the smaller','la plus grande moins la moitié de l’autre'),true)+tPv(T('المال المستثمر','Money invested','Montant investi'),usd(gross),s.eq?B(tN(gross/s.eq*100,0)+'%'):'')}</div>
      <div class="env-bar" style="margin-top:12px"><div style="width:${Math.min(100,all/TT_TOTAL_CAP*100)}%;background:${all>=TT_TOTAL_CAP?'var(--red)':'var(--green)'}"></div></div>
      <p class="fine">${T(`${all} من ${TT_TOTAL_CAP} وحدة. حد السهم الواحد 5 وحدات، وهو من الكتاب. أما سقف ${TT_TOTAL_CAP} للمحفظة فاختيارنا. وإذا جمعت الشراء والبيع خفّف أحدهما خطر الآخر.`,`${all} of ${TT_TOTAL_CAP} units. The limit of 5 per stock is from the book; the portfolio cap of ${TT_TOTAL_CAP} is our choice. Longs and shorts partly offset each other.`,`${all} unités sur ${TT_TOTAL_CAP}. La limite de 5 par action vient du livre ; le plafond de ${TT_TOTAL_CAP} est notre choix. Achats et ventes à découvert se compensent en partie.`)}</p>`)}
    ${tCard(T('📒 المراكز المفتوحة','📒 Open positions','📒 Positions ouvertes'),`${ttOpenTable(j,s)}
      <div class="jr-msg" aria-live="polite">${esc(TT.msg.jr||'')}</div>
      <div class="sub-h">${T('تسجيل مركز جديد','Log a new position','Noter une position')}</div>
      <form class="jr-form" onsubmit="ttNew(event)"><label>${T('الرمز','Symbol','Symbole')}<input name="sym" required maxlength="10" placeholder="NVDA" autocomplete="off"></label>
        <label>${T('الاتجاه','Side','Sens')}<select name="dir"><option value="1">${tDir(1)}</option><option value="-1">${tDir(-1)}</option></select></label>
        <label>${T('النظام','System','Système')}<select name="sys"><option value="1">1</option><option value="2" selected>2</option></select></label>
        ${inp('price',T('السعر ($)','Price ($)','Prix ($)'),'','min="0.01" step="0.01" required')+inp('shares',T('عدد الأسهم','Shares','Actions'),'','min="1" step="1" required')}
        <button class="jr-btn pri" type="submit">＋ ${T('تسجيل','Log','Noter')}</button></form>
      <p class="fine">${T('تجلب المنصة N وتضع الوقف على بعد 2N. السجل محفوظ في هذا المتصفح، وهو منفصل عن سجل مينرفيني.','The platform fetches N and sets the stop 2N away. The log stays in this browser and is separate from the Minervini journal.','La plateforme récupère N et place le stop à 2N. Le journal reste dans ce navigateur, séparé de celui de Minervini.')}</p>`,'span-2')}
    ${tCard(T('📊 نتائجي','📊 My results','📊 Mes résultats'),c.length?`<div class="plan-grid">${tPv(T('الصفقات المغلقة','Closed trades','Trades clôturés'),c.length)+tPv(T('نسبة الرابحة','Win rate','Taux de gain'),tN(w.length/c.length*100,0)+'%')+tPv(T('متوسط الربح','Average win','Gain moyen'),tR(av(w)))+tPv(T('متوسط الخسارة','Average loss','Perte moyenne'),tR(av(l)))+tPv(T('المتوسط للصفقة','Average per trade','Moyenne par trade'),tR(av(c)),'',true,'exp')}</div>
      ${tTable([T('السهم','Stock','Action'),T('الاتجاه','Side','Sens'),T('المدة','Dates','Dates'),T('الوحدات','Units','Unités'),T('الربح أو الخسارة','Profit or loss','Gain ou perte'),'R'],
        c.slice(0,15).map(t=>`<tr><td><b>${esc(t.sym)}</b></td><td>${tDir(t.dir)}</td><td class="num">${t.from} → ${t.to}</td><td class="num">${t.units}</td><td class="num ${tCol(t.pnl)}">${t.pnl>=0?'+':'−'}${usd(Math.abs(t.pnl))}</td><td class="num ${tCol(t.r)}">${tR(t.r)}</td></tr>`).join(''))}`
      :`<p class="fine">${T('تظهر الأرقام هنا بعد إغلاق أول صفقة.','Numbers appear here after your first closed trade.','Les chiffres apparaissent après votre premier trade clôturé.')}</p>`,'span-2')}<div class="span-2" id="cmp-turtle"></div></div>`;
  cmpMount('turtle');
}
function ttOpenTable(j,s){
  if(!j.open.length)return `<p class="fine">${T('لا مراكز مفتوحة. سجّل أول وحدة من بوابة التداول.','No open positions. Log the first unit from the trade gate.','Aucune position. Notez la première unité depuis la porte Trading.')}</p>`;
  let basso='';
  const rows=j.open.map(p=>{
    const x=tPos(p), r=ttLoadMon(ttMonKey(p.sym,p)), m=r.monitor, last=p.units.at(-1), next=p.units.length<TT_MAX_UNITS?last.price+p.dir*last.n:null, tag=(k,t)=>`<span class="jr-tag ${k}">${t}</span>`;
    const st=r.loading?'⏳':!m?(r.error==='date_out_of_range'?`<small>${T('تبدأ المتابعة مع الجلسة القادمة','Starts with the next session','Commence à la prochaine séance')}</small>`:'—'):{hold:tag('good',T('احتفظ','Hold','Garder')),add:tag('good',T('عزّز','Add','Renforcer')),exit:tag('bad',T('اخرج','Exit','Sortir'))}[m.status];
    const per=m?p.dir*(m.last-p.stop):0, now=per*x.sh/s.eq*100, keep=Math.floor(s.eq*.02/per);   // المخاطرة القائمة عند باسو
    if(per>0&&s.eq&&now>2.005)basso+=tLi('w',T(`${p.sym}: مخاطرته الآن ${B(tN(now)+'%')} من رأس المال`,`${p.sym}: now ${tN(now)}% of capital at risk`,`${p.sym} : ${tN(now)} % du capital en risque`),T(`للعودة إلى 2% أبقِ ${keep} من أصل ${x.sh}.`,`To return to 2%, keep ${keep} of ${x.sh} shares.`,`Pour revenir à 2 %, gardez ${keep} actions sur ${x.sh}.`));
    return `<tr><td><b>${esc(p.sym)}</b><br><small>${tDir(p.dir)} · ${T('نظام','System','Système')} ${p.sys}</small></td><td class="num">${p.units.length} / 5<br><small>${x.sh}</small></td><td class="num">${usd(x.avg)}</td><td class="num">${m?usd(m.last):'—'}</td><td class="num">${usd(p.stop)}</td><td class="num">${next?usd(next):'—'}</td><td class="num ${m?tCol(m.r):''}">${m?tR(m.r):'—'}</td><td>${st}</td>
      <td><form class="tt-act" onsubmit="return false"><input id="ttPx-${p.id}" type="number" step="0.01" min="0.01" aria-label="${T('السعر','Price','Prix')}" value="${(m?m.last:last.price).toFixed(2)}"><button class="jr-btn" type="button" onclick="this.blur();ttAct(${p.id},'add')" ${next?'':'disabled'}>＋ ${T('وحدة','unit','unité')}</button><button class="jr-btn" type="button" onclick="this.blur();ttAct(${p.id},'close')">${T('إغلاق','Close','Clôturer')}</button></form></td></tr>`;}).join('');
  return tTable([T('السهم','Stock','Action'),T('الوحدات والأسهم','Units and shares','Unités et actions'),T('متوسط السعر','Average price','Prix moyen'),T('السعر الآن','Price now','Prix actuel'),T('وقف الكل','Stop for all','Stop commun'),T('التعزيز القادم','Next add','Prochain ajout'),T('النتيجة','Result','Résultat'),T('القاعدة تقول','The rule says','La règle dit'),T('سجّل بسعر','Log at price','Noter au prix')],rows)+
    (basso?`<div class="jr-sug"><p style="font-weight:700">🧭 ${T('ملاحظة من توم باسو، وليست من قواعد السلاحف','A note from Tom Basso, not a Turtle rule','Note d’après Tom Basso, hors règles des Tortues')}${tTip('basso')}</p><ul class="why-list">${basso}</ul></div>`:'');
}
function ttAcc(f){
  const v=k=>+f.elements[k].value||0;
  tSetSave({eq:Math.max(0,v('eq')),peak:Math.max(v('peak'),v('eq'),0),risk:Math.max(.25,Math.min(2,v('risk')||2))});
  document.activeElement?.blur(); ttPortfolio();
}
async function ttNew(e){
  e.preventDefault(); const f=Object.fromEntries(new FormData(e.target)), sym=f.sym.trim().toUpperCase();
  document.activeElement?.blur(); TT.msg.jr='⏳'; ttPortfolio();
  try{
    const d=TT.data?.sym===sym?TT.data:await ttFetch(sym);
    TT.msg.jr=ttOpenPos({sym,dir:+f.dir,sys:+f.sys,price:+f.price,n:d.n,shares:Math.floor(+f.shares)})||T(`سُجّل ${sym}.`,`${sym} logged.`,`${sym} notée.`);
  }catch(err){TT.msg.jr=T(`تعذّر جلب N للسهم ${sym}، فلم نسجّل المركز.`,`Could not fetch N for ${sym}, so nothing was logged.`,`Impossible de récupérer N pour ${sym} ; rien n’a été noté.`);}
  if(ttOn()&&currentGate==='market')ttPortfolio();
}

// ─── 7. الاختبار والتعلّم ───
const ttVar=k=>({s1:tSys(1),s2:tSys(2),s1_nofilter:T('النظام الأول بلا مرشّح','System 1 without the filter','Système 1 sans filtre'),s2_single:T('النظام الثاني بلا تعزيز','System 2 without adds','Système 2 sans ajouts'),both:T('النظامان معاً','Both systems','Les deux systèmes'),hold:T('شراء واحتفاظ','Buy and hold','Acheter et garder')}[k]);
const ttWarn=k=>({
  survivorship_bias:T('الأسهم هي القائمة الحالية. فالشركات التي فشلت وخرجت من المؤشر غائبة، وهذا يجمّل النتائج.','The stocks are today’s list. Companies that failed and left the index are missing, which flatters the results.','Les actions sont celles d’aujourd’hui. Les sociétés qui ont échoué et quitté l’indice manquent, ce qui embellit les résultats.'),
  adjusted_prices_only:T('الأسعار معدّلة للتوزيعات والتجزئة من Yahoo.','Prices are adjusted for dividends and splits (Yahoo).','Prix ajustés des dividendes et divisions (Yahoo).'),
  paper_only:T('نتائج على الورق، لا صفقات فعلية.','Paper results, not real trades.','Résultats sur papier, pas de vrais trades.'),
  stocks_not_futures:T('السلاحف تداولوا عقوداً آجلة على سلع وعملات وسندات. والأسهم تتحرك معاً، فالتنويع هنا أضعف.','The Turtles traded futures on commodities, currencies and bonds. Stocks move together, so diversification is weaker here.','Les Tortues traitaient des contrats à terme sur matières premières, devises et obligations. Les actions bougent ensemble : la diversification est plus faible ici.'),
  small_sample:T('العيّنة أقل من 100 صفقة، فالنتائج غير مستقرة.','Fewer than 100 trades, so results are unstable.','Moins de 100 trades : résultats instables.'),
  short_costs:T('البيع على المكشوف له كلفة استعارة لم نحسبها.','Short selling has borrowing costs we did not include.','La vente à découvert a un coût d’emprunt non compté.')}[k]||k);
const ttBest=P=>['s1','s2','both'].reduce((a,k)=>P[k].cagr>P[a].cagr?k:a,'s1');
function ttLearn(){
  const r=TT.bt, c=r?.config||{}, ok=r&&!r.error;
  const sel=(n,t,o,v)=>`<label>${t}<select name="${n}">${o.map(([k,x])=>`<option value="${k}"${String(k)===String(v)?' selected':''}>${x}</option>`).join('')}</select></label>`;
  const num=(n,t,v,a)=>`<label>${t}<input name="${n}" type="number" value="${v}" ${a}></label>`;
  $t('tt-learn').innerHTML=tCard(T('🧪 اختبار تاريخي لقواعد السلاحف','🧪 Backtest of the Turtle rules','🧪 Test historique des règles des Tortues'),`<form class="bt-form" onsubmit="ttBtRun(event)">${
      sel('list',T('الأسهم','Stocks','Actions'),[['leaders30','Leaders 30'],['nasdaq50','Nasdaq 50'],['sp100','S&P 100'],['broad','S&P 500 (~250)']],r?.universe||'sp100')+
      sel('years',T('السنوات','Years','Années'),[[3,3],[5,5],[10,10]],r?.lookback_years||5)+
      sel('short',T('الاتجاه','Side','Sens'),[['',T('شراء فقط','Long only','Achat seul')],['1',T('شراء وبيع على المكشوف','Long and short','Achat et découvert')]],c.short?'1':'')+
      num('risk',T('مخاطرة الوحدة (%)','Unit risk (%)','Risque par unité (%)'),c.risk??2,'min="0.25" max="2" step="0.25"')+
      num('cost',T('التكلفة لكل صفقة (%)','Cost per trade (%)','Coût par trade (%)'),c.cost??.2,'min="0" max="2" step="0.05"')+
      sel('leverage',T('الرافعة','Leverage','Levier'),[[1,T('بلا رافعة','None','Aucun')],[2,'×2'],[3,'×3']],c.leverage||1)}
    <button class="scan-btn" type="submit" ${TT.btBusy?'disabled':''}>▶ ${T('تشغيل الاختبار','Run the test','Lancer le test')}</button></form>
    <div class="jr-msg" id="ttBtMsg" aria-live="polite">${TT.btMsg}</div>
    <p class="fine">${T('نطبّق القواعد يوماً بيوم، وكل قرار يعرف ماضيه فقط. الدخول بسعر الكسر، أو بسعر الافتتاح إذا قفز السعر فوقه.','The rules run day by day, and every decision sees only the past. Entry is at the breakout price, or at the open if the price gaps beyond it.','Les règles s’appliquent jour après jour, chaque décision ne voyant que le passé. Entrée au prix de cassure, ou à l’ouverture si le prix a sauté au-delà.')}</p>`)+
    `<div style="margin-top:16px">${ok?ttBtOut(r):r?`<p class="fine">${T('لا صفقات كافية في هذه البيانات. جرّب قائمة أوسع أو سنوات أكثر.','Not enough trades in this data. Try a wider list or more years.','Pas assez de trades. Essayez une liste plus large ou plus d’années.')}</p>`:''}</div>${ok?ttRepBox('learn'):''}`;
  if(ok)ttBtChart(r);
}
function ttBtOut(r){
  const P=r.portfolio, H=P.hold, b=ttBest(P), beat=H&&P[b].cagr>H.cagr, ci=a=>a&&Number.isFinite(a[0])?B(`[${tN(a[0],2)}, ${tN(a[1],2)}]`):'—';
  const yr=k=>`${ttVar(k)}: ${B(tP(P[k].cagr))} ${T('سنوياً، وأكبر تراجع','a year, worst drop','par an, pire repli')} ${B(tP(P[k].max_drawdown))}.`;
  const rule=([k,m])=>m.n?`<tr><td><b>${ttVar(k)}</b></td><td class="num">${m.n}</td><td class="num">${m.win_rate}%</td><td class="num up">${tR(m.avg_win)}</td><td class="num dn">${tR(m.avg_loss)}</td><td class="num ${tCol(m.expectancy)}">${tR(m.expectancy)}<br><small>${ci(m.expectancy_ci)}</small></td><td class="num ${tCol(m.without_top5)}">${tR(m.without_top5)}</td><td class="num">${m.avg_days}</td></tr>`:`<tr><td><b>${ttVar(k)}</b></td><td class="num">0</td><td colspan="6">—</td></tr>`;
  return `<div class="bt-warn"><b>⚠️ ${T('حدود هذه النتائج','Limits of these results','Limites de ces résultats')}</b><ul>${r.warnings.map(w=>`<li>${ttWarn(w)}</li>`).join('')}</ul></div>
    ${H?`<div class="card" style="margin-bottom:16px"><div class="decision" data-kind="${beat?'go':'wait'}"><span class="d-ico">${beat?'✅':'⚖️'}</span><div><div class="d-t">${beat?T('تفوقت السلاحف على الاحتفاظ في هذه المدة','The Turtles beat buy and hold in this period','Les Tortues ont battu l’achat simple sur la période'):T('الاحتفاظ بالأسهم كان أربح في هذه المدة','Simply holding the stocks earned more in this period','Garder les actions a rapporté plus sur la période')}</div><div class="d-s">${yr(b)} ${yr('hold')}</div></div></div></div>`:''}
    <div class="env-grid">${tCard(T('💰 محفظة واحدة من البداية إلى النهاية','💰 One portfolio, start to finish','💰 Un seul portefeuille, du début à la fin'),`<div class="mini-chart"><canvas id="ttCurve"></canvas></div>${
      tTable([T('الطريقة','Method','Méthode'),T('في السنة','Per year','Par an'),T('المجموع','Total','Total'),T('أكبر تراجع','Worst drop','Pire repli'),T('وحدات نُفّذت','Units taken','Unités prises'),T('وحدات تُركت','Units skipped','Unités laissées')],
        ['s1','s2','both','hold'].filter(k=>P[k]).map(k=>`<tr><td><b>${ttVar(k)}</b></td><td class="num ${tCol(P[k].cagr)}">${tP(P[k].cagr)}</td><td class="num ${tCol(P[k].total_pct)}">${tP(P[k].total_pct)}</td><td class="num dn">${tP(P[k].max_drawdown)}</td><td class="num">${P[k].units_taken??'—'}</td><td class="num">${P[k].units_skipped??'—'}</td></tr>`).join(''))}
      <p class="fine">${T('نترك الوحدة إذا نفد المال أو بلغنا 12 وحدة. وعند تزاحم الإشارات نقدّم السهم الأهدأ، وهذا الترتيب اختيارنا.','A unit is skipped when the money runs out or 12 units are held. When signals compete, the calmest stock goes first; that order is our choice.','Une unité est laissée quand l’argent manque ou que 12 unités sont prises. Si les signaux se bousculent, l’action la plus calme passe d’abord ; cet ordre est notre choix.')}</p>`,'span-2')}
    ${tCard(T('⚖️ الصفقات حسب القاعدة','⚖️ Trades by rule','⚖️ Les trades selon la règle'),tTable([T('القاعدة','Rule','Règle'),T('الصفقات','Trades','Trades'),T('الرابحة','Winners','Gagnants'),T('متوسط الربح','Average win','Gain moyen'),T('متوسط الخسارة','Average loss','Perte moyenne'),T('المتوقع للصفقة','Expected per trade','Attendu par trade'),T('بلا أفضل 5%','Without the top 5%','Sans les 5 % meilleurs'),T('الأيام','Days','Jours')],Object.entries(r.comparison).map(rule).join(''))+
      `<p class="fine">${T('بين القوسين مدى الثقة 95%. إذا ضم الصفر فلا دليل على ربح ثابت. وعمود «بلا أفضل 5%» يبيّن كم يعتمد النظام على صفقات قليلة كبيرة.','Brackets show the 95% range. If it includes zero there is no proof of a steady edge. “Without the top 5%” shows how much the system leans on a few big trades.','Entre crochets, l’intervalle à 95 %. S’il contient zéro, aucun avantage n’est prouvé. « Sans les 5 % meilleurs » montre combien le système dépend de quelques gros trades.')}</p>`,'span-2')}
    ${r.sides?tCard(T('↕️ الشراء مقابل البيع على المكشوف','↕️ Long versus short','↕️ Achat contre découvert'),tTable([T('النظام','System','Système'),T('الاتجاه','Side','Sens'),T('الصفقات','Trades','Trades'),T('الرابحة','Winners','Gagnants'),T('المتوقع','Expected','Attendu')],
      ['s1','s2'].flatMap(k=>[['long',1],['short',-1]].map(([n,d])=>{const m=r.sides[k][n];return `<tr><td>${ttVar(k)}</td><td>${tDir(d)}</td><td class="num">${m.n}</td><td class="num">${m.n?m.win_rate+'%':'—'}</td><td class="num ${tCol(m.expectancy)}">${tR(m.expectancy)}</td></tr>`;})).join('')),'span-2'):''}
    ${tCard(T('📅 سنة بعد سنة','📅 Year by year','📅 Année par année'),tTable([T('السنة','Year','Année'),T('النظام الأول','System 1','Système 1'),T('النظام الثاني','System 2','Système 2')],r.years.map(y=>`<tr><td class="num">${y.year}</td>${['s1','s2'].map(k=>y[k].n?`<td class="num ${tCol(y[k].expectancy)}">${tR(y[k].expectancy)} <small>(${y[k].n})</small></td>`:'<td>—</td>').join('')}</tr>`).join(''))+`<p class="fine">${T('المتوسط للصفقة الواحدة، وعدد الصفقات بين القوسين.','Average per trade, with the number of trades in brackets.','Moyenne par trade, nombre de trades entre parenthèses.')}</p>`)}
    ${tCard(T('🏆 أكبر خمس صفقات','🏆 The five biggest trades','🏆 Les cinq plus gros trades'),tTable([T('السهم','Stock','Action'),T('النظام','System','Système'),T('الاتجاه','Side','Sens'),T('الدخول','Entry','Entrée'),T('الأيام','Days','Jours'),T('النتيجة','Result','Résultat')],r.top_trades.map(t=>`<tr><td><b>${esc(t.sym)}</b></td><td>${t.system}</td><td>${tDir(t.dir)}</td><td class="num">${t.date}</td><td class="num">${t.days}</td><td class="num ${tCol(t.r)}">${tR(t.r)}</td></tr>`).join('')))}</div>
    <p class="fine">${B(`${r.period[0]} → ${r.period[1]}`)} · ${T(`عدد الأسهم ${r.symbols}`,`${r.symbols} stocks`,`${r.symbols} actions`)} · ${B(`${r.rules_version} · ${r.data_version}`)}</p>`;
}
function ttBtChart(r){
  const col={s1:'#2c7be5',s2:'#00c364',both:'#7c5cfc',hold:'#6b7a99'}, keys=Object.keys(col).filter(k=>r.portfolio[k]);
  const dates=[...new Set(keys.flatMap(k=>r.portfolio[k].curve.map(x=>x[0])))].sort();
  ttDraw('ttCurve',{type:'line',data:{labels:dates,datasets:keys.map(k=>{const m=new Map(r.portfolio[k].curve);return {label:ttVar(k),data:dates.map(d=>m.has(d)?+(m.get(d)*100).toFixed(1):null),borderColor:col[k],borderWidth:2,borderDash:k==='hold'?[6,4]:undefined,pointRadius:0,spanGaps:true};})},
    options:{plugins:{legend:ttLegend},scales:{x:{ticks:{maxTicksLimit:6},grid:{display:false}},y:{position:'right'}}}});
}
async function ttBtRun(e){
  e.preventDefault(); if(TT.btBusy)return;
  const cfg=Object.fromEntries(new FormData(e.target)); TT.btBusy=true; e.target.querySelector('button').disabled=true;
  const say=(calc,p)=>{TT.btMsg=`⏳ ${calc?T('جارٍ حساب الصفقات','Working through the trades','Calcul des trades'):T('جارٍ جلب الأسعار التاريخية','Loading past prices','Chargement des prix passés')} ${Math.round((p||0)*100)}%`;const x=$t('ttBtMsg');if(x)x.textContent=TT.btMsg;};
  say();
  try{
    const s=await fetch('/api/backtest/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...cfg,system:'turtle'})});
    const {job}=await s.json(); if(!job)throw new Error('start');
    for(let miss=0;;){
      await new Promise(x=>setTimeout(x,1500));
      const j=await fetch('/api/backtest/status/'+job).then(q=>q.ok?q.json():null).catch(()=>null);
      if(!j){if(++miss>5)throw new Error('lost');continue;}
      if(j.status==='error')throw new Error('job');
      if(j.status==='done'){TT.bt=j.result;LS.set('turtle_bt_last',j.result);break;}
      say(j.status!=='fetching',j.progress);
    }
    TT.btMsg='';
  }catch(err){TT.btMsg=T('تعذّر الاختبار. حاول مرة أخرى بعد قليل.','The test failed. Try again in a moment.','Le test a échoué. Réessayez dans un instant.');}
  TT.btBusy=false; if(ttOn()&&currentGate==='learn')ttLearn();
}

// ═══ التقارير المكتوبة ═══
function ttRepBox(k){
  const t={analysis:T('ماذا يعني هذا السهم للسلاحف؟','What does this stock mean to a Turtle?','Que voit une Tortue dans cette action ?'),forecast:T('ماذا تعني نتيجة التنبؤ؟','What does the forecast mean?','Que signifie la prévision ?'),trade:T('لماذا هذه الخطة؟','Why this plan?','Pourquoi ce plan ?'),monitor:T('ماذا أفعل بالصفقة الآن؟','What do I do with the trade now?','Que faire du trade maintenant ?'),learn:T('ماذا يقول الاختبار التاريخي؟','What does the backtest say?','Que dit le test historique ?')}[k];
  const miss=k==='forecast'&&!fcCurve(TT.data.sym).points.length, L=repL();
  return `<div class="rep card"><div class="rep-head"><button class="rep-btn" ${miss?'disabled':''} onclick="TT.rep['${k}']=!TT.rep['${k}'];ttRender()">📝 ${T('تقرير مكتوب: ','Written report: ','Rapport écrit : ')}${t}</button>
    <span class="rep-note">${miss?REP_UI[L].nofc:T('تكتبه المنصة من الأرقام مباشرة، بلا ذكاء اصطناعي ولا كلفة.','Written by the platform straight from the numbers, with no AI and no cost.','Rédigé par la plateforme à partir des chiffres, sans IA ni coût.')}</span></div>
    ${TT.rep[k]&&!miss?`<article class="rep-out" lang="${L}">${repHtml(ttReport(k))}</article>`:''}</div>`;
}
function ttReport(k){
  const d=TT.data, out=[], H=(...a)=>out.push('## '+T(...a)), P=(...a)=>out.push(T(...a));
  ({learn:ttRepLearn,analysis:ttRepAnalysis,trade:ttRepTrade,forecast:ttRepForecast,monitor:ttRepMonitor}[k])(H,P,out,d);
  out.push(DISC[repL()]); return out.join('\n\n');
}
const ttPlain=x=>x.replace(/<[^>]+>/g,'');
function ttRepLearn(H,P,out){
  const r=TT.bt, C=r.comparison, F=r.portfolio, b=ttBest(F), a=F[b], h=F.hold;
  H('الخلاصة','The short version','L’essentiel');
  P(`اختبرنا القواعد على ${r.symbols} سهماً من ${r.period[0]} إلى ${r.period[1]}. أفضل محفظة للسلاحف كانت «${ttVar(b)}». ربحت ${tP(a.cagr)} في السنة، وبلغ أكبر تراجع ${tP(a.max_drawdown)}. أما شراء الأسهم نفسها والاحتفاظ بها فأعطى ${tP(h?.cagr)} في السنة، وأكبر تراجع ${tP(h?.max_drawdown)}.`,
    `We ran the rules on ${r.symbols} stocks from ${r.period[0]} to ${r.period[1]}. The best Turtle portfolio was “${ttVar(b)}”: ${tP(a.cagr)} a year with a worst drop of ${tP(a.max_drawdown)}. Buying the same stocks and holding them gave ${tP(h?.cagr)} a year with a worst drop of ${tP(h?.max_drawdown)}.`,
    `Nous avons appliqué les règles à ${r.symbols} actions du ${r.period[0]} au ${r.period[1]}. Le meilleur portefeuille Tortues était « ${ttVar(b)} » : ${tP(a.cagr)} par an, pire repli ${tP(a.max_drawdown)}. Acheter et garder les mêmes actions a donné ${tP(h?.cagr)} par an, pire repli ${tP(h?.max_drawdown)}.`);
  const m=C.s2.n?C.s2:C.s1, two=C.s2.n;
  H('كم مرة يربح النظام؟','How often does it win?','Gagne-t-il souvent ?');
  P(`ربح النظام ${two?'الثاني':'الأول'} ${m.win_rate}% من صفقاته. ومتوسط الربح ${tR(m.avg_win)} مقابل خسارة ${tR(m.avg_loss)}، فالمتوقع للصفقة ${tR(m.expectancy)}. ولو فاتتك أفضل 5% من الصفقات لصار ${tR(m.without_top5)}. ولذلك لا يصح أن تختار من الإشارات ما يعجبك.`,
    `System ${two?2:1} won ${m.win_rate}% of its trades. The average win was ${tR(m.avg_win)} against an average loss of ${tR(m.avg_loss)}, which gives ${tR(m.expectancy)} per trade. Miss the best 5% of trades and that becomes ${tR(m.without_top5)}. That is why you cannot pick only the signals you like.`,
    `Le système ${two?2:1} a gagné ${m.win_rate} % de ses trades. Le gain moyen était de ${tR(m.avg_win)} contre une perte moyenne de ${tR(m.avg_loss)}, soit ${tR(m.expectancy)} par trade. Sans les 5 % meilleurs trades, cela devient ${tR(m.without_top5)}. On ne peut donc pas choisir seulement les signaux qui plaisent.`);
  if(two&&C.s2_single.n){H('هل أفاد التعزيز؟','Did adding units help?','Renforcer a-t-il aidé ?');
    P(`بلا تعزيز كان المتوقع ${tR(C.s2_single.expectancy)} للصفقة، ومع خمس وحدات ${tR(C.s2.expectancy)}. التعزيز يكبّر الاتجاهات الطويلة، لكنه يزيد الخسارة حين ينعكس السعر سريعاً.`,`Without adds the expected result was ${tR(C.s2_single.expectancy)} per trade; with up to five units, ${tR(C.s2.expectancy)}. Adding magnifies long trends but makes quick reversals cost more.`,`Sans ajouts, le résultat attendu était de ${tR(C.s2_single.expectancy)} par trade ; avec cinq unités au plus, ${tR(C.s2.expectancy)}. Renforcer amplifie les longues tendances mais alourdit les retournements rapides.`);}
  H('الحدود','Limits','Limites'); out.push(r.warnings.map(ttWarn).join(' '));
}
function ttRepAnalysis(H,P,out,d){
  const dec=tDecision(d), s1=d.s1, s2=d.s2, blocked=s1.blocked, L=d.dir>0, a=L?s1.long_level:s1.short_level, b=L?s2.long_level:s2.short_level;
  H('الخلاصة','The short version','L’essentiel');
  out.push(`${d.sym}: ${usd(d.cur)}. ${dec.t}. ${ttPlain(dec.s)}`);
  H('كيف يتحرك السهم؟','How does the stock move?','Comment bouge l’action ?');
  P(`يتحرك ${d.sym} عادةً ${usd(d.n)} في اليوم، أي ${tN(d.n_pct)}% من سعره. هذا هو N. وهو الآن ${tN(d.n_ratio*100,0)}% من متوسطه خلال سنة، فالسهم ${d.n_ratio<=1?'أهدأ من المعتاد':'أكثر حركة من المعتاد'}. ومن N نحسب الوقف وعدد الأسهم.`,
    `${d.sym} usually moves ${usd(d.n)} a day, or ${tN(d.n_pct)}% of its price. That is N. It is now ${tN(d.n_ratio*100,0)}% of its one-year average, so the stock is ${d.n_ratio<=1?'calmer':'livelier'} than usual. The stop and the number of shares both come from N.`,
    `${d.sym} bouge d’habitude de ${usd(d.n)} par jour, soit ${tN(d.n_pct)} % de son prix. C’est N. Il est à ${tN(d.n_ratio*100,0)} % de sa moyenne sur un an : l’action est plus ${d.n_ratio<=1?'calme':'agitée'} que d’habitude. Le stop et le nombre d’actions viennent de N.`);
  H('ما المستويات التي تهمنا؟','Which levels matter?','Quels niveaux comptent ?');
  P(`${tLvl(d.dir,20)}: ${usd(a)}. و${tLvl(d.dir,55)}: ${usd(b)}. كسر الأول إشارة النظام السريع، وكسر الثاني إشارة النظام الأبطأ.${blocked?' لكن إشارة 20 يوماً السابقة ربحت، فيمنعنا المرشّح من التالية.':''}`,
    `The ${tLvl(d.dir,20)} is ${usd(a)} and the ${tLvl(d.dir,55)} is ${usd(b)}. Breaking the first is the fast system’s signal; breaking the second is the slower system’s.${blocked?' But the last 20-day signal won, so the filter skips the next one.':''}`,
    `Le ${tLvl(d.dir,20)} est ${usd(a)}, le ${tLvl(d.dir,55)} est ${usd(b)}. Franchir le premier est le signal du système rapide ; franchir le second, celui du système lent.${blocked?' Mais le dernier signal de 20 jours a gagné : le filtre écarte le suivant.':''}`);
  H('ماذا حدث في السابق؟','What happened before?','Et par le passé ?');
  P(`عدد إشاراته المغلقة في سنتين ${d.history_n}، ومجموعها ${tR(d.history_r)} على الورق. هذا عدد قليل، فلا تبنِ عليه حكماً.`,`It gave ${d.history_n} closed signals in two years, adding up to ${tR(d.history_r)} on paper. That is a small number, so do not judge by it.`,`Elle a donné ${d.history_n} signaux clôturés en deux ans, pour un total de ${tR(d.history_r)} sur papier. C’est peu : n’en tirez pas de conclusion.`);
}
function ttRepTrade(H,P,out,d){
  const p=tPlan(d), dec=tDecision(d,p), s=tSet(), price=TT.msg.price??p.entry, u=tUnit(price,d.n,s), ex=p.managed===2?20:10;
  H('الخلاصة','The short version','L’essentiel'); out.push(`${dec.t}. ${ttPlain(dec.s)}`);
  H('كم الحجم؟','How much?','Combien ?');
  P(`تخاطر الوحدة بـ${tN(u.risk,2)}% من رأس مالك، أي ${usd(s.eq*u.risk/100)}. والمسافة إلى الوقف ${usd(2*d.n)} للسهم. فالحجم المناسب ${u.shares<1?'أقل من سهم واحد':rShares('ar',u.shares)}${u.capped?' بعد مراعاة المال المتاح':''}، والقيمة ${usd(u.shares*price)}.`,
    `One unit risks ${tN(u.risk,2)}% of your capital, or ${usd(s.eq*u.risk/100)}. The stop is ${usd(2*d.n)} per share away. That gives ${rShares('en',u.shares)}${u.capped?' after your buying-power limit':''}, worth ${usd(u.shares*price)}.`,
    `Une unité risque ${tN(u.risk,2)} % de votre capital, soit ${usd(s.eq*u.risk/100)}. Le stop est à ${usd(2*d.n)} par action. Cela donne ${rShares('fr',u.shares)}${u.capped?' compte tenu de votre pouvoir d’achat':''}, pour ${usd(u.shares*price)}.`);
  H('متى أخرج؟','When do I get out?','Quand sortir ?');
  const st=usd(price-p.dir*2*d.n), add=usd(price+p.dir*d.n);
  P(`إذا بلغ السعر ${st} فاخرج فوراً. وإذا سار لصالحك فأضف وحدة عند ${add}، وانقل وقف الجميع معها. بعد ذلك لا تخرج لأنك رابح، بل انتظر أن يكسر السعر ${tLvl(-p.dir,ex)}. ستعيد جزءاً من الربح قبل الخروج، وهذا ثمن البقاء في الاتجاهات الكبيرة.`,
    `If the price reaches ${st}, get out at once. If it goes your way, add a unit at ${add} and move the stop of all units. After that you do not leave because you are ahead; you wait for the price to break its ${tLvl(-p.dir,ex)}. You will give back part of the gain before leaving. That is the price of staying in big trends.`,
    `Si le prix atteint ${st}, sortez aussitôt. S’il va dans votre sens, ajoutez une unité à ${add} et déplacez le stop de toutes. Ensuite, on ne sort pas parce qu’on gagne ; on attend que le prix casse son ${tLvl(-p.dir,ex)}. Vous rendrez une partie du gain avant de sortir : c’est le prix à payer pour rester dans les grandes tendances.`);
  if(p.dir<0){H('تنبيه عن البيع على المكشوف','A word on short selling','À propos de la vente à découvert');P('خسارة البيع على المكشوف لا سقف لها إذا قفز السعر صعوداً. وتحتاج إلى حساب بالهامش، وتدفع كلفة استعارة السهم.','A short can lose without limit if the price jumps up. It needs a margin account and you pay to borrow the stock.','Une vente à découvert peut perdre sans limite si le prix bondit. Il faut un compte sur marge et payer l’emprunt de l’action.');}
}
function ttRepForecast(H,P,out,d){
  const pts=fcCurve(d.sym).points, x=pts.find(p=>p.h===+$t('forecastForm').elements.horizon.value)||pts.at(-1), v=usd(x.pivot);
  H('ماذا قال التنبؤ؟','What did the forecast say?','Que dit la prévision ?');
  P(`احتمال أن يبلغ ${d.sym} مستوى ${v} خلال ${x.h} جلسة هو ${x.p}%، أي ${rIn10('ar',x.p)}.${x.partial?' وهو تقدير جزئي، لأن بعض النماذج لم يجب.':''}`,`The chance that ${d.sym} reaches ${v} within ${x.h} sessions is ${x.p}%, ${rIn10('en',x.p)}.${x.partial?' It is a partial estimate because some models did not answer.':''}`,`La probabilité que ${d.sym} atteigne ${v} en ${x.h} séances est de ${x.p} %, soit ${rIn10('fr',x.p)}.${x.partial?' C’est une estimation partielle : certains modèles n’ont pas répondu.':''}`);
  H('كيف تستعمله مع السلاحف؟','How does it fit the Turtles?','Quel usage avec les Tortues ?');
  P('السلاحف لا يتنبؤون. ينتظرون الكسر ثم ينفّذون. فاستعمل الاحتمال لترتيب ما تراقبه، لا لتدخل قبل الكسر ولا لتترك إشارة وقعت. وبلوغ المستوى لا يعني الربح، فأكثر الكسور تفشل.','The Turtles do not forecast. They wait for the breakout, then act. Use the chance to order your watchlist, not to enter early or to skip a signal that came. And reaching the level does not mean a profit: most breakouts fail.','Les Tortues ne prévoient pas. Elles attendent la cassure, puis agissent. Servez-vous de la probabilité pour classer vos actions suivies, pas pour entrer trop tôt ni pour ignorer un signal. Et atteindre le niveau n’est pas un gain : la plupart des cassures échouent.');
  if(Math.abs(x.pivot-d.fc_level)>.005)P(`انتبه: حُسب التنبؤ على مستوى ${v}، والمستوى الآن ${usd(d.fc_level)}. شغّله من جديد.`,`Note: the forecast used ${v}, but the level is now ${usd(d.fc_level)}. Run it again.`,`Attention : la prévision portait sur ${v}, le niveau est maintenant ${usd(d.fc_level)}. Relancez-la.`);
}
function ttRepMonitor(H,P,out,d){
  const pos=tJr().open.find(x=>x.sym===d.sym), r=TT.mon[ttMonKey(d.sym,pos,TT.sys||d.system,d.dir)], m=r.monitor;
  H('ماذا أفعل الآن؟','What do I do now?','Que faire maintenant ?');
  if(m.exited)P(`انتهت هذه الصفقة على الورق في ${m.exited.date}، ونتيجتها ${tR(m.r)}. لا شيء تفعله حتى تأتي إشارة جديدة.`,`This paper trade ended on ${m.exited.date} at ${tR(m.r)}. There is nothing to do until a new signal comes.`,`Ce trade sur papier s’est terminé le ${m.exited.date} à ${tR(m.r)}. Rien à faire avant un nouveau signal.`);
  else if(m.status==='exit')P('تقول القاعدة: اخرج بكل الوحدات. لا تنتظر عودة السعر.','The rule says: exit every unit. Do not wait for the price to come back.','La règle dit : sortez toutes les unités. N’attendez pas que le prix revienne.');
  else if(m.status==='add')P(`بلغ السعر مستوى التعزيز ${usd(m.next_add)}. تسمح القاعدة بوحدة جديدة، ثم ينتقل وقف الجميع.`,`The price reached the add level, ${usd(m.next_add)}. The rule allows one more unit, then the stop of all units moves.`,`Le prix a atteint le niveau d’ajout, ${usd(m.next_add)}. La règle autorise une unité de plus, puis le stop de toutes les unités suit.`);
  else P(`لا شيء سوى الانتظار. مضت على الصفقة ${m.days} جلسة، ونتيجتها ${tR(m.r)}.`,`Nothing but wait. The trade is ${m.days} sessions old and stands at ${tR(m.r)}.`,`Rien, sinon attendre. Le trade a ${m.days} séances et en est à ${tR(m.r)}.`);
  if(!m.exited){H('أين الخط الأحمر؟','Where is the line?','Où est la limite ?');
    P(`الوقف ${usd(m.stop)}، ومستوى الخروج ${usd(m.exit_level)}. أيهما بلغه السعر أولاً ينهي الصفقة. ومستوى الخروج يتغير كل يوم، فراجعه بعد الإغلاق.`,`The stop is ${usd(m.stop)} and the exit level ${usd(m.exit_level)}. Whichever is reached first ends the trade. The exit level changes daily, so check it after the close.`,`Le stop est à ${usd(m.stop)} et le niveau de sortie à ${usd(m.exit_level)}. Le premier atteint met fin au trade. Le niveau de sortie change chaque jour : vérifiez-le après la clôture.`);}
  H('مقارنة طرق الخروج','Comparing the exits','Comparaison des sorties');
  out.push(Object.entries(r.plans).map(([x,v])=>`${ttPlanName(x)}: ${tR(v.r)}`).join(T('؛ ','; ',' ; '))+'.');
}

// ═══ قائمة المراقبة والتنبيهات ═══
const ttSnap=d=>({status:d.status,dir:d.dir,dist:d.dist_n,pivot:d.pivot,at:new Date().toISOString()});
function ttCheckWatch(list){
  const w=watchSet(), a=LS.get('turtle_alerts',[]), inn=s=>s==='signal'||s==='trend';
  for(const d of list){
    const e=w[d.sym]; if(!e)continue;
    const was=e.last?.status;
    const k=d.status==='signal'&&was!=='signal'?'signal':d.status==='near'&&was!=='near'?'near':inn(was)&&!inn(d.status)?'end':null;
    if(k)a.unshift({sym:d.sym,k,dir:d.dir,pivot:d.pivot,system:d.system,at:new Date().toISOString(),seen:false});
    e.last=ttSnap(d);
  }
  LS.set('turtle_watch',w); LS.set('turtle_alerts',a.slice(0,50)); renderAlertPanel();
}
function ttAlertPanel(){
  const w=watchSet(), a=LS.get('turtle_alerts',[]), un=a.filter(x=>!x.seen).length, b=$t('alertCount');
  b.hidden=!un; b.textContent=un;
  const t=iso=>iso?new Date(iso).toLocaleString(LOC(),{dateStyle:'short',timeStyle:'short'}):'—';
  const text=x=>({signal:T(`إشارة ${tDir(x.dir)} عند ${B(usd(x.pivot))}، النظام ${x.system}`,`${tDir(x.dir)} signal at ${usd(x.pivot)}, System ${x.system}`,`Signal (${tDir(x.dir)}) à ${usd(x.pivot)}, système ${x.system}`),near:T(`اقترب من الكسر عند ${B(usd(x.pivot))}`,`Close to a breakout at ${usd(x.pivot)}`,`Proche d’une cassure à ${usd(x.pivot)}`),end:T('انتهى الاتجاه: تحقق شرط الخروج','Trend over: the exit rule was hit','Tendance finie : règle de sortie déclenchée')}[x.k]);
  $t('watchList').innerHTML=Object.entries(w).map(([s,e])=>`<li><span><b>${esc(s)}</b> · ${e.last?TT_STATUS[e.last.status][2]():'—'}${Number.isFinite(e.last?.dist)&&!['signal','trend'].includes(e.last.status)?' · '+B(tN(e.last.dist)+'N'):''}<br><small>${T('آخر فحص','Last check','Dernier contrôle')} ${t(e.last?.at)}</small></span><button class="link-btn" onclick="toggleAlerts(false);ttSelect('${esc(s)}')">${T('فتح','Open','Ouvrir')}</button></li>`).join('')||`<li class="empty">${T('أضف سهماً بالنجمة ☆ بجانب اسمه','Add a stock with the ☆ next to its name','Ajoutez une action avec ☆ à côté de son nom')}</li>`;
  $t('alertList').innerHTML=a.map(x=>`<li data-kind="${{signal:'cross',near:'near',end:'lost'}[x.k]}"><span><b>${esc(x.sym)}</b>: ${text(x)}<br><small>${t(x.at)}</small></span></li>`).join('')||`<li class="empty">${T('لا تنبيهات بعد','No alerts yet','Aucune alerte')}</li>`;
}
