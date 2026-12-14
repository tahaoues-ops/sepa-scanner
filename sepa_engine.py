"""
محرك SEPA — منهج مارك مينيرفيني
================================
دوال حسابية خالصة (بلا شبكة) حتى يسهل اختبارها:
  - المتوسطات المتحركة وشروط Trend Template الثمانية
  - RS خام بأوزان IBD (40% للربع الأخير) وترتيبه المئوي داخل كون من الأسهم
  - خط القوة النسبية مقابل SPY
  - كشف VCP: قمة يسار القاعدة، ثم انكماشات متتالية بطريقة ZigZag
  - نقطة الاختراق من قمة آخر انكماش، والوقف تحت قاعه
  - تقييم الأرباح والمبيعات من بيانات حقيقية
  - حالة السوق العام من SPY
"""

from bisect import bisect_left
import math

# ═══════════════════════════════════════════════════════════
# أدوات عامة
# ═══════════════════════════════════════════════════════════

def sma(values, period):
    """متوسط متحرك بسيط بنافذة منزلقة. يُرجع None قبل اكتمال النافذة."""
    out = [None] * len(values)
    if period <= 0 or len(values) < period:
        return out
    s = sum(values[:period])
    out[period - 1] = s / period
    for i in range(period, len(values)):
        s += values[i] - values[i - period]
        out[i] = s / period
    return out


def pct(a, b):
    """نسبة التغير من b إلى a بالمئة."""
    if a is None or b is None or b == 0:
        return None
    return (a / b - 1) * 100


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def atr_pct(highs, lows, closes, period=20):
    """متوسط المدى الحقيقي كنسبة من السعر."""
    n = len(closes)
    if n < 2:
        return 0.02
    trs = []
    for i in range(max(1, n - period), n):
        tr = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
        trs.append(tr / closes[i] if closes[i] else 0)
    return sum(trs) / len(trs) if trs else 0.02


# ═══════════════════════════════════════════════════════════
# القوة النسبية RS
# ═══════════════════════════════════════════════════════════

def rs_raw(closes):
    """
    أداء موزون على طريقة IBD:
      0.4 × أداء 3 أشهر + 0.2 × أداء 6 أشهر + 0.2 × أداء 9 أشهر + 0.2 × أداء 12 شهراً
    فالربع الأخير يأخذ ضعف وزن كل ربع سابق.
    """
    n = len(closes)
    if n < 64:
        return None
    cur = closes[-1]

    def roc(k):
        k = min(k, n - 1)
        base = closes[-1 - k]
        return (cur / base - 1) if base else 0

    return 0.4 * roc(63) + 0.2 * roc(126) + 0.2 * roc(189) + 0.2 * roc(252)


def rs_percentile(value, universe_sorted):
    """الترتيب المئوي (1–99) لقيمة داخل قائمة مرتبة تصاعدياً."""
    if value is None or not universe_sorted:
        return None
    below = bisect_left(universe_sorted, value)
    return int(clamp(round(below / len(universe_sorted) * 99), 1, 99))


def rs_line_stats(closes, bench_closes):
    """
    خط القوة النسبية = سعر السهم ÷ سعر SPY.
    يقيس مينيرفيني قوته بقربه من قمته السنوية، وبصعوده قبل السعر نفسه.
    """
    m = min(len(closes), len(bench_closes))
    if m < 60:
        return None
    line = [c / b if b else 0 for c, b in zip(closes[-m:], bench_closes[-m:])]
    window = line[-252:]
    hi = max(window)
    cur = line[-1]
    ago = line[-22] if len(line) >= 22 else line[0]
    return {
        'rs_line_new_high': cur >= hi * 0.995,
        'rs_line_pct_from_high': round((cur / hi - 1) * 100, 1) if hi else None,
        'rs_line_rising_1m': cur > ago,
        'vs_spy_1y': round(pct(closes[-1], closes[-min(252, m)]) - pct(bench_closes[-1], bench_closes[-min(252, m)]), 1),
    }


# ═══════════════════════════════════════════════════════════
# حالة السوق العام
# ═══════════════════════════════════════════════════════════

def market_state(spy_closes):
    """يحكم على اتجاه السوق من SPY: فوق MA200، وMA50 فوق MA200، وMA200 صاعد."""
    if not spy_closes or len(spy_closes) < 220:
        return {'market_ok': None, 'market_label': 'غير معروف', 'spy_vs_ma200': None}
    m50 = sma(spy_closes, 50)
    m200 = sma(spy_closes, 200)
    cur = spy_closes[-1]
    rising = m200[-1] > m200[-22]
    above = cur > m200[-1]
    golden = m50[-1] > m200[-1]
    ok = above and golden and rising
    if ok:
        label = 'سوق صاعد ✓'
    elif above:
        label = 'سوق متذبذب ⚠'
    else:
        label = 'سوق هابط ✗'
    return {
        'market_ok': ok, 'market_label': label,
        'spy_vs_ma200': round(pct(cur, m200[-1]), 1),
        'spy_above_ma50': cur > m50[-1],
    }


# ═══════════════════════════════════════════════════════════
# كشف VCP
# ═══════════════════════════════════════════════════════════

def _zigzag(highs, lows, start, threshold):
    """
    يرسم نقاط الارتداد بعد قمة يسار القاعدة.
    يبدأ بقمة (H) عند start، ويسجل قاعاً (L) حين يرتد السعر بنسبة threshold،
    ثم قمة حين يهبط بالنسبة نفسها، وهكذا. النقطة الأخيرة مؤقتة (tentative).
    """
    n = len(highs)
    pivots = [{'type': 'H', 'idx': start, 'price': highs[start], 'tentative': False}]
    mode = 'down'
    ext, ext_idx = lows[start], start
    for i in range(start + 1, n):
        if mode == 'down':
            if lows[i] < ext:
                ext, ext_idx = lows[i], i
            elif highs[i] >= ext * (1 + threshold):
                pivots.append({'type': 'L', 'idx': ext_idx, 'price': ext, 'tentative': False})
                mode, ext, ext_idx = 'up', highs[i], i
        else:
            if highs[i] > ext:
                ext, ext_idx = highs[i], i
            elif lows[i] <= ext * (1 - threshold):
                pivots.append({'type': 'H', 'idx': ext_idx, 'price': ext, 'tentative': False})
                mode, ext, ext_idx = 'down', lows[i], i
    if ext_idx != pivots[-1]['idx']:
        pivots.append({'type': 'L' if mode == 'down' else 'H', 'idx': ext_idx,
                       'price': ext, 'tentative': True})
    return pivots


def detect_vcp(highs, lows, closes, vols, max_lookback=260, min_base_bars=15):
    """
    يكشف نمط انقباض التذبذب (VCP).

    الخطوات:
      1. قمة يسار القاعدة = أعلى قمة خلال آخر سنة (إن كانت قبل 15 جلسة على الأقل).
      2. ZigZag من تلك القمة لاستخراج الانكماشات (قمة ← قاع).
      3. القاعدة صالحة إذا: انكماشان أو أكثر، كل انكماش أضيق من سابقه تقريباً،
         آخر انكماش ≤ 12%، العمق الكلي ≤ 40%، صعود سابق ≥ 25%،
         وحجم آخر انكماش أقل من حجم الأول.
      4. Pivot = قمة آخر انكماش. الوقف = تحت قاع آخر انكماش (بحد أقصى 8%).
    """
    n = len(closes)
    look = min(n, max_lookback)
    seg = highs[n - look:]
    start = n - look + max(range(len(seg)), key=lambda k: seg[k])
    base_bars = n - 1 - start
    cur = closes[-1]

    res = {
        'vcp_valid': False, 'base_status': '', 'contractions': [],
        'base_start': start, 'base_bars': base_bars,
        'base_len_weeks': round(base_bars / 5, 1),
        'base_high': highs[start], 'base_low': min(lows[start:]) if base_bars > 0 else lows[-1],
        'pivot_raw': highs[start], 'last_low': None,
        'prior_advance': None, 'vol_contracting': None, 'tight_closes_pct': None,
        'reasons': [],
    }
    res['base_depth'] = (res['base_high'] - res['base_low']) / res['base_high'] * 100 if res['base_high'] else 0

    # صعود سابق قبل القاعدة (Stage 2): من أدنى إغلاق في 6 أشهر قبل القمة
    pre = closes[max(0, start - 126):start + 1]
    if len(pre) > 20:
        res['prior_advance'] = round(pct(highs[start], min(pre)), 1)

    # تقارب الإغلاقات في آخر 10 جلسات
    last10 = closes[-10:]
    res['tight_closes_pct'] = round((max(last10) - min(last10)) / max(last10) * 100, 1)

    if base_bars < min_base_bars:
        res['base_status'] = 'عند قمة جديدة / بلا قاعدة' if base_bars < 5 else 'قاعدة قصيرة جداً'
        res['reasons'].append('القاعدة أقصر من 3 أسابيع')
        return res

    thr = clamp(2 * atr_pct(highs, lows, closes), 0.03, 0.08)
    piv = _zigzag(highs, lows, start, thr)

    contractions = []
    for a, b in zip(piv, piv[1:]):
        if a['type'] == 'H' and b['type'] == 'L':
            depth = (a['price'] - b['price']) / a['price'] * 100
            seg_v = vols[a['idx']:b['idx'] + 1] or [0]
            contractions.append({
                'high': round(a['price'], 2), 'low': round(b['price'], 2),
                'high_idx': a['idx'], 'low_idx': b['idx'],
                'depth': round(depth, 1),
                'avg_vol': sum(seg_v) / len(seg_v),
                'in_progress': b['tentative'],
            })
    res['contractions'] = [{k: v for k, v in c.items() if k != 'avg_vol'} for c in contractions]

    if not contractions:
        res['base_status'] = 'لا انكماشات واضحة'
        return res

    last = contractions[-1]
    first = contractions[0]
    res['pivot_raw'] = last['high']
    res['last_low'] = last['low']

    # تحقق الشروط
    decreasing = all(c2['depth'] <= c1['depth'] * 1.15 for c1, c2 in zip(contractions, contractions[1:]))
    res['vol_contracting'] = last['avg_vol'] < first['avg_vol'] if len(contractions) >= 2 else None
    ok = True
    if len(contractions) < 2:
        ok = False; res['reasons'].append('انكماش واحد فقط (المطلوب 2 فأكثر)')
    if len(contractions) >= 2 and not decreasing:
        ok = False; res['reasons'].append('الانكماشات لا تضيق تدريجياً')
    if last['depth'] > 12:
        ok = False; res['reasons'].append(f'آخر انكماش واسع ({last["depth"]}%)')
    if res['base_depth'] > 40:
        ok = False; res['reasons'].append(f'القاعدة عميقة جداً ({res["base_depth"]:.0f}%)')
    if res['prior_advance'] is not None and res['prior_advance'] < 25:
        ok = False; res['reasons'].append(f'صعود سابق ضعيف ({res["prior_advance"]}%)')
    if res['vol_contracting'] is False:
        ok = False; res['reasons'].append('الحجم لم يجف مع الانكماشات')
    if cur < last['low']:
        ok = False; res['reasons'].append('السعر كسر قاع آخر انكماش')

    res['vcp_valid'] = ok
    if ok:
        res['base_status'] = f'VCP صالح — {len(contractions)} انكماشات'
    else:
        res['base_status'] = 'قاعدة غير مكتملة'
    return res


# ═══════════════════════════════════════════════════════════
# الأرباح والمبيعات
# ═══════════════════════════════════════════════════════════

def growth(cur, prev):
    """نمو بالمئة. إذا كانت القيمة السابقة سالبة أو صفراً فالنمو غير معرّف."""
    if cur is None or prev is None or prev <= 0:
        return None
    return (cur / prev - 1) * 100


def evaluate_fundamentals(f):
    """
    f = {'eps_q': [أحدث ربع، ...]، 'rev_q': [...]، 'eps_y': [أحدث سنة، ...]،
         'eps_growth_info'، 'rev_growth_info'}
    القوائم مرتبة من الأحدث إلى الأقدم.
    معايير مينيرفيني: نمو أرباح ربعي قوي (≥25%) ومتسارع، نمو مبيعات (≥20%)،
    وأرباح سنوية صاعدة.
    """
    if not f:
        return {'available': False, 'checks': [], 'eps_score': None, 'fund_ok': None}

    eps_q, rev_q, eps_y = f.get('eps_q') or [], f.get('rev_q') or [], f.get('eps_y') or []

    def yoy(series, k):
        return growth(series[k], series[k + 4]) if len(series) > k + 4 else None

    eps_g = yoy(eps_q, 0)
    eps_g_prev = yoy(eps_q, 1)
    rev_g = yoy(rev_q, 0)
    rev_g_prev = yoy(rev_q, 1)
    src = 'quarterly'
    if eps_g is None and f.get('eps_growth_info') is not None:
        eps_g = f['eps_growth_info'] * 100; src = 'info'
    if rev_g is None and f.get('rev_growth_info') is not None:
        rev_g = f['rev_growth_info'] * 100
    turned_profitable = len(eps_q) > 4 and eps_q[0] is not None and eps_q[4] is not None and eps_q[4] <= 0 < eps_q[0]
    annual_up = (len(eps_y) >= 2 and eps_y[0] is not None and eps_y[1] is not None and eps_y[0] > eps_y[1])
    accel = (eps_g is not None and eps_g_prev is not None and eps_g > eps_g_prev)

    def fmt(g):
        return f'{g:+.0f}%' if g is not None else '—'

    checks = [
        {'name': 'نمو EPS ربعي ≥ 25%', 'pass': (eps_g is not None and eps_g >= 25) or turned_profitable,
         'val': 'تحوّل للربح' if turned_profitable and eps_g is None else fmt(eps_g)},
        {'name': 'تسارع نمو EPS', 'pass': accel,
         'val': f'{fmt(eps_g_prev)} ← {fmt(eps_g)}' if eps_g_prev is not None else '—'},
        {'name': 'نمو المبيعات ≥ 20%', 'pass': rev_g is not None and rev_g >= 20, 'val': fmt(rev_g)},
        {'name': 'EPS سنوي صاعد', 'pass': annual_up,
         'val': f'{eps_y[1]:.2f} → {eps_y[0]:.2f}' if len(eps_y) >= 2 and None not in eps_y[:2] else '—'},
    ]
    available = eps_g is not None or rev_g is not None or len(eps_y) >= 2
    passed = sum(c['pass'] for c in checks)

    # درجة أرباح 1–99 مبنية على نمو حقيقي (ليست تصنيف IBD الرسمي)
    eps_score = None
    if eps_g is not None:
        eps_score = clamp(40 + eps_g * 0.6 + (10 if accel else 0) + (8 if annual_up else 0)
                          + (min(rev_g, 60) * 0.15 if rev_g else 0), 1, 99)
        eps_score = int(round(eps_score))
    elif turned_profitable:
        eps_score = 70

    return {
        'available': available, 'checks': checks, 'passed': passed,
        'eps_growth_q': round(eps_g, 1) if eps_g is not None else None,
        'eps_growth_prev_q': round(eps_g_prev, 1) if eps_g_prev is not None else None,
        'rev_growth_q': round(rev_g, 1) if rev_g is not None else None,
        'rev_growth_prev_q': round(rev_g_prev, 1) if rev_g_prev is not None else None,
        'eps_accelerating': accel, 'annual_eps_up': annual_up, 'source': src,
        'eps_score': eps_score,
        'fund_ok': (passed >= 3) if available else None,
    }


# ═══════════════════════════════════════════════════════════
# التحليل الكامل لسهم
# ═══════════════════════════════════════════════════════════

def analyze(sym, bars, *, bench_closes=None, rs_universe=None, fundamentals=None,
            market=None, source='yfinance'):
    """
    bars: قائمة قواميس {t,o,h,l,c,v} مرتبة زمنياً (يُفضّل سنتان).
    bench_closes: إغلاقات SPY بالمحاذاة الزمنية نفسها (للخط النسبي).
    rs_universe: قائمة مرتبة لقيم RS الخام لكون الأسهم.
    fundamentals: ناتج evaluate_fundamentals.
    market: ناتج market_state.
    """
    n = len(bars)
    if n < 60:
        return None

    closes = [b['c'] for b in bars]
    highs = [b['h'] for b in bars]
    lows = [b['l'] for b in bars]
    vols = [b['v'] for b in bars]

    ma50, ma150, ma200 = sma(closes, 50), sma(closes, 150), sma(closes, 200)
    cur = closes[-1]
    m50 = ma50[-1]
    m150 = ma150[-1]
    m200 = ma200[-1]
    have_200 = m200 is not None

    # 52 أسبوعاً = آخر 252 جلسة فقط (لا كامل البيانات المجلوبة)
    yr = slice(max(0, n - 252), n)
    hi52, lo52 = max(highs[yr]), min(lows[yr])
    vol50 = sum(vols[-50:]) / min(50, n)

    # MA200 صاعد: شهر على الأقل، والأفضل 4–5 أشهر
    def ma200_up(days):
        if not have_200 or n < 200 + days or ma200[-1 - days] is None:
            return None
        return ma200[-1] > ma200[-1 - days]

    up_1m, up_4m = ma200_up(21), ma200_up(84)
    ma200_rising = bool(up_1m)

    # RS
    raw = rs_raw(closes)
    rs_rating = rs_percentile(raw, rs_universe) if rs_universe else None
    rs_method = 'percentile'
    if rs_rating is None and raw is not None:
        # بديل عند غياب الكون: تقدير تقريبي من الأداء الموزون
        rs_rating = int(clamp(round(50 + raw * 100 / 2), 1, 99)); rs_method = 'approx'
    rs_rating = rs_rating or 1
    rsl = rs_line_stats(closes, bench_closes) if bench_closes else None

    def f2(x, d=0):
        return f'{x:.{d}f}%' if x is not None else '—'

    tt = [
        {'name': 'السعر > MA150 & MA200', 'pass': have_200 and cur > m150 and cur > m200,
         'val': f2(pct(cur, m200))},
        {'name': 'MA150 > MA200', 'pass': have_200 and m150 > m200, 'val': f2(pct(m150, m200), 1)},
        {'name': 'MA200 صاعد ≥ 1 شهر', 'pass': ma200_rising,
         'val': ('✓ صاعد 4+ أشهر' if up_4m else '✓ صاعد') if ma200_rising else ('✗ راكد' if have_200 else 'بيانات ناقصة')},
        {'name': 'MA50 > MA150 & MA200', 'pass': have_200 and m50 > m150 and m50 > m200,
         'val': f2(pct(m50, m150), 1)},
        {'name': 'السعر > MA50', 'pass': m50 is not None and cur > m50, 'val': f2(pct(cur, m50))},
        {'name': '30%+ فوق القاع السنوي', 'pass': cur >= lo52 * 1.3, 'val': f2(pct(cur, lo52))},
        {'name': 'ضمن 25% من القمة السنوية', 'pass': cur >= hi52 * 0.75, 'val': f2(pct(cur, hi52))},
        {'name': 'RS Rating ≥ 70', 'pass': rs_rating >= 70, 'val': str(rs_rating)},
    ]
    tt_pass = sum(1 for t in tt if t['pass'])

    # VCP
    vcp = detect_vcp(highs, lows, closes, vols)
    pivot = round(vcp['pivot_raw'] + max(0.01, vcp['pivot_raw'] * 0.001), 2)
    if vcp['last_low'] is not None:
        stop = round(vcp['last_low'] * 0.99, 2)
    else:
        stop = round(pivot * 0.92, 2)
    stop_capped = False
    if (pivot - stop) / pivot > 0.08 or stop >= pivot:
        stop, stop_capped = round(pivot * 0.92, 2), True
    risk_pct = round((pivot - stop) / pivot * 100, 1)
    t1 = round(pivot * 1.20, 2)
    t2 = round(pivot * 1.25, 2)
    rr = round((t1 - pivot) / (pivot - stop), 1) if pivot > stop else 0

    pivot_dist = round((pivot - cur) / pivot * 100, 1)
    # pivot_dist موجب = السعر تحت Pivot، سالب = فوقه
    very_near_pivot = -1 <= pivot_dist <= 2
    near_pivot = -5 <= pivot_dist <= 5
    extended = cur > pivot * 1.05

    # الحجم
    recent_vol = sum(vols[-5:]) / 5
    vol_pct = round(recent_vol / vol50 * 100) if vol50 else 100
    vol_dryup = vol_pct < 70
    w1 = sum(vols[-5:]) / 5
    w2 = sum(vols[-10:-5]) / 5
    w3 = sum(vols[-15:-10]) / 5
    progressive_dryup = w1 < w2 < w3

    # NR7
    rng = [highs[i] - lows[i] for i in range(n - 7, n)]
    is_nr7 = rng[-1] <= min(rng)

    fund = fundamentals or {'available': False, 'checks': [], 'eps_score': None, 'fund_ok': None}
    mkt = market or {'market_ok': None, 'market_label': 'غير معروف'}

    # ═══ SEPA Score (0–100) ═══
    contr = vcp['contractions']
    vcp_pts = 0
    if vcp['vcp_valid']:
        vcp_pts = 15
    elif len(contr) >= 2:
        vcp_pts = 8
    elif contr:
        vcp_pts = 4
    fund_pts = (fund.get('passed', 0) / 4 * 15) if fund.get('available') else 7  # غير متاح = محايد
    mkt_pts = 10 if mkt.get('market_ok') else (5 if mkt.get('market_ok') is None else 0)
    sepa_score = round(
        (tt_pass / 8) * 30 + (rs_rating / 99) * 15 + fund_pts + vcp_pts
        + (8 if (vol_dryup or progressive_dryup) else 0)
        + (7 if near_pivot and not extended else 0)
        + mkt_pts + (5 if rsl and rsl['rs_line_new_high'] else 0)
        - (10 if extended else 0)
    )
    sepa_score = int(clamp(sepa_score, 0, 100))

    # ═══ جاهزية الاختراق (مؤشر ترتيبي وليس احتمالاً معايَراً) ═══
    readiness = (
        (tt_pass / 8) * 25 + (rs_rating / 99) * 10
        + (15 if vcp['vcp_valid'] else 5 if len(contr) >= 2 else 0)
        + (12 if progressive_dryup else 8 if vol_dryup else 0)
        + (12 if very_near_pivot else 6 if near_pivot else 0)
        + (6 if is_nr7 else 0)
        + (6 if (vcp['tight_closes_pct'] or 99) < 5 else 0)
        + (8 if mkt.get('market_ok') else 0)
        + (6 if fund.get('fund_ok') else 0)
    )
    prob = int(clamp(round(readiness), 5, 95))

    if extended:
        timing = 'تجاوز نقطة الاختراق — ممتد'
    elif is_nr7 and progressive_dryup and very_near_pivot and vcp['vcp_valid']:
        timing = 'أيام قليلة — وشيك!'
    elif (vol_dryup or progressive_dryup) and very_near_pivot:
        timing = '1–2 أسبوع'
    elif (vol_dryup or progressive_dryup) and near_pivot:
        timing = '1–3 أسابيع'
    elif vol_dryup or is_nr7:
        timing = '2–4 أسابيع'
    else:
        timing = '4–8 أسابيع أو أكثر'

    # ═══ القرار ═══
    qualified = tt_pass == 8
    if extended:
        action = 'ممتد — لا تطارد'
    elif qualified and vcp['vcp_valid'] and near_pivot and mkt.get('market_ok') is not False:
        action = 'BUY 50%' if fund.get('fund_ok') else 'BUY 25%'
    elif tt_pass >= 7:
        action = 'راقب'
    else:
        action = 'تجنب'

    # فحوص إضافية تُعرض في الواجهة
    extra_checks = [
        {'name': 'اتجاه السوق (SPY)', 'pass': bool(mkt.get('market_ok')), 'val': mkt.get('market_label', '—')},
        {'name': 'خط RS عند قمة سنوية', 'pass': bool(rsl and rsl['rs_line_new_high']),
         'val': (f"{rsl['rs_line_pct_from_high']:+.1f}%" if rsl else '—')},
        {'name': 'نمط VCP صالح', 'pass': vcp['vcp_valid'],
         'val': ' ← '.join(f"{c['depth']:.0f}%" for c in contr[-4:]) or '—'},
        {'name': 'جفاف الحجم', 'pass': vol_dryup or progressive_dryup, 'val': f'{vol_pct}%'},
    ] + fund.get('checks', [])

    return {
        'sym': sym, 'source': source, 'last_date': bars[-1]['t'],
        'cur': cur, 'm50': round(m50 or cur, 2), 'm150': round(m150 or cur, 2), 'm200': round(m200 or cur, 2),
        'hi52': hi52, 'lo52': lo52,
        'ma50': [round(x, 2) if x else None for x in ma50[-60:]],
        'ma150': [round(x, 2) if x else None for x in ma150[-60:]],
        'ma200': [round(x, 2) if x else None for x in ma200[-60:]],
        'bars_60': bars[-60:],
        'tt': tt, 'tt_pass': tt_pass, 'qualified': qualified,
        'ma200_up_4m': up_4m,
        'pivot': pivot, 'stop': stop, 't1': t1, 't2': t2, 'risk_pct': risk_pct, 'stop_capped': stop_capped,
        'base_start_idx': vcp['base_bars'],  # عدد الجلسات منذ بداية القاعدة
        'base_high': round(vcp['base_high'], 2), 'base_low': round(vcp['base_low'], 2),
        'base_depth': round(vcp['base_depth'], 1), 'base_len_weeks': vcp['base_len_weeks'],
        'base_status': vcp['base_status'], 'vcp_valid': vcp['vcp_valid'],
        'contractions': contr, 'vcp_reasons': vcp['reasons'],
        'prior_advance': vcp['prior_advance'], 'tight_closes_pct': vcp['tight_closes_pct'],
        'vol_pct': vol_pct, 'vol_dryup': vol_dryup, 'progressive_dryup': progressive_dryup,
        'pivot_dist': pivot_dist, 'very_near_pivot': very_near_pivot, 'near_pivot': near_pivot,
        'extended': extended, 'is_nr7': is_nr7,
        'rs_rating': rs_rating, 'rs_method': rs_method, 'rs_raw': round(raw * 100, 1) if raw is not None else None,
        'rs_line': rsl,
        'eps_rating': fund.get('eps_score'),
        'comp_rating': (int(round(0.5 * rs_rating + 0.5 * fund['eps_score'])) if fund.get('eps_score') else None),
        'fundamentals': fund, 'market': mkt,
        'extra_checks': extra_checks,
        'sepa_score': sepa_score, 'prob': prob, 'timing': timing,
        'action': action, 'rr': rr,
        'change_1y': round(pct(cur, closes[max(0, n - 252)]), 1),
        'ma200_rising': ma200_rising,
    }


# ═══════════════════════════════════════════════════════════
# بيئة السوق والتعرّض التدريجي (البوابة الخامسة)
# ═══════════════════════════════════════════════════════════
# فكرة مينيرفيني: «لا تتجرأ وأنت تخسر». السوق يُقاس بما يحدث للصفقات نفسها:
#   هل تواصل الاختراقات الصعود؟ هل يكثر البيع المؤسسي (أيام التوزيع)؟
#   هل تتسع القيادة (أسهم كثيرة في المرحلة الثانية قرب قممها)؟
# والنتيجة نسبة تعرّض مقترحة 0/25/50/100%، ترتفع درجة واحدة كل أسبوع على الأكثر،
# وتنخفض فوراً حين تسوء الظروف.

EXPOSURE_STEPS = (0, 25, 50, 100)
ENV_WINDOW = 25           # نافذة أيام التوزيع وفحص الاختراقات (نحو 5 أسابيع)
STEP_UP_GAP = 5           # أقل عدد جلسات بين رفعين متتاليين للتعرّض


def distribution_days(bars, end=None, window=ENV_WINDOW, drop=0.2, expire_gain=5.0):
    """
    يوم توزيع = هبوط الإغلاق ≥ 0.2% بحجم أعلى من اليوم السابق.
    يسقط اليوم من العدّ إذا صعد المؤشر بعده 5% فوق إغلاقه (قاعدة IBD المعروفة).
    end: فهرس آخر جلسة تُحتسب (افتراضياً آخر جلسة).
    """
    n = len(bars) if end is None else end + 1
    if n < window + 2:
        return {'count': None, 'days': []}
    days = []
    for t in range(n - window, n):
        c, pc = bars[t]['c'], bars[t - 1]['c']
        if pc and (c / pc - 1) * 100 <= -drop and bars[t]['v'] > bars[t - 1]['v'] > 0:
            later = max((bars[k]['c'] for k in range(t + 1, n)), default=c)
            if (later / c - 1) * 100 < expire_gain:
                days.append(bars[t]['t'])
    return {'count': len(days), 'days': days}


def _prep_stock(bars, need):
    """مصفوفات جاهزة لسهم واحد. قمم وقيعان 52 أسبوعاً السابقة تُحسب لآخر need+5 جلسة فقط."""
    c = [b['c'] for b in bars]
    h = [b['h'] for b in bars]
    l = [b['l'] for b in bars]
    v = [b['v'] for b in bars]
    n = len(c)
    hi_prev, lo_prev = {}, {}
    for k in range(max(252, n - need - 5), n):
        hi_prev[k] = max(h[k - 251:k])
        lo_prev[k] = min(l[k - 251:k])
    return {'c': c, 'h': h, 'l': l, 'v': v, 'hi_prev': hi_prev, 'lo_prev': lo_prev,
            'm50': sma(c, 50), 'm150': sma(c, 150), 'm200': sma(c, 200), 'n': n}


def _stage2_at(s, t):
    """قالب الاتجاه المختصر عند الجلسة t: السعر > MA50 > MA150 > MA200، وMA200 صاعد، وضمن 25% من القمة."""
    m50, m150, m200 = s['m50'][t], s['m150'][t], s['m200'][t]
    if None in (m50, m150, m200) or t < 21 or s['m200'][t - 21] is None:
        return None
    hi = max(s['hi_prev'][t], s['h'][t]) if t in s['hi_prev'] else max(s['h'][max(0, t - 251):t + 1])
    c = s['c'][t]
    return c > m50 > m150 > m200 and m200 > s['m200'][t - 21] and c >= hi * 0.75


def _breakouts_at(s, end, window=ENV_WINDOW, min_follow=5, base_len=50, vol_mult=1.4):
    """
    اختراقات السهم خلال النافذة التي سبقت end بخمس جلسات على الأقل (حتى نرى ما بعدها).
    اختراق = إغلاق فوق أعلى قمة لـ 50 جلسة سابقة، بحجم ≥ 1.4 × متوسط 50 جلسة،
    والسهم في اتجاه صاعد (السعر > MA50 > MA200).
    النتيجة: worked (صعد 5% فوق إغلاق الاختراق دون أن يعود للقاعدة)،
             failed (أغلق تحت نقطة الاختراق بـ 3%)، أو stalled.
    نأخذ آخر اختراق فقط لكل سهم.
    """
    c, h, v, m50, m200 = s['c'], s['h'], s['v'], s['m50'], s['m200']
    last = None
    for t in range(max(base_len + 1, end - window + 1), end - min_follow + 1):
        if m50[t] is None or m200[t] is None:
            continue
        pivot = max(h[t - base_len:t])
        avg_v = sum(v[t - base_len:t]) / base_len
        if c[t] > pivot and c[t - 1] <= pivot and avg_v and v[t] >= vol_mult * avg_v and c[t] > m50[t] > m200[t]:
            last = (t, pivot)
    if last is None:
        return None
    t, pivot = last
    after = c[t + 1:end + 1]
    if min(after) < pivot * 0.97:
        return 'failed'
    if max(after) >= c[t] * 1.05:
        return 'worked'
    return 'stalled'


def _new_hi_lo_at(s, t, recent=5):
    """هل سجّل السهم قمة أو قاعاً لـ 52 أسبوعاً في آخر 5 جلسات حتى t؟"""
    ks = range(t - recent + 1, t + 1)
    if any(k not in s['hi_prev'] for k in ks):
        return None, None
    hi_new = any(s['h'][k] >= s['hi_prev'][k] for k in ks)
    lo_new = any(s['l'][k] <= s['lo_prev'][k] for k in ks)
    return hi_new, lo_new


def _score_env(trend_ok, above200, dist, bo, breadth_pct, nh, nl):
    """نقاط كل مقياس من 0 إلى 2، ثم مستوى التعرّض الخام من المجموع (0–8)."""
    pts = {}
    pts['trend'] = 2 if trend_ok else (1 if above200 else 0)
    pts['dist'] = None if dist is None else (2 if dist <= 3 else 1 if dist <= 5 else 0)
    tot = bo['total']
    if tot < 3:
        pts['breakouts'] = 0          # قلة الاختراقات نفسها علامة على شريط بارد
    else:
        r = bo['worked'] / tot * 100
        pts['breakouts'] = 2 if r >= 40 else 1 if r >= 25 else 0
        if tot < 6:
            pts['breakouts'] = min(pts['breakouts'], 1)   # عيّنة صغيرة: لا نثق بها كثيراً
    if breadth_pct is None:
        pts['breadth'] = None
    else:
        b = 2 if breadth_pct >= 35 else 1 if breadth_pct >= 20 else 0
        if nl > nh:
            b = max(0, b - 1)
        pts['breadth'] = b
    known = [p for p in pts.values() if p is not None]
    total = sum(known) * (8 / (2 * len(known))) if known else 0   # تطبيع إن غاب مقياس
    level = 100 if total >= 7 else 50 if total >= 5 else 25 if total >= 3 else 0
    # سقوف صارمة: مؤشر تحت MA200، أو توزيع كثيف = لا أكثر من 25%
    if not above200 or (dist is not None and dist >= 6):
        level = min(level, 25)
    return pts, round(total, 1), level


def _env_snapshot(index_bars, stocks, offset):
    """كل المقاييس عند جلسة معيّنة (offset جلسات قبل الأخيرة)."""
    spy = index_bars.get('SPY') or next(iter(index_bars.values()))
    end_spy = len(spy) - 1 - offset
    spy_closes = [b['c'] for b in spy[:end_spy + 1]]
    mk = market_state(spy_closes)
    m200 = sma(spy_closes, 200)
    above200 = bool(m200[-1] and spy_closes[-1] > m200[-1])

    dist_by = {}
    for name, bars in index_bars.items():
        d = distribution_days(bars, end=len(bars) - 1 - offset)
        if d['count'] is not None:
            dist_by[name] = d
    dist = max((d['count'] for d in dist_by.values()), default=None)

    bo = {'worked': 0, 'failed': 0, 'stalled': 0, 'total': 0}
    s2 = valid = nh = nl = 0
    for s in stocks:
        t = s['n'] - 1 - offset
        r = _breakouts_at(s, t)
        if r:
            bo[r] += 1; bo['total'] += 1
        st = _stage2_at(s, t)
        if st is not None:
            valid += 1; s2 += st
        hi_new, lo_new = _new_hi_lo_at(s, t)
        nh += bool(hi_new); nl += bool(lo_new)
    breadth_pct = round(s2 / valid * 100, 1) if valid >= 20 else None
    pts, total, level = _score_env(mk.get('market_ok'), above200, dist, bo, breadth_pct, nh, nl)
    return {
        'date': spy[end_spy]['t'], 'market': mk, 'above200': above200,
        'dist': dist, 'dist_by': dist_by, 'breakouts': bo,
        'breakout_success': round(bo['worked'] / bo['total'] * 100) if bo['total'] else None,
        'breadth_pct': breadth_pct, 'stage2': s2, 'universe': valid,
        'new_highs': nh, 'new_lows': nl,
        'points': pts, 'score': total, 'level': level,
    }


def market_environment(index_bars, universe_bars, history=ENV_WINDOW):
    """
    index_bars: {'SPY': bars, 'QQQ': bars}  (بيانات يومية لسنتين)
    universe_bars: {sym: bars} — كون الأسهم نفسه المستعمل لحساب RS.
    يُرجع لقطة اليوم + سجل الجلسات الأخيرة + التعرّض المقترح بعد قاعدة التدرّج.
    """
    if not index_bars or not any(index_bars.values()):
        return None
    spy = index_bars.get('SPY') or next(iter(index_bars.values()))
    last_date = spy[-1]['t']
    # نأخذ فقط الأسهم المتزامنة مع المؤشر وببيانات كافية
    stocks = [_prep_stock(b, history) for b in universe_bars.values()
              if b and len(b) >= 260 and b[-1]['t'] == last_date]
    history = max(1, min(history, len(spy) - 260))

    hist = []
    level, last_up = None, -STEP_UP_GAP
    for i, off in enumerate(range(history - 1, -1, -1)):
        snap = _env_snapshot(index_bars, stocks, off)
        raw = snap['level']
        if level is None:
            level = raw
        elif raw < level:
            level = raw                                   # التخفيض فوري
        elif raw > level and i - last_up >= STEP_UP_GAP:
            level = EXPOSURE_STEPS[EXPOSURE_STEPS.index(level) + 1]   # الرفع درجة واحدة فقط
            last_up = i
        hist.append({'date': snap['date'], 'raw': raw, 'level': level, 'score': snap['score']})
        today = snap

    if level < today['level']:
        regime = 'building'      # الظروف تتحسن، والتعرّض يُبنى تدريجياً
    elif level == 0:
        regime = 'cash'
    elif level == 25:
        regime = 'defensive'
    elif level == 50:
        regime = 'selective'
    else:
        regime = 'aggressive'

    return {
        'as_of': last_date,
        'exposure': level, 'raw_exposure': today['level'], 'regime': regime,
        'score': today['score'], 'points': today['points'],
        'trend': {'market_ok': today['market']['market_ok'], 'above200': today['above200'],
                  'spy_vs_ma200': today['market'].get('spy_vs_ma200')},
        'distribution': {'count': today['dist'],
                         'by_index': {k: v['count'] for k, v in today['dist_by'].items()},
                         'days': sorted({d for v in today['dist_by'].values() for d in v['days']})},
        'breakouts': dict(today['breakouts'], success_pct=today['breakout_success']),
        'breadth': {'pct': today['breadth_pct'], 'stage2': today['stage2'], 'universe': today['universe'],
                    'new_highs': today['new_highs'], 'new_lows': today['new_lows']},
        'history': hist,
    }
