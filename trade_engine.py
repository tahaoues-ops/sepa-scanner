"""
محركا المراقبة والخروج (تداول ورقي فقط)
=====================================
دوال حسابية خالصة بلا شبكة:
  - find_breakout: آخر اختراق لقمة 50 جلسة بحجم مرتفع
  - monitor: تأكيدات الاختراق وانتهاكاته بعد الدخول
  - simulate_exits: مقارنة ثلاث خطط خروج على الجلسات الفعلية بعد الدخول
  - expectancy: العائد المتوقع بعد التكاليف ونسبة التعادل

افتراضات محافظة:
  - إذا فُتحت الجلسة تحت الوقف، يُنفَّذ البيع بسعر الافتتاح لا بسعر الوقف (فجوة).
  - إذا لمس السعر الهدف والوقف في الجلسة نفسها، نفترض الوقف أولاً ونسجّل الحالة ملتبسة.
لا شيء هنا يرسل أوامر حقيقية.
"""

from sepa_engine import sma

BREAKOUT_LOOKBACK = 30
BASE_LEN = 50
VOL_MULT = 1.4


def _avg(xs):
    return sum(xs) / len(xs) if xs else 0


# ═══════════════════════════════════════════════════════════
# كشف الاختراق
# ═══════════════════════════════════════════════════════════

def find_breakout(bars, lookback=BREAKOUT_LOOKBACK, base_len=BASE_LEN, vol_mult=VOL_MULT):
    """
    آخر جلسة أغلقت فوق أعلى قمة لـ 50 جلسة سابقة، خلال آخر lookback جلسة.
    نفضّل الاختراق بحجم ≥ 1.4 × المتوسط، فإن لم يوجد نأخذ آخر اختراق بأي حجم ونقول ذلك.
    """
    n = len(bars)
    best = None
    for t in range(max(base_len + 1, n - lookback), n):
        pivot = max(b['h'] for b in bars[t - base_len:t])
        if bars[t]['c'] > pivot and bars[t - 1]['c'] <= pivot:
            avg_v = _avg([b['v'] for b in bars[t - base_len:t]])
            vr = bars[t]['v'] / avg_v if avg_v else None
            cand = {'idx': t, 'date': bars[t]['t'], 'pivot': round(pivot, 2), 'price': bars[t]['c'],
                    'vol_ratio': round(vr, 2) if vr else None, 'volume_ok': bool(vr and vr >= vol_mult)}
            if cand['volume_ok'] or best is None or not best['volume_ok']:
                best = cand
    return best


def index_of_date(bars, date):
    """فهرس أول جلسة تاريخها ≥ date (نص YYYY-MM-DD)."""
    for i, b in enumerate(bars):
        if b['t'] >= date:
            return i
    return None


# ═══════════════════════════════════════════════════════════
# محرك المراقبة
# ═══════════════════════════════════════════════════════════

def monitor(bars, entry_idx, entry_price, pivot, stop):
    """
    تأكيدات وانتهاكات ما بعد الدخول. كل فحص: key، status (ok/warn/bad/na)، والقيم.
    الحالة العامة: exit إذا وُجد انتهاك واحد، warning إذا وُجد تحذيران، وإلا healthy.
    """
    n = len(bars)
    closes = [b['c'] for b in bars]
    vols = [b['v'] for b in bars]
    after = bars[entry_idx + 1:]
    days = len(after)
    avg50 = _avg(vols[max(0, entry_idx - 50):entry_idx]) or 1
    last = bars[-1]
    ma20 = sma(closes, 20)[-1]
    ma50 = sma(closes, 50)[-1]

    hi_after = max([b['h'] for b in after], default=entry_price)
    lo_after = min([b['l'] for b in after], default=entry_price)
    mfe = (hi_after / entry_price - 1) * 100
    mae = (lo_after / entry_price - 1) * 100
    gain = (last['c'] / entry_price - 1) * 100

    checks = []

    def add(key, status, **vals):
        checks.append(dict(key=key, status=status, **vals))

    # 1) المتابعة: صعود 5% فوق سعر الدخول (بالإغلاق) خلال 10 جلسات
    max_close = max([b['c'] for b in after], default=entry_price)
    ft = (max_close / entry_price - 1) * 100
    if ft >= 5:
        add('follow_through', 'ok', pct=round(ft, 1), days=days)
    elif days < 3:
        add('follow_through', 'na', pct=round(ft, 1), days=days)
    elif days >= 10 and ft < 2:
        add('follow_through', 'warn', pct=round(ft, 1), days=days)
    else:
        add('follow_through', 'na' if days < 10 else 'warn', pct=round(ft, 1), days=days)

    # 2) الثبات فوق نقطة الاختراق، والعودة إلى القاعدة
    below = sum(1 for b in after if b['c'] < pivot)
    if last['c'] < pivot * 0.97:
        add('hold_pivot', 'bad', closes_below=below, last_vs_pivot=round((last['c'] / pivot - 1) * 100, 1))
    elif below:
        add('hold_pivot', 'warn', closes_below=below, last_vs_pivot=round((last['c'] / pivot - 1) * 100, 1))
    else:
        add('hold_pivot', 'ok', closes_below=0, last_vs_pivot=round((last['c'] / pivot - 1) * 100, 1))

    # 3) حجم يوم الاختراق/الدخول
    vr = vols[entry_idx] / avg50
    add('breakout_volume', 'ok' if vr >= VOL_MULT else 'warn', ratio=round(vr, 2))

    # 4) الطلب: حجم الأيام الصاعدة مقابل الهابطة، وأيام البيع الثقيل
    up_v = dn_v = 0
    heavy_down = 0
    for i in range(entry_idx + 1, n):
        if closes[i] >= closes[i - 1]:
            up_v += vols[i]
        else:
            dn_v += vols[i]
            if vols[i] > avg50 * 1.25:
                heavy_down += 1
    ud = up_v / dn_v if dn_v else None
    if days < 3:
        st = 'na'
    elif heavy_down >= 2:
        st = 'bad'
    elif ud is not None and ud < 1:
        st = 'warn'
    else:
        st = 'ok'
    add('demand', st, up_down=round(ud, 2) if ud else None, heavy_down=heavy_down)

    # 5) المتوسطات: إغلاق تحت MA20 تحذير، وتحت MA50 انتهاك
    if ma50 and last['c'] < ma50:
        add('moving_avgs', 'bad', vs_ma20=round((last['c'] / ma20 - 1) * 100, 1), vs_ma50=round((last['c'] / ma50 - 1) * 100, 1))
    elif ma20 and last['c'] < ma20:
        add('moving_avgs', 'warn', vs_ma20=round((last['c'] / ma20 - 1) * 100, 1), vs_ma50=round((last['c'] / ma50 - 1) * 100, 1) if ma50 else None)
    else:
        add('moving_avgs', 'ok', vs_ma20=round((last['c'] / ma20 - 1) * 100, 1) if ma20 else None,
            vs_ma50=round((last['c'] / ma50 - 1) * 100, 1) if ma50 else None)

    # 6) الوقف
    hit = any(b['l'] <= stop for b in after)
    add('stop', 'bad' if hit else 'ok', stop=round(stop, 2), dist=round((last['c'] / stop - 1) * 100, 1))

    bad = sum(c['status'] == 'bad' for c in checks)
    warn = sum(c['status'] == 'warn' for c in checks)
    status = 'exit' if bad else 'warning' if warn >= 2 else 'healthy'
    return {
        'status': status, 'checks': checks, 'days': days,
        'entry_date': bars[entry_idx]['t'], 'entry_price': round(entry_price, 2), 'pivot': round(pivot, 2),
        'last': round(last['c'], 2), 'gain_pct': round(gain, 1),
        'mfe_pct': round(mfe, 1), 'mae_pct': round(mae, 1),
    }


# ═══════════════════════════════════════════════════════════
# محرك الخروج
# ═══════════════════════════════════════════════════════════

def _fill(bar, level, side):
    """سعر التنفيذ: للوقف، إن افتُتحت الجلسة تحته نبيع بالافتتاح. للهدف، إن افتُتحت فوقه نبيع بالافتتاح."""
    if side == 'stop':
        return min(bar['o'], level)
    return max(bar['o'], level)


def _run_plan(after, entry, legs, partial=None):
    """
    legs: [(نسبة الكمية، سعر الوقف)] تُنفَّذ كلٌّ على حدة.
    partial: (نسبة الكمية، سعر الهدف) — بعد بيعها يرتفع وقف الباقي إلى سعر الدخول.
    يُرجع النتيجة بالنسبة إلى رأس المال المستثمر (٪) وحالتها.
    """
    open_legs = [list(l) for l in legs]
    realized = 0.0
    events = []
    ambiguous = False
    took_partial = False
    for b in after:
        if partial and not took_partial:
            frac, tgt = partial
            stop_hit = any(b['l'] <= s for _, s in open_legs)
            if b['h'] >= tgt:
                if stop_hit:
                    ambiguous = True          # الهدف والوقف في الجلسة نفسها: الوقف أولاً
                else:
                    px = _fill(b, tgt, 'target')
                    realized += frac * (px / entry - 1)
                    events.append({'date': b['t'], 'kind': 'partial', 'price': round(px, 2), 'frac': frac})
                    took_partial = True
                    rest = sum(q for q, _ in open_legs) - frac
                    open_legs = [[rest, max(entry, max(s for _, s in open_legs))]] if rest > 1e-9 else []
                    continue
        still = []
        for q, s in open_legs:
            if b['l'] <= s:
                px = _fill(b, s, 'stop')
                realized += q * (px / entry - 1)
                events.append({'date': b['t'], 'kind': 'stop', 'price': round(px, 2), 'frac': round(q, 3)})
            else:
                still.append([q, s])
        open_legs = still
        if not open_legs:
            break
    left = sum(q for q, _ in open_legs)
    last = after[-1]['c'] if after else entry
    unreal = left * (last / entry - 1)
    return {
        'realized_pct': round(realized * 100, 2), 'open_frac': round(left, 3),
        'total_pct': round((realized + unreal) * 100, 2), 'closed': left <= 1e-9,
        'ambiguous': ambiguous, 'events': events,
    }


def simulate_exits(bars, entry_idx, entry_price, stop, target_pct=20.0, tier=(6.0, 10.0), partial_frac=0.5):
    """
    ثلاث خطط على الجلسات الفعلية بعد الدخول (من الجلسة التالية):
      full    — بيع المركز كله عند الوقف.
      tiered  — نصف عند −6% ونصف عند −10% (خسارة مخططة 8%).
      partial — بيع النصف عند +target_pct، ثم رفع وقف الباقي إلى سعر الدخول.
    مع الخسارة المخططة لكل خطة إن ضُرب الوقف قبل أي ربح.
    """
    after = bars[entry_idx + 1:]
    e = entry_price
    t1, t2 = e * (1 - tier[0] / 100), e * (1 - tier[1] / 100)
    tgt = e * (1 + target_pct / 100)
    plans = {
        'full': _run_plan(after, e, [(1.0, stop)]),
        'tiered': _run_plan(after, e, [(0.5, t1), (0.5, t2)]),
        'partial': _run_plan(after, e, [(1.0, stop)], partial=(partial_frac, tgt)),
    }
    plans['full']['planned_loss_pct'] = round((stop / e - 1) * 100, 2)
    plans['tiered']['planned_loss_pct'] = round(-(tier[0] + tier[1]) / 2, 2)
    plans['partial']['planned_loss_pct'] = round((stop / e - 1) * 100, 2)
    # أسوأ حالة بعد البيع الجزئي: النصف بربح، والباقي عند سعر الدخول
    plans['partial']['worst_after_partial_pct'] = round(partial_frac * target_pct, 2)
    return {
        'sessions': len(after), 'entry_price': round(e, 2), 'stop': round(stop, 2),
        'tier_prices': [round(t1, 2), round(t2, 2)], 'target_price': round(tgt, 2),
        'target_pct': target_pct, 'plans': plans,
        'assumptions': ['gap_fill_at_open', 'same_bar_stop_first'],
    }


# ═══════════════════════════════════════════════════════════
# مثلث التداول
# ═══════════════════════════════════════════════════════════

def expectancy(win_rate, avg_gain, avg_loss, cost=0.0):
    """
    E = p×G − (1−p)×L − C   (كلها بالمئة، وL موجبة)
    نسبة التعادل قبل التكاليف = L/(G+L)، وبعدها = (L+C)/(G+L).
    """
    p = win_rate / 100
    L = abs(avg_loss)
    G = avg_gain
    if G + L <= 0:
        return None
    return {
        'gross': round(p * G - (1 - p) * L, 3),
        'net': round(p * G - (1 - p) * L - cost, 3),
        'breakeven_gross': round(L / (G + L) * 100, 1),
        'breakeven_net': round((L + cost) / (G + L) * 100, 1),
    }
