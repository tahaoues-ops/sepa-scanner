"""
محرك البجعات السوداء — منهج مارك سبيتزناغل
============================================
دوال خالصة بلا شبكة. المصادر ثلاثة:
  [D] The Dao of Capital (2013)، الفصلان 9 و10   [S] Safe Haven (2021)   [F] The Felder Report (2016)

من المصادر:
  - مقياس التشوّه MS = نسبة Q لتوبن ÷ متوسطها الهندسي الجاري. الربع الأعلى = وقت التحوّط [D, F].
  - التحوّط: 0.5% من المحفظة كل شهر على عقود بيع S&P 500، مدتها شهران وسعر تنفيذها أدنى بنحو 30%.
    تُباع بعد شهر ويُشترى غيرها. والباقي 99.5% يبقى في المؤشر [D, F].
  - الحجم البديل: عدد العقود الذي يعوّض هبوط 20% في شهر [F].
  - زيغفريد: عائد على رأس المال المستثمر فوق 100%، ثم الأقل في نسبة فاوستمان. أوزان متساوية،
    ومراجعة كل سنة، ونحو 40 سهماً، بلا مصارف [D].
  - الحكم على الملاذ: هل يرفع النمو المركّب للمحفظة كلها، لا ربحه وحده؟ [S].

من عندنا (ومذكور في الواجهة):
  - «الأقل» = أرخص ربع من الأسهم التي تجاوزت 100% داخل القائمة الممسوحة.
  - حد السيولة، وقائمة الشركات المالية المستبعدة، وتقريب رأس المال المستثمر من قوائم Yahoo.
  - مقاييس بافيت وشيلر وعلامات الضعف الثلاث: للتنبيه فقط، ولا تغيّر قاعدة التحوّط.
  - تسعير العقود في السيناريوهات والاختبار بمعادلة بلاك-شولز ومنحنى تقلب تقريبي.
"""
from bisect import bisect_right, insort
from datetime import date, timedelta
from math import erf, exp, log, sqrt

import numpy as np

RULES_VERSION = 'swan-1.0'
BUDGET_PCT = 0.5            # % من المحفظة كل شهر [D, F]
OTM = 0.30                  # سعر التنفيذ أدنى من السوق [D, F]
MIN_ROIC = 100.0            # [D]
NEAR_ROIC = 50.0            # عتبة الشكل 10.3 [D]
POSITIONS = 40              # [D]
MIN_DOLLAR_VOL = 20e6       # اختيارنا
RATE = 0.02                 # فائدة تقريبية للتسعير، وأثرها في عقد بعيد وقصير طفيف

# «أتجاهل قطاعات مثل المصارف» [D]. أضفنا التأمين والوساطة لأن أموال العملاء تشوّه رأس المال المستثمر.
FINANCIALS = set("""JPM BAC WFC C MS GS SCHW USB PNC TFC COF AXP BLK BRK-B AIG MET PRU TRV ALL PGR AFL HIG CB AON MMC
UNH ELV CI HUM PYPL""".split())


# ═══════════════════════════════════════════════════════════
# مقياس التشوّه
# ═══════════════════════════════════════════════════════════

def ms_index(equity, networth):
    """
    equity وnetworth: {تاريخ الربع: مليون دولار} من جداول Z.1.
    كل قراءة تُقسم على المتوسط الهندسي للقراءات المعروفة حتى يومها، فلا نظر إلى المستقبل.
    """
    rows, total = [], 0.0
    for k, t in enumerate(sorted(t for t in equity if networth.get(t) and equity[t]), 1):
        q = equity[t] / networth[t]
        total += log(q)
        rows.append({'t': t, 'q': round(q, 3), 'ms': round(q / exp(total / k), 3)})
    if len(rows) < 40:
        return None
    vals = []
    for r in rows:
        vals.append(r['ms'])
        pct = sum(v <= r['ms'] for v in vals) / len(vals) * 100
        r['pct'] = round(pct, 1)
        r['quartile'] = min(4, int(pct / 25 - 1e-9) + 1)
    last, s = rows[-1], sorted(vals)
    at = lambda p: round(s[int(p * (len(s) - 1))], 2)
    return {'last': last, 'q_level': at(.75), 'median': at(.5), 'low_level': at(.25), 'since': rows[0]['t'],
            'n': len(rows), 'hedge': last['quartile'] == 4, 'rows': rows}


def quartile_known(ms, day):
    """ربع التشوّه كما كان معروفاً يومها. بيانات الربع تصدر بعد نهايته بنحو 75 يوماً، وt أول يوم في الربع."""
    if not ms:
        return None
    cut = (date.fromisoformat(day) - timedelta(days=92 + 75)).isoformat()
    past = [r for r in ms['rows'] if r['t'] <= cut]
    return past[-1]['quartile'] if past else None


# ═══════════════════════════════════════════════════════════
# غلاء السوق وعلامات الضعف (من عندنا، لا من كتابي سبيتزناغل)
# ═══════════════════════════════════════════════════════════
DEAR_PCT = 75.0             # المقياس «غالٍ» إذا دخل الربع الأعلى من تاريخه المعروف يومها
CREDIT_RISE = 0.5           # نقطة مئوية فوق أدنى فرق في 12 شهراً
TREND_MONTHS = 10           # نحو 200 جلسة
LEVELS = ('calm', 'weak', 'dear', 'high')


def _percentiles(series):
    """موضع كل قراءة بين القراءات السابقة لها وحدها."""
    out, seen = [], []
    for t in sorted(series):
        insort(seen, series[t])
        out.append((t, bisect_right(seen, series[t]) / len(seen) * 100))
    return out


def _known(rows, cut):
    i = bisect_right(rows, (cut, 1e9))
    return rows[i - 1] if i else None


def _month(t, k=0):
    n = int(t[:4]) * 12 + int(t[5:7]) - 1 + k
    return f'{n // 12}-{n % 12 + 1:02d}-01'


def _year_before(series, day):
    """قراءات آخر 12 شهراً حتى آخر شهر منشور، من الأحدث إلى الأقدم."""
    last = next((m for m in (_month(day, -k) for k in range(3)) if m in series), None)
    return last, [series[m] for m in (_month(last, -k) for k in range(12)) if m in series] if last else []


def risk_gauges(equity, networth, gdp, cape, gs10, tb3, baa, index):
    """
    مجموعتان. الغلاء: بافيت (قيمة الأسهم ÷ الناتج المحلي)، وشيلر (CAPE)، وQ لتوبن. السوق غالٍ إذا كان اثنان منها في الربع الأعلى.
    الضعف: انقلاب منحنى العائد في آخر 12 شهراً، واتساع فرق الائتمان، ومؤشر تحت متوسط 10 أشهر. الضعف قائم إذا ظهر اثنان.
    ثم نعدّ ما حدث بعد كل درجة منذ 1953. العتبات وُضعت قبل رؤية النتائج، ولم تُضبط عليها.
    """
    both = [t for t in equity if networth.get(t) and equity[t]]
    q = {t: equity[t] / networth[t] for t in both}
    buffett = {t: equity[t] / 1000 / gdp[t] * 100 for t in equity if equity[t] and gdp.get(t)}
    curve = {t: gs10[t] - tb3[t] for t in gs10 if t in tb3}
    credit = {t: baa[t] - gs10[t] for t in gs10 if t in baa}
    if not (q and buffett and cape and curve and credit and index):
        return None
    ranks = {'buffett': _percentiles(buffett), 'cape': _percentiles(cape), 'tobin': _percentiles(q)}
    values = {'buffett': buffett, 'cape': cape, 'tobin': q}
    ends = month_ends(index)
    closes = [b['c'] for b in index]

    def at(n):
        day, c = index[ends[n]]['t'], closes[ends[n]]
        lag = (date.fromisoformat(day) - timedelta(days=92 + 75)).isoformat()      # صدور البيانات الفصلية
        dear = []
        for k, rows in ranks.items():
            r = _known(rows, day if k == 'cape' else lag)
            if r:
                dear.append({'k': k, 't': r[0], 'value': round(values[k][r[0]], 2), 'pct': round(r[1], 1), 'on': r[1] >= DEAR_PCT})
        cm, cv = _year_before(curve, day)
        sm, sp = _year_before(credit, day)
        if len(dear) < 3 or not cv or not sp or n < TREND_MONTHS - 1:
            return None
        avg = sum(closes[i] for i in ends[n - TREND_MONTHS + 1:n + 1]) / TREND_MONTHS
        weak = [{'k': 'curve', 't': cm, 'value': round(cv[0], 2), 'low': round(min(cv), 2), 'on': min(cv) < 0},
                {'k': 'credit', 't': sm, 'value': round(sp[0], 2), 'low': round(min(sp), 2), 'on': sp[0] - min(sp) >= CREDIT_RISE},
                {'k': 'trend', 't': day, 'value': round((c / avg - 1) * 100, 1), 'on': c < avg}]
        a, b = sum(x['on'] for x in dear) >= 2, sum(x['on'] for x in weak) >= 2
        return {'t': day, 'dear': dear, 'weak': weak, 'level': LEVELS[2 * a + b]}

    now, past = None, []
    for n in range(len(ends)):
        r = at(n)
        if not r:
            continue
        now, i = r, ends[n]
        fut = closes[i + 1:i + 253]
        if len(fut) == 252:
            past.append((r['t'], r['level'], min(fut) / closes[i] - 1, fut[-1] / closes[i] - 1))
    if not now:
        return None

    def count(x):
        if not x:
            return None
        hit = [r[0] for r in x if r[2] <= -.20]         # أشهر متتالية قبل الانهيار نفسه تُعدّ انهياراً واحداً
        crashes = bool(hit) + sum((date.fromisoformat(b) - date.fromisoformat(a)).days > 400 for a, b in zip(hit, hit[1:]))
        share = lambda d: round(sum(r[2] <= d for r in x) / len(x) * 100, 1)
        return {'months': len(x), 'crashes': crashes, 'drop20': share(-.20), 'drop10': share(-.10),
                'ret': round(sum(r[3] for r in x) / len(x) * 100, 1)}

    since = [r for r in past if r[0] >= '2010']
    return {**now, 'since': past[0][0] if past else None,
            'history': [{'level': k, **c} for k in LEVELS if (c := count([r for r in past if r[1] == k]))],
            'all': count(past), 'high_since_2010': count([r for r in since if r[1] == 'high'])}


# ═══════════════════════════════════════════════════════════
# عقود البيع
# ═══════════════════════════════════════════════════════════

def _cdf(x):
    return .5 * (1 + erf(x / sqrt(2)))


def bs_put(s, k, t, iv, r=RATE):
    if t <= 0 or iv <= 0:
        return max(k - s, 0.0)
    d1 = (log(s / k) + (r + iv * iv / 2) * t) / (iv * sqrt(t))
    return max(k * exp(-r * t) * _cdf(iv * sqrt(t) - d1) - s * _cdf(-d1), 0.0)


def implied_vol(price, s, k, t):
    """التقلب الضمني من السعر. None إن كان السعر خارج المعقول."""
    if t <= 0 or price <= max(k - s, 0) or price >= k:
        return None
    lo, hi = .01, 5.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if bs_put(s, k, t, mid) < price else (lo, mid)
    return hi if hi < 4.9 else None


def crash_iv(drop):
    """تقلب العقد بعد هبوط خلال شهر. مرساته من [F]: ‏55% بعد هبوط 20%. وكل نقطة هبوط تغيّره نقطة، وهذا تقريبنا."""
    return max(.25, .55 + (drop - .20))


def pick_put(rows, spot, otm=OTM):
    """أقرب سعر تنفيذ إلى المطلوب وله سعر. بعد الإغلاق قد يغيب سعر البائع فنأخذ آخر صفقة."""
    target = spot * (1 - otm)
    best = None
    for r in rows:
        ask, last = r.get('ask') or 0, r.get('last') or 0
        px = ask if ask > 0 else last
        if px <= 0 or not r.get('strike') or abs(r['strike'] / target - 1) > .05:
            continue
        key = (ask <= 0, abs(r['strike'] - target), -(r.get('oi') or 0))
        if best is None or key < best[0]:
            best = (key, {**r, 'price': px, 'quote': 'ask' if ask > 0 else 'last'})
    return best[1] if best else None


def hedge_quote(spot, rows, expiry, today, otm=OTM):
    """عقد اليوم: من سلسلة الخيارات إن توفرت، وإلا سعر نظري بتقلب 40% كما في [D]."""
    if rows and expiry:
        p = pick_put(rows, spot, otm)
        if p:
            t = (date.fromisoformat(expiry) - date.fromisoformat(today)).days / 365
            return {'strike': p['strike'], 'expiry': expiry, 'price': round(p['price'], 3), 'quote': p['quote'],
                    'bid': p.get('bid') or None, 'oi': p.get('oi') or None, 'iv': implied_vol(p['price'], spot, p['strike'], t)}
    exp_day = (date.fromisoformat(today) + timedelta(days=61)).isoformat()
    k = float(round(spot * (1 - otm)))
    return {'strike': k, 'expiry': exp_day, 'price': round(max(bs_put(spot, k, 61 / 365, .40), .01), 3),
            'quote': 'model', 'bid': None, 'oi': None, 'iv': .40}


SCENARIOS = (0.05, 0.0, -0.10, -0.20, -0.30, -0.40)


def scenarios(q, spot, today):
    """قيمة العقد الواحد بعد 30 يوماً إذا تحرك المؤشر هكذا."""
    left = max((date.fromisoformat(q['expiry']) - date.fromisoformat(today)).days - 30, 0) / 365
    out = []
    for m in SCENARIOS:
        iv = crash_iv(-m) if m < 0 else (q.get('iv') or .40)
        v = bs_put(spot * (1 + m), q['strike'], left, iv)
        out.append({'move': round(m * 100), 'value': round(v, 3), 'mult': round(v / q['price'], 1), 'iv': round(iv * 100)})
    return out


# ═══════════════════════════════════════════════════════════
# زيغفريد: عائد مرتفع بسعر منخفض
# ═══════════════════════════════════════════════════════════

def company(f, price):
    """
    f: قوائم سنوية من الأحدث إلى الأقدم: years, ebit, equity, debt, preferred, minority, cash, intangibles, capex، ومعها shares.
    رأس المال المستثمر = حقوق الملكية + الدين + الممتازة + الأقلية − النقد − الشهرة والأصول غير الملموسة.
    صافي القيمة = رأس المال المستثمر + النقد − الدين − الممتازة − الأقلية [D].
    """
    if not f or not f.get('years'):
        return {'why': 'nodata', 'history': []}
    hist = []
    for i, y in enumerate(f['years'][:5]):
        g = lambda k: (f.get(k) or [])[i] if i < len(f.get(k) or []) else None
        ebit, eq = g('ebit'), g('equity')
        if ebit is None or eq is None:
            continue
        oth = {k: g(k) or 0.0 for k in ('debt', 'preferred', 'minority', 'cash', 'intangibles')}
        ic = eq + oth['debt'] + oth['preferred'] + oth['minority'] - oth['cash'] - oth['intangibles']
        hist.append({'year': y, 'ebit': ebit, 'equity': eq, **oth, 'ic': ic, 'net_worth': eq - oth['intangibles'],
                     'capex': g('capex'), 'roic': round(ebit / ic * 100, 1) if ic > 0 else None})
    if not hist:
        return {'why': 'nodata', 'history': []}
    h = hist[0]
    out = {'why': None, 'history': hist, 'roic': h['roic'], 'ebit': h['ebit'], 'ic': h['ic'], 'net_worth': h['net_worth'],
           'cap': None, 'faustmann': None}
    if f.get('shares') and price:
        out['cap'] = f['shares'] * price
        if h['net_worth'] > 0:
            out['faustmann'] = round(out['cap'] / h['net_worth'], 2)
    if h['roic'] is None:
        out['why'] = 'ic' if h['ebit'] > 0 else 'loss'
    elif h['roic'] >= NEAR_ROIC and out['faustmann'] is None:
        out['why'] = 'networth' if h['net_worth'] <= 0 else 'nodata'
    return out


RANK = {'pick': 0, 'pricey': 1, 'near': 2, 'low': 3, 'na': 4}


def analyze(sym, bars, f, source='yfinance'):
    """سهم واحد قبل الترتيب. الحالة النهائية تحتاج المقارنة بغيره: انظر rank()."""
    if not bars or len(bars) < 30:
        return None
    cur = bars[-1]['c']
    fin = sym in FINANCIALS
    c = {'why': 'bank', 'history': []} if fin else company(f, cur)
    roic, h = c.get('roic'), c['history']
    vol = sum(b['c'] * b['v'] for b in bars[-20:]) / min(20, len(bars))
    if c['why']:
        status = 'low' if c['why'] == 'loss' else 'na'
    else:
        status = 'pricey' if roic >= MIN_ROIC else 'near' if roic >= NEAR_ROIC else 'low'
    known = [x['roic'] for x in h if x['roic'] is not None]
    grow = lambda k: round((h[0][k] / h[1][k] - 1) * 100, 1) if len(h) > 1 and h[0].get(k) and h[1].get(k) and h[1][k] > 0 else None
    yr = bars[-252:]
    return {
        'engine': 'swan', 'rules_version': RULES_VERSION, 'sym': sym, 'source': source, 'last_date': bars[-1]['t'],
        'cur': cur, 'status': status, 'why': c['why'], 'roic': roic, 'faustmann': c.get('faustmann'),
        'cap': c.get('cap'), 'ebit': c.get('ebit'), 'ic': c.get('ic'), 'net_worth': c.get('net_worth'), 'history': h,
        'roic_min': min(known) if known else None, 'roic_years': len(known),
        'ebit_growth': grow('ebit'), 'ic_growth': grow('ic'), 'capex_growth': grow('capex'),
        'dollar_vol': round(vol), 'liquid': vol >= MIN_DOLLAR_VOL,
        'hi52': max(b['h'] for b in yr), 'lo52': min(b['l'] for b in yr),
        'change_1y': round((cur / yr[0]['c'] - 1) * 100, 1),
        'closes': [[b['t'], b['c']] for b in bars[-504::2]],
        'rank': None, 'peers': 0, 'cut': None,
    }


def rank(items):
    """من تجاوز 100% وله سيولة يُرتَّب بنسبة فاوستمان، وأرخص ربع هو المختار (سهم واحد على الأقل)."""
    group = sorted((d for d in items if d['status'] in ('pick', 'pricey') and d['liquid']), key=lambda d: d['faustmann'])
    take = -(-len(group) // 4)
    for d in items:
        d['peers'] = len(group)
        d['cut'] = group[take - 1]['faustmann'] if group else None
        if d['status'] in ('pick', 'pricey'):
            d['status'] = 'pricey'
            d['rank'] = None
    for i, d in enumerate(group):
        d['rank'] = i + 1
        d['status'] = 'pick' if i < take else 'pricey'
    return sorted(items, key=lambda d: (RANK[d['status']], d['faustmann'] if d['status'] in ('pick', 'pricey') else -(d['roic'] or -1e9)))


def place(d, peers):
    """موضع سهم مفرد بين نتائج مسح سابق. peers: نسب فاوستمان لمن تجاوز 100%، بلا هذا السهم."""
    d['peers'] = len(peers)
    if d['status'] != 'pricey' or not d['liquid']:
        return d
    if len(peers) < 3:
        d['status'], d['peers'] = 'unranked', 0
        return d
    group = sorted(peers + [d['faustmann']])
    take = -(-len(group) // 4)
    d.update(rank=group.index(d['faustmann']) + 1, peers=len(group), cut=group[take - 1])
    d['status'] = 'pick' if d['faustmann'] <= d['cut'] else 'pricey'
    return d


# ═══════════════════════════════════════════════════════════
# الفئة المرجعية للتنبؤ
# ═══════════════════════════════════════════════════════════

def drop_base_rate(bars, ratio, horizon, check, since=None):
    """
    كم مرة بلغ المؤشر ratio من سعره خلال horizon جلسة؟ نوافذ غير متداخلة، ونكررها بخمس بدايات
    مختلفة ونأخذ المتوسط، لأن الأحداث النادرة حساسة لنقطة البداية.
    check(closes, lows, level) يقرر هل تحقق الشرط.
    """
    c, l = [b['c'] for b in bars], [b['l'] for b in bars]
    first = next((i for i, b in enumerate(bars) if not since or b['t'] >= since), 0)
    hits = total = 0
    offs = sorted({int(horizon * k / 5) for k in range(5)})
    for off in offs:
        for i in range(first + off, len(c) - horizon, horizon):
            j = slice(i + 1, i + 1 + horizon)
            hits += bool(check(c[j], l[j], c[i] * ratio))
            total += 1
    return {'rate': round(hits / total * 100, 2) if total else None, 'hits': round(hits / len(offs), 1),
            'windows': round(total / len(offs)), 'from': bars[first]['t']}


# ═══════════════════════════════════════════════════════════
# الاختبار التاريخي
# ═══════════════════════════════════════════════════════════

DEFAULT_CFG = {'budget': BUDGET_PCT, 'otm': 30.0, 'iv_shift': 0.0, 'cost': 10.0}
HAVENS = {'gold': ('GLD', .20), 'bonds': ('TLT', .34), 'cash': ('BIL', .50)}   # الأوزان من [S]
BINS = ((-1e9, -15), (-15, 0), (0, 15), (15, 30), (30, 1e9))                   # شرائح [S]


def skew(otm, t=2 / 12):
    """
    كم يزيد تقلب العقد البعيد على VIX؟ مرساتان: ‏+10 نقاط عند بُعد 10% [F]، و+22 عند 30%، وبها يصير السعر
    المعتاد نحو 40% كما افترض [D]. ونقيس البعد بجذر الزمن الباقي، لأن العقد الأقصر يزداد تقلبه مع البعد.
    """
    o = max(0.0, otm) * sqrt((2 / 12) / t)
    return o * 100 if o <= .10 else min(10 + (o - .10) * 60, 40)


def month_ends(bars):
    return [i for i in range(len(bars) - 1) if bars[i]['t'][:7] != bars[i + 1]['t'][:7]] + [len(bars) - 1]


def put_months(spy, vix, cfg, ends):
    """عائد عقد اشتُري في نهاية كل شهر وبيع في نهاية التالي، نسبةً إلى ثمنه."""
    v = {b['t']: b['c'] for b in vix}
    days = sorted(v)
    out, j = [], 0
    vx = []
    for i in ends:
        while j + 1 < len(days) and days[j + 1] <= spy[i]['t']:
            j += 1
        vx.append(v[days[j]] if days and days[j] <= spy[i]['t'] else None)
    half = cfg['cost'] / 200
    for a in range(len(ends) - 1):
        s0, s1 = spy[ends[a]]['c'], spy[ends[a + 1]]['c']
        if vx[a] is None or vx[a + 1] is None:
            out.append(None)
            continue
        k = s0 * (1 - cfg['otm'] / 100)
        iv0 = max(.05, (vx[a] + skew(1 - k / s0) + cfg['iv_shift']) / 100)
        iv1 = max(.05, (vx[a + 1] + skew(1 - k / s1, 1 / 12) + cfg['iv_shift']) / 100)
        buy, sell = bs_put(s0, k, 2 / 12, iv0) * (1 + half), bs_put(s1, k, 1 / 12, iv1) * (1 - half)
        out.append(sell / buy - 1)
    return out


def book_months(px, cfg):
    """
    تسعير الكتاب [D]: كل شهر نشتري بتقلب ثابت 40%، ثم يتبع التقلب حركة المؤشر في الشهر نفسه (crash_iv).
    لا يحتاج VIX، فيصل إلى ما قبل 1990 ويشمل انهيار 1987.
    """
    half, m = cfg['cost'] / 200, 1 - cfg['otm'] / 100
    buy = bs_put(1, m, 2 / 12, .40) * (1 + half)
    return [bs_put(b / a, m, 1 / 12, crash_iv(1 - b / a)) * (1 - half) / buy - 1 for a, b in zip(px, px[1:])]


def book_test(index, ms, cfg=None):
    """اختبار الشكل 9.6 بتقريبنا: فرق المحفظة المتحوّطة عن المؤشر، مقسوماً على أرباع التشوّه المعروفة يومها."""
    cfg = {**DEFAULT_CFG, **(cfg or {})}
    ends = month_ends(index) if index else []
    if len(ends) < 121 or not ms:
        return None
    days, px, w = [index[i]['t'] for i in ends], [index[i]['c'] for i in ends], cfg['budget'] / 100
    rs = [b / a - 1 for a, b in zip(px, px[1:])]
    puts = book_months(px, cfg)
    rows = {q: [] for q in (1, 2, 3, 4)}
    for d, r, p in zip(days, rs, puts):
        q = quartile_known(ms, d)
        if q:
            rows[q].append((d, w * (p - r), r, p))
    out = []
    for q, x in rows.items():
        if x:
            best = max(x, key=lambda v: v[1])
            n = len(x)
            out.append({'quartile': q, 'months': n, 'edge': round(sum(v[1] for v in x) / n * 1200, 2),
                        'best_month': best[0], 'best_put': round(best[3] + 1, 1),
                        'without_best': round((sum(v[1] for v in x) - best[1]) / max(1, n - 1) * 1200, 2)})
    return {'period': [days[0], days[-1]], 'quartiles': out} if out else None


def _stats(rs):
    eq = peak = 1.0
    mdd = 0.0
    for r in rs:
        eq *= 1 + r
        peak = max(peak, eq)
        mdd = min(mdd, eq / peak - 1)
    return {'cagr': round((eq ** (12 / len(rs)) - 1) * 100, 2), 'max_drawdown': round(mdd * 100, 1), 'final': round(eq, 2)}


def scoreboard(base, mix, paths=10000, years=25, seed=7):
    """
    لوحة [S]: نرمي نردّاً وجوهه عوائد 12 شهراً متتالية، 25 رمية لكل مسار. الكلفة = فرق المتوسط الحسابي،
    والصافي = فرق وسيط النمو المركّب. وp5 هو أسوأ المسارات (المئين الخامس).
    """
    year = lambda rs: np.array([np.prod([1 + x for x in rs[i:i + 12]]) for i in range(len(rs) - 11)])
    b, m = year(base), year(mix)
    if len(b) < 24:
        return None
    idx = np.random.default_rng(seed).integers(0, len(b), (paths, years))
    cagr = lambda y: (np.exp(np.log(y)[idx].mean(axis=1)) - 1) * 100
    cb, cm = cagr(b), cagr(m)
    r = lambda x: round(float(x), 2)
    return {'mean_base': r((b.mean() - 1) * 100), 'mean': r((m.mean() - 1) * 100), 'cost': r((m.mean() - b.mean()) * 100),
            'p50_base': r(np.median(cb)), 'p50': r(np.median(cm)), 'net': r(np.median(cm) - np.median(cb)),
            'p5_base': r(np.percentile(cb, 5)), 'p5': r(np.percentile(cm, 5)), 'p5_net': r(np.percentile(cm, 5) - np.percentile(cb, 5))}


def run_backtest(spy, vix, havens=None, ms=None, cfg=None):
    """
    spy, vix: أشرطة يومية. havens: {'gold': bars}. ms: ناتج ms_index أو None.
    نقارن المؤشر وحده بالمؤشر مع التحوّط الدائم، ومع التحوّط في الربع الأعلى فقط، ومع الملاذات الأخرى.
    """
    cfg = {**DEFAULT_CFG, **(cfg or {})}
    rec = {'engine': 'swan', 'rules_version': RULES_VERSION, 'config': cfg}
    if spy and vix:
        first = max(spy[0]['t'], vix[0]['t'])
        spy = [b for b in spy if b['t'] >= first]
    ends = month_ends(spy) if spy else []
    if not vix or len(ends) < 61:
        return {**rec, 'error': 'no_data'}
    days = [spy[i]['t'] for i in ends]
    base = [spy[b]['c'] / spy[a]['c'] - 1 for a, b in zip(ends, ends[1:])]
    w = cfg['budget'] / 100

    def hedged(shift=0.0, only=None):
        p = put_months(spy, vix, {**cfg, 'iv_shift': cfg['iv_shift'] + shift}, ends)
        return p, [(1 - w) * r + w * x if x is not None and (only is None or only[i]) else r
                   for i, (r, x) in enumerate(zip(base, p)) for w in (cfg['budget'] / 100,)]

    puts, always = hedged()
    out = {'spy': {**_stats(base), 'from': days[0], 'months': len(base)}}

    def add(key, rs, b=base, start=days[0], weight=None):
        out[key] = {**_stats(rs), 'from': start, 'months': len(rs), 'weight': weight,
                    'spy': _stats(b), 'score': scoreboard(b, rs)}

    add('always', always, weight=cfg['budget'])
    quart = [quartile_known(ms, d) for d in days[:-1]]
    if any(quart):
        on = [q == 4 for q in quart]
        add('q4', hedged(only=on)[1], weight=cfg['budget'])
        out['q4']['months_on'] = sum(on)
    for name, bars in (havens or {}).items():
        px = {b['t']: b['c'] for b in bars or []}
        k0 = next((i for i, d in enumerate(days) if d in px), None)
        if k0 is None or any(d not in px for d in days[k0:]) or len(days) - k0 < 61:
            continue
        wt = HAVENS[name][1]
        h = [px[b] / px[a] - 1 for a, b in zip(days[k0:], days[k0 + 1:])]
        add(name, [(1 - wt) * r + wt * x for r, x in zip(base[k0:], h)], base[k0:], days[k0], wt * 100)

    buckets = []
    if any(quart):
        for q in range(1, 5):
            ix = [i for i, x in enumerate(quart) if x == q]
            if ix:
                buckets.append({'quartile': q, 'months': len(ix),
                                'edge': round(sum(always[i] - base[i] for i in ix) / len(ix) * 1200, 2),
                                'spy': round(sum(base[i] for i in ix) / len(ix) * 1200, 1)})
    worst = sorted(range(len(base)), key=lambda i: base[i])[:6]
    yr = lambda rs, i: float(np.prod([1 + x for x in rs[i:i + 12]]) - 1) * 100
    prof = []
    for lo, hi in BINS:
        ix = [i for i in range(len(base) - 11) if lo < yr(base, i) <= hi]
        prof.append({'lo': None if lo < -1e8 else lo, 'hi': None if hi > 1e8 else hi, 'n': len(ix),
                     'spy': round(sum(yr(base, i) for i in ix) / len(ix), 1) if ix else None,
                     'mix': round(sum(yr(always, i) for i in ix) / len(ix), 1) if ix else None})
    sens = []
    for shift in (-5, 0, 5, 10):
        rs = hedged(shift)[1]
        sens.append({'shift': shift, **_stats(rs), 'net': scoreboard(base, rs, paths=4000)['net']})
    curves = {}
    step = max(1, len(base) // 160)
    for key, rs in {'spy': base, 'always': always, **({'q4': hedged(only=[q == 4 for q in quart])[1]} if any(quart) else {})}.items():
        eq, pts = 1.0, [[days[0], 1.0]]
        for i, r in enumerate(rs):
            eq *= 1 + r
            if (i + 1) % step == 0 or i == len(rs) - 1:
                pts.append([days[i + 1], round(eq, 3)])
        curves[key] = pts
    lost = [x for x in puts if x is not None]
    return {**rec, 'period': [days[0], days[-1]], 'results': out, 'quartiles': buckets, 'profile': prof, 'sensitivity': sens,
            'worst': [{'from': days[i], 'to': days[i + 1], 'spy': round(base[i] * 100, 1), 'mix': round(always[i] * 100, 1),
                       'put': round(puts[i] + 1, 1) if puts[i] is not None else None} for i in worst],
            'put_loss_months': round(sum(x < 0 for x in lost) / len(lost) * 100, 1), 'curves': curves,
            'warnings': ['model_prices', 'one_path', 'overlap'] + ([] if any(quart) else ['no_q'])}
