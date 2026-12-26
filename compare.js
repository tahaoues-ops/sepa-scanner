// ═══════════════════════════════════════════════════════
// محفظتي الورقية مقابل المؤشر
// بطاقة واحدة لكل نظام: مينرفيني والسلاحف والبجعات السوداء، من يوم يختاره المستخدم.
// تقرأ سجل النظام من المتصفح، والحساب في compare_engine.py.
// ═══════════════════════════════════════════════════════
const CMP={res:{},key:{},at:{},busy:{},again:{}};
const cmpGet=s=>LS.get('compare_'+s,null);
const cmpCap=s=>s==='turtle'?tSet().eq:s==='swan'?swSet().eq:(LS.get('sepa_calc',{})||{}).cap||5000;
const cmpUsd=v=>(v<0?'−':'')+'$'+Math.abs(v).toLocaleString('en-US',{maximumFractionDigits:0});
const cmpDay=t=>new Date(t+'T12:00:00').toLocaleDateString(LOC(),{day:'numeric',month:'short',year:'numeric'});
// العدد مع المعدود. الصفقات مرفوعة بعد «لديك»، والأيام مجرورة بعد «في»
const cmpArN=(n,one,two,few,many)=>n===1?one:n===2?two:n%100>=3&&n%100<=10?`${n} ${few}`:`${n} ${many}`;
const cmpNT=n=>T(cmpArN(n,'صفقة واحدة','صفقتان','صفقات','صفقة'),`${n} trade${n===1?'':'s'}`,`${n} trade${n>1?'s':''}`);
const cmpND=n=>T(cmpArN(n,'يوم واحد','يومين','أيام','يوماً'),`${n} day${n===1?'':'s'}`,`${n} jour${n>1?'s':''}`);

// صفقات النظام بصيغة واحدة، مع وقت فتح كل مركز. المراكز الأقدم من البداية لا تدخل المقارنة
function cmpAll(s){
  const lot=(p,n)=>({price:p.price,shares:n??p.shares,date:p.date});
  if(s==='turtle'){
    const j=tJr();
    return [...j.open.map(p=>({at:p.id,sym:p.sym,dir:p.dir,lots:p.units.map(u=>lot(u))})),
      ...j.closed.map(c=>({at:c.lots?c.at:0,sym:c.sym,dir:c.dir,lots:(c.lots||[]).map(u=>lot(u)),exit:{price:c.exit,date:c.to}}))];
  }
  if(s==='swan'){
    const j=swJr(), one=(p,exit)=>p.strike?{at:p.id,kind:'put',strike:p.strike,expiry:p.expiry,lots:[lot(p,p.n)],exit}:{at:p.id,sym:p.sym,lots:[lot(p)],exit};
    return [...j.puts.map(p=>one(p)),...j.stocks.map(p=>one(p)),...j.closed.filter(c=>c.pos).map(c=>one(c.pos,{price:c.exit,date:c.to}))];
  }
  const j=jr();
  return [...j.open.map(p=>({at:p.at||0,sym:p.sym,lots:p.lots.map(l=>lot(l))})),
    ...j.closed.map(c=>({at:c.lots&&c.at||0,sym:c.sym,lots:(c.lots||[]).map(l=>lot(l)),exit:{price:c.exit,date:c.date}}))];
}

function cmpStart(e,s){
  e.preventDefault(); const cap=+e.target.elements.cap.value; if(!(cap>0))return;
  document.activeElement?.blur();
  const now=new Date(), ny=o=>now.toLocaleString('en-CA',{timeZone:'America/New_York',...o});
  LS.set('compare_'+s,{at:+now,cap,date:now.toLocaleDateString('en-CA',{timeZone:'America/New_York'}),after:+ny({hour:'2-digit',hourCycle:'h23'}).slice(0,2)>=16});
  CMP.again[s]=false; delete CMP.key[s]; delete CMP.res[s]; cmpMount(s);
}
function cmpLoad(s,set,force){
  const body=JSON.stringify({capital:set.cap,start:set.date,after:set.after,trades:cmpAll(s).filter(t=>t.at>=set.at).map(({at,...t})=>t)});
  if(!force&&CMP.key[s]===body&&Date.now()-CMP.at[s]<9e5)return;
  CMP.key[s]=body; CMP.at[s]=Date.now(); CMP.busy[s]=true;
  fetch('/api/compare',{method:'POST',headers:{'Content-Type':'application/json'},body}).then(r=>r.ok?r.json():{error:true}).catch(()=>({error:true})).then(r=>{
    if(CMP.key[s]!==body)return;            // تغيّر السجل أثناء الجلب، والطلب الأحدث في الطريق
    CMP.busy[s]=false; CMP.res[s]=r; cmpDraw(s);
  });
}
function cmpMount(s){
  if(!$t('cmp-'+s))return;
  const set=cmpGet(s), shown={minervini:'market',turtle:'market',swan:'monitor'}[s]===currentGate&&sysName()===s;
  if(set&&shown)cmpLoad(s,set);
  cmpDraw(s);
}
function cmpDraw(s){
  const el=$t('cmp-'+s); if(!el||el.contains(document.activeElement)&&document.activeElement.tagName==='INPUT')return;
  const set=cmpGet(s), r=CMP.res[s], title=T('⚖️ أنا أم المؤشر؟','⚖️ Me or the index?','⚖️ Moi ou l’indice ?');
  if(!set||CMP.again[s]){el.innerHTML=tCard(title,cmpIntro(s,set)); return;}
  const body=!r?`<p>⏳ ${T('جارٍ حساب المقارنة','Working out the comparison','Calcul de la comparaison')}</p>`
    :r.error?`<p>${T('تعذّر جلب الأسعار الآن. سجلك محفوظ ولم يتغير.','Prices could not be loaded. Your log is safe and unchanged.','Les prix n’ont pas pu être chargés. Votre journal est intact.')} <button class="jr-btn" type="button" onclick="cmpRetry('${s}')">${T('حاول مرة أخرى','Try again','Réessayer')}</button></p>`
    :cmpOut(s,set,r);
  el.innerHTML=tCard(title,`${body}<div class="jr-form"><button class="jr-btn" type="button" onclick="CMP.again['${s}']=true;cmpDraw('${s}')">${T('ابدأ من جديد','Start over','Recommencer')}</button></div>`,'',
    `<span class="card-count">${T('منذ','Since','Depuis le')} ${cmpDay(set.date)}</span>`);
  if(r?.points?.length>2)cmpChart(s,r);
}
function cmpRetry(s){delete CMP.res[s];cmpLoad(s,cmpGet(s),true);cmpDraw(s);}
function cmpIntro(s,set){
  return `<p>${T('هل يربح نظامك أكثر من شراء المؤشر والجلوس؟ نضع المبلغ نفسه في الطرفين من اليوم. ثم نتابع كل صفقة تسجلها هنا، ونقارنها بصندوق SPY الذي يتبع أكبر 500 شركة أمريكية.','Does your system earn more than buying the index and sitting still? We put the same amount on both sides from today. Then we follow every trade you log here and compare it with SPY, a fund that tracks 500 of the largest US companies.','Votre système gagne-t-il plus que l’achat de l’indice, sans rien faire ? On place le même montant des deux côtés dès aujourd’hui. Puis on suit chaque trade noté ici et on le compare à SPY, un fonds qui suit 500 des plus grandes sociétés américaines.')}</p>
    ${set?`<p style="margin-top:8px"><b>${T('البداية الجديدة تمحو المقارنة الحالية. أما سجل صفقاتك فيبقى.','Starting over erases the current comparison. Your trade log stays.','Recommencer efface la comparaison actuelle. Votre journal reste.')}</b></p>`:''}
    <form class="jr-form" onsubmit="cmpStart(event,'${s}')"><label>${T('رأس المال على الورق ($)','Paper capital ($)','Capital sur papier ($)')}<input name="cap" type="number" min="1" step="any" required value="${cmpCap(s)}"></label>
      <button class="jr-btn pri" type="submit">▶ ${T('ابدأ المقارنة من اليوم','Start comparing today','Comparer dès aujourd’hui')}</button>${set?`<button class="jr-btn" type="button" onclick="CMP.again['${s}']=false;cmpDraw('${s}')">${T('تراجع','Cancel','Annuler')}</button>`:''}</form>
    <p class="fine">${T('اكتب المبلغ الذي تنوي التداول به كله، لا ثمن صفقة واحدة. والمراكز المفتوحة قبل البداية لا تدخل المقارنة.','Enter all the money you plan to trade with, not the price of one trade. Positions opened before the start are left out.','Indiquez tout l’argent que vous comptez engager, pas le prix d’un seul trade. Les positions ouvertes avant le départ ne comptent pas.')}</p>`;
}
function cmpVerdict(r){
  const gap=r.you.value-r.index.value, up=gap>=0, m=B(cmpUsd(Math.abs(gap))), n=r.trades;
  if(r.state==='wait')return {kind:'wait',ico:'⏳',t:T('بدأت المقارنة','The comparison has started','La comparaison a commencé'),s:T('تظهر أول نتيجة بعد الجلسة القادمة. سجّل صفقاتك كالمعتاد.','The first result appears after the next session. Log your trades as usual.','Le premier résultat apparaîtra après la prochaine séance. Notez vos trades comme d’habitude.')};
  if(!n)return {kind:'wait',ico:'📒',t:T('لم تسجّل صفقة منذ البداية','No trade logged since the start','Aucun trade noté depuis le départ'),s:T('مالك كله نقد، والمؤشر يتحرك وحده. سجّل صفقة لتبدأ المقارنة فعلاً.','All your money is in cash while the index moves alone. Log a trade to make it a real comparison.','Tout votre argent est en liquide et l’indice avance seul. Notez un trade pour une vraie comparaison.')};
  const t=Math.abs(gap)<.5?T('أنت والمؤشر متعادلان حتى الآن','You and the index are level so far','Vous êtes à égalité avec l’indice pour l’instant')
    :up?T(`أنت متقدم على المؤشر بـ${m}`,`You are ahead of the index by ${m}`,`Vous devancez l’indice de ${m}`):T(`المؤشر متقدم عليك بـ${m}`,`The index is ahead of you by ${m}`,`L’indice vous devance de ${m}`);
  if(r.state==='early')return {kind:'wait',ico:'🌱',t,s:T(`لكن الحكم مبكر. لديك ${cmpNT(n)} في ${cmpND(r.days)}، وعدد قليل كهذا قد يربح أو يخسر بالحظ. انتظر حتى تبلغ ${r.need.trades} صفقة وسنة كاملة.`,`But it is too early to judge. You have ${cmpNT(n)} over ${cmpND(r.days)}, and so few can win or lose by luck. Wait for ${r.need.trades} trades and a full year.`,`Mais il est trop tôt pour juger. Vous avez ${cmpNT(n)} en ${cmpND(r.days)} : si peu peut gagner ou perdre par chance. Attendez ${r.need.trades} trades et une année entière.`)};
  if(r.state==='luck')return {kind:'wait',ico:'🎲',t,s:T('الفرق صغير قياساً إلى تقلّب النتائج من يوم إلى يوم. فقد يكون حظاً، ولا يثبت أن أحدهما أفضل.','The gap is small next to the daily ups and downs. It could be luck, and does not prove either side is better.','L’écart est faible face aux variations quotidiennes. Il peut venir de la chance et ne prouve rien.')};
  return up?{kind:'go',ico:'✅',t,s:T('الفرق أكبر مما يفسّره الحظ عادةً. هذه علامة جيدة، لكنها لا تضمن السنة القادمة.','The gap is larger than luck usually explains. A good sign, though no promise for next year.','L’écart dépasse ce que la chance explique d’habitude. Bon signe, mais sans garantie pour l’an prochain.')}
    :{kind:'no',ico:'⚠️',t,s:T('الفرق أكبر مما يفسّره الحظ عادةً. شراء المؤشر كان أنفع لك من هذا النظام.','The gap is larger than luck usually explains. Buying the index would have served you better than this system.','L’écart dépasse ce que la chance explique d’habitude. Acheter l’indice vous aurait mieux servi que ce système.')};
}
function cmpOut(s,set,r){
  const v=cmpVerdict(r), row=(n,x)=>`<tr><td><b>${n}</b></td><td class="num">${cmpUsd(x.value)}</td><td class="num ${tCol(x.pct)}">${tP(x.pct)}</td><td class="num">${x.drop?tP(x.drop):'0%'}</td></tr>`;
  const old=cmpAll(s).filter(t=>t.at<set.at&&!t.exit).length, li=[], idle=Math.max(0,100-r.used);
  if(r.trades&&r.state!=='wait')li.push(tLi('n',T(`في المتوسط كان ${B(tN(r.used,0)+'%')} من مالك في صفقات`,`On average ${tN(r.used,0)}% of your money was in trades`,`En moyenne, ${tN(r.used,0)} % de votre argent était investi`),
    idle>=5?T('والباقي نقد لا يربح. نحسبه عليك لأن مال المؤشر يعمل كله. لكنه يخفف هبوط حسابك أيضاً.','The rest sat in cash and earned nothing. We count it, because all the index money is at work. It also softens your falls.','Le reste dormait en liquide. Nous le comptons, car tout l’argent de l’indice travaille. Il amortit aussi vos baisses.'):''));
  if(r.used_max>101)li.push(tLi('w',T(`بلغت صفقاتك ${B(tN(r.used_max,0)+'%')} من حسابك`,`Your trades reached ${tN(r.used_max,0)}% of your account`,`Vos trades ont atteint ${tN(r.used_max,0)} % de votre compte`),T('أي أنك تداولت بأكثر مما تملك. وهذا يضخّم الربح والخسارة، فلا تعود المقارنة عادلة.','You traded with more than you have. That magnifies gains and losses, so the comparison is no longer fair.','Vous avez engagé plus que votre argent. Gains et pertes sont amplifiés, et la comparaison n’est plus équitable.')));
  if(r.odd.length)li.push(tLi('w',T(`راجع سعر الشراء: ${B(r.odd.map(esc).join(', '))}`,`Check the buy price: ${r.odd.map(esc).join(', ')}`,`Vérifiez le prix d’achat : ${r.odd.map(esc).join(', ')}`),T('سجّلت سعراً لم يبلغه السهم في ذلك اليوم. فالصفقة لم تكن ممكنة بهذا السعر.','You logged a price the stock did not reach that day, so the trade was not possible at that price.','Le prix noté n’a pas été atteint ce jour-là ; le trade n’était pas possible à ce prix.')));
  if(r.missing.length)li.push(tLi('w',T(`لا أسعار لهذه الرموز: ${B(r.missing.map(esc).join(', '))}`,`No prices for: ${r.missing.map(esc).join(', ')}`,`Pas de prix pour : ${r.missing.map(esc).join(', ')}`),T('حسبناها بسعر الشراء حتى تصل أسعارها.','Open positions are held at your buy price until prices arrive.','Les positions ouvertes restent au prix d’achat en attendant.')));
  if(old)li.push(tLi('n',T(`مراكز مفتوحة قبل البداية ولا تدخل المقارنة: ${old}`,`Positions opened before the start and left out: ${old}`,`Positions ouvertes avant le départ, non comptées : ${old}`)));
  return `<div class="decision" data-kind="${v.kind}"><span class="d-ico">${v.ico}</span><div><div class="d-t">${v.t}</div><div class="d-s">${v.s}</div></div></div>
    ${r.state==='wait'?'':`${tTable(['',T('القيمة الآن','Value now','Valeur actuelle'),T('الربح أو الخسارة','Gain or loss','Gain ou perte'),T('أكبر هبوط','Worst drop','Pire baisse')],row(T('أنت','You','Vous'),r.you)+row(T('المؤشر (SPY)','Index (SPY)','Indice (SPY)'),r.index))}
    ${r.points.length>2?`<div class="mini-chart" style="margin-top:12px"><canvas id="cmpCv-${s}" role="img" aria-label="${T('قيمة حسابك وقيمة المؤشر يوماً بيوم','Your account and the index, day by day','Votre compte et l’indice, jour par jour')}"></canvas></div>`:''}`}
    ${li.length?`<ul class="why-list" style="margin-top:12px">${li.join('')}</ul>`:''}
    <p class="fine">${T(`بدأ الطرفان بـ${B(cmpUsd(set.cap))} عند إغلاق ${cmpDay(r.from)}. الأرباح الموزعة محسوبة للطرفين، والعمولات والضرائب غير محسوبة. وحدّ الثلاثين صفقة والسنة من اختيارنا.${s==='swan'?' وقيمة العقود بين الشراء واليوم محسوبة بمعادلة، لا بأسعار فعلية.':''}`,`Both sides began with ${cmpUsd(set.cap)} at the close of ${cmpDay(r.from)}. Dividends count on both sides; fees and taxes do not. The bar of 30 trades and one year is our choice.${s==='swan'?' Contract values between purchase and today come from a formula, not real quotes.':''}`,`Les deux côtés partent de ${cmpUsd(set.cap)} à la clôture du ${cmpDay(r.from)}. Les dividendes comptent des deux côtés, pas les frais ni les impôts. Le seuil de 30 trades et d’un an est notre choix.${s==='swan'?' Entre l’achat et aujourd’hui, la valeur des contrats vient d’une formule, pas de cotations réelles.':''}`)}</p>`;
}
function cmpChart(s,r){
  const line=(label,i,c,dash)=>({label,data:r.points.map(p=>p[i]),borderColor:c,backgroundColor:c,borderWidth:2,borderDash:dash,pointRadius:0,pointHoverRadius:4});
  ttDraw('cmpCv-'+s,{type:'line',data:{labels:r.points.map(p=>cmpDay(p[0])),datasets:[line(T('أنت','You','Vous'),1,'#2c7be5'),line(T('المؤشر','Index','Indice'),2,'#6b7a99',[6,4])]},
    options:{plugins:{legend:{...ttLegend,labels:{...ttLegend.labels,usePointStyle:true,pointStyle:'line',pointStyleWidth:28}},tooltip:{callbacks:{label:c=>`${c.dataset.label}: ${cmpUsd(c.parsed.y)}`}}},scales:{x:{ticks:{maxTicksLimit:innerWidth<600?3:6,maxRotation:0,callback:v=>new Date(r.points[v][0]+'T12:00:00').toLocaleDateString(LOC(),{day:'numeric',month:'short'})},grid:{display:false}},y:{position:'right',ticks:{maxTicksLimit:6,callback:v=>cmpUsd(v)}}}}});
}
