"""اختبارات محرك الاختبار التاريخي. شغّلها بـ: python -m pytest tests"""
import os, sys, random, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backtest_engine as B
from datetime import date, timedelta


def mk(closes, vols=None, opens=None):
    d = date(2020, 1, 1); out = []
    vols = vols or [1_000_000] * len(closes)
    for i, c in enumerate(closes):
        o = opens[i] if opens and i in opens else (closes[i - 1] if i else c)
        out.append({'t': (d + timedelta(days=i)).isoformat(), 'o': o, 'h': max(o, c) * 1.002,
                    'l': min(o, c) * 0.998, 'c': c, 'v': vols[i]})
    return out


def trend_with_breakout(after):
    cs = [50 + i * 0.25 for i in range(240)] + [110 + ((i % 6) - 3) * 0.3 for i in range(40)] + [112] + after
    vs = [1_000_000] * len(cs); vs[280] = 3_000_000
    return cs, vs


def test_event_detected_and_no_lookahead():
    cs, vs = trend_with_breakout([113 + i for i in range(25)])
    ev1 = B.detect_events('X', mk(cs, vs))
    # تغيير المستقبل بعد يوم الاختراق لا يغيّر الحدث ولا خصائصه
    cs2, vs2 = trend_with_breakout([100 - i for i in range(25)])
    ev2 = B.detect_events('X', mk(cs2, vs2))
    assert ev1 and ev2 and ev1[0]['idx'] == ev2[0]['idx'] == 280
    strip = lambda e: {k: v for k, v in e.items()}
    assert strip(ev1[0]) == strip(ev2[0])


def test_incomplete_event_is_dropped():
    cs, vs = trend_with_breakout([113, 114, 115])   # أقل من 20 جلسة بعد الاختراق
    assert B.detect_events('X', mk(cs, vs)) == []


def test_fixed_target_before_stop():
    cs, vs = trend_with_breakout([113 + i for i in range(25)])
    bars = mk(cs, vs); ev = B.detect_events('X', bars)[0]
    r = B.simulate(bars, ev, B.RULES['fixed'], 5, 10, 20)
    assert r['success'] and abs(r['ret'] - 10.0) < 0.6


def test_gap_below_stop_fills_at_open():
    cs, vs = trend_with_breakout([100] + [100] * 24)
    bars = mk(cs, vs, opens={281: 100}); ev = B.detect_events('X', bars)[0]
    r = B.simulate(bars, ev, B.RULES['fixed'], 5, 10, 20)
    assert abs(r['ret'] - (100 / 112 - 1) * 100) < 0.01 and not r['success']


def test_same_bar_ambiguity_assumes_stop():
    cs, vs = trend_with_breakout([112] * 25)
    bars = mk(cs, vs); ev = B.detect_events('X', bars)[0]
    bars[281].update({'h': 130, 'l': 100})
    r = B.simulate(bars, ev, B.RULES['fixed'], 5, 10, 20)
    assert r['ambiguous'] and not r['success'] and r['ret'] < 0


def test_tiered_stop_eight_percent():
    cs, vs = trend_with_breakout([110, 106, 104, 100, 99] + [99] * 20)
    bars = mk(cs, vs); ev = B.detect_events('X', bars)[0]
    r = B.simulate(bars, ev, B.RULES['tiered'], 5, 10, 20)
    assert abs(r['ret'] - (-8.0)) < 0.01


def test_wilson_and_brier():
    lo, hi = B.wilson(50, 100)
    assert lo == 40.4 and hi == 59.6
    assert B.brier([0.5, 0.5], [1, 0]) == 0.25
    assert B.brier([1, 0], [1, 0]) == 0


def test_walk_forward_uses_only_past_for_training():
    random.seed(1)
    uni = {}
    for s in range(40):
        p = 50; cs = []; vs = []
        for i in range(1200):
            r = random.gauss(0.0008, 0.02); p *= math.exp(r)
            cs.append(round(p, 2)); vs.append(int(1e6 * (1 + (6 * r / 0.02 if r > 0.02 else 0))))
        uni[f'S{s}'] = mk(cs, vs)
    res = B.run_backtest(uni)
    assert res['events'] > 50 and res['walk_forward']['folds']
    for f in res['walk_forward']['folds']:
        assert f['train'][1] == f['test'][0] and f['train'][0] < f['train'][1] < f['test'][1]
    assert all(c['requires_approval'] for c in res['candidates'])
    assert 'survivorship_bias' in res['warnings']


def test_training_labels_resolve_before_test_starts():
    """التنقية: كل صفقة تدريب تُعرف نتيجتها قبل بداية فترة الاختبار."""
    random.seed(2)
    uni = {}
    for s in range(30):
        p = 50; cs = []; vs = []
        for i in range(1000):
            r = random.gauss(0.0008, 0.02); p *= math.exp(r)
            cs.append(round(p, 2)); vs.append(int(1e6 * (1 + (6 * r / 0.02 if r > 0.02 else 0))))
        uni[f'S{s}'] = mk(cs, vs)
    evs = [e for sym, b in uni.items() for e in B.detect_events(sym, b)]
    assert evs and all(e['label_end'] > e['date'] for e in evs)
    res = B.run_backtest(uni)
    last = max(e['date'] for e in evs)
    for f in res['walk_forward']['folds']:
        n_purged = sum(1 for e in evs if f['train'][0] <= e['date'] < f['train'][1] and e['label_end'] < f['train'][1])
        assert f['n_train'] == n_purged
        assert f['test'][1] <= last


def _trail_bars(path, start=100.0):
    """220 جلسة هادئة ثم مسار الأسعار المعطى (افتتاح = إغلاق سابق)."""
    cs = [start] * 220 + list(path)
    bars = []
    for i, c in enumerate(cs):
        o = cs[i - 1] if i else c
        bars.append({'t': f'2024-{1 + i // 28 % 12:02d}-{1 + i % 28:02d}', 'o': o, 'h': max(o, c) * 1.001,
                     'l': min(o, c) * 0.999, 'c': c, 'v': 1e6})
    return bars


def test_trail_pct_lets_winner_run_past_fixed_target():
    path = [100 + 2 * k for k in range(1, 41)] + [180 - 3 * k for k in range(1, 20)]
    bars = _trail_bars(path)
    ev = {'idx': 219, 'entry': 100.0, 'pivot': 100.0}
    fixed = B.simulate(bars, ev, B.RULES['fixed'], 5, 10, 20)
    tr = B.simulate_trail(bars, ev, B.RULES['trail_pct'], 5, 10, 120, 10)
    assert round(fixed['ret']) == 10
    assert tr['ret'] > 50          # خرج بعد تراجع 10% من القمة 180
    assert not tr['open_end']


def test_trail_initial_stop_and_gap():
    bars = _trail_bars([99, 98, 90])
    bars[-1]['o'] = 92             # فجوة تحت الوقف الأولي 95: البيع بالافتتاح
    ev = {'idx': 219, 'entry': 100.0, 'pivot': 100.0}
    tr = B.simulate_trail(bars, ev, B.RULES['be_trail'], 5, 10, 120, 10)
    assert tr['ret'] == -8.0 and tr['days'] == 3


def test_breakeven_then_trail():
    path = [103, 106, 104, 101, 99.5]   # بلغ +6% ثم عاد تحت سعر الدخول
    bars = _trail_bars(path)
    ev = {'idx': 219, 'entry': 100.0, 'pivot': 100.0}
    tr = B.simulate_trail(bars, ev, B.RULES['be_trail'], 5, 10, 120, 10)
    assert tr['ret'] == 0.0 and tr['days'] == 5


def test_ma50_exit_and_open_end():
    path = [101, 102, 103, 95]          # إغلاق تحت متوسط 50 (نحو 100)
    bars = _trail_bars(path)
    ev = {'idx': 219, 'entry': 100.0, 'pivot': 100.0}
    tr = B.simulate_trail(bars, ev, B.RULES['trail_ma50'], 10, 10, 120, 10)
    assert tr['ret'] == -5.0 and tr['days'] == 4
    bars2 = _trail_bars([101, 102, 103])
    tr2 = B.simulate_trail(bars2, ev, B.RULES['trail_pct'], 5, 10, 120, 10)
    assert tr2['open_end'] and tr2['ret'] == 3.0
