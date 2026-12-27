"""
محفظتك الورقية مقابل المؤشر، من يوم البداية إلى آخر جلسة. حسابات بلا شبكة.

قواعد العدل بين الطرفين:
- يبدآن بالمبلغ نفسه وفي اليوم نفسه. والمال غير المستثمر يبقى في حسابك ويُحسب، بلا فائدة.
- التوزيعات للطرفين: توزيعات أسهمك تدخل نقداً، وتوزيعات المؤشر يُعاد استثمارها فيه.
- المراكز المفتوحة بسعر آخر إغلاق، والمغلقة بالسعر الذي سجّله المستخدم.
- بلا عمولات ولا ضرائب للطرفين.

الأسعار من Yahoo معدّلة للتجزئة لا للتوزيعات. ولذلك نعدّل عدد الأسهم إذا جاءت تجزئة بعد الشراء.
"""

from bisect import bisect_right
from datetime import date
from math import sqrt

import swan_engine as SW

# حدّا الحكم من اختيارنا: قبلهما نقول «مبكر» مهما كان الفرق
MIN_TRADES = 30
MIN_DAYS = 365
T_CLEAR = 2.0


def index_growth(bars):
    """نمو دولار في المؤشر مع إعادة استثمار التوزيعات."""
    out = [1.0]
    for a, b in zip(bars, bars[1:]):
        out.append(out[-1] * (b['c'] + b.get('div', 0)) / a['c'])
    return out


def _max_drop(vals):
    peak, worst = vals[0], 0.0
    for v in vals:
        peak = max(peak, v)
        worst = min(worst, v / peak - 1)
    return round(worst * 100, 2) + 0.0


def _split(events, after, until='9999'):
    f = 1.0
    for b in events:
        if after < b['t'] <= until and b.get('split'):
            f *= b['split']
    return f


def _prep(bars):
    """(الأسعار، التواريخ، أيام التوزيع والتجزئة وحدها) حتى لا نمرّ على كل الجلسات لكل صفقة وكل يوم."""
    return bars, [b['t'] for b in bars], [b for b in bars if b.get('div') or b.get('split')]


def _stock(tr, prep, t):
    """(الربح أو الخسارة، القيمة في السوق) لصفقة سهم عند إغلاق اليوم t."""
    (bars, dates, events), ex, pnl, held = prep, tr.get('exit'), 0.0, 0.0
    out = bool(ex) and ex['date'] <= t
    i = bisect_right(dates, t) - 1
    for lot in tr['lots']:
        if lot['date'] > t:
            continue
        cost, end = lot['price'] * lot['shares'], ex['date'] if out else t
        shares = lot['shares'] * _split(events, lot['date'])        # بوحدة الأسعار المعدّلة
        if out:
            value = ex['price'] * lot['shares'] * _split(events, lot['date'], ex['date'])
        elif i >= 0 and bars[i]['t'] >= lot['date']:
            value = bars[i]['c'] * shares
        else:
            value = cost                                             # لم تأتِ جلسة بعد الشراء
        div = sum(b.get('div', 0) for b in events if lot['date'] < b['t'] <= end) * shares
        pnl += tr['dir'] * (value + div - cost)
        held += 0 if out else value
    return pnl, held


def _put(tr, spy, vix, t, final):
    """عقد بيع على SPY: السعر الفعلي في آخر يوم إن وُجد، ومعادلة بلاك-شولز في الأيام السابقة."""
    lot, ex, k, exp = tr['lots'][0], tr.get('exit'), tr['strike'], tr['expiry']
    if lot['date'] > t:
        return 0.0, 0.0
    size = lot['shares'] * 100
    if ex and ex['date'] <= t:
        return (ex['price'] - lot['price']) * size, 0.0
    at = lambda bars, day: next((b['c'] for b in reversed(bars) if b['t'] <= day), None)
    s, v = at(spy, min(t, exp)), at(vix, t)
    left = (date.fromisoformat(exp) - date.fromisoformat(t)).days
    if left <= 0:
        price = max(k - s, 0.0)
    elif final and tr.get('quote') is not None:
        price = tr['quote']
    elif v is None or spy[-1]['t'] < lot['date']:
        price = lot['price']
    else:
        price = SW.bs_put(s, k, left / 365, max(.05, (v + SW.skew(1 - k / s, left / 365)) / 100))
    return (price - lot['price']) * size, price * size if left > 0 else 0.0


def odd_prices(trades, prices, tol=0.01):
    """رموز سُجّل شراؤها بسعر لم يبلغه السهم في ذلك اليوم. في العطلة نقبل الجلسة السابقة أو التالية."""
    out = []
    for tr in trades:
        bars = prices.get(tr.get('sym')) if tr['kind'] == 'stock' else None
        for lot in tr['lots'] if bars else []:
            i = bisect_right([b['t'] for b in bars], lot['date']) - 1
            near = bars[i:i + 1] if i >= 0 and bars[i]['t'] == lot['date'] else bars[max(i, 0):i + 2]
            if i == len(bars) - 1 and bars[i]['t'] < lot['date']:
                continue                                             # لا جلسة بعد التسجيل: ننتظرها
            p = lot['price'] / _split(bars, lot['date'])
            if near and not any(b['l'] * (1 - tol) <= p <= b['h'] * (1 + tol) for b in near):
                out.append(tr['sym'])
                break
    return sorted(set(out))


def compare(capital, start, after_close, trades, spy, prices, vix=()):
    """
    trades: [{kind: stock|put, sym, dir, lots: [{price, shares, date}], exit: {price, date}|None, strike, expiry, quote}]
    start يوم البداية بتوقيت نيويورك. إذا ضُغط الزر بعد الإغلاق فنقطة البداية إغلاق اليوم نفسه، وإلا فالإغلاق السابق.
    """
    first = [i for i, b in enumerate(spy) if (b['t'] <= start if after_close else b['t'] < start)]
    if not first:
        return {'error': 'no_index'}
    spy_all, spy = spy, spy[first[-1]:]
    growth, days = index_growth(spy), [b['t'] for b in spy]
    events = [lot['date'] for tr in trades for lot in tr['lots']] + [tr['exit']['date'] for tr in trades if tr.get('exit')]
    if events and max(events) > days[-1]:                            # صفقة سُجّلت بعد آخر جلسة
        days.append(max(events))
        growth.append(growth[-1])
    prep = {tr['sym']: _prep(prices.get(tr['sym']) or []) for tr in trades}
    mine, idx, used = [float(capital)], [float(capital)], []
    for n, t in enumerate(days[1:], 1):
        pnl = held = 0.0
        for tr in trades:
            a, b = (_put(tr, spy_all, vix, t, n == len(days) - 1) if tr['kind'] == 'put'
                    else _stock(tr, prep[tr['sym']], t))
            pnl, held = pnl + a, held + b
        eq = capital + pnl
        mine.append(eq)
        idx.append(capital * growth[n])
        used.append(held / eq * 100 if eq > 0 else 0.0)
    side = lambda v: {'value': round(v[-1], 2), 'pct': round((v[-1] / capital - 1) * 100, 2), 'drop': _max_drop(v)}
    span = (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days
    d = [a / a0 - b / b0 for a0, a, b0, b in zip(mine, mine[1:], idx, idx[1:]) if a0 > 0]
    score = None
    if len(d) > 1:
        m = sum(d) / len(d)
        sd = sqrt(sum((x - m) ** 2 for x in d) / (len(d) - 1))
        score = m / sd * sqrt(len(d)) if sd > 0 else None
    state = ('wait' if len(days) < 2 else 'early' if len(trades) < MIN_TRADES or span < MIN_DAYS
             else 'clear' if score is not None and abs(score) >= T_CLEAR else 'luck')
    return {
        'from': days[0], 'to': days[-1], 'days': span, 'trades': len(trades), 'state': state,
        'points': [[t, round(a, 2), round(b, 2)] for t, a, b in zip(days, mine, idx)],
        'you': side(mine), 'index': side(idx),
        'used': round(sum(used) / len(used), 1) if used else 0.0, 'used_max': round(max(used, default=0), 1),
        'missing': sorted({tr['sym'] for tr in trades if tr['kind'] == 'stock' and not prices.get(tr['sym'])}),
        'odd': odd_prices(trades, prices), 'need': {'trades': MIN_TRADES, 'days': MIN_DAYS},
    }


# ─── قراءة طلب المتصفح ───
def _num(v, hi=1e9):
    v = float(v)
    if not 0 < v < hi:
        raise ValueError('رقم خارج المدى')
    return v


def _day(v):
    return date.fromisoformat(str(v)).isoformat()


def parse(body):
    """يتحقق من الطلب ويعيد (capital, start, after, trades). يرفع ValueError إن كان غير صالح."""
    try:
        raw = body['trades']
        if not isinstance(raw, list) or len(raw) > 600:
            raise ValueError('عدد الصفقات')
        trades = []
        for r in raw:
            put = r.get('kind') == 'put'
            sym = 'SPY' if put else str(r['sym']).upper()
            if not sym or len(sym) > 12 or not all(c.isascii() and (c.isalnum() or c in '.-^=') for c in sym):
                raise ValueError('رمز')
            lots = [{'price': _num(x['price']), 'shares': _num(x['shares']), 'date': _day(x['date'])} for x in r['lots'][:50]]
            if not lots:
                raise ValueError('صفقة بلا شراء')
            ex = r.get('exit')
            if ex:
                price = float(ex['price'])
                if not 0 <= price < 1e9:                             # العقد قد يُباع بصفر
                    raise ValueError('سعر البيع')
                ex = {'price': price, 'date': _day(ex['date'])}
            t = {'kind': 'put' if put else 'stock', 'sym': sym, 'dir': -1 if r.get('dir') == -1 else 1, 'lots': lots, 'exit': ex or None}
            if put:
                t.update(strike=_num(r['strike'], 1e6), expiry=_day(r['expiry']))
            trades.append(t)
        return _num(body['capital']), _day(body['start']), bool(body.get('after')), trades
    except (KeyError, TypeError, AttributeError) as e:
        raise ValueError(str(e))
