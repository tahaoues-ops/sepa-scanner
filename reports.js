// ═══════════════════════════════════════════════════════
// التقارير المكتوبة للأنظمة الثلاثة، لقارئ لا يعرف البورصة.
// تُبنى من الأرقام مباشرة، بلا ذكاء اصطناعي ولا كلفة.
//
// قواعد الصياغة:
//  - يبدأ كل تقرير بالخلاصة: ماذا أفعل الآن؟
//  - لا مصطلح بلا شرح، ولا رمز مثل RS وVCP وR وN.
//  - النسب تصير مبالغ أو «من كل 100»، والخسارة تُذكر بالكلمة لا بالإشارة السالبة.
//  - لا وعد بالربح، ولا يغيب تحذير كان في الأرقام.
// النصوص عبر T(عربي، إنجليزي، فرنسي)، والأدوات من index.html وturtle.js وswan.js.
// ═══════════════════════════════════════════════════════

// ─── أدوات ───
const SY_MONTHS={'يناير':'كانون الثاني','فبراير':'شباط','مارس':'آذار','أبريل':'نيسان','مايو':'أيار','يونيو':'حزيران','يوليو':'تموز','أغسطس':'آب','سبتمبر':'أيلول','أكتوبر':'تشرين الأول','نوفمبر':'تشرين الثاني','ديسمبر':'كانون الأول'};
function repNew(){
  const out=[];
  return {H:(...a)=>out.push('## '+T(...a)),
    P:(...a)=>out.push(T(...a).replace(/\s+/g,' ').trim()),
    L:items=>out.push(items.filter(Boolean).map(x=>'- '+x[0].toUpperCase()+x.slice(1)).join('\n')),
    done(){
      out.push(DISC[repL()]);
      let t=out.filter(Boolean).join('\n\n');
      if(I18N.lang==='ar')t=t.replace(new RegExp(`(${Object.keys(SY_MONTHS).join('|')})(?!/)`,'g'),m=>m+'/'+SY_MONTHS[m]);
      if(I18N.lang==='fr')t=t.replace(/ ([:;?!»%])/g,'\u00a0$1').replace(/« /g,'«\u00a0');
      return t;
    }};
}
const rDay=iso=>{const d=new Date(iso+'T12:00:00Z');return isNaN(d)?iso:d.toLocaleDateString({en:'en-GB',fr:'fr-FR'}[I18N.lang]||'ar-u-nu-latn',{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'}).replace(/[\u200e\u200f]/g,'');};
const rA=(v,k=1)=>rN(Math.abs(v),k);                       // رقم بلا إشارة
const rUsd=v=>'$'+Math.abs(v).toLocaleString('en-US',Math.abs(v)<10&&!Number.isInteger(+(+v).toFixed(2))?{minimumFractionDigits:2,maximumFractionDigits:2}:{maximumFractionDigits:0});
const rOn1000=p=>rUsd(1000*p/100);                          // نسبة من 1000 دولار
const rGL=(v,x)=>v>=0?T(`ربح ${x}`,`a gain of ${x}`,`un gain de ${x}`):T(`خسارة ${x}`,`a loss of ${x}`,`une perte de ${x}`);
const rR=v=>Number.isFinite(v)?rGL(v,rUsd(v*100)):'—';      // نتيجة بافتراض خسارة مقبولة 100 دولار
const rBig=v=>{const a=Math.abs(v), m=a>=1e9?[a/1e9,'مليار','billion','milliard']:[a/1e6,'مليون','million','million'], n=rN(m[0],m[0]<10?1:0);
  return a>=1e12&&I18N.lang!=='fr'?T(`${rN(a/1e12,2)} تريليون دولار`,`$${rN(a/1e12,2)} trillion`):T(`${n} ${m[1]} دولار`,`$${n} ${m[2]}`,`${n} ${m[3]}${m[0]>=2?'s':''} de dollars`);};
const rSpan=h=>({5:T('نحو أسبوع','about a week','environ une semaine'),10:T('نحو أسبوعين','about two weeks','environ deux semaines'),20:T('نحو شهر','about a month','environ un mois'),40:T('نحو شهرين','about two months','environ deux mois')}[h]||'');
const rWeeks=n=>n<=1?'أسبوع':n===2?'أسبوعين':n<=10?`${n} أسابيع`:`${n} أسبوعاً`;
// بعد حرف جر: أكثر من سهم واحد، من سهمين، من 3 أسهم
const rCount=n=>{const m=n%100;return n===1?'سهم واحد':n===2?'سهمين':m>=3&&m<=10?`${n} أسهم`:m>10?`${n} سهماً`:`${n} سهم`;};
const rDays=h=>rD(I18N.lang,h)+(rSpan(h)?T(`، أي ${rSpan(h)}،`,` (${rSpan(h)})`,` (${rSpan(h)})`):'');
// قمة أو قاع آخر n يوماً، بالكلمات
const rLvl=(dir,n)=>dir>0?T(`أعلى سعر في آخر ${tDays(n)}`,`the highest price of the last ${n} days`,`le plus haut des ${n} derniers jours`):T(`أدنى سعر في آخر ${tDays(n)}`,`the lowest price of the last ${n} days`,`le plus bas des ${n} derniers jours`);
const rVs=(p,ar,en,fr)=>p>=0?T(`أعلى بـ${rA(p)}% من ${ar}`,`${rA(p)}% above ${en}`,`${rA(p)} % au-dessus de ${fr}`):T(`أقل بـ${rA(p)}% من ${ar}`,`${rA(p)}% below ${en}`,`${rA(p)} % au-dessous de ${fr}`);

const REP_WARN=k=>({
  survivorship_bias:T('اخترنا الأسهم من قائمة اليوم. فالشركات التي فشلت واختفت ليست فيها، ولذلك تبدو النتائج أجمل من الحقيقة.','We picked the stocks from today’s list. Companies that failed and vanished are not on it, so the results look better than reality.','Les actions viennent de la liste d’aujourd’hui. Les entreprises qui ont échoué et disparu n’y sont pas : les résultats paraissent donc meilleurs qu’en réalité.'),
  adjusted_prices_only:T('الأسعار من Yahoo، وقد تختلف قليلاً عن السعر الذي كنت ستدفعه فعلاً.','Prices come from Yahoo and may differ slightly from what you would really have paid.','Les prix viennent de Yahoo et peuvent différer un peu de ce que vous auriez vraiment payé.'),
  paper_only:T('هذه تجربة على الورق، ولم يُدفع فيها مال حقيقي.','This is a test on paper. No real money was used.','C’est un essai sur papier, sans argent réel.'),
  small_sample:T('عدد الصفقات قليل (أقل من 100)، فقد تتغير النتيجة كثيراً مع صفقات جديدة.','There are few trades (under 100), so new ones could change the result a lot.','Il y a peu d’opérations (moins de 100) : de nouvelles pourraient beaucoup changer le résultat.'),
  same_bar_ambiguity:T('في بعض الأيام بلغ السعر حد الربح وحد الخسارة معاً. فحسبنا اليوم خسارة، حتى لا نبالغ.','On some days the price hit both the profit and the loss limit. We counted those as losses, to be careful.','Certains jours, le prix a touché la limite de gain et celle de perte. Nous avons compté une perte, par prudence.'),
  open_at_end:T('بعض الصفقات الأخيرة لم تنتهِ بعد، فحسبناها بآخر سعر معروف.','Some recent trades are not finished, so we valued them at the last known price.','Certaines opérations récentes ne sont pas terminées ; nous les avons évaluées au dernier prix connu.'),
  stocks_not_futures:T('جُرّبت هذه الطريقة أصلاً على سلع وعملات وسندات. أما الأسهم فتهبط معاً في الغالب، فالحماية من توزيع المال عليها أضعف.','The method was built for commodities, currencies and bonds. Stocks often fall together, so spreading your money across them protects you less.','La méthode a été conçue pour les matières premières, les devises et les obligations. Les actions baissent souvent ensemble : répartir son argent entre elles protège moins.'),
  short_costs:T('الربح من هبوط السهم يحتاج إلى استعارته بأجر، ولم نحسب هذا الأجر.','Betting on a fall means paying to borrow the stock. We did not count that cost.','Parier sur une baisse oblige à payer l’emprunt de l’action. Ce coût n’est pas compté.'),
  model_prices:T('أسعار عقود الحماية محسوبة بمعادلة، وليست أسعاراً حقيقية من الماضي. وهذا أكبر مصدر للخطأ هنا.','The prices of the protection contracts come from a formula, not from real past prices. This is the largest source of error here.','Les prix des contrats de protection viennent d’une formule, pas de vrais prix passés. C’est la plus grande source d’erreur.'),
  one_path:T('الانهيارات في هذا التاريخ قليلة. وقد يقلب انهيار جديد واحد النتيجة.','This history holds few crashes. A single new one could reverse the result.','Cette période compte peu de krachs. Un seul de plus pourrait inverser le résultat.'),
  overlap:T('نستبدل العقد في آخر يوم من كل شهر. فالهبوط الذي يبدأ وينتهي بين الموعدين لا يظهر كاملاً.','We replace the contract on the last day of each month, so a fall that starts and ends in between does not show in full.','Nous remplaçons le contrat le dernier jour du mois ; une chute qui commence et finit entre deux dates n’apparaît pas entièrement.'),
  no_q:T('لم نجد مقياس غلاء السوق لهذه المدة.','The gauge of how expensive the market is was not available for this period.','L’indice de cherté du marché manquait pour cette période.')}[k]||k);

// ═══════════════════════════════════════════════════════
// مينرفيني
// ═══════════════════════════════════════════════════════

// الفحوص الثمانية بالترتيب نفسه في apiToUI
const TT_PLAIN=[
 {ar:'السعر أعلى من متوسطه في 150 يوماً وفي 200 يوم',en:'the price is above its 150-day and 200-day averages',fr:'le prix est au-dessus de ses moyennes sur 150 et 200 jours'},
 {ar:'متوسط السعر في 150 يوماً أعلى من متوسطه في 200 يوم',en:'the average price over 150 days is above the average over 200 days',fr:'le prix moyen sur 150 jours est au-dessus de celui sur 200 jours'},
 {ar:'متوسط السعر في 200 يوم يصعد منذ شهر على الأقل',en:'the average price over 200 days has been rising for at least a month',fr:'le prix moyen sur 200 jours monte depuis au moins un mois'},
 {ar:'متوسط السعر في 50 يوماً أعلى من متوسطه في 150 و200 يوم',en:'the average price over 50 days is above the averages over 150 and 200 days',fr:'le prix moyen sur 50 jours est au-dessus de ceux sur 150 et 200 jours'},
 {ar:'السعر أعلى من متوسطه في 50 يوماً',en:'the price is above its 50-day average',fr:'le prix est au-dessus de sa moyenne sur 50 jours'},
 {ar:'السعر أعلى بـ30% على الأقل من أدنى سعر في السنة',en:'the price is at least 30% above its lowest price of the year',fr:'le prix dépasse d’au moins 30 % son plus bas de l’année'},
 {ar:'السعر لا يقل بأكثر من 25% عن أعلى سعر في السنة',en:'the price is within 25% of its highest price of the year',fr:'le prix est à moins de 25 % de son plus haut de l’année'},
 {ar:'أداؤه أفضل من 70 سهماً على الأقل من كل 100',en:'it has done better than at least 70 stocks in 100',fr:'elle a fait mieux qu’au moins 70 actions sur 100'}];

// أسباب نقص نموذج VCP بكلمات عادية. المفتاح بداية نص المحرك، والرقم بين القوسين يبقى.
const R_REST=[
  ['القاعدة أقصر',()=>T('مدتها أقل من 3 أسابيع','it has lasted under 3 weeks','elle dure depuis moins de 3 semaines')],
  ['انكماش واحد',()=>T('السعر لم ينزل ويرتد إلا مرة واحدة','the price has dipped and recovered only once','le prix n’a reculé puis rebondi qu’une fois')],
  ['الانكماشات لا تضيق',()=>T('مرات النزول لا تصغر واحدة بعد أخرى','the dips are not getting smaller','les reculs ne diminuent pas')],
  ['آخر انكماش واسع',x=>T(`آخر نزول كان كبيراً${x}`,`the last dip was large${x}`,`le dernier recul était important${x}`)],
  ['القاعدة عميقة',x=>T(`السعر نزل فيها كثيراً${x}`,`the price fell a lot during it${x}`,`le prix y a beaucoup baissé${x}`)],
  ['صعود سابق ضعيف',x=>T(`الصعود الذي سبقها كان ضعيفاً${x}`,`the rise before it was weak${x}`,`la hausse qui l’a précédée était faible${x}`)],
  ['الحجم لم يجف',()=>T('حركة البيع والشراء لم تهدأ','buying and selling have not quietened down','les achats et les ventes ne se sont pas calmés')],
  ['السعر كسر قاع',()=>T('السعر نزل تحت أدنى سعر في آخر نزول','the price fell below the low of its last dip','le prix est passé sous le creux de son dernier recul')]];
const rRest=s=>{const e=R_REST.find(x=>s.startsWith(x[0])), n=s.match(/\(([-\d.]+)%\)/);return e?e[1](n?T(` (${rA(+n[1])}%)`,` (${rA(+n[1])}%)`,` (${rA(+n[1])} %)`):''):i18nT(s);};

// ما ينفع السهم وما يضره، من أرقام المحرك وبكلمات عادية
function rPlainFactors(d){
  const up=[],down=[],m=d.market?.market_ok;
  if(d.volDryup)up.push(T('هدأ البيع والشراء في السهم','trading in the stock has gone quiet','les échanges sur l’action se sont calmés'));
  else down.push(T('لم يهدأ البيع والشراء في السهم بعد','trading in the stock has not gone quiet yet','les échanges sur l’action ne se sont pas encore calmés'));
  if(d.rsRating>=80)up.push(T('أداؤه أفضل من أكثر الأسهم','it has done better than most stocks','elle a fait mieux que la plupart des actions'));
  if(d.rsRating<70)down.push(T('أداؤه ليس أفضل بوضوح من غيره','it has not clearly done better than others','elle n’a pas nettement fait mieux que les autres'));
  if(d.vcpValid)up.push(T('كل نزول في سعره أصغر من الذي قبله','each dip in its price is smaller than the last','chaque recul du prix est plus petit que le précédent'));
  else down.push(T('لم تكتمل فترة الراحة التي تسبق الصعود عادةً','the rest that usually comes before a rise is not complete','le repos qui précède d’habitude une hausse n’est pas complet'));
  if(d.pivotDist>0&&d.pivotDist<=3)up.push(T('سعره قريب جداً من نقطة الانطلاق','its price is very close to the breakout point','son prix est tout près du point de cassure'));
  if(m===true)up.push(T('السوق كله صاعد','the whole market is rising','l’ensemble du marché monte'));
  if(m===false)down.push(T('السوق كله ليس صاعداً','the whole market is not rising','l’ensemble du marché ne monte pas'));
  if(d.extended)down.push(T('ارتفع كثيراً فوق نقطة الانطلاق','it has run far above the breakout point','elle est montée bien au-dessus du point de cassure'));
  if(!d.fund?.available)down.push(T('لا نعرف أرباح الشركة','the company’s profits are unknown to us','nous ne connaissons pas les bénéfices de l’entreprise'));
  return {up,down};
}
const R_FUND=[
  ['نمو EPS ربعي',()=>T('لم تزد أرباح آخر ربع سنة بنسبة 25%','profit in the latest quarter did not grow by 25%','le bénéfice du dernier trimestre n’a pas augmenté de 25 %')],
  ['تسارع نمو EPS',()=>T('نمو الأرباح لا يتسارع','profit growth is not speeding up','la croissance des bénéfices n’accélère pas')],
  ['نمو المبيعات',()=>T('لم تزد المبيعات بنسبة 20%','sales did not grow by 20%','les ventes n’ont pas augmenté de 20 %')],
  ['EPS سنوي',()=>T('الأرباح السنوية لا تصعد بانتظام','yearly profit is not rising steadily','le bénéfice annuel ne monte pas régulièrement')]];

const rPivotIs=d=>T(`السعر الذي ننتظره هو ${rM(d.pivot)}، ونسميه «نقطة الانطلاق». هو قمة قريبة بلغها السهم ثم نزل عنها. فإذا أغلق فوقها، فقد يكون بدأ صعوداً جديداً.`,
  `The price we are waiting for is ${rM(d.pivot)}. We call it the “breakout point”: a recent peak the stock reached and then slipped back from. A close above it may be the start of a new rise.`,
  `Le prix que nous attendons est ${rM(d.pivot)}. Nous l’appelons « point de cassure » : un sommet récent que l’action a atteint avant de reculer. Une clôture au-dessus peut marquer le début d’une nouvelle hausse.`);

function reportAnalysis(d){
  const {H,P,L,done}=repNew(), s=d.sym, tt=d.tt||[], lang=I18N.lang, act=String(d.action||''), hasPivot=Number.isFinite(d.pivot);
  const st=act.startsWith('BUY')?'buy':act.startsWith('تجنب')?'avoid':act.startsWith('ممتد')||d.extended?'late':'watch';
  const failed=tt.map((t,i)=>t.pass?null:TT_PLAIN[i]?.[lang]).filter(Boolean);
  H('الخلاصة','The short version','L’essentiel');
  P(`سعر ${s} الآن ${rM(d.cur)}. ${{buy:'قد يصلح للشراء، لكن بعد أن تتحقق شروط الدخول.',avoid:'الأفضل أن تتركه الآن.',late:'ارتفع كثيراً، فالشراء الآن متأخر.',watch:'راقبه، ولا تشترِه الآن.'}[st]}`,
    `${s} costs ${rM(d.cur)} now. ${{buy:'It may be worth buying, but only once the entry conditions are met.',avoid:'It is better to leave it alone for now.',late:'It has already climbed a long way, so buying now is late.',watch:'Watch it, but do not buy it yet.'}[st]}`,
    `${s} vaut ${rM(d.cur)} en ce moment. ${{buy:'L’achat peut se justifier, mais seulement une fois les conditions d’entrée remplies.',avoid:'Mieux vaut la laisser de côté pour l’instant.',late:'Elle a déjà beaucoup monté : acheter maintenant serait tardif.',watch:'Surveillez-la, mais ne l’achetez pas encore.'}[st]}`);
  P(`نجح السهم في ${d.ttPass} من 8 فحوص لاتجاه سعره، ودرجته ${d.sepaScore} من 100. هذه الدرجة ترتّبه بين الأسهم. ولا تعني أن فرصة الربح ${d.sepaScore}%.`,
    `It passed ${d.ttPass} of 8 checks on its price trend and scores ${d.sepaScore} out of 100. The score ranks it among other stocks. It does not mean a ${d.sepaScore}% chance of profit.`,
    `Elle réussit ${d.ttPass} vérifications sur 8 sur la tendance de son prix et obtient ${d.sepaScore} sur 100. Cette note la classe parmi les autres actions. Elle ne signifie pas ${d.sepaScore} % de chances de gain.`);

  H('هل سعره يصعد فعلاً؟','Is the price really rising?','Le prix monte-t-il vraiment ?');
  P(`لو وضعت فيه $1,000 قبل سنة، لصارت الآن نحو ${rUsd(1000+10*d.change1y)}.`,`$1,000 put into it a year ago would now be about ${rUsd(1000+10*d.change1y)}.`,`1 000 $ placés il y a un an vaudraient aujourd’hui environ ${rUsd(1000+10*d.change1y)}.`);
  const v50=pct(d.cur,d.m50), v200=pct(d.cur,d.m200), hi=pct(d.cur,d.hi52);
  P(`ولنعرف الاتجاه، نقارن سعر اليوم بمتوسط سعره في الفترة الماضية. السعر ${rVs(v50,'متوسط آخر 50 يوم تداول')}، و${rVs(v200,'متوسط آخر 200 يوم')}. ${v50>=0&&v200>=0?'وهذه علامة صعود.':v50<0&&v200<0?'وهذه علامة هبوط.':'فالإشارتان متعارضتان.'} ${hi>=0?'وهو الآن عند أعلى سعر له في سنة.':`وهو أقل بـ${rA(hi)}% من أعلى سعر له في سنة.`}`,
    `To see the direction, we compare today’s price with its average over past days. It is ${rVs(v50,'','its average of the last 50 trading days')}, and ${rVs(v200,'','its average of the last 200')}. ${v50>=0&&v200>=0?'That is a sign of a rising stock.':v50<0&&v200<0?'That is a sign of a falling stock.':'The two signs disagree.'} ${hi>=0?'It is now at its highest price of the year.':`It is ${rA(hi)}% below its highest price of the year.`}`,
    `Pour voir la direction, on compare le prix du jour à sa moyenne passée. Il est ${rVs(v50,'','','sa moyenne des 50 dernières séances')}, et ${rVs(v200,'','','celle des 200 dernières')}. ${v50>=0&&v200>=0?'C’est le signe d’une hausse.':v50<0&&v200<0?'C’est le signe d’une baisse.':'Les deux signes se contredisent.'} ${hi>=0?'Il est à son plus haut de l’année.':`Il est ${rA(hi)} % au-dessous de son plus haut de l’année.`}`);
  if(failed.length){
    P('وهذه الشروط لم تتحقق بعد:','These conditions are not met yet:','Ces conditions ne sont pas encore remplies :'); L(failed);
  }

  H('هل هو أقوى من غيره؟','Is it stronger than others?','Est-elle plus forte que les autres ?');
  const rs=d.rsRating, rl=d.rsLine;
  P(`كان أداؤه خلال سنة أفضل من نحو ${rs} سهماً من كل 100 سهم قارنّاه بها. ${rs>=80?'هذه قوة واضحة.':rs>=70?'هذا جيد، لكنه ليس من الأفضل.':'لكننا نطلب 70 على الأقل، فهذا لا يكفي.'} ${rl?rl.rs_line_new_high?'وأداؤه مقارنة بالسوق هو الآن الأفضل منذ سنة.':'وأداؤه مقارنة بالسوق كان أفضل في وقت سابق من السنة.':''}`,
    `Over the past year it did better than about ${rs} of every 100 stocks we compared it with. ${rs>=80?'That is clear strength.':rs>=70?'That is good, but not among the best.':'We ask for at least 70, so this is not enough.'} ${rl?rl.rs_line_new_high?'Compared with the market, it is now at its strongest in a year.':'Compared with the market, it was stronger earlier in the year.':''}`,
    `Sur un an, elle a fait mieux qu’environ ${rs} actions comparées sur 100. ${rs>=80?'C’est une force nette.':rs>=70?'C’est bien, sans être parmi les meilleures.':'Nous en demandons au moins 70 : cela ne suffit pas.'} ${rl?rl.rs_line_new_high?'Face au marché, elle est à son plus fort depuis un an.':'Face au marché, elle était plus forte plus tôt dans l’année.':''}`);

  H('هل حان وقت الشراء؟','Is it time to buy?','Est-ce le moment d’acheter ?');
  const w=d.baseLenWeeks;
  P(`السهم القوي يصعد، ثم يرتاح، وقد يصعد من جديد. ونحن ننتظر نهاية الراحة. ${w>0?`بدأت راحة ${s} ${w<1?'منذ أقل من أسبوع':`قبل نحو ${rWeeks(Math.round(w))}`}، ونزل سعره فيها ${rA(d.baseDepth)}% على الأكثر.`:''}`,
    `A strong stock climbs, rests, and may then climb again. We wait for the end of the rest. ${w>0?`The current one began ${w<1?'less than a week ago':`about ${rN(w,0)} week${Math.round(w)===1?'':'s'} ago`}, and the price fell by ${rA(d.baseDepth)}% at most.`:''}`,
    `Une action forte monte, se repose, puis peut remonter. Nous attendons la fin du repos. ${w>0?`Celui-ci a commencé il y a ${w<1?'moins d’une semaine':`environ ${rN(w,0)} semaine${Math.round(w)===1?'':'s'}`}, et le prix a baissé de ${rA(d.baseDepth)} % au plus.`:''}`);
  if(d.vcpValid)P('وكل نزول فيها أصغر من الذي قبله. هذه علامة جيدة، فقد يعني ذلك أن البائعين يقلّون.','Each dip is smaller than the one before. That is a good sign: sellers may be running out.','Chaque recul est plus petit que le précédent. C’est bon signe : les vendeurs se font peut-être rares.');
  else if(d.vcpReasons?.length){P('لكن هذه الراحة لا تكفي بعد، والسبب:','But this rest is not good enough yet. Why:','Mais ce repos ne suffit pas encore. Pourquoi :'); L(d.vcpReasons.map(rRest));}
  else P('لكن هذه الراحة لا تكفي بعد.','But this rest is not good enough yet.','Mais ce repos ne suffit pas encore.');
  P(`وحركة البيع والشراء اليومية عند ${d.volPct}% من المعتاد. ${d.volDryup?'فالسهم هادئ، وهذا ما نريده قبل الانطلاق.':'ونحن نفضّل أن تكون أهدأ من ذلك قبل الانطلاق.'}`,
    `Daily buying and selling is at ${d.volPct}% of its usual level. ${d.volDryup?'The stock is quiet, which is what we want before a breakout.':'We would like it quieter before a breakout.'}`,
    `Les achats et ventes quotidiens sont à ${d.volPct} % de leur niveau habituel. ${d.volDryup?'L’action est calme, comme on le souhaite avant une cassure.':'On les voudrait plus calmes avant une cassure.'}`);
  if(hasPivot){
    const t=rPivotIs(d); P(t,t,t);
    P(d.pivotDist>0?`السعر الآن أقل منها بـ${rA(d.pivotDist)}%، فلم يحدث هذا بعد.`:`السعر الآن أعلى منها بـ${rA(d.pivotDist)}%${d.extended?'، وقد ابتعد أكثر مما ينبغي':''}.`,
      d.pivotDist>0?`The price is ${rA(d.pivotDist)}% below it, so this has not happened yet.`:`The price is ${rA(d.pivotDist)}% above it${d.extended?', which is too far':''}.`,
      d.pivotDist>0?`Le prix est ${rA(d.pivotDist)} % au-dessous : ce n’est donc pas encore fait.`:`Le prix est ${rA(d.pivotDist)} % au-dessus${d.extended?', ce qui est trop loin':''}.`);
  }

  H('ماذا عن السوق والشركة؟','What about the market and the company?','Et le marché, et l’entreprise ?');
  const mk=d.market?.market_ok, f=d.fund||{}, bad=(f.checks||[]).filter(c=>!c.pass&&c.val!=='—').map(c=>R_FUND.find(x=>c.name.startsWith(x[0]))?.[1]()).filter(Boolean);
  if((f.checks||[]).some(c=>!c.pass&&c.val==='—'))bad.push(T('بعض الأرقام لم تصلنا','some figures did not reach us','certains chiffres ne nous sont pas parvenus'));
  P(`أكثر الأسهم تصعد وتهبط مع السوق كله. ${mk===true?'والسوق الأمريكي الآن صاعد، وهذا يساعد السهم.':mk===false?'والسوق الأمريكي الآن ليس صاعداً، وهذا يضعف فرصة السهم.':'ولم نتمكن من معرفة حال السوق اليوم.'}`,
    `Most stocks rise and fall with the whole market. ${mk===true?'The US market is rising now, which helps.':mk===false?'The US market is not rising now, which hurts the stock’s chances.':'We could not read the market today.'}`,
    `La plupart des actions montent et baissent avec le marché. ${mk===true?'Le marché américain monte en ce moment, ce qui aide.':mk===false?'Le marché américain ne monte pas en ce moment, ce qui réduit ses chances.':'Nous n’avons pas pu lire l’état du marché aujourd’hui.'}`);
  P(f.available?`أما الشركة نفسها فنجحت في ${f.passed??0} من ${(f.checks||[]).length} فحوص للأرباح والمبيعات.${bad.length?' وما لم يتحقق:':''}`:'أما أرباح الشركة ومبيعاتها فلم تصلنا، فلا نستطيع الحكم عليها.',
    f.available?`The company itself passed ${f.passed??0} of ${(f.checks||[]).length} checks on profit and sales.${bad.length?' What fell short:':''}`:'We have no data on the company’s profit and sales, so we cannot judge them.',
    f.available?`L’entreprise réussit ${f.passed??0} vérifications sur ${(f.checks||[]).length} sur ses bénéfices et ses ventes.${bad.length?' Ce qui manque :':''}`:'Nous n’avons pas de données sur ses bénéfices et ses ventes ; nous ne pouvons donc pas les juger.');
  if(f.available&&bad.length)L(bad);

  H('ماذا أفعل الآن؟','What do I do now?','Que faire maintenant ?');
  if(st==='avoid')P('اتركه. وارجع إليه حين ينجح في الفحوص الثمانية.','Leave it. Come back when it passes all eight checks.','Laissez-la. Revenez-y quand elle réussira les huit vérifications.');
  else if(st==='late')P('لا تلحق به. انتظر حتى يرتاح السهم وتظهر نقطة انطلاق جديدة.','Do not chase it. Wait until the stock rests and a new breakout point appears.','Ne lui courez pas après. Attendez qu’elle se repose et qu’un nouveau point de cassure apparaisse.');
  else if(hasPivot)P(`ضع تنبيهاً عند ${rM(d.pivot)}. فإذا أغلق السهم فوقه في يوم نشط، أي زاد فيه البيع والشراء بوضوح، فافتح خطة التداول. وإذا هبط أو ضعف السوق فاتركه.`,
    `Set an alert at ${rM(d.pivot)}. If the stock closes above it on a busy day, with clearly more buying and selling than usual, open the trade plan. If it falls, or the market weakens, leave it.`,
    `Placez une alerte à ${rM(d.pivot)}. Si l’action clôture au-dessus un jour actif, avec nettement plus d’échanges que d’habitude, ouvrez le plan de trading. Si elle baisse, ou si le marché faiblit, laissez-la.`);
  P('وتذكّر أن أفضل الأسهم قد يهبط. فلا تشترِ قبل أن تحدد السعر الذي ستبيع عنده إذا خسرت.','Remember that even the best stock can fall. Never buy before you have set the price at which you will sell if you are losing.','N’oubliez pas que même la meilleure action peut baisser. N’achetez jamais sans avoir fixé le prix auquel vous vendrez en cas de perte.');
  return done();
}

// ألفاظ المشرف الفنية بكلمات عادية (النص العربي وحده)
const rSoft=t=>[[/(نمط|نموذج)?\s*(الـ)?VCP/g,' نمط الراحة قبل الصعود'],[/(نقطة\s*)?(الـ)?\bPivot\b/gi,'نقطة الانطلاق'],[/(الـ)?\bRS\b( Rating)?/g,'القوة مقارنة بغيره'],[/\bNR7\b/g,'أهدأ يوم في سبعة أيام'],[/\bEPS\b/g,'ربح السهم'],[/جفاف الحجم/g,'هدوء البيع والشراء'],[/انكماشات/g,'مرات نزول'],[/انكماش/g,'نزول'],[/ممتد/g,'مرتفع أكثر من اللازم'],[/\bSPY\b/g,'السوق الأمريكي']]
  .reduce((s,[a,b])=>s.replace(a,b),t).replace(/\s+/g,' ').trim().replace(/[.،؛]+$/,'');

function reportForecast(d){
  const fc=fcCurve(d.sym), pts=fc.points; if(!pts.length)return '';
  const {H,P,L,done}=repNew(), s=d.sym, last=pts.at(-1), piv=rM(last.pivot||d.pivot), p=last.p;
  H('الخلاصة','The short version','L’essentiel');
  P(`فرصة أن يتجاوز ${s} سعر ${piv} خلال ${rDays(last.h)} هي ${p} من كل 100. ${p>=60?'هذه فرصة جيدة، لكنها غير مضمونة.':p>=35?'فالأمر غير محسوم: قد يحدث وقد لا يحدث.':'فالأرجح ألا يحدث ذلك في هذه المدة.'}`,
    `The chance that ${s} goes above ${piv} within ${rDays(last.h)} is ${p} in 100. ${p>=60?'That is a good chance, not a certainty.':p>=35?'So it is open: it may happen, or it may not.':'So it will probably not happen in that time.'}`,
    `La chance que ${s} dépasse ${piv} en ${rDays(last.h)} est de ${p} sur 100. ${p>=60?'C’est une bonne chance, pas une certitude.':p>=35?'Rien n’est joué : cela peut arriver ou non.':'Cela n’arrivera donc probablement pas dans ce délai.'}`);
  if(last.partial)P('هذا تقدير ناقص، لأن بعض برامج التنبؤ لم يُكمل عمله.','This estimate is incomplete because some of the forecasting programs did not finish.','Cette estimation est incomplète : certains programmes de prévision n’ont pas terminé.');
  P('ولا تشترِ لأن الرقم مرتفع. اشترِ فقط إذا تجاوز السهم هذا السعر فعلاً.','Do not buy because the number is high. Buy only if the stock really does pass that price.','N’achetez pas parce que le chiffre est élevé. Achetez seulement si l’action dépasse vraiment ce prix.');

  H('كيف أفهم هذا الرقم؟','How do I read this number?','Comment lire ce chiffre ?');
  P(`تخيّل 100 سهم في مثل حال ${s} اليوم. نتوقع أن يتجاوز نحو ${p} منها السعر المطلوب، وألا يتجاوزه ${100-p}. ولا أحد يعرف في أي المجموعتين سيكون ${s}.`,
    `Picture 100 stocks in the same state as ${s} today. We expect about ${p} of them to pass the price and ${100-p} not to. Nobody knows which group ${s} will be in.`,
    `Imaginez 100 actions dans la même situation que ${s}. On s’attend à ce qu’environ ${p} dépassent le prix et que ${100-p} ne le dépassent pas. Personne ne sait dans quel groupe sera ${s}.`);
  const rule={close:T('يُحسب التجاوز إذا أغلق السهم يوماً واحداً فوق هذا السعر.','It counts if the stock closes above that price on any one day.','Cela compte si l’action clôture au-dessus de ce prix, ne serait-ce qu’un jour.'),
    close2:T('يُحسب التجاوز إذا أغلق السهم فوق هذا السعر يومين متتاليين.','It counts if the stock closes above that price two days in a row.','Cela compte si l’action clôture au-dessus de ce prix deux jours de suite.'),
    high:T('يُحسب التجاوز إذا بلغ السهم هذا السعر ولو للحظة أثناء اليوم.','It counts if the stock touches that price even for a moment during the day.','Cela compte si l’action touche ce prix, même un instant dans la journée.')}[last.rule];
  if(rule)P(rule,rule,rule);

  if(pts.length>1){
    H('متى قد يحدث ذلك؟','When might it happen?','Quand cela pourrait-il arriver ?');
    L(pts.map(x=>T(`خلال ${rD('ar',x.h)}${x.date?` (حتى ${x.date})`:''}: ${x.p} من كل 100${x.partial?'، وهو تقدير ناقص':''}`,`Within ${rD('en',x.h)}${x.date?` (until ${x.date})`:''}: ${x.p} in 100${x.partial?', an incomplete estimate':''}`,`En ${rD('fr',x.h)}${x.date?` (jusqu’au ${x.date})`:''} : ${x.p} sur 100${x.partial?', estimation incomplète':''}`)));
    if(fc.best?.p>0)P(`والفترة الأرجح تقع ${rWin('ar',fc)}.`,`The likeliest window is ${rWin('en',fc)}.`,`La période la plus probable se situe ${rWin('fr',fc)}.`);
  }

  H('من أين جاء الرقم؟','Where does the number come from?','D’où vient ce chiffre ?');
  const from=[...pts].reverse().find(x=>(x.agents||[]).some(a=>Number.isFinite(a.final)))||last, ag=(from.agents||[]).filter(a=>Number.isFinite(a.final));
  if(ag.length){
    const v=ag.map(a=>a.final), gap=Math.max(...v)-Math.min(...v), each=ag.map(a=>`${AGENT_NAMES[a.k]||a.k}${T(':',':',' :')} ${a.final}`);
    P(`سألنا برامج ذكاء اصطناعي مختلفة، وأجاب كل منها وحده.${pts.length>1?` وهذه أجوبتها لمدة ${rD('ar',from.h)}، من كل 100:`:' وهذه أجوبتها من كل 100:'}`,
      `We asked different AI programs, and each answered on its own. ${pts.length>1?`Their answers for ${rD('en',from.h)}, out of 100:`:'Their answers, out of 100:'}`,
      `Nous avons interrogé différents programmes d’IA, chacun répondant seul. ${pts.length>1?`Leurs réponses pour ${rD('fr',from.h)}, sur 100 :`:'Leurs réponses, sur 100 :'}`);
    L(each);
    if(ag.length>1)P(gap<=10?'الأجوبة متقاربة، وهذا يزيد الثقة قليلاً.':gap<=25?'بين الأجوبة بعض الاختلاف.':'الأجوبة متباعدة، فلا تعتمد على الرقم كثيراً.',gap<=10?'The answers are close, which adds a little confidence.':gap<=25?'The answers differ somewhat.':'The answers are far apart, so do not lean on the number too much.',gap<=10?'Les réponses sont proches, ce qui renforce un peu la confiance.':gap<=25?'Les réponses diffèrent un peu.':'Les réponses sont très écartées : ne vous fiez pas trop au chiffre.');
  }else P('سألنا برامج ذكاء اصطناعي مختلفة، وأجاب كل منها وحده. ولم تُحفظ أجوبتها المفصلة لهذه المرة.','We asked different AI programs, and each answered on its own. Their separate answers were not saved this time.','Nous avons interrogé différents programmes d’IA, chacun répondant seul. Le détail n’a pas été conservé cette fois.');
  P(`ثم أخذنا الجواب الأوسط، وراجع برنامج آخر الأسباب${Number.isFinite(from.sup)?`. وتقديره هو: ${from.sup} من كل 100`:''}.`,`We then took the middle answer, and another program checked the reasons${Number.isFinite(from.sup)?`. Its own estimate was ${from.sup} in 100`:''}.`,`Nous avons ensuite retenu la réponse du milieu, et un autre programme a vérifié les raisons${Number.isFinite(from.sup)?`. Sa propre estimation : ${from.sup} sur 100`:''}.`);

  const f=rPlainFactors(d), wf=[...pts].reverse().find(x=>x.up?.length||x.down?.length);
  // ما كتبه المشرف نص عربي حر، فيظهر في التقرير العربي وحده
  const sup=k=>I18N.lang==='ar'?(wf?.[k]||[]).map(rSoft).filter(Boolean):[], said=k=>{const x=sup(k); if(x.length){P('وأضاف برنامج المراجعة:','',''); L(x);}};
  if(f.up.length||sup('up').length){H('ما الذي يساعد السهم؟','What helps the stock?','Qu’est-ce qui aide l’action ?'); if(f.up.length)L(f.up); said('up');}
  if(f.down.length||sup('down').length){H('وما الذي يعطّله؟','What holds it back?','Qu’est-ce qui la freine ?'); if(f.down.length)L(f.down); said('down');}

  H('ماذا أفعل بهذا الرقم؟','What do I do with this number?','Que faire de ce chiffre ?');
  P(`استعمله لتعرف أي سهم تراقبه أولاً. فإذا كانت الفرصة جيدة فانظر إليه كل يوم. وإذا كانت ضعيفة فيكفيك تنبيه عند ${rM(d.pivot)}.`,`Use it to decide what to watch first. A stock with a good chance deserves a look every day. With a low chance, an alert at ${rM(d.pivot)} is enough.`,`Servez-vous-en pour choisir quoi surveiller d’abord. Une action avec une bonne chance mérite un regard chaque jour. Avec une faible chance, une alerte à ${rM(d.pivot)} suffit.`);
  P('وأعد التنبؤ إذا تغيّر السوق أو ظهر خبر مهم عن الشركة. وقبل أي شراء، حدد السعر الذي ستبيع عنده إذا خسرت.','Run the forecast again if the market changes or important company news appears. Before any purchase, set the price at which you will sell if you are losing.','Relancez la prévision si le marché change ou si une nouvelle importante paraît sur l’entreprise. Avant tout achat, fixez le prix auquel vous vendrez en cas de perte.');
  return done();
}

function reportTrade(d){
  const {H,P,L,done}=repNew(), dec=decisionFor(d), s=d.sym, ok=Number.isFinite(d.pivot)&&Number.isFinite(d.stop);
  const v=id=>parseFloat(document.getElementById(id)?.value);
  const cap=v('calcCap'),risk=v('calcRisk'),entry=v('calcEntry'),stop=v('calcStop'),target=v('calcTarget');
  H('الخلاصة','The short version','L’essentiel');
  if(!ok){
    P(`لا خطة لشراء ${s} الآن، لأننا لم نجد سعراً مناسباً للشراء. فاتركه وانتظر.`,`There is no plan to buy ${s} now, because we found no suitable buying price. Leave it and wait.`,`Pas de plan d’achat pour ${s} en ce moment : nous n’avons pas trouvé de prix d’achat convenable. Laissez-la et attendez.`);
    return done();
  }
  const max=d.pivot*1.05, late=d.extended||String(d.action||'').startsWith('ممتد'), avoid=dec.kind==='no'&&!late;
  if(dec.kind==='go')P(`يمكنك الشراء بشرط واحد: أن يغلق السهم فوق ${rM(d.pivot)} في يوم نشط، أي زاد فيه البيع والشراء عن المعتاد.`,`You may buy on one condition: the stock closes above ${rM(d.pivot)} on a busy day, with more buying and selling than usual.`,`Vous pouvez acheter à une condition : que l’action clôture au-dessus de ${rM(d.pivot)} un jour actif, avec plus d’échanges que d’habitude.`);
  else if(late)P(`لا تشترِ الآن. ارتفع السهم أكثر من 5% فوق السعر المناسب للشراء، ففات الوقت هذه المرة.`,`Do not buy now. The stock is more than 5% above the right buying price, so this chance has gone.`,`N’achetez pas maintenant. L’action a dépassé de plus de 5 % le bon prix d’achat : cette occasion est passée.`);
  else if(avoid)P(`لا تشترِ هذا السهم. نجح في ${d.ttPass} فقط من 8 فحوص، وهذا لا يكفي. والأسعار التالية للاطلاع فقط.`,`Do not buy this stock. It passed only ${d.ttPass} of 8 checks, which is not enough. The prices below are for information only.`,`N’achetez pas cette action. Elle ne réussit que ${d.ttPass} vérifications sur 8, ce qui ne suffit pas. Les prix ci-dessous sont donnés pour information.`);
  else if(d.cur<d.pivot)P(`لا تشترِ الآن. السعر ${rM(d.cur)}، والخطة تنتظر أن يغلق السهم فوق ${rM(d.pivot)}.`,`Do not buy now. The price is ${rM(d.cur)}, and the plan waits for a close above ${rM(d.pivot)}.`,`N’achetez pas maintenant. Le prix est de ${rM(d.cur)}, et le plan attend une clôture au-dessus de ${rM(d.pivot)}.`);
  else P(`لا تشترِ الآن. تجاوز السهم ${rM(d.pivot)}، لكن بقية شروط الشراء لم تكتمل.`,`Do not buy now. The stock has passed ${rM(d.pivot)}, but the other buying conditions are not all met.`,`N’achetez pas maintenant. L’action a dépassé ${rM(d.pivot)}, mais les autres conditions d’achat ne sont pas toutes remplies.`);
  if(d.market?.market_ok===false)P('والسوق كله ليس صاعداً الآن. فالأسلم أن تنتظر، أو أن تشتري كمية أقل.','The whole market is not rising now. It is safer to wait, or to buy less.','L’ensemble du marché ne monte pas. Il est plus sûr d’attendre, ou d’acheter moins.');

  H('الخطة في أربعة أسعار','The plan in four prices','Le plan en quatre prix');
  L([T(`سعر الشراء: ${rM(d.pivot)}، بعد أن يغلق السهم فوقه.`,`Buy at: ${rM(d.pivot)}, once the stock has closed above it.`,`Acheter à : ${rM(d.pivot)}, une fois que l’action a clôturé au-dessus.`),
    T(`أعلى سعر تدفعه: ${rM(max)}. إذا تجاوزه السهم قبل أن تشتري، فلا تلحق به.`,`Most you should pay: ${rM(max)}. If the stock passes it before you buy, do not chase it.`,`Prix maximal : ${rM(max)}. Si l’action le dépasse avant votre achat, ne lui courez pas après.`),
    T(`سعر البيع عند الخسارة: ${rM(d.stop)}، أي أقل من سعر الشراء بـ${rA(d.riskPct)}%. ويسمى «وقف الخسارة».`,`Sell at a loss at: ${rM(d.stop)}, ${rA(d.riskPct)}% below the buying price. This is called the “stop loss”.`,`Vendre à perte à : ${rM(d.stop)}, soit ${rA(d.riskPct)} % sous le prix d’achat. C’est le « stop ».`),
    T(`سعر البيع عند الربح: جزء عند ${rM(d.t1)}، أي أعلى بـ${rA(pct(d.t1,d.pivot))}%، والباقي عند ${rM(d.t2)}، أي أعلى بـ${rA(pct(d.t2,d.pivot))}%.`,`Sell at a profit at: part at ${rM(d.t1)} (${rA(pct(d.t1,d.pivot))}% higher), the rest at ${rM(d.t2)} (${rA(pct(d.t2,d.pivot))}% higher).`,`Vendre avec gain à : une partie à ${rM(d.t1)} (${rA(pct(d.t1,d.pivot))} % plus haut), le reste à ${rM(d.t2)} (${rA(pct(d.t2,d.pivot))} % plus haut).`)]);
  if(d.rr)P(`فمقابل كل دولار قد تخسره، قد تربح نحو ${rN(d.rr)} دولار عند أول بيع. ${d.rr>=3?'وهذا جيد.':d.rr>=2?'وهذا مقبول.':'وهذا قليل، والأفضل ألا يقل عن دولارين.'}`,
    `For each dollar you might lose, you might gain about $${rN(d.rr)} at the first sale. ${d.rr>=3?'That is good.':d.rr>=2?'That is acceptable.':'That is low; it is better not to accept less than $2.'}`,
    `Pour chaque dollar que vous pourriez perdre, vous pourriez en gagner environ ${rN(d.rr)} à la première vente. ${d.rr>=3?'C’est bien.':d.rr>=2?'C’est acceptable.':'C’est peu ; mieux vaut ne pas accepter moins de 2 $.'}`);

  H('كم أشتري؟ وكم قد أخسر؟','How much do I buy, and what could I lose?','Combien acheter, et combien puis-je perdre ?');
  const r=positionSize(cap,risk,entry,stop);
  if(r.error)P(`لا نستطيع حساب الكمية بالأرقام الموجودة في الحاسبة. ${r.error}`,`We cannot work out the quantity from the numbers in the calculator. ${i18nT(r.error)}`,`Impossible de calculer la quantité avec les chiffres de la calculatrice. ${i18nT(r.error)}`);
  else if(!r.shares)P(`بهذه الأرقام لا يمكنك شراء سهم كامل دون أن تتجاوز الخسارة التي قبلتها. فاترك هذه الصفقة.`,`With these numbers you cannot buy even one whole share without going over the loss you accepted. Skip this trade.`,`Avec ces chiffres, vous ne pouvez pas acheter une seule action sans dépasser la perte acceptée. Renoncez à cette opération.`);
  else{
    P(`كتبت في الحاسبة أن رأس مالك ${rUsd(cap)}، وأنك تقبل خسارة ${rUsd(cap*risk/100)} على الأكثر في هذه الصفقة. فلا تشترِ أكثر من ${rCount(r.shares)}، وثمن ذلك نحو ${rUsd(r.invested)}.`,
      `You told the calculator that you have ${rUsd(cap)} and accept to lose ${rUsd(cap*risk/100)} at most on this trade. The right quantity is ${rShares('en',r.shares)}, for about ${rUsd(r.invested)}.`,
      `Vous avez indiqué un capital de ${rUsd(cap)} et une perte acceptée de ${rUsd(cap*risk/100)} au plus sur cette opération. La bonne quantité est de ${rShares('fr',r.shares)}, pour environ ${rUsd(r.invested)}.`);
    L([T(`إذا هبط السهم إلى ${rM(stop)} وبعت، تخسر نحو ${rUsd(r.loss)}.`,`If the stock falls to ${rM(stop)} and you sell, you lose about ${rUsd(r.loss)}.`,`Si l’action tombe à ${rM(stop)} et que vous vendez, vous perdez environ ${rUsd(r.loss)}.`),
      target>entry&&T(`إذا صعد إلى ${rM(target)} وبعت، تربح نحو ${rUsd(r.shares*(target-entry))}.`,`If it rises to ${rM(target)} and you sell, you gain about ${rUsd(r.shares*(target-entry))}.`,`Si elle monte à ${rM(target)} et que vous vendez, vous gagnez environ ${rUsd(r.shares*(target-entry))}.`)]);
    P('وقد تخسر أكثر من ذلك إذا هبط السهم فجأة بين يوم ويوم.','You could lose more if the stock drops suddenly overnight.','Vous pourriez perdre davantage si l’action chute brusquement d’un jour à l’autre.');
  }

  H('لماذا أبيع وأنا خاسر؟','Why sell at a loss?','Pourquoi vendre à perte ?');
  P(`لأن الهبوط إلى ${rM(d.stop)} يعني أن الفكرة لم تنجح. والخسارة الصغيرة تُعوَّض، أما الكبيرة فتعويضها صعب. فبِع عندها فوراً، ولا تنتظر أن يعود السعر.`,
    `Because a fall to ${rM(d.stop)} means the idea did not work. A small loss can be made up; a large one is hard to recover. So sell at once, and do not wait for the price to come back.`,
    `Parce qu’une baisse à ${rM(d.stop)} signifie que l’idée n’a pas marché. Une petite perte se rattrape ; une grosse, difficilement. Vendez donc aussitôt, sans attendre que le prix remonte.`);

  H('متى أترك الخطة؟','When do I drop the plan?','Quand abandonner le plan ?');
  L([T(`إذا أغلق السهم تحت ${rM(d.stop)}.`,`The stock closes below ${rM(d.stop)}.`,`L’action clôture sous ${rM(d.stop)}.`),
    T(`إذا تجاوز ${rM(max)} قبل أن تشتري.`,`It passes ${rM(max)} before you buy.`,`Elle dépasse ${rM(max)} avant votre achat.`),
    T(`إذا تجاوز ${rM(d.pivot)} والإقبال عليه ضعيف، ثم عاد تحته.`,`It passes ${rM(d.pivot)} with little interest from buyers, then slips back below.`,`Elle dépasse ${rM(d.pivot)} sans beaucoup d’acheteurs, puis repasse dessous.`),
    T('إذا لم يعد ينجح في الفحوص الثمانية.','It no longer passes all eight checks.','Elle ne réussit plus les huit vérifications.'),
    T('إذا بدأ السوق كله يهبط.','The whole market starts to fall.','L’ensemble du marché se met à baisser.')]);
  const lp=fcCurve(s).points.at(-1);
  if(lp)P(`وللعلم، قدّر التنبؤ فرصة تجاوز ${rM(lp.pivot||d.pivot)} خلال ${rDays(lp.h)} بـ${lp.p} من كل 100.`,`For reference, the forecast put the chance of passing ${rM(lp.pivot||d.pivot)} within ${rDays(lp.h)} at ${lp.p} in 100.`,`Pour information, la prévision estime à ${lp.p} sur 100 la chance de dépasser ${rM(lp.pivot||d.pivot)} en ${rDays(lp.h)}.`);
  return done();
}

function reportMonitor(d){
  const r=monFor(d); if(!r)return null;
  const {H,P,L,done}=repNew(), m=r.monitor, X=r.exits, pl=X.plans, own=r.source==='position', g=m.gain_pct;
  const stopC=m.checks.find(c=>c.key==='stop');
  H('الخلاصة','The short version','L’essentiel');
  if(!own)P(`لم تسجّل شراء ${d.sym} عندك. فنحن نتابع ما كان سيحدث لو اشتريته يوم انطلق. والكلام التالي لمن يملكه.`,`You have not logged a purchase of ${d.sym}. We are following what would have happened had you bought it on the day it broke out. What follows is for someone who holds it.`,`Vous n’avez pas noté d’achat de ${d.sym}. Nous suivons ce qui se serait passé si vous l’aviez achetée le jour de sa cassure. La suite s’adresse à qui la détient.`);
  if(m.status==='exit')P('تقول القاعدة: بِع الآن، ولا تنتظر أن يعود السعر. فالخسارة الصغيرة تحفظ مالك لفرصة أخرى.','The rule says: sell now, and do not wait for the price to come back. A small loss keeps your money for another chance.','La règle dit : vendez maintenant, sans attendre que le prix remonte. Une petite perte préserve votre argent pour une autre occasion.');
  else if(m.status==='warning')P('لا تبع الآن، ولا تشترِ المزيد. ظهرت علامات ضعف، فراقب السعر عن قرب.','Do not sell now, and do not buy more. Signs of weakness have appeared, so watch the price closely.','Ne vendez pas maintenant, et n’achetez pas davantage. Des signes de faiblesse sont apparus : suivez le prix de près.');
  else P('احتفظ بالسهم، فهو يتصرف كما ينبغي. ويمكنك أن ترفع سعر البيع عند الخسارة شيئاً فشيئاً، لتحمي ربحك.','Keep the stock: it is behaving as it should. You can raise your stop-loss price little by little to protect your gain.','Gardez l’action : elle se comporte comme il faut. Vous pouvez relever peu à peu votre prix de vente à perte pour protéger le gain.');

  H('كم الربح أو الخسارة؟','What is the gain or loss?','Quel est le gain ou la perte ?');
  P(`سعر الشراء ${rM(m.entry_price)}، والسعر الآن ${rM(m.last)}. فكل $1,000 صارت نحو ${rUsd(1000+10*g)}${g?`، أي ${rGL(g,rA(g)+'%')}`:''}. وعدد أيام التداول منذ الشراء: ${m.days}.`,
    `The buying price was ${rM(m.entry_price)} and the price now is ${rM(m.last)}. Every $1,000 is now about ${rUsd(1000+10*g)}${g?`, ${rGL(g,rA(g)+'%')}`:''}. Trading days since the purchase: ${m.days}.`,
    `Le prix d’achat était de ${rM(m.entry_price)}, le prix actuel est de ${rM(m.last)}. Chaque tranche de 1 000 $ vaut environ ${rUsd(1000+10*g)}${g?`, soit ${rGL(g,rA(g)+' %')}`:''}. Séances depuis l’achat : ${m.days}.`);
  P(`${m.mfe_pct>0?`وفي أفضل لحظة كان الربح ${rA(m.mfe_pct)}%.`:'ولم يرتفع السعر فوق سعر الشراء.'} ${m.mae_pct<0?`وفي أسوأ لحظة كانت الخسارة ${rA(m.mae_pct)}%.`:'ولم ينزل السعر تحت سعر الشراء.'}`,
    `${m.mfe_pct>0?`At its best moment the gain was ${rA(m.mfe_pct)}%.`:'The price never rose above the buying price.'} ${m.mae_pct<0?`At its worst the loss was ${rA(m.mae_pct)}%.`:'The price never fell below the buying price.'}`,
    `${m.mfe_pct>0?`Au meilleur moment, le gain était de ${rA(m.mfe_pct)} %.`:'Le prix n’est jamais passé au-dessus du prix d’achat.'} ${m.mae_pct<0?`Au pire, la perte était de ${rA(m.mae_pct)} %.`:'Le prix n’est jamais passé sous le prix d’achat.'}`);

  H('ماذا رأينا؟','What did we see?','Qu’avons-nous observé ?');
  const say={
    follow_through:{ok:c=>T('صعد بعد الشراء كما ينبغي.','It rose after the purchase, as it should.','Elle a monté après l’achat, comme il faut.'),warn:()=>T('صعوده بعد الشراء ضعيف.','Its rise after the purchase was weak.','Sa hausse après l’achat est faible.'),na:()=>T('لم يصعد كثيراً بعد، والوقت مبكر للحكم.','It has not risen much yet, and it is too early to judge.','Elle n’a pas encore beaucoup monté, et il est trop tôt pour juger.')},
    hold_pivot:{ok:()=>T(`بقي فوق نقطة الانطلاق ${rM(m.pivot)}.`,`It stayed above the breakout point, ${rM(m.pivot)}.`,`Elle est restée au-dessus du point de cassure, ${rM(m.pivot)}.`),warn:c=>T(`نزل تحت نقطة الانطلاق ${rM(m.pivot)} عند الإغلاق. عدد المرات: ${c.closes_below}.`,`It closed below the breakout point, ${rM(m.pivot)}. Number of times: ${c.closes_below}.`,`Elle a clôturé sous le point de cassure, ${rM(m.pivot)}. Nombre de fois : ${c.closes_below}.`),bad:c=>T(`نزل تحت نقطة الانطلاق بـ${rA(c.last_vs_pivot)}%.`,`It is ${rA(c.last_vs_pivot)}% below the breakout point.`,`Elle est ${rA(c.last_vs_pivot)} % sous le point de cassure.`)},
    breakout_volume:{ok:()=>T('كان الإقبال عليه قوياً يوم انطلق.','Interest was strong on the day it broke out.','L’intérêt était fort le jour de la cassure.'),warn:()=>T('كان الإقبال عليه ضعيفاً يوم انطلق.','Interest was weak on the day it broke out.','L’intérêt était faible le jour de la cassure.')},
    demand:{ok:()=>T('المشترون أنشط من البائعين.','Buyers are more active than sellers.','Les acheteurs sont plus actifs que les vendeurs.'),warn:()=>T('البائعون أنشط من المشترين.','Sellers are more active than buyers.','Les vendeurs sont plus actifs que les acheteurs.'),bad:c=>T(`باعه كثيرون دفعة واحدة. عدد هذه الأيام: ${c.heavy_down}.`,`There were days of heavy selling: ${c.heavy_down}.`,`Il y a eu des jours de fortes ventes : ${c.heavy_down}.`)},
    moving_avgs:{ok:()=>T('سعره أعلى من متوسطه في الفترة الأخيرة.','Its price is above its recent average.','Son prix est au-dessus de sa moyenne récente.'),warn:()=>T('سعره نزل تحت متوسط آخر 20 يوم تداول.','Its price fell below its average of the last 20 trading days.','Son prix est passé sous sa moyenne des 20 dernières séances.'),bad:()=>T('سعره نزل تحت متوسط آخر 50 يوم تداول.','Its price fell below its average of the last 50 trading days.','Son prix est passé sous sa moyenne des 50 dernières séances.')},
    stop:{ok:c=>T(`لم يبلغ سعر البيع عند الخسارة، وهو ${rM(c.stop)}.`,`It has not reached the stop-loss price, ${rM(c.stop)}.`,`Elle n’a pas atteint le prix de vente à perte, ${rM(c.stop)}.`),bad:c=>T(`بلغ سعر البيع عند الخسارة، وهو ${rM(c.stop)}.`,`It reached the stop-loss price, ${rM(c.stop)}.`,`Elle a atteint le prix de vente à perte, ${rM(c.stop)}.`)}};
  L(m.checks.map(c=>{const t=say[c.key]?.[c.status]?.(c);return t&&({ok:'✅ ',warn:'⚠️ ',bad:'⛔ ',na:'⏳ '}[c.status]+t);}));
  if(stopC&&m.status!=='exit')P(`وأهم رقم هنا هو ${rM(stopC.stop)}. إذا نزل السعر إليه فبِع فوراً.`,`The number to remember is ${rM(stopC.stop)}. If the price falls to it, sell at once.`,`Le chiffre à retenir est ${rM(stopC.stop)}. Si le prix y descend, vendez aussitôt.`);

  H('أي طريقة بيع كانت أفضل؟','Which way of selling did best?','Quelle façon de vendre a le mieux marché ?');
  const nm={full:T('بيع كل الأسهم إذا بلغ السعر حد الخسارة','Sell everything if the price hits the loss limit','Tout vendre si le prix atteint la limite de perte'),
    tiered:T('بيع النصف عند خسارة 6%، والباقي عند خسارة 10%','Sell half at a 6% loss and the rest at a 10% loss','Vendre la moitié à 6 % de perte et le reste à 10 %'),
    partial:T(`بيع النصف عند ربح ${rN(X.target_pct??20)}%، والباقي إذا عاد السعر إلى سعر الشراء`,`Sell half at a ${rN(X.target_pct??20)}% gain, and the rest if the price returns to the buying price`,`Vendre la moitié à ${rN(X.target_pct??20)} % de gain, et le reste si le prix revient au prix d’achat`)};
  P('قارنّا ثلاث طرق على هذا السهم. وهذه نتيجة كل منها حتى الآن:','We compared three ways on this stock. Results so far:','Nous avons comparé trois façons sur cette action. Résultats à ce jour :');
  L(Object.entries(pl).map(([k,x])=>`${nm[k]}${T(':',':',' :')} ${rGL(x.total_pct,rA(x.total_pct)+T('%','%',' %'))}`));
  P('لكنها صفقة واحدة، ولا تثبت أن طريقة أفضل من غيرها. لذلك نحتاج إلى عشرات الصفقات، كما في بوابة الاختبار.','But this is one trade, and it does not prove one way is better. That takes dozens of trades, as in the test gate.','Mais ce n’est qu’une opération : elle ne prouve pas qu’une façon est meilleure. Il en faut des dizaines, comme dans la porte de test.');

  H('حدود هذا التقرير','Limits of this report','Limites de ce rapport');
  P('هذه حسابات على الورق قبل التكاليف، والمنصة لا تبيع ولا تشتري عنك. وحدود الفحوص من اختيارنا، وقد تتغير بعد الاختبار.','These are paper calculations before costs, and the platform never buys or sells for you. The limits used in the checks are our own choice and may change after testing.','Ce sont des calculs sur papier, avant frais, et la plateforme n’achète ni ne vend à votre place. Les seuils des vérifications sont notre choix et peuvent changer après test.');
  return done();
}

function reportBacktest(){
  const r=BT.result; if(!r||r.error)return null;
  const {H,P,L,done}=repNew(), C=r.comparison, f=C.fixed, wf=r.walk_forward, c=r.config, ci=f.expectancy_ci;
  const nm={fixed:T(`البيع عند ربح ${c.target}% أو خسارة ${c.stop}%`,`selling at a ${c.target}% gain or a ${c.stop}% loss`,`vendre à ${c.target} % de gain ou ${c.stop} % de perte`),
    tiered:T('بيع النصف عند خسارة 6%، والباقي عند 10%','selling half at a 6% loss and the rest at 10%','vendre la moitié à 6 % de perte et le reste à 10 %'),
    partial:T('بيع النصف عند الربح المطلوب، وترك الباقي','selling half at the target and keeping the rest','vendre la moitié à l’objectif et garder le reste'),
    base:T('البيع إذا عاد السعر تحت نقطة الانطلاق','selling if the price falls back below the breakout point','vendre si le prix repasse sous le point de cassure'),
    trail_ma50:T('البيع إذا نزل السعر تحت متوسط آخر 50 يوماً','selling when the price falls below its 50-day average','vendre quand le prix passe sous sa moyenne de 50 jours'),
    trail_pct:T(`البيع إذا نزل السعر ${c.trail_pct??10}% عن أعلى إغلاق بلغه`,`selling when the price falls ${c.trail_pct??10}% from its highest close`,`vendre quand le prix baisse de ${c.trail_pct??10} % depuis sa plus haute clôture`),
    be_trail:T(`حماية سعر الشراء أولاً، ثم البيع إذا نزل السعر ${c.trail_pct??10}% عن أعلى إغلاق بلغه`,`protecting the buying price first, then selling on a ${c.trail_pct??10}% fall from the highest close`,`protéger d’abord le prix d’achat, puis vendre après une baisse de ${c.trail_pct??10} % depuis la plus haute clôture`)};
  const e=x=>rGL(x,rOn1000(x)), zero=a=>a&&a[0]<=0&&a[1]>=0, rate=(k)=>C[k].expectancy_net??-1e9;
  const best=Object.keys(C).sort((a,b)=>rate(b)-rate(a))[0], has=ci&&Number.isFinite(ci[0]);

  H('الخلاصة','The short version','L’essentiel');
  P(`جرّبنا قواعد المنصة على أسعار الماضي. لو وضعت $1,000 في كل صفقة، لكانت النتيجة ${e(f.expectancy_net)} في الصفقة الواحدة في المتوسط، بعد التكاليف.`,
    `We tried the platform’s rules on past prices. With $1,000 in every trade, the average result would have been ${e(f.expectancy_net)} per trade, after costs.`,
    `Nous avons essayé les règles de la plateforme sur les prix passés. Avec 1 000 $ par opération, le résultat moyen aurait été ${e(f.expectancy_net)} par opération, après frais.`);
  if(has)P(zero(ci)?`لكن هذا قد يكون مجرد حظ. فالمتوسط الحقيقي قد يقع بين ${e(ci[0])} و${e(ci[1])}. فلا دليل بعد على أن القاعدة رابحة.`:f.expectancy_net>0?`ويصعب أن يكون هذا حظاً وحده في هذه الصفقات. فالمتوسط الحقيقي يقع على الأرجح بين ${e(ci[0])} و${e(ci[1])}. لكن الماضي لا يضمن المستقبل.`:`فالقاعدة خسرت في هذه الصفقات، ويصعب أن نرجع ذلك إلى سوء الحظ وحده.`,
    zero(ci)?`But this may be luck. The true average could lie anywhere between ${e(ci[0])} and ${e(ci[1])}. So there is no proof yet that the rule makes money.`:f.expectancy_net>0?`That is hard to explain by luck alone in these trades. The true average probably lies between ${e(ci[0])} and ${e(ci[1])}. But the past does not guarantee the future.`:`So the rule lost money in these trades, and bad luck alone hardly explains it.`,
    zero(ci)?`Mais c’est peut-être de la chance. La vraie moyenne pourrait se situer entre ${e(ci[0])} et ${e(ci[1])}. Rien ne prouve donc encore que la règle rapporte.`:f.expectancy_net>0?`La chance seule l’explique difficilement sur ces opérations. La vraie moyenne se situe probablement entre ${e(ci[0])} et ${e(ci[1])}. Mais le passé ne garantit pas l’avenir.`:`La règle a donc perdu sur ces opérations, et la malchance seule l’explique difficilement.`);

  H('ماذا اختبرنا؟','What did we test?','Qu’avons-nous testé ?');
  P(`بحثنا في ${r.symbols} من الأسهم، من ${rDay(r.period[0])} إلى ${rDay(r.period[1])}. ووجدنا ${r.events} من حالات الانطلاق. والانطلاق هو أن يغلق سهم صاعد فوق أعلى سعر له في 50 يوم تداول، مع إقبال كبير عليه.`,
    `We searched ${r.symbols} stocks from ${rDay(r.period[0])} to ${rDay(r.period[1])} and found ${r.events} breakouts. A breakout is a rising stock that closes above its highest price of 50 trading days, with strong interest from buyers.`,
    `Nous avons examiné ${r.symbols} actions du ${rDay(r.period[0])} au ${rDay(r.period[1])} et trouvé ${r.events} cassures. Une cassure : une action en hausse clôture au-dessus de son plus haut de 50 séances, avec un fort intérêt des acheteurs.`);
  P(`وعددنا الحالة ناجحة إذا ربحت ${c.target}% قبل أن تخسر ${c.stop}%، خلال ${c.horizon} يوم تداول على الأكثر. ونجحت ${rN(r.base_rate)} من كل 100 حالة.`,
    `We called it a success if it gained ${c.target}% before losing ${c.stop}%, within ${c.horizon} trading days. That happened ${rN(r.base_rate)} times in 100.`,
    `Nous l’avons jugée réussie si elle gagnait ${c.target} % avant de perdre ${c.stop} %, en ${c.horizon} séances au plus. C’est arrivé ${rN(r.base_rate)} fois sur 100.`);

  H('أي طريقة بيع كانت أفضل؟','Which way of selling did best?','Quelle façon de vendre a le mieux marché ?');
  P(`${best==='fixed'?'أفضلها هي الطريقة الأساسية نفسها':'أفضلها في هذه الحالات'}: ${nm[best]}. ونتيجتها ${e(C[best].expectancy_net)} في المتوسط لكل $1,000.`,
    `${best==='fixed'?'The basic way itself did best':'The best in these cases was'}: ${nm[best]}. The average result was ${e(C[best].expectancy_net)} per $1,000.`,
    `${best==='fixed'?'La façon de base a été la meilleure':'La meilleure dans ces cas'} : ${nm[best]}. Résultat moyen : ${e(C[best].expectancy_net)} pour 1 000 $.`);
  const tb=['trail_ma50','trail_pct','be_trail'].filter(k=>C[k]?.n).sort((a,b)=>rate(b)-rate(a))[0];
  if(tb){
    const t=C[tb], cd=(r.candidates||[]).find(x=>x.rule===tb), di=cd?.diff_ci;
    P(`${tb===best?'وهي تترك السهم الرابح يصعد بلا حد. فقد':`وجرّبنا أيضاً أن نترك السهم الرابح يصعد بلا حد. وأفضل طريقة لذلك: ${nm[tb]}. فقد`} ربحت ${rN(t.win_rate)} من كل 100 صفقة${tb===best?'':`، ونتيجتها ${e(t.expectancy_net)} في المتوسط لكل $1,000`}. وبلغ أكبر ربح ${rA(t.best)}%.`,
      `${tb===best?'It lets winners rise with no ceiling.':`We also tried letting winners rise with no ceiling. The best way to do that: ${nm[tb]}.`} It won ${rN(t.win_rate)} trades in 100${tb===best?'':`, with an average result of ${e(t.expectancy_net)} per $1,000`}. The largest gain was ${rA(t.best)}%.`,
      `${tb===best?'Elle laisse monter les gagnantes sans plafond.':`Nous avons aussi essayé de laisser monter les gagnantes sans plafond. La meilleure façon : ${nm[tb]}.`} Elle a gagné ${rN(t.win_rate)} fois sur 100${tb===best?'':`, avec un résultat moyen de ${e(t.expectancy_net)} pour 1 000 $`}. Le plus gros gain a atteint ${rA(t.best)} %.`);
    if(di&&Number.isFinite(di[0]))P(zero(di)?'لكن الفرق بينها وبين الطريقة الأساسية قد يكون حظاً.':di[0]>0?'وهي أفضل من الطريقة الأساسية بفرق يصعب أن يكون حظاً وحده.':'لكنها أضعف من الطريقة الأساسية في هذه الحالات.',
      zero(di)?'But the difference from the basic way may be luck.':di[0]>0?'It beat the basic way by a margin that luck alone hardly explains.':'But it did worse than the basic way in these cases.',
      zero(di)?'Mais l’écart avec la façon de base peut tenir à la chance.':di[0]>0?'Elle bat la façon de base d’un écart que la chance seule explique difficilement.':'Mais elle fait moins bien que la façon de base dans ces cas.');
  }

  H('هل تنجح في فترة لم نرها؟','Does it work on a period we had not seen?','Marche-t-elle sur une période inconnue ?');
  const a=wf?.oos_chosen?.expectancy_net, b=wf?.oos_baseline?.expectancy_net;
  if(Number.isFinite(a)&&Number.isFinite(b)){
    P(`من السهل أن نجد طريقة تناسب الماضي بعد أن نعرفه. لذلك اخترنا الأفضل من فترة، ثم جرّبناه على الفترة التي بعدها. فكانت النتيجة ${e(a)} لكل $1,000، مقابل ${e(b)} للطريقة الأساسية.`,
      `It is easy to find a method that fits the past once you know it. So we picked the best one from one period and tried it on the next. The result was ${e(a)} per $1,000, against ${e(b)} for the basic way.`,
      `Il est facile de trouver une méthode qui colle au passé une fois qu’on le connaît. Nous avons donc choisi la meilleure sur une période, puis l’avons essayée sur la suivante. Résultat : ${e(a)} pour 1 000 $, contre ${e(b)} pour la façon de base.`);
    if(wf.brier_model!=null)P(wf.brier_model<wf.brier_base_rate?'واستطاعت المنصة أن تميّز مسبقاً الحالات الأقرب إلى النجاح، لكن بفارق صغير.':'ولم تستطع المنصة أن تعرف مسبقاً أي الحالات ستنجح.',wf.brier_model<wf.brier_base_rate?'The platform could tell in advance which cases were likelier to succeed, but only slightly.':'The platform could not tell in advance which cases would succeed.',wf.brier_model<wf.brier_base_rate?'La plateforme a su repérer à l’avance les cas les plus prometteurs, mais de peu.':'La plateforme n’a pas su dire à l’avance quels cas réussiraient.');
  }else P('لم نجد صفقات كافية لهذا الفحص. فلا نعرف الجواب بعد.','There were not enough trades for this check, so we do not know yet.','Il n’y avait pas assez d’opérations pour cette vérification : nous ne le savons pas encore.');

  H('لماذا لا أثق بالنتيجة تماماً؟','Why not trust the result fully?','Pourquoi ne pas s’y fier entièrement ?');
  L(r.warnings.map(REP_WARN));
  P('ولا تغيّر المنصة أي قاعدة إلا بعد موافقتك.','The platform changes no rule without your approval.','La plateforme ne change aucune règle sans votre accord.');
  return done();
}

// ═══════════════════════════════════════════════════════
// السلاحف
// ═══════════════════════════════════════════════════════
const ttSys2=k=>k===1?T('الطريقة السريعة (20 يوماً)','the fast method (20 days)','la méthode rapide (20 jours)'):T('الطريقة الأبطأ (55 يوماً)','the slower method (55 days)','la méthode plus lente (55 jours)');
const ttPlainVar=k=>k==='s1'?ttSys2(1):k==='s2'?ttSys2(2):T('الطريقتان معاً','both methods together','les deux méthodes ensemble');
const rAct=dir=>dir>0?T('الشراء','buying','achat'):T('البيع على المكشوف','short selling','vente à découvert');
const r100=()=>T('لو جعلت الخسارة المقبولة $100 في كل عملية','If you had accepted a $100 loss on each entry','Si vous aviez accepté 100 $ de perte par entrée');

function ttNow(R,d,p){
  const len=p.managed===2?55:20, up=p.dir>0;
  if(!p.liquid)R.P('اترك هذا السهم. التداول فيه قليل، أقل من 20 مليون دولار في اليوم. وهذه الطريقة لا تصلح إلا للأسهم النشطة.','Leave this stock alone. It trades less than $20 million a day, and this method only suits busy stocks.','Laissez cette action. Elle échange moins de 20 millions de dollars par jour, et cette méthode ne convient qu’aux actions très échangées.');
  else if(p.today)R.P(`ظهرت إشارة ${rAct(p.dir)} في آخر يوم تداول. فقد ${up?'تجاوز':'نزل'} السعر ${up?'':'تحت '}${rLvl(p.dir,len)}. وتقول القاعدة: ادخل بدفعة واحدة، وحدد سعر الخروج فوراً.`,
    `A ${up?'buying':'short-selling'} signal came on the last trading day: the price went ${up?'above':'below'} ${rLvl(p.dir,len)}. The rule says: enter once, and set your exit price at the same time.`,
    `Un signal ${up?'d’achat':'de vente à découvert'} est apparu à la dernière séance : le prix est passé ${up?'au-dessus':'au-dessous'} du seuil des ${len} derniers jours. La règle : entrer une seule fois et fixer aussitôt votre prix de sortie.`);
  else if(p.open)R.P(`بدأت الحركة قبل اليوم، فأنت متأخر. جاءت الإشارة في ${rDay(p.open.entry_date)} عند ${rM(p.open.entry)}. والسعر الآن ${rM(d.cur)}. تسمح القاعدة بالدخول المتأخر بدفعة واحدة، وتحسب سعر الخروج من سعرك أنت.`,
    `The move has already begun, so you are late. The signal came on ${rDay(p.open.entry_date)} at ${rM(p.open.entry)}, and the price is now ${rM(d.cur)}. The rule allows one late entry, with an exit price worked out from your own price.`,
    `Le mouvement a déjà commencé : vous arrivez tard. Le signal date du ${rDay(p.open.entry_date)} à ${rM(p.open.entry)}, et le prix est maintenant de ${rM(d.cur)}. La règle autorise une seule entrée tardive, avec un prix de sortie calculé à partir du vôtre.`);
  else if(p.blocked)R.P(`لا تدخل عند الإشارة القريبة. فالإشارة السابقة ربحت، والقاعدة تقول: تجاهل التي بعدها. ادخل فقط إذا بلغ السعر ${rM(p.far)}. وسعره الآن ${rM(d.cur)}.`,
    `Do not act on the next nearby signal. The last one made money, and the rule says to skip the one after a win. Enter only if the price reaches ${rM(p.far)}. It is now ${rM(d.cur)}.`,
    `N’agissez pas au prochain signal proche. Le précédent a gagné, et la règle dit d’ignorer celui qui suit un gain. N’entrez que si le prix atteint ${rM(p.far)}. Il est de ${rM(d.cur)}.`);
  else R.P(`انتظر. لا تدخل قبل أن يبلغ السعر ${rM(p.level)}. وسعره الآن ${rM(d.cur)}.`,`Wait. Do not enter before the price reaches ${rM(p.level)}. It is now ${rM(d.cur)}.`,`Attendez. N’entrez pas avant que le prix atteigne ${rM(p.level)}. Il est de ${rM(d.cur)}.`);
}

function ttReport(k){
  const R=repNew();
  ({learn:ttRepLearn,analysis:ttRepAnalysis,trade:ttRepTrade,forecast:ttRepForecast,monitor:ttRepMonitor}[k])(R,TT.data);
  return R.done();
}
function ttRepAnalysis(R,d){
  const {H,P,L}=R, p=tPlan(d), up=d.dir>0, a=up?d.s1.long_level:d.s1.short_level, b=up?d.s2.long_level:d.s2.short_level, calm=d.n_ratio<=1;
  H('الخلاصة','The short version','L’essentiel'); ttNow(R,d,p);
  H('ما فكرة هذه الطريقة؟','What is the idea?','Quelle est l’idée ?');
  P(`لا نحاول أن نعرف المستقبل. ننتظر أن ${up?'يتجاوز السعر أعلى سعر بلغه':'ينزل السعر تحت أدنى سعر بلغه'} أخيراً، ثم نسير مع الحركة ما دامت مستمرة. تخسر هذه الطريقة قليلاً في أكثر المرات، وتعوّل على مرات قليلة قد تربح فيها كثيراً.`,
    `We do not try to guess the future. We wait for the price to go ${up?'above its recent highest':'below its recent lowest'} level, then follow the move for as long as it lasts. The method loses a little most of the time and counts on a few large wins.`,
    `Nous n’essayons pas de deviner l’avenir. Nous attendons que le prix passe ${up?'au-dessus de son plus haut':'sous son plus bas'} récent, puis nous suivons le mouvement tant qu’il dure. La méthode perd un peu la plupart du temps et compte sur quelques gros gains.`);
  H('ما الأسعار المهمة؟','Which prices matter?','Quels prix comptent ?');
  L([T(`${rM(a)}: ${rLvl(d.dir,20)}. ${d.s1.blocked?'نتجاهله هذه المرة، لأن الإشارة السابقة ربحت.':'بلوغه إشارة سريعة.'}`,`${rM(a)}: ${rLvl(d.dir,20)}. ${d.s1.blocked?'We skip it this time, because the last signal made money.':'Reaching it is a quick signal.'}`,`${rM(a)} : ${rLvl(d.dir,20)}. ${d.s1.blocked?'Nous l’ignorons cette fois, car le dernier signal a gagné.':'L’atteindre donne un signal rapide.'}`),
    T(`${rM(b)}: ${rLvl(d.dir,55)}. بلوغه إشارة أبطأ، ولا نتجاهلها أبداً.`,`${rM(b)}: ${rLvl(d.dir,55)}. Reaching it is a slower signal, and we never skip it.`,`${rM(b)} : ${rLvl(d.dir,55)}. L’atteindre donne un signal plus lent, que l’on n’ignore jamais.`)]);
  H('هل السهم هادئ أم متقلب؟','Is the stock calm or jumpy?','L’action est-elle calme ou agitée ?');
  P(`يتحرك سعر ${d.sym} في اليوم العادي نحو ${rM(d.n)}، أي ${tN(d.n_pct)}% من سعره. وهو الآن ${calm?'أهدأ من عادته خلال سنة، أو مثلها':'أكثر تقلباً من عادته خلال سنة'}. وكلما زادت حركة السهم اشترينا منه عدداً أقل، حتى لا تكبر الخسارة.`,
    `On a normal day ${d.sym} moves about ${rM(d.n)}, or ${tN(d.n_pct)}% of its price. It is now ${calm?'no jumpier than its usual self over the past year':'jumpier than its usual self over the past year'}. The more a stock moves, the fewer shares we take, so that a loss stays small.`,
    `Un jour normal, ${d.sym} bouge d’environ ${rM(d.n)}, soit ${tN(d.n_pct)} % de son prix. Elle est en ce moment ${calm?'aussi calme ou plus calme que d’habitude sur un an':'plus agitée que d’habitude sur un an'}. Plus une action bouge, moins on en prend, pour que la perte reste petite.`);
  if(d.history_n){H('ماذا حدث في السابق؟','What happened before?','Et par le passé ?');
    P(`عدد إشارات هذا السهم التي انتهت في السنتين الماضيتين: ${d.history_n}. ${r100()}، لكان المجموع ${rR(d.history_r)}. لكن العدد قليل، فلا تحكم به.`,
      `Finished signals on this stock in the past two years: ${d.history_n}. ${r100()}, the total would be ${rR(d.history_r)}. That is too few to judge by.`,
      `Signaux terminés sur cette action en deux ans : ${d.history_n}. ${r100()}, le total serait ${rR(d.history_r)}. C’est trop peu pour juger.`);}
}
function ttRepTrade(R,d){
  const {H,P,L}=R, p=tPlan(d), s=tSet(), price=TT.msg.price??p.entry, u=tUnit(price,d.n,s), ex=p.managed===2?20:10, up=p.dir>0, st=rM(price-p.dir*2*d.n), loss=u.shares*2*d.n;
  H('الخلاصة','The short version','L’essentiel'); ttNow(R,d,p);
  H('كم أشتري؟ وكم قد أخسر؟','How much, and what could I lose?','Combien, et combien puis-je perdre ?');
  if(u.shares<1)P(`تقبل أن تخسر ${rUsd(s.eq*u.risk/100)} في هذه العملية، والسعر ${rM(price)}. وهذا لا يكفي لسهم واحد بمالك المتاح. فاترك هذه الصفقة.`,
    `You accept to lose ${rUsd(s.eq*u.risk/100)} on this entry, and the price is ${rM(price)}. With the money available, that does not cover even one share. Skip this trade.`,
    `Vous acceptez de perdre ${rUsd(s.eq*u.risk/100)} sur cette entrée, et le prix est de ${rM(price)}. Avec l’argent disponible, cela ne suffit pas pour une seule action. Renoncez à cette opération.`);
  else{
    P(`رأس مالك ${rUsd(s.eq)}، وتقبل خسارة ${rUsd(s.eq*u.risk/100)} على الأكثر في كل دفعة. فالكمية لا تزيد على ${rCount(u.shares)}، وقيمتها نحو ${rUsd(u.shares*price)}.${u.capped?' وقد خفّضنا العدد لأن مالك المتاح لا يكفي لأكثر منه.':''}`,
      `You have ${rUsd(s.eq)} and accept to lose ${rUsd(s.eq*u.risk/100)} at most on each entry. The right quantity is ${rShares('en',u.shares)}, worth about ${rUsd(u.shares*price)}.${u.capped?' We lowered the number because your available money does not cover more.':''}`,
      `Vous avez ${rUsd(s.eq)} et acceptez de perdre ${rUsd(s.eq*u.risk/100)} au plus à chaque entrée. La bonne quantité est de ${rShares('fr',u.shares)}, pour environ ${rUsd(u.shares*price)}.${u.capped?' Nous l’avons réduite, car votre argent disponible ne permet pas plus.':''}`);
    P(`وإذا ${up?'هبط':'صعد'} السعر إلى ${st} تخسر نحو ${rUsd(loss)}. وقد تزيد الخسارة إذا قفز السعر فجأة بين يوم ويوم.`,
      `If the price ${up?'falls':'rises'} to ${st}, you lose about ${rUsd(loss)}. The loss could be larger if the price jumps overnight.`,
      `Si le prix ${up?'tombe':'monte'} à ${st}, vous perdez environ ${rUsd(loss)}. La perte peut être plus grande si le prix saute d’un jour à l’autre.`);
  }
  H('ماذا أفعل بعد الدخول؟','What do I do after entering?','Que faire après l’entrée ?');
  L([T(`إذا بلغ السعر ${st} فاخرج فوراً، ولا تنتظر أن يعود.`,`If the price reaches ${st}, get out at once. Do not wait for it to come back.`,`Si le prix atteint ${st}, sortez aussitôt, sans attendre qu’il revienne.`),
    T(`إذا سار السعر لصالحك وبلغ ${rM(price+p.dir*d.n)}، يمكنك أن تضيف دفعة ثانية. وانقل معها سعر الخروج لكل ما عندك.`,`If the price goes your way and reaches ${rM(price+p.dir*d.n)}, you may add a second time. Move the exit price for everything you hold along with it.`,`Si le prix va dans votre sens et atteint ${rM(price+p.dir*d.n)}, vous pouvez renforcer une fois. Déplacez alors le prix de sortie de tout ce que vous détenez.`),
    T(`إذا كنت رابحاً فلا تستعجل. ابقَ حتى ${up?'ينزل':'يصعد'} السعر إلى ${rLvl(-p.dir,ex)}، ثم اخرج.`,`If you are ahead, do not hurry. Stay until the price ${up?'falls':'rises'} to ${rLvl(-p.dir,ex)}, then get out.`,`Si vous gagnez, ne vous pressez pas. Restez jusqu’à ce que le prix ${up?'descende':'monte'} jusqu’${up?'au plus bas':'au plus haut'} des ${ex} derniers jours, puis sortez.`)]);
  P('ستعيد بهذا جزءاً من ربحك قبل أن تخرج. وهذا ثمن البقاء في الحركات الكبيرة.','You will give back part of your gain before you leave. That is the price of staying in the big moves.','Vous rendrez ainsi une partie de votre gain avant de sortir. C’est le prix à payer pour rester dans les grands mouvements.');
  H('ماذا أتوقع؟','What should I expect?','À quoi s’attendre ?');
  P('توقّع أن تخسر أكثر الصفقات. ففي الكتاب تربح نحو 35 صفقة من كل 100. والفكرة أن الأرباح القليلة الكبيرة تغطي الخسائر الصغيرة الكثيرة، وهذا غير مضمون.','Expect most trades to lose. In the book about 35 in 100 win. The idea is that a few large gains cover many small losses, and that is not guaranteed.','Attendez-vous à perdre la plupart des opérations. Dans le livre, environ 35 sur 100 gagnent. L’idée est que quelques gros gains couvrent de nombreuses petites pertes, et ce n’est pas garanti.');
  if(!up){H('تنبيه: هذا رهان على الهبوط','Warning: this is a bet on a fall','Attention : c’est un pari sur la baisse');
    P('هنا تبيع سهماً استعرته، وتربح إذا هبط سعره. فإذا قفز السعر صعوداً فلا حد لخسارتك. وتحتاج إلى حساب خاص يسمح بالاقتراض، وتدفع أجر استعارة السهم.','Here you sell a stock you have borrowed, and you gain if its price falls. If the price jumps up, there is no limit to your loss. You need a special account that allows borrowing, and you pay to borrow the stock.','Ici, vous vendez une action empruntée et vous gagnez si son prix baisse. Si le prix bondit, votre perte n’a pas de limite. Il faut un compte spécial qui permet d’emprunter, et l’emprunt de l’action est payant.');}
}
function ttRepForecast(R,d){
  const {H,P}=R, pts=fcCurve(d.sym).points, x=pts.find(q=>q.h===+$t('forecastForm').elements.horizon.value)||pts.at(-1), v=rM(x.pivot);
  H('الخلاصة','The short version','L’essentiel');
  P(`فرصة أن يبلغ ${d.sym} سعر ${v} خلال ${rDays(x.h)} هي ${x.p} من كل 100. فلو كان عندنا 100 حالة مشابهة، لبلغ السعر هذا الحد في نحو ${x.p} منها.${x.partial?' وهذا تقدير ناقص، لأن بعض البرامج لم يجب.':''}`,
    `The chance that ${d.sym} reaches ${v} within ${rDays(x.h)} is ${x.p} in 100. In other words, out of 100 similar cases, about ${x.p} would get there.${x.partial?' This estimate is incomplete because some programs did not answer.':''}`,
    `La chance que ${d.sym} atteigne ${v} en ${rDays(x.h)} est de ${x.p} sur 100. Autrement dit, sur 100 cas semblables, environ ${x.p} y arriveraient.${x.partial?' Cette estimation est incomplète : certains programmes n’ont pas répondu.':''}`);
  if(Math.abs(x.pivot-d.fc_level)>.005)P(`انتبه: تغيّر السعر الذي ننتظره، وصار ${rM(d.fc_level)}. فأعد التنبؤ.`,`Note: the price we are waiting for has changed to ${rM(d.fc_level)}. Run the forecast again.`,`Attention : le prix attendu a changé, il est maintenant de ${rM(d.fc_level)}. Relancez la prévision.`);
  H('ماذا أفعل بهذا الرقم؟','What do I do with this number?','Que faire de ce chiffre ?');
  P('استعمله لتعرف أي سهم تراقبه أولاً. ولا تدخل قبل أن يبلغ السعر الحد المطلوب، مهما كان الرقم مرتفعاً. وإذا جاءت الإشارة فلا تتركها لأن الرقم منخفض.','Use it to decide which stock to watch first. Do not enter before the price gets there, however high the number. And if the signal comes, do not skip it because the number was low.','Servez-vous-en pour choisir quelle action surveiller d’abord. N’entrez pas avant que le prix y soit, même si le chiffre est élevé. Et si le signal arrive, ne l’ignorez pas parce que le chiffre était faible.');
  H('هل بلوغ السعر يعني الربح؟','Does getting there mean a profit?','Y arriver, est-ce gagner ?');
  P('لا. فأكثر هذه الإشارات تفشل، ويعود السعر بعدها. ولذلك نحدد سعر الخروج قبل الدخول.','No. Most of these signals fail and the price turns back. That is why we set the exit price before entering.','Non. La plupart de ces signaux échouent et le prix repart en arrière. C’est pourquoi on fixe le prix de sortie avant d’entrer.');
}
function ttRepMonitor(R,d){
  const {H,P,L}=R, pos=tJr().open.find(x=>x.sym===d.sym), r=TT.mon[ttMonKey(d.sym,pos,TT.sys||d.system,d.dir)], m=r.monitor;
  H('ماذا أفعل الآن؟','What do I do now?','Que faire maintenant ?');
  if(m.exited)P(`لا شيء. انتهت هذه الصفقة في ${rDay(m.exited.date)}. فانتظر إشارة جديدة.`,`Nothing. This trade ended on ${rDay(m.exited.date)}. Wait for a new signal.`,`Rien. Cette opération s’est terminée le ${rDay(m.exited.date)}. Attendez un nouveau signal.`);
  else if(m.status==='exit')P('اخرج من الصفقة كلها. هذا ما تقوله القاعدة، فلا تنتظر أن يعود السعر.','Get out of the whole trade. That is what the rule says, so do not wait for the price to come back.','Sortez de toute l’opération. C’est ce que dit la règle : n’attendez pas que le prix revienne.');
  else if(m.status==='add')P(`السعر يسير لصالحك وبلغ ${rM(m.next_add)}. تسمح القاعدة بأن تضيف دفعة جديدة. وانقل معها سعر الخروج لكل ما عندك.`,`The price is going your way and has reached ${rM(m.next_add)}. The rule allows you to add once more. Move the exit price for everything you hold along with it.`,`Le prix va dans votre sens et a atteint ${rM(m.next_add)}. La règle vous permet de renforcer une fois de plus. Déplacez alors le prix de sortie de tout ce que vous détenez.`);
  else P('انتظر فقط. لا تبع لأنك ربحت قليلاً، ولا تضف شيئاً الآن.','Just wait. Do not sell because you are a little ahead, and do not add anything now.','Attendez, c’est tout. Ne vendez pas parce que vous gagnez un peu, et n’ajoutez rien pour l’instant.');
  if(!pos)P('لم تسجّل هذه الصفقة عندك. فنحن نتابع آخر إشارة على الورق.','You have not logged this trade. We are following the last signal on paper.','Vous n’avez pas noté cette opération. Nous suivons le dernier signal sur papier.');
  H('كيف تسير الصفقة؟','How is the trade doing?','Comment va l’opération ?');
  P(`${m.exited?`كان الدخول بسعر ${rM(m.entry)}.`:`سعر الدخول ${rM(m.entry)}، والسعر الآن ${rM(m.last)}.`} ${r100()}، لكانت النتيجة ${rR(m.r)}.${m.exited?'':` وعدد أيام التداول منذ الدخول: ${m.days}.`}`,
    `${m.exited?`The entry price was ${rM(m.entry)}.`:`The entry price was ${rM(m.entry)} and the price now is ${rM(m.last)}.`} ${r100()}, the result would be ${rR(m.r)}.${m.exited?'':` Trading days since the entry: ${m.days}.`}`,
    `${m.exited?`Le prix d’entrée était de ${rM(m.entry)}.`:`Le prix d’entrée était de ${rM(m.entry)}, le prix actuel est de ${rM(m.last)}.`} ${r100()}, le résultat serait ${rR(m.r)}.${m.exited?'':` Séances depuis l’entrée : ${m.days}.`}`);
  if(!m.exited){H('متى أخرج؟','When do I get out?','Quand sortir ?');
    P(`راقب سعرين: ${rM(m.stop)} و${rM(m.exit_level)}. الأول يحدّ خسارتك، والثاني يخبرك أن الحركة انتهت. فإذا بلغ السعر أحدهما فاخرج. والسعر الثاني يتغير كل يوم، فراجعه بعد إغلاق السوق.`,
      `Watch two prices: ${rM(m.stop)} and ${rM(m.exit_level)}. The first limits your loss; the second tells you the move is over. If the price reaches either, get out. The second changes every day, so check it after the market closes.`,
      `Surveillez deux prix : ${rM(m.stop)} et ${rM(m.exit_level)}. Le premier limite votre perte ; le second indique que le mouvement est fini. Si le prix atteint l’un des deux, sortez. Le second change chaque jour : vérifiez-le après la clôture.`);}
  H('أي طريقة خروج كانت أفضل؟','Which way out did best?','Quelle façon de sortir a le mieux marché ?');
  P(`${r100()}، لكانت النتائج هكذا:`,`${r100()}, the results would be:`,`${r100()}, les résultats seraient :`);
  const nm={exit10:T('إضافة دفعات، والخروج السريع (10 أيام)','Adding along the way, quick exit (10 days)','Renforcer en route, sortie rapide (10 jours)'),exit20:T('إضافة دفعات، والخروج الأبطأ (20 يوماً)','Adding along the way, slower exit (20 days)','Renforcer en route, sortie plus lente (20 jours)'),single:T('دفعة واحدة بلا إضافة','One entry, nothing added','Une seule entrée, sans renfort')};
  L(Object.entries(r.plans).map(([k,v])=>`${nm[k]||ttPlanName(k)}${T(':',':',' :')} ${rR(v.r)}`));
  P('وهذه صفقة واحدة قبل التكاليف. فلا تكفي لتقول إن طريقة أفضل من غيرها.','This is one trade, before costs. It is not enough to say that one way is better.','Ce n’est qu’une opération, avant frais. Cela ne suffit pas pour dire qu’une façon est meilleure.');
}
function ttRepLearn(R){
  const {H,P,L}=R, r=TT.bt, C=r.comparison, F=r.portfolio, b=ttBest(F), a=F[b], h=F.hold, k0=b==='both'||!C[b]?.n?(C.s2.n?'s2':'s1'):b, m=C[k0], k=+k0[1], two=C.s2.n;
  const grow=v=>v>=0?T(`زاد المال ${rA(v)}% في السنة`,`the money grew ${rA(v)}% a year`,`l’argent a augmenté de ${rA(v)} % par an`):T(`نقص المال ${rA(v)}% في السنة`,`the money shrank ${rA(v)}% a year`,`l’argent a diminué de ${rA(v)} % par an`);
  const dip=v=>T(`وفي أسوأ فترة هبط ${rA(v)}%، أي أن كل $1,000 كانت ستصير ${rUsd(1000+10*v)}`,`In the worst stretch it fell ${rA(v)}%: every $1,000 would have dropped to ${rUsd(1000+10*v)}`,`Dans la pire période, il a baissé de ${rA(v)} % : chaque tranche de 1 000 $ serait tombée à ${rUsd(1000+10*v)}`);
  H('الخلاصة','The short version','L’essentiel');
  if(h)P(a.cagr>h.cagr?'في هذا الاختبار ربحت الطريقة أكثر من شراء الأسهم نفسها وتركها.':'في هذا الاختبار كان شراء الأسهم نفسها وتركها أربح من هذه الطريقة.',a.cagr>h.cagr?'In this test the method earned more than simply buying the same stocks and leaving them alone.':'In this test, simply buying the same stocks and leaving them alone earned more than the method.',a.cagr>h.cagr?'Dans ce test, la méthode a rapporté plus que d’acheter les mêmes actions et de ne plus y toucher.':'Dans ce test, acheter les mêmes actions et ne plus y toucher a rapporté plus que la méthode.');
  L([T(`هذه الطريقة: ${grow(a.cagr)}. ${dip(a.max_drawdown)}.`,`The method: ${grow(a.cagr)}. ${dip(a.max_drawdown)}.`,`La méthode : ${grow(a.cagr)}. ${dip(a.max_drawdown)}.`),
    h&&T(`الشراء والترك: ${grow(h.cagr)}. ${dip(h.max_drawdown)}.`,`Buying and leaving alone: ${grow(h.cagr)}. ${dip(h.max_drawdown)}.`,`Acheter et garder : ${grow(h.cagr)}. ${dip(h.max_drawdown)}.`)]);
  P(`جرّبنا ${r.symbols} من الأسهم من ${rDay(r.period[0])} إلى ${rDay(r.period[1])}. والأرقام أعلاه لأفضل نسخة جرّبناها، وهي ${ttPlainVar(b)}.`,`We tried ${r.symbols} stocks from ${rDay(r.period[0])} to ${rDay(r.period[1])}. The figures above are for the best version we tried, ${ttPlainVar(b)}.`,`Nous avons essayé ${r.symbols} actions du ${rDay(r.period[0])} au ${rDay(r.period[1])}. Les chiffres ci-dessus sont ceux de la meilleure version essayée : ${ttPlainVar(b)}.`);
  H('كم مرة تربح؟','How often does it win?','Gagne-t-elle souvent ?');
  P(`ربحت ${ttSys2(k)} في ${rN(m.win_rate)} من كل 100 صفقة. ${r100()}، لربحت الصفقة الرابحة ${rUsd(m.avg_win*100)} في المتوسط. وخسرت الخاسرة ${rUsd(m.avg_loss*100)} في المتوسط. والمحصلة ${rR(m.expectancy)} في الصفقة الواحدة.`,
    `${k===2?'The slower method (55 days)':'The fast method (20 days)'} won ${rN(m.win_rate)} trades in 100. ${r100()}, a winning trade would gain ${rUsd(m.avg_win*100)} on average and a losing one would lose ${rUsd(m.avg_loss*100)}. Overall that makes ${rR(m.expectancy)} per trade.`,
    `${k===2?'La méthode plus lente (55 jours)':'La méthode rapide (20 jours)'} a gagné ${rN(m.win_rate)} opérations sur 100. ${r100()}, une opération gagnante rapporterait en moyenne ${rUsd(m.avg_win*100)} et une perdante coûterait ${rUsd(m.avg_loss*100)}. Au total, cela fait ${rR(m.expectancy)} par opération.`);
  P(`ولو فاتتك أفضل 5 صفقات من كل 100، لصارت المحصلة ${rR(m.without_top5)}. فلا تختر من الإشارات ما يعجبك، لأن الربح يأتي من عدد قليل منها.`,
    `Miss the best 5 trades in 100 and that becomes ${rR(m.without_top5)}. So do not pick only the signals you like: the profit comes from a few of them.`,
    `Sans les 5 meilleures opérations sur 100, cela deviendrait ${rR(m.without_top5)}. Ne choisissez donc pas seulement les signaux qui vous plaisent : le gain vient de quelques-uns.`);
  if(two&&C.s2_single?.n){H('هل يفيد أن أضيف وأنا رابح؟','Does it help to add while winning?','Faut-il renforcer quand on gagne ?');
    P(`جرّبنا ذلك في الطريقة الأبطأ. بدفعة واحدة كانت المحصلة ${rR(C.s2_single.expectancy)} في الصفقة. ومع الإضافة حتى خمس دفعات صارت ${rR(C.s2.expectancy)}. فالإضافة تكبّر الربح في الحركات الطويلة، وتزيد الخسارة إذا انقلب السعر سريعاً.`,
      `We tried it with the slower method. With a single entry the result was ${rR(C.s2_single.expectancy)} per trade. Adding up to five entries made it ${rR(C.s2.expectancy)}. Adding enlarges the gain in long moves and the loss when the price turns quickly.`,
      `Essai avec la méthode plus lente. Avec une seule entrée, le résultat était ${rR(C.s2_single.expectancy)} par opération. En allant jusqu’à cinq entrées, il devient ${rR(C.s2.expectancy)}. Renforcer augmente le gain dans les longs mouvements, et la perte quand le prix se retourne vite.`);}
  H('لماذا لا أثق بالنتيجة تماماً؟','Why not trust the result fully?','Pourquoi ne pas s’y fier entièrement ?'); L(r.warnings.map(REP_WARN));
}

// ═══════════════════════════════════════════════════════
// البجعات السوداء
// ═══════════════════════════════════════════════════════
function swReport(k){
  const R=repNew();
  ({analysis:swRepAnalysis,forecast:swRepForecast,trade:swRepTrade,monitor:swRepMonitor,learn:swRepLearn}[k])(R);
  return R.done();
}
function swRepAnalysis({H,P}){
  const d=SW.data, x=d.history?.[0], why=()=>({
    bank:T('هي شركة مالية، وأموال العملاء عندها تُفسد هذا الحساب.','It is a financial company, and its clients’ money distorts these sums.','C’est une société financière, et l’argent de ses clients fausse ce calcul.'),
    networth:T('ديونها أكبر من أصولها الملموسة، فلا نستطيع أن نقيس رخصها.','It owes more than its physical and cash assets are worth, so we cannot measure how cheap it is.','Ses dettes dépassent ses actifs tangibles : nous ne pouvons pas mesurer si elle est bon marché.'),
    ic:T('لا يظهر في حساباتها مال يحتاجه عملها، فلا نستطيع أن نقيس ربحها منه.','Its accounts show no money tied up in the business, so we cannot measure what it earns on it.','Ses comptes ne montrent aucun argent immobilisé dans l’activité : nous ne pouvons pas mesurer ce qu’il rapporte.'),
    currency:T('حساباتها ليست بالدولار، فلا تصح مقارنتها بسعر السهم.','Its accounts are not in dollars, so they cannot be compared with the share price.','Ses comptes ne sont pas en dollars : on ne peut pas les comparer au prix de l’action.'),
    nodata:T('لم تصلنا حساباتها من Yahoo.','We did not receive its accounts from Yahoo.','Nous n’avons pas reçu ses comptes de Yahoo.')}[d.why]||'');
  H('الخلاصة','The short version','L’essentiel');
  const s={pick:T('تنجح هذه الشركة في الشرطين: تربح كثيراً من مالها، وسعرها رخيص مقارنة بما تملكه.','This company passes both tests: it earns a lot on its money, and its price is low for what it owns.','Cette entreprise réussit les deux tests : elle gagne beaucoup avec son argent, et son prix est bas par rapport à ce qu’elle possède.'),
    pricey:d.liquid?T('شركة ممتازة، لكن سعرها مرتفع. فانتظر سعراً أرخص.','An excellent company at a high price. Wait for a cheaper one.','Une excellente entreprise, mais chère. Attendez un meilleur prix.'):T('اتركها، فالتداول في سهمها قليل، أقل من 20 مليون دولار في اليوم.','Leave it: its stock trades less than $20 million a day.','Laissez-la : son action échange moins de 20 millions de dollars par jour.'),
    near:T('شركة جيدة، لكن ربحها من مالها أقل قليلاً من المطلوب.','A good company, but it earns a little less on its money than we require.','Une bonne entreprise, mais elle gagne un peu moins avec son argent que ce que nous demandons.'),
    low:d.why==='loss'?T('اتركها، فهي تخسر في عملها.','Leave it: it is losing money in its business.','Laissez-la : elle perd de l’argent dans son activité.'):T('اتركها، فربحها من مالها قليل. والسعر المنخفض وحده لا يكفي.','Leave it: it earns too little on its money. A low price alone is not enough.','Laissez-la : elle gagne trop peu avec son argent. Un prix bas ne suffit pas.'),
    na:T('لا نستطيع الحكم على هذه الشركة بهذه الطريقة.','This method cannot judge this company.','Cette méthode ne permet pas de juger cette entreprise.')+' '+why(),
    unranked:T('تربح هذه الشركة كثيراً من مالها. لكننا لا نعرف بعد هل سعرها رخيص. شغّل الماسح أولاً لنقارنها بغيرها.','This company earns a lot on its money, but we do not know yet whether it is cheap. Run the scanner first so we can compare it with others.','Cette entreprise gagne beaucoup avec son argent, mais nous ne savons pas encore si elle est bon marché. Lancez d’abord le scanner pour la comparer aux autres.')}[d.status]||'';
  P(`سعر سهم ${d.sym} الآن ${rM(d.cur)}. ${s}`,`One share of ${d.sym} costs ${rM(d.cur)} now. ${s}`,`L’action ${d.sym} vaut ${rM(d.cur)} en ce moment. ${s}`);
  if(!x||d.roic==null)return;
  H('كم تربح الشركة من مالها؟','What does it earn on its money?','Que rapporte son argent ?');
  P(`يحتاج عملها إلى ${rBig(x.ic)}، و${x.ebit>=0?'ربحت منه':'خسرت'} ${rBig(x.ebit)} في سنة ${x.year}، قبل الضرائب وفوائد الديون. أي ${d.roic>=0?'ربح':'خسارة'} نحو ${rUsd(d.roic)} من كل $100. والمطلوب في الكتاب ربح $100 من كل $100.`,
    `Its business needs ${rBig(x.ic)} and ${x.ebit>=0?'earned':'lost'} ${rBig(x.ebit)} in ${x.year}, before tax and interest. That is ${d.roic>=0?'a gain':'a loss'} of about ${rUsd(d.roic)} on every $100. The book asks for $100 on every $100.`,
    `Son activité demande ${rBig(x.ic)} et a ${x.ebit>=0?'rapporté':'perdu'} ${rBig(x.ebit)} en ${x.year}, avant impôts et intérêts. Soit ${d.roic>=0?'un gain':'une perte'} d’environ ${rUsd(d.roic)} pour 100 $. Le livre demande 100 $ pour 100 $.`);
  if(d.faustmann!=null){H('هل سعرها رخيص؟','Is it cheap?','Est-elle bon marché ?');
    P(`إذا اشتريت سهمها تدفع نحو ${rUsd(d.faustmann)} مقابل كل دولار تملكه بعد طرح ديونها. ونحسب هنا الأشياء الملموسة، لا الشهرة والعلامات.${d.cut?` وحتى تكون من أرخص ربع في قائمتك، ينبغي ألا يزيد هذا على ${rUsd(d.cut)}.`:''}`,
      `Buying the share means paying about ${rUsd(d.faustmann)} for every dollar it owns once its debts are taken off. We count tangible things here, not reputation or brands.${d.cut?` To be in the cheapest quarter of your list, that should be no more than ${rUsd(d.cut)}.`:''}`,
      `Acheter l’action, c’est payer environ ${rUsd(d.faustmann)} pour chaque dollar qu’elle possède, dettes déduites. On compte ici les biens tangibles, pas la réputation ni les marques.${d.cut?` Pour être dans le quart le moins cher de votre liste, il ne faudrait pas dépasser ${rUsd(d.cut)}.`:''}`);}
  H('ما الذي لا تقوله الأرقام؟','What do the numbers not say?','Que ne disent pas les chiffres ?');
  P('لا تقول لماذا سعرها هكذا. فقد يكون للشركة مشكلة لا تظهر هنا. اقرأ أخبارها وقضاياها في المحاكم قبل أن تشتري. وتوقّع أن تنتظر سنوات.','They do not say why the price is where it is. The company may have a problem that does not show here. Read its news and court cases before you buy, and expect to wait for years.','Ils ne disent pas pourquoi le prix est à ce niveau. L’entreprise a peut-être un problème invisible ici. Lisez ses actualités et ses procès avant d’acheter, et attendez-vous à patienter des années.');
}
function swRepTrade({H,P,L}){
  const s=swSet(), c=swContracts(s), m=swMs(), hg=swHedge(), x=swAt(-20), all=c.n*x.value*100-c.cost-(s.eq-c.cost)*.2, on=swHedgeOn(s);
  H('الخلاصة','The short version','L’essentiel');
  if(m){
    const pc=T(`السوق الآن أغلى مما كان في ${tN(m.last.pct,0)}% من الأوقات السابقة.`,`The market is now dearer than in ${tN(m.last.pct,0)}% of past readings.`,`Le marché est plus cher que dans ${tN(m.last.pct,0)} % des relevés passés.`);
    P(m.hedge?`${pc} وتقول القاعدة: اشترِ حماية من الانهيار.`:on?`${pc} والقاعدة لا تطلب حماية الآن، لكنك اخترت أن تشتريها دائماً.`:`${pc} فلا حاجة إلى شراء حماية الآن. وما يلي للاطلاع فقط.`,
      m.hedge?`${pc} The rule says: buy protection against a crash.`:on?`${pc} The rule does not call for protection now, but you chose to buy it at all times.`:`${pc} There is no need to buy protection now. What follows is for information only.`,
      m.hedge?`${pc} La règle dit : achetez une protection contre un krach.`:on?`${pc} La règle ne demande pas de protection maintenant, mais vous avez choisi d’en acheter toujours.`:`${pc} Pas besoin d’acheter une protection maintenant. La suite est donnée pour information.`);
  }
  P('والحماية هنا عقد يشبه التأمين على البيت. تدفع ثمنه، وتخسره إذا لم يحدث شيء. وإذا انهار السوق ارتفعت قيمته كثيراً.','The protection is a contract that works like home insurance. You pay for it and lose the money if nothing happens. If the market crashes, its value jumps.','La protection est un contrat semblable à une assurance habitation. Vous le payez et perdez cet argent s’il ne se passe rien. Si le marché s’effondre, sa valeur bondit.');
  H('ماذا أشتري؟','What do I buy?','Qu’est-ce que j’achète ?');
  if(c.n<1)P(`لا شيء من هذه العقود. فأنت تخصص للحماية ${rUsd(c.cash)} في الشهر، وثمن العقد الواحد ${rUsd(c.one)}. ومحفظتك أصغر من أن تتحمله. وأبسط بديل في الكتاب أن تقلل ما تملكه من الأسهم حين يغلو السوق.`,
    `None of these contracts. You set aside ${rUsd(c.cash)} a month for protection, and one contract costs ${rUsd(c.one)}, too much for your portfolio. The book’s simplest alternative is to hold fewer stocks when the market is expensive.`,
    `Aucun de ces contrats. Vous réservez ${rUsd(c.cash)} par mois à la protection, et un contrat coûte ${rUsd(c.one)} : c’est trop pour votre portefeuille. L’alternative la plus simple du livre est de détenir moins d’actions quand le marché est cher.`);
  else{
    P('اطلب من الوسيط الذي تتعامل معه عقد Put بهذه المواصفات:','Ask your broker for a “put” contract with these details:','Demandez à votre courtier un contrat « put » avec ces caractéristiques :');
    L([T('على: SPY، وهو صندوق يتبع أكبر 500 شركة أمريكية','On: SPY, a fund that follows the 500 largest US companies','Sur : SPY, un fonds qui suit les 500 plus grandes entreprises américaines'),
      T(`سعر التنفيذ (Strike): ${rM(c.q.strike)}`,`Strike price: ${rM(c.q.strike)}`,`Prix d’exercice (strike) : ${rM(c.q.strike)}`),
      T(`تاريخ الانتهاء (Expiry): ${rDay(c.q.expiry)}`,`Expiry date: ${rDay(c.q.expiry)}`,`Date d’échéance : ${rDay(c.q.expiry)}`),
      T(`العدد: ${c.n}. والثمن كله نحو ${rUsd(c.cost)}`,`Number: ${c.n}. Total price: about ${rUsd(c.cost)}`,`Nombre : ${c.n}. Prix total : environ ${rUsd(c.cost)}`)]);
    P(`ثم بِعه في ${rDay(swMonthLater(hg.today))}، واشترِ غيره في اليوم نفسه إذا بقيت القاعدة تطلب ذلك.`,`Then sell it on ${rDay(swMonthLater(hg.today))} and buy a new one the same day, if the rule still calls for it.`,`Puis vendez-le le ${rDay(swMonthLater(hg.today))} et rachetez-en un le même jour, si la règle le demande toujours.`);
    H('ماذا لو هبط السوق 20%؟','What if the market falls 20%?','Et si le marché chute de 20 % ?');
    L([T(`بلا حماية: تخسر نحو ${rUsd(s.eq*.2)}.`,`Without protection: you lose about ${rUsd(s.eq*.2)}.`,`Sans protection : vous perdez environ ${rUsd(s.eq*.2)}.`),
      T(`مع الحماية: ${all>=0?'تربح':'تخسر'} نحو ${rUsd(Math.round(all))} في المحفظة كلها.`,`With protection: you ${all>=0?'gain':'lose'} about ${rUsd(Math.round(all))} on the whole portfolio.`,`Avec protection : vous ${all>=0?'gagnez':'perdez'} environ ${rUsd(Math.round(all))} sur tout le portefeuille.`)]);
    P('هذا تقدير محسوب لهبوط يقع خلال شهر تقريباً، وقد يختلف السعر الحقيقي عنه.','This is a calculated estimate for a fall within about a month. The real price may differ.','C’est une estimation calculée pour une chute survenant en un mois environ. Le prix réel peut différer.');
  }
  H('كم تكلّفني الحماية؟','What does the protection cost me?','Combien me coûte la protection ?');
  P(`إذا لم يقع انهيار تخسر أكثر ما تدفعه. وقد يبلغ ذلك ${s.size==='cover'&&c.n?`${rUsd(c.cost*12)} في السنة إذا بقي الثمن نفسه`:`${tN(s.budget*12)}% من مالك في السنة`}. فراجع بوابة الاختبار قبل أن تقرر.`,
    `Without a crash you lose most of what you pay. That can reach ${s.size==='cover'&&c.n?`${rUsd(c.cost*12)} a year if the price stays the same`:`${tN(s.budget*12)}% of your money a year`}. Look at the test gate before you decide.`,
    `Sans krach, vous perdez l’essentiel de ce que vous payez. Cela peut atteindre ${s.size==='cover'&&c.n?`${rUsd(c.cost*12)} par an si le prix ne change pas`:`${tN(s.budget*12)} % de votre argent par an`}. Consultez la porte de test avant de décider.`);
}
function swRepForecast({H,P}){
  const pts=fcCurve('SPY').points, x=pts.find(p=>p.h===+$t('forecastForm').elements.horizon.value)||pts.at(-1);
  H('الخلاصة','The short version','L’essentiel');
  P(`قد يهبط السوق الأمريكي إلى الحد الذي نخشاه خلال ${rDays(x.h).replace(/،$/,'')}. وفرصة ذلك ${x.p} من كل 100. ونقيسها بصندوق SPY، وحدّه ${rM(x.pivot)}.${x.partial?' وهذا تقدير ناقص، لأن بعض البرامج لم يجب.':''}`,
    `The chance that the US market falls to the level we fear within ${rDays(x.h)} is ${x.p} in 100. We measure it with the SPY fund, and the level is ${rM(x.pivot)}.${x.partial?' This estimate is incomplete because some programs did not answer.':''}`,
    `La chance que le marché américain tombe au niveau redouté en ${rDays(x.h)} est de ${x.p} sur 100. On la mesure avec le fonds SPY, et ce niveau est ${rM(x.pivot)}.${x.partial?' Cette estimation est incomplète : certains programmes n’ont pas répondu.':''}`);
  H('هل أنا آمن إذا كان الرقم صغيراً؟','Am I safe if the number is small?','Suis-je à l’abri si le chiffre est petit ?');
  P('لا. فالحدث نادر، لكن ضرره كبير إذا وقع. والحريق أيضاً نادر، ومع ذلك نؤمّن على البيت قبله.','No. The event is rare, but the damage is large when it comes. House fires are rare too, and we still insure the house beforehand.','Non. L’événement est rare, mais le dommage est grand quand il survient. Les incendies aussi sont rares, et pourtant on assure sa maison avant.');
  H('ماذا أفعل بهذا الرقم؟','What do I do with this number?','Que faire de ce chiffre ?');
  P('لا تغيّر به خطة الحماية. فالخطة تعتمد على غلاء السوق، لا على توقع موعد الهبوط.','Do not change your protection plan because of it. The plan depends on how expensive the market is, not on guessing when it will fall.','Ne changez pas votre plan de protection pour autant. Il dépend de la cherté du marché, pas d’une date de chute devinée.');
}
function swRepMonitor({H,P}){
  const j=swJr(), roll=j.puts.filter(p=>swPutState(p,SW.putv[swPutKey(p)])!=='hold'), sell=j.stocks.filter(p=>swStockState(p,SW.rev[p.sym])==='sell').map(p=>p.sym), next=j.puts.map(p=>swMonthLater(p.date)).sort()[0];
  H('عقود الحماية','The protection contracts','Les contrats de protection');
  if(!j.puts.length)P('لا عقود مسجّلة عندك، فمحفظتك بلا حماية.','You have no contracts logged, so your portfolio has no protection.','Vous n’avez noté aucun contrat : votre portefeuille est sans protection.');
  else if(roll.length)P(`عليك أن تتحرك الآن. حان موعد استبدال ما اشتريته من عقود، وعدد عمليات الشراء هذه: ${roll.length}. بِع القديم في يومه، ربحت أو خسرت. ${swHedgeOn()?'واشترِ الجديد في اليوم نفسه.':'ولا تشترِ جديداً، لأن القاعدة لا تطلب حماية الآن.'}`,
    `You need to act now. Purchases due for replacement: ${roll.length}. Sell the old contracts, whether you gained or lost. ${swHedgeOn()?'Buy new ones the same day.':'Do not buy new ones, because the rule does not call for protection now.'}`,
    `Vous devez agir maintenant. Achats à remplacer : ${roll.length}. Vendez les anciens contrats, que vous ayez gagné ou perdu. ${swHedgeOn()?'Achetez les nouveaux le même jour.':'N’en rachetez pas : la règle ne demande pas de protection pour l’instant.'}`);
  else P(`لا شيء الآن. موعدك القادم ${rDay(next)}. ومن الطبيعي أن يخسر العقد في أكثر الشهور.`,`Nothing for now. Your next date is ${rDay(next)}. It is normal for the contract to lose money in most months.`,`Rien pour l’instant. Votre prochaine date est le ${rDay(next)}. Il est normal que le contrat perde de l’argent la plupart des mois.`);
  if(j.stocks.length){H('شركاتي','My companies','Mes entreprises');
    if(sell.length)P(`بِع: ${sell.join('، ')}. فلم تعد تنجح في الشرطين معاً: الربح الكبير والسعر الرخيص.`,`Sell: ${sell.join(', ')}. They no longer pass both tests, high earnings and a low price.`,`Vendez : ${sell.join(', ')}. Les deux conditions, gains élevés et prix bas, ne sont plus réunies.`);
    else P('لا تبع شيئاً الآن. ولا تنظر إلى السعر كل يوم، فالمراجعة مرة في السنة. وهبوط السعر وحده ليس سبباً للبيع في هذه الطريقة.','Sell nothing now. Do not watch the price every day; the review is once a year. In this method, a falling price alone is no reason to sell.','Ne vendez rien pour l’instant. Ne regardez pas le prix chaque jour : la révision est annuelle. Dans cette méthode, une baisse du prix ne suffit pas pour vendre.');}
}
function swRepLearn({H,P,L}){
  const r=SW.bt, a=r.results.always, q=r.results.q4, w=r.worst[0], best=q&&q.cagr>a.cagr?q:a, helped=best.cagr>a.spy.cagr;
  const row=(x,n)=>`${n}${T(':',':',' :')} ${x.cagr>=0?T(`زاد المال ${rN(x.cagr)}% في السنة`,`the money grew ${rN(x.cagr)}% a year`,`l’argent a augmenté de ${rN(x.cagr)} % par an`):T(`نقص المال ${rA(x.cagr)}% في السنة`,`the money shrank ${rA(x.cagr)}% a year`,`l’argent a diminué de ${rA(x.cagr)} % par an`)}${Number.isFinite(x.final)?T(`، وصارت كل $1,000 نحو ${rUsd(1000*x.final)}`,`, and every $1,000 became about ${rUsd(1000*x.final)}`,`, et chaque tranche de 1 000 $ est devenue environ ${rUsd(1000*x.final)}`):''}.`;
  const mv=v=>v<0?T(`نزل بنسبة ${rA(v)}%`,`fell ${rA(v)}%`,`a baissé de ${rA(v)} %`):T(`صعد بنسبة ${rA(v)}%`,`rose ${rA(v)}%`,`a gagné ${rA(v)} %`);
  H('الخلاصة','The short version','L’essentiel');
  P(helped?'في هذا الاختبار استحقت الحماية ثمنها: زاد المال معها أكثر.':'في هذا الاختبار لم تستحق الحماية ثمنها: زاد المال أكثر بلا حماية.',helped?'In this test the protection was worth its price: the money grew faster with it.':'In this test the protection was not worth its price: the money did better without it.',helped?'Dans ce test, la protection valait son prix : l’argent a mieux progressé avec elle.':'Dans ce test, la protection ne valait pas son prix : l’argent a mieux progressé sans elle.');
  L([row(a.spy,T('بلا حماية','Without protection','Sans protection')),row(a,T('مع حماية دائمة','Always protected','Toujours protégé')),q&&row(q,T('مع حماية حين يغلو السوق فقط','Protected only when the market is expensive','Protégé seulement quand le marché est cher'))]);
  P(`المدة: من ${rDay(r.period[0])} إلى ${rDay(r.period[1])}.`,`Period: ${rDay(r.period[0])} to ${rDay(r.period[1])}.`,`Période : du ${rDay(r.period[0])} au ${rDay(r.period[1])}.`);
  H('هل حمتني في أسوأ شهر؟','Did it protect me in the worst month?','M’a-t-elle protégé le pire mois ?');
  P(`في أسوأ شهر، السوق ${mv(w.spy)}. أما المال المحمي فقد ${mv(w.mix)}. تنفع الحماية إذا جاء الهبوط فجأة وكان ثمنها رخيصاً قبله. أما في الهبوط البطيء فنفعها قليل.`,
    `In the worst month the market ${mv(w.spy)}, while the protected money ${mv(w.mix)}. Protection helps when the fall is sudden and it was cheap beforehand. In a slow decline it helps little.`,
    `Le pire mois, le marché ${mv(w.spy)}, tandis que l’argent protégé ${mv(w.mix)}. La protection aide quand la chute est soudaine et qu’elle était bon marché avant. Dans une baisse lente, elle aide peu.`);
  H('لماذا لا أثق بالنتيجة تماماً؟','Why not trust the result fully?','Pourquoi ne pas s’y fier entièrement ?'); L(r.warnings.map(REP_WARN));
}
