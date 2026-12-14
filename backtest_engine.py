"""
محرك الاختبار التاريخي والتعلّم (ورقي فقط)
=========================================
دوال خالصة بلا شبكة، تتبع «حزمة مراجعات مينيرفيني»:

  1. detect_events: فرص الاختراق كما كانت معروفة يوم القرار فقط (لا تسرّب للمستقبل).
     كل الحسابات عند الجلسة t تستعمل بيانات حتى t فقط.
  2. simulate: نتيجة قاعدة خروج على الجلسات بعد الدخول، مع:
       - الفجوة: إن افتُتحت الجلسة تحت الوقف نبيع بالافتتاح.
       - اليوم الملتبس: إن لمس السعر الهدف والوقف في اليوم نفسه نفترض الوقف أولاً ونسجّل ذلك.
       - التكاليف: تُطرح من كل صفقة (ذهاباً وإياباً).
  3. metrics: نسبة النجاح وفاصل ويلسون 95%، ومتوسط الربح والخسارة، والعائد المتوقع وفاصل ثقته،
     والتراجع الأقصى، ومدة الاحتفاظ.
  4. walk_forward: نختار القاعدة على فترة تدريب، ونقيسها على الفترة التالية فقط.
     ونبني احتمالاً بسيطاً من معدلات الفئات في التدريب، ونقيسه خارج العينة بـ Brier والمعايرة.
  5. candidates: تعديلات مرشحة لا تُعتمد إلا بموافقة المستخدم.

تنبيه: كون الأسهم هو القائمة الحالية، فالأسهم المشطوبة غائبة (تحيّز البقاء). نقول ذلك في كل نتيجة.
"""

import hashlib
import math
from datetime import date

from sepa_engine import sma

RULES_VERSION = 'bt-1.1'

DEFAULT_CFG = {
    'base_len': 50,          # قاعدة الاختراق: أعلى قمة لـ 50 جلسة سابقة
    'vol_mult': 1.4,         # حجم يوم الاختراق ≥ 1.4 × متوسط 50 جلسة
    'horizon': 20,           # أقصى مدة للصفقة بالجلسات
    'target': 10.0,          # تعريف النجاح: +10% قبل −5% خلال 20 جلسة (فرضية الحزمة)
    'stop': 5.0,
    'cost': 0.2,             # تكاليف الصفقة ذهاباً وإياباً بالمئة
    'train_months': 12,
    'test_months': 6,
    'min_train': 20,         # أقل عدد صفقات تدريب لاختيار قاعدة
    # «دع الرابح يجري»: قواعد بلا هدف ثابت، بوقف متحرك ومدة أطول
    'trail_max': 120,        # أقصى مدة للصفقة المتحركة (نحو 6 أشهر)
    'trail_pct': 10.0,       # الوقف المتحرك تحت أعلى إغلاق
}


# ═══════════════════════════════════════════════════════════
# أدوات
# ═══════════════════════════════════════════════════════════

def _d(s):
    return date.fromisoformat(s[:10])


def _add_months(d, m):
    y, mo = divmod(d.month - 1 + m, 12)
    return date(d.year + y, mo + 1, min(d.day, 28))


def wilson(k, n, z=1.96):
    """فاصل ويلسون 95% لنسبة نجاح k من n (بالمئة)."""
    if n == 0:
        return (None, None)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (round((c - h) * 100, 1), round((c + h) * 100, 1))


def mean_ci(xs, z=1.96):
    n = len(xs)
    if n == 0:
        return (None, None, None)
    m = sum(xs) / n
    if n < 2:
        return (m, None, None)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    h = z * sd / math.sqrt(n)
    return (m, m - h, m + h)


def data_version(universe):
    """بصمة البيانات: الرموز وأول تاريخ وآخره وعدد الجلسات وأول إغلاق وآخره
    (يتغير الإغلاق الأول إذا عُدّلت الأسعار التاريخية لتوزيعات أو تجزئة)."""
    h = hashlib.sha1()
    for sym in sorted(universe):
        b = universe[sym]
        if b:
            h.update(f'{sym}|{b[0]["t"]}|{b[-1]["t"]}|{len(b)}|{b[0]["c"]}|{b[-1]["c"]};'.encode())
    return h.hexdigest()[:10]


# ═══════════════════════════════════════════════════════════
# 1) الأحداث بلا تسرّب للمستقبل
# ═══════════════════════════════════════════════════════════

def _prep(bars):
    c = [b['c'] for b in bars]
    return {'o': [b['o'] for b in bars], 'h': [b['h'] for b in bars], 'l': [b['l'] for b in bars],
            'c': c, 'v': [b['v'] for b in bars], 't': [b['t'] for b in bars],
            'm50': sma(c, 50), 'm150': sma(c, 150), 'm200': sma(c, 200)}


def _features_at(s, t, pivot, base_len):
    """خصائص معروفة يوم t فقط."""
    c, h, l = s['c'], s['h'], s['l']
    m50, m150, m200 = s['m50'][t], s['m150'][t], s['m200'][t]
    hi = max(h[max(0, t - 251):t + 1])
    lo = min(l[max(0, t - 251):t + 1])
    rising = s['m200'][t - 21] is not None and m200 > s['m200'][t - 21]
    tt = sum([c[t] > m150 and c[t] > m200, m150 > m200, rising, m50 > m150 > m200,
              c[t] > m50, c[t] >= lo * 1.3, c[t] >= hi * 0.75])
    base_low = min(l[t - base_len:t])
    return {'tt': tt, 'depth': round((pivot - base_low) / pivot * 100, 1)}


def detect_events(sym, bars, cfg=None):
    """
    اختراق يوم t: إغلاق فوق أعلى قمة لـ base_len جلسة سابقة، وإغلاق الأمس تحتها،
    وحجم ≥ vol_mult × متوسط 50 جلسة، والسهم في اتجاه صاعد (السعر > MA50 > MA200 وMA200 صاعد).
    الصفقات لا تتداخل في السهم الواحد: بعد كل حدث نتخطى horizon جلسة.
    نُسقط الأحداث التي لم تكتمل جلساتها بعد (لا نعرف نتيجتها).
    """
    cfg = {**DEFAULT_CFG, **(cfg or {})}
    bl, H = cfg['base_len'], cfg['horizon']
    s = _prep(bars)
    n = len(bars)
    ev = []
    t = max(220, bl + 1)
    while t < n - H:
        m50, m200 = s['m50'][t], s['m200'][t]
        if m50 is None or m200 is None or s['m150'][t] is None or s['m200'][t - 21] is None:
            t += 1
            continue
        pivot = max(s['h'][t - bl:t])
        avg_v = sum(s['v'][t - 50:t]) / 50
        c = s['c'][t]
        if (c > pivot and s['c'][t - 1] <= pivot and avg_v and s['v'][t] >= cfg['vol_mult'] * avg_v
                and c > m50 > m200 and m200 > s['m200'][t - 21]):
            f = _features_at(s, t, pivot, bl)
            f['vol'] = round(s['v'][t] / avg_v, 2)
            ev.append({'sym': sym, 'idx': t, 'date': s['t'][t], 'label_end': s['t'][t + H], 'pivot': round(pivot, 4), 'entry': c, **f})
            t += H
        else:
            t += 1
    return ev


# ═══════════════════════════════════════════════════════════
# 2) محاكاة قاعدة الخروج
# ═══════════════════════════════════════════════════════════

RULES = {
    # الاسم: (النوع، المعاملات). النسب بالمئة.
    'fixed':   {'kind': 'fixed'},                         # وقف وهدف ثابتان
    'tiered':  {'kind': 'tiered', 'tiers': (6.0, 10.0)},  # نصف عند −6% ونصف عند −10%
    'partial': {'kind': 'partial', 'frac': 0.5},          # نصف عند الهدف، والباقي بوقف عند الدخول
    'base':    {'kind': 'base', 'back': 3.0},             # خروج مبكر عند العودة للقاعدة
    # دع الرابح يجري (bt-1.1): لا هدف، والوقف الأولي نفسه −stop%
    'trail_ma50': {'kind': 'trail', 'mode': 'ma50'},      # بيع بالإغلاق تحت متوسط 50 جلسة
    'trail_pct':  {'kind': 'trail', 'mode': 'pct'},       # وقف متحرك 10% تحت أعلى إغلاق
    'be_trail':   {'kind': 'trail', 'mode': 'be'},        # تعادل بعد +stop%، ثم تتبّع بعد +target%
}


def simulate(bars, ev, rule, stop, target, horizon):
    """
    يُرجع: ret (٪ قبل التكاليف)، days، success (الهدف قبل الوقف)، ambiguous، mfe، mae.
    الدخول بإغلاق يوم الاختراق. الخروج بالافتتاح عند الفجوة، وبالإغلاق في آخر جلسة.
    """
    e = ev['entry']
    i0 = ev['idx']
    seg = bars[i0 + 1:i0 + 1 + horizon]
    kind = rule['kind']
    tgt = e * (1 + target / 100)
    if kind == 'tiered':
        legs = [[0.5, e * (1 - rule['tiers'][0] / 100)], [0.5, e * (1 - rule['tiers'][1] / 100)]]
    else:
        legs = [[1.0, e * (1 - stop / 100)]]
    ret = 0.0
    ambiguous = False
    success = False
    took_partial = False
    mfe = mae = 0.0
    days = 0
    for k, b in enumerate(seg, 1):
        days = k
        mfe = max(mfe, (b['h'] / e - 1) * 100)
        mae = min(mae, (b['l'] / e - 1) * 100)
        stop_hit = any(b['l'] <= s for _, s in legs)
        tgt_hit = b['h'] >= tgt
        if stop_hit and tgt_hit:
            ambiguous = True
        # الهدف (إن لم يُلمس الوقف في اليوم نفسه)
        if tgt_hit and not stop_hit:
            px = max(b['o'], tgt)
            if kind == 'partial' and not took_partial:
                q = rule['frac']
                ret += q * (px / e - 1)
                took_partial = True
                success = True
                rest = sum(x for x, _ in legs) - q
                legs = [[rest, e]]
                continue
            if kind != 'partial':
                q = sum(x for x, _ in legs)
                ret += q * (px / e - 1)
                success = True
                legs = []
                break
        # الوقف (أولاً عند الالتباس)
        still = []
        for q, s in legs:
            if b['l'] <= s:
                ret += q * (min(b['o'], s) / e - 1)
            else:
                still.append([q, s])
        legs = still
        if not legs:
            break
        # الخروج المبكر عند العودة إلى القاعدة (بالإغلاق)
        if kind == 'base' and b['c'] < ev['pivot'] * (1 - rule['back'] / 100):
            ret += sum(q for q, _ in legs) * (b['c'] / e - 1)
            legs = []
            break
    if legs:  # انتهت المدة: نبيع بالإغلاق
        last = seg[-1]['c'] if seg else e
        ret += sum(q for q, _ in legs) * (last / e - 1)
    return {'ret': round(ret * 100, 3), 'days': days, 'success': success,
            'ambiguous': ambiguous, 'mfe': round(mfe, 2), 'mae': round(mae, 2)}


def simulate_trail(bars, ev, rule, stop, target, trail_max, trail_pct):
    """
    «دع الرابح يجري»: لا هدف ثابت. وقف أولي عند −stop%، ثم:
      ma50: بيع بالإغلاق إذا أغلق السهم تحت متوسط 50 جلسة (محسوب حتى ذلك اليوم فقط).
      pct:  وقف متحرك trail_pct% تحت أعلى إغلاق منذ الدخول.
      be:   الوقف إلى سعر الدخول بعد إغلاق عند +stop%، ثم وقف متحرك بعد إغلاق عند +target%.
    الوقف يُحدَّث بعد الإغلاق ويُطبَّق من الجلسة التالية. الفجوة تحت الوقف تُباع بالافتتاح.
    إذا انتهت البيانات قبل الخروج نبيع بآخر إغلاق ونعلّم الصفقة open_end.
    """
    e = ev['entry']
    i0 = ev['idx']
    mode = rule['mode']
    stop_px = e * (1 - stop / 100)
    hi_close = e
    mfe = mae = 0.0
    days = 0
    exit_px = None
    end = min(len(bars) - 1, i0 + trail_max)
    for j in range(i0 + 1, end + 1):
        b = bars[j]
        days = j - i0
        mfe = max(mfe, (b['h'] / e - 1) * 100)
        mae = min(mae, (b['l'] / e - 1) * 100)
        if b['l'] <= stop_px:
            exit_px = min(b['o'], stop_px)
            break
        c = b['c']
        if mode == 'ma50' and j >= 49:
            ma = sum(x['c'] for x in bars[j - 49:j + 1]) / 50
            if c < ma:
                exit_px = c
                break
        hi_close = max(hi_close, c)
        if mode == 'pct':
            stop_px = max(stop_px, hi_close * (1 - trail_pct / 100))
        elif mode == 'be':
            if hi_close >= e * (1 + stop / 100):
                stop_px = max(stop_px, e)
            if hi_close >= e * (1 + target / 100):
                stop_px = max(stop_px, hi_close * (1 - trail_pct / 100))
    open_end = exit_px is None and end < i0 + trail_max
    if exit_px is None:
        exit_px = bars[end]['c'] if end > i0 else e
    ret = (exit_px / e - 1) * 100
    return {'ret': round(ret, 3), 'days': days, 'success': ret >= target, 'ambiguous': False,
            'mfe': round(mfe, 2), 'mae': round(mae, 2), 'open_end': open_end}


def label(bars, ev, stop, target, horizon):
    """تعريف النجاح الموحّد للمعايرة: الهدف قبل الوقف خلال المدة (الوقف أولاً عند الالتباس)."""
    return simulate(bars, ev, RULES['fixed'], stop, target, horizon)['success']


# ═══════════════════════════════════════════════════════════
# 3) المقاييس
# ═══════════════════════════════════════════════════════════

def max_drawdown(trades, fraction=0.1):
    """
    منحنى رأس مال افتراضي: كل صفقة تأخذ 10% من رأس المال، بترتيب تاريخ الخروج.
    يُرجع أقصى تراجع من قمة بالمئة.
    """
    eq = peak = 1.0
    mdd = 0.0
    for t in sorted(trades, key=lambda x: x['exit_date']):
        eq *= 1 + fraction * t['net'] / 100
        peak = max(peak, eq)
        mdd = min(mdd, eq / peak - 1)
    return round(mdd * 100, 2)


def metrics(trades):
    n = len(trades)
    if n == 0:
        return {'n': 0}
    nets = [t['net'] for t in trades]
    wins = [x for x in nets if x > 0]
    losses = [x for x in nets if x <= 0]
    m, lo, hi = mean_ci(nets)
    lo_w, hi_w = wilson(len(wins), n)
    gross = sum(t['ret'] for t in trades) / n
    return {
        'n': n, 'win_rate': round(len(wins) / n * 100, 1), 'win_ci': [lo_w, hi_w],
        'avg_gain': round(sum(wins) / len(wins), 2) if wins else None,
        'avg_loss': round(sum(losses) / len(losses), 2) if losses else None,
        'expectancy_gross': round(gross, 3),
        'expectancy_net': round(m, 3), 'expectancy_ci': [round(lo, 3) if lo is not None else None,
                                                         round(hi, 3) if hi is not None else None],
        'max_drawdown': max_drawdown(trades),
        'avg_days': round(sum(t['days'] for t in trades) / n, 1),
        'avg_mfe': round(sum(t['mfe'] for t in trades) / n, 2),
        'avg_mae': round(sum(t['mae'] for t in trades) / n, 2),
        'ambiguous': sum(t['ambiguous'] for t in trades),
        'best': round(max(nets), 2),
        'big_winners': round(sum(1 for x in nets if x >= 20) / n * 100, 1),   # نسبة الصفقات ≥ +20%
        'open_end': sum(1 for t in trades if t.get('open_end')),
        'small_sample': n < 30,
    }


def brier(preds, outcomes):
    if not preds:
        return None
    return round(sum((p - o) ** 2 for p, o in zip(preds, outcomes)) / len(preds), 4)


def calibration(preds, outcomes, bins=5):
    """جدول المعايرة: لكل شريحة احتمال، متوسط الاحتمال المتوقع والنسبة الفعلية وعدد الحالات."""
    rows = []
    for k in range(bins):
        lo, hi = k / bins, (k + 1) / bins
        idx = [i for i, p in enumerate(preds) if lo <= p < hi or (k == bins - 1 and p == 1)]
        if idx:
            rows.append({'bin': [round(lo * 100), round(hi * 100)], 'n': len(idx),
                         'predicted': round(sum(preds[i] for i in idx) / len(idx) * 100, 1),
                         'observed': round(sum(outcomes[i] for i in idx) / len(idx) * 100, 1)})
    return rows


# ═══════════════════════════════════════════════════════════
# 4) نموذج احتمال بسيط من فئات التدريب
# ═══════════════════════════════════════════════════════════

def bucket(ev):
    """فئة الحدث من خصائص يوم القرار: قوة الاتجاه، وحجم الاختراق، وعمق القاعدة."""
    tt = 'tt7' if ev['tt'] >= 7 else 'tt<7'
    vol = 'v3+' if ev['vol'] >= 3 else 'v2-3' if ev['vol'] >= 2 else 'v<2'
    dep = 'd<15' if ev['depth'] < 15 else 'd15-30' if ev['depth'] < 30 else 'd30+'
    return f'{tt}|{vol}|{dep}'


def fit_rates(train, min_n=10):
    """معدل النجاح لكل فئة (مع تمهيد لابلاس)، وإلا المعدل العام."""
    base = (sum(e['success'] for e in train) + 1) / (len(train) + 2) if train else 0.5
    groups = {}
    for e in train:
        groups.setdefault(bucket(e), []).append(e['success'])
    rates = {k: (sum(v) + 1) / (len(v) + 2) for k, v in groups.items() if len(v) >= min_n}
    return base, rates


# ═══════════════════════════════════════════════════════════
# 5) التشغيل الكامل
# ═══════════════════════════════════════════════════════════

def _trades(bars_by, events, rule, cfg):
    out = []
    for ev in events:
        bars = bars_by[ev['sym']]
        R = RULES[rule]
        if R['kind'] == 'trail':
            r = simulate_trail(bars, ev, R, cfg['stop'], cfg['target'], cfg['trail_max'], cfg['trail_pct'])
        else:
            r = simulate(bars, ev, R, cfg['stop'], cfg['target'], cfg['horizon'])
        exit_i = min(ev['idx'] + r['days'], len(bars) - 1)
        out.append({**r, 'net': round(r['ret'] - cfg['cost'], 3), 'sym': ev['sym'],
                    'date': ev['date'], 'exit_date': bars[exit_i]['t']})
    return out


def run_backtest(universe, cfg=None, progress=None):
    """
    universe: {sym: bars} (يُفضّل 5 سنوات). يُرجع تقريراً كاملاً قابلاً للعرض.
    """
    cfg = {**DEFAULT_CFG, **(cfg or {})}
    record = {'rules_version': RULES_VERSION, 'data_version': data_version(universe),
              'config': cfg, 'symbols': len(universe)}

    events = []
    for k, (sym, bars) in enumerate(universe.items()):
        if bars and len(bars) > 260:
            evs = detect_events(sym, bars, cfg)
            for ev in evs:
                ev['success'] = label(bars, ev, cfg['stop'], cfg['target'], cfg['horizon'])
            events += evs
        if progress and k % 20 == 0:
            progress(k / max(1, len(universe)))
    events.sort(key=lambda e: e['date'])
    record['events'] = len(events)
    if not events:
        return {**record, 'error': 'no_events'}

    # مقارنة القواعد على الفرص نفسها وبالتكاليف نفسها
    trades = {r: _trades(universe, events, r, cfg) for r in RULES}
    comparison = {r: metrics(tr) for r, tr in trades.items()}

    # الأداء حسب السنة (هل تتراجع الفعالية؟)
    by_year = {}
    for t in trades['fixed']:
        by_year.setdefault(t['date'][:4], []).append(t)
    years = [{'year': y, **{k: v for k, v in metrics(ts).items()
                            if k in ('n', 'win_rate', 'expectancy_net', 'expectancy_ci')}}
             for y, ts in sorted(by_year.items())]

    # الاختبار المتدحرج
    first, last = _d(events[0]['date']), _d(events[-1]['date'])
    folds = []
    oos_rule_trades = []
    oos_base_trades = []
    preds, outs, base_preds = [], [], []
    start = first
    while True:
        tr_end = _add_months(start, cfg['train_months'])
        te_end = _add_months(tr_end, cfg['test_months'])
        if tr_end > last:
            break
        # تنقية: نستبعد من التدريب كل صفقة لم تُعرف نتيجتها قبل بداية الاختبار
        tr_idx = [i for i, e in enumerate(events)
                  if start <= _d(e['date']) < tr_end and _d(e.get('label_end', e['date'])) < tr_end]
        te_idx = [i for i, e in enumerate(events) if tr_end <= _d(e['date']) < te_end]
        scores = {}
        if len(tr_idx) >= cfg['min_train'] and te_idx:
            # اختيار القاعدة على التدريب فقط
            # ولكل قاعدة نحسب فقط صفقات التدريب التي أُغلقت قبل بداية الاختبار
            # (الصفقات المتحركة أطول، فلا نسمح لنتيجتها بالتسرّب إلى فترة الاختبار)
            for r in RULES:
                done = [trades[r][i]['net'] for i in tr_idx if _d(trades[r][i]['exit_date']) < tr_end]
                if len(done) >= cfg['min_train']:
                    scores[r] = sum(done) / len(done)
        if len(tr_idx) >= cfg['min_train'] and te_idx and scores:
            chosen = max(scores, key=scores.get)
            test_chosen = [trades[chosen][i] for i in te_idx]
            test_base = [trades['fixed'][i] for i in te_idx]
            oos_rule_trades += test_chosen
            oos_base_trades += test_base
            # الاحتمال من فئات التدريب
            base_rate, rates = fit_rates([events[i] for i in tr_idx])
            for i in te_idx:
                p = rates.get(bucket(events[i]), base_rate)
                preds.append(p)
                base_preds.append(base_rate)
                outs.append(1 if events[i]['success'] else 0)
            folds.append({
                'train': [start.isoformat(), tr_end.isoformat()], 'test': [tr_end.isoformat(), min(te_end, last).isoformat()],
                'n_train': len(tr_idx), 'n_test': len(te_idx), 'chosen': chosen,
                'train_expectancy': round(scores[chosen], 3),
                'test_expectancy': round(sum(t['net'] for t in test_chosen) / len(test_chosen), 3),
                'test_baseline': round(sum(t['net'] for t in test_base) / len(test_base), 3),
            })
        start = _add_months(start, cfg['test_months'])

    wf = {
        'folds': folds,
        'oos_chosen': metrics(oos_rule_trades),
        'oos_baseline': metrics(oos_base_trades),
        'brier_model': brier(preds, outs), 'brier_base_rate': brier(base_preds, outs),
        'calibration': calibration(preds, outs), 'n_predictions': len(preds),
    }

    # تعديلات مرشحة: قاعدة أفضل من الحالية على الفرص نفسها، بفرق مزدوج فاصله فوق الصفر
    cands = []
    for r in RULES:
        if r == 'fixed':
            continue
        diffs = [a['net'] - b['net'] for a, b in zip(trades[r], trades['fixed'])]
        m, lo, hi = mean_ci(diffs)
        # النصف الثاني من الزمن وحده (خارج أي اختيار): هل يبقى الفرق؟
        half = diffs[len(diffs) // 2:]
        m2, lo2, _ = mean_ci(half)
        evidence = 'strong' if (lo is not None and lo > 0 and lo2 is not None and lo2 > 0 and len(diffs) >= 60) \
            else 'weak' if (m is not None and m > 0) else 'none'
        cands.append({'id': f'{RULES_VERSION}:{r}:{record["data_version"]}', 'rule': r,
                      'diff_mean': round(m, 3) if m is not None else None,
                      'diff_ci': [round(lo, 3) if lo is not None else None, round(hi, 3) if hi is not None else None],
                      'diff_recent': round(m2, 3) if m2 is not None else None,
                      'n': len(diffs), 'evidence': evidence, 'requires_approval': True})
    cands.sort(key=lambda c: (c['evidence'] == 'strong', c['diff_mean'] or -1e9), reverse=True)

    warnings = ['survivorship_bias', 'adjusted_prices_only', 'paper_only']
    if len(events) < 100:
        warnings.append('small_sample')
    if comparison['fixed'].get('ambiguous'):
        warnings.append('same_bar_ambiguity')
    if any(comparison[r].get('open_end') for r in RULES if RULES[r]['kind'] == 'trail'):
        warnings.append('open_at_end')

    return {**record, 'period': [events[0]['date'], events[-1]['date']],
            'base_rate': round(sum(e['success'] for e in events) / len(events) * 100, 1),
            'comparison': comparison, 'years': years, 'walk_forward': wf,
            'candidates': cands, 'warnings': warnings}
