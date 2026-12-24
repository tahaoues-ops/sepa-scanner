"""اختبارات محرك السلاحف. الأرقام المرجعية من أمثلة الفصل الخامس في كتاب كوفل."""
import os, sys, random, math
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import turtle_engine as T


def mk(closes, spread=0.5):
    d = date(2022, 1, 3)
    return [{'t': (d + timedelta(days=i)).isoformat(), 'o': closes[i - 1] if i else c,
             'h': max(c, closes[i - 1] if i else c) + spread, 'l': min(c, closes[i - 1] if i else c) - spread,
             'c': c, 'v': 1_000_000} for i, c in enumerate(closes)]


def walk(seed, n=600, drift=0.0005):
    random.seed(seed)
    p, out = 100.0, []
    for _ in range(n):
        p *= math.exp(random.gauss(drift, 0.018))
        out.append(round(p, 2))
    return mk(out, 0.6)


FLAT = [100 + (i % 4) * 0.5 for i in range(80)]


def test_true_range_uses_previous_close():
    bars = mk([100] * 30)
    bars[25].update({'o': 110, 'h': 111, 'l': 109.5, 'c': 110})    # فجوة: المدى من إغلاق أمس
    s, base = T.prep(bars), T.prep(mk([100] * 30))
    assert abs((s['n'][25] - base['n'][25]) * 20 - (11 - 1)) < 1e-9


def test_book_corn_unit():
    # حساب 100,000 ومخاطرة 2%، وN = ‏0.07$ × 5000 = ‏350$، والوقف 2N = ‏700$.
    # يطبع الكتاب 2.67، لكن 2000 ÷ 700 = ‏2.86
    assert abs(T.unit_shares(100_000, 2, 350) - 2000 / 700) < 1e-9


def test_book_swiss_franc_unit():
    assert int(T.unit_shares(150_000, 1.5, 800)) == 1 and round(T.unit_shares(150_000, 1.5, 800), 1) == 1.4


def test_book_live_cattle_ladder():
    # دخول 74.00 وN=0.80: الإضافة 74.80 والوقف 72.40 ثم 73.20
    rows = T.ladder(74.0, 0.8)
    assert rows[0]['stop'] == 72.4 and rows[1]['price'] == 74.8 and rows[1]['stop'] == 73.2
    assert len(rows) == 5
    # المخاطرة الكلية تبلغ أقصاها 1.5 وحدة، وتصير صفراً عند الخامسة
    assert max(r['risk_r'] for r in rows) == 1.5 and rows[4]['risk_r'] == 0


def test_book_drawdown_rule():
    assert T.drawdown_risk(2, 95, 100) == 2
    assert abs(T.drawdown_risk(2, 89, 100) - 1.6) < 1e-9
    assert abs(T.drawdown_risk(2, 78, 100) - 1.28) < 1e-9
    assert T.drawdown_risk(2, 101, 100) == 2


def test_long_trend_pyramids_to_five_and_exits_on_channel():
    bars = mk(FLAT + [102 + i for i in range(40)] + [141 - 2 * i for i in range(20)])
    p = T.run_system(T.prep(bars), 2, (1,))[0]
    assert len(p['units']) == 5 and p['exit_idx'] is not None
    assert all(b['price'] > a['price'] for a, b in zip(p['units'], p['units'][1:]))
    assert T.result_r(p) > 5


def test_short_mirrors_long():
    up = FLAT + [102 + i for i in range(40)]
    dn = [200 - x for x in up]
    a = T.run_system(T.prep(mk(up)), 2, (1, -1))[-1]
    b = T.run_system(T.prep(mk(dn)), 2, (1, -1))[-1]
    assert (a['dir'], b['dir']) == (1, -1)
    assert abs(a['entry'] + b['entry'] - 200) < 1e-6 and abs(a['stop'] + b['stop'] - 200) < 1e-6


def test_false_breakout_loses_about_one_r():
    bars = mk(FLAT + [102.3, 101, 98, 96, 95, 95])
    p = T.run_system(T.prep(bars), 2, (1,))[0]
    assert p['exit_idx'] is not None and -1.3 < T.result_r(p) < -0.5


def test_gap_through_stop_fills_at_open():
    bars = mk(FLAT + [102.3, 102.4, 102.4])
    bars[-1].update({'o': 80, 'h': 81, 'l': 79, 'c': 80})
    p = T.run_system(T.prep(bars), 2, (1,))[0]
    assert p['exit'] == 80 and T.result_r(p) < -1


def test_filter_skips_after_winner_and_falls_back_to_55():
    bars = [b for seed in range(6) for b in [walk(seed)]]
    skipped = fallback = 0
    for b in bars:
        s = T.prep(b)
        theo = T.theoretical_s1(s)
        for p in T.run_system(s, 1, (1, -1), theo=theo):
            i = p['entry_idx']
            won = T.last_signal_won(theo[i], i, p['entry'])
            if p['managed'] == 1:
                assert not won                       # لا دخول 20 يوماً بعد إشارة رابحة
            else:
                fallback += 1
                k = 'hi55' if p['dir'] > 0 else 'lo55'
                assert p['dir'] * (p['entry'] - s[k][i]) >= 0
        skipped += len(T.run_system(s, 1, (1, -1), use_filter=False))
    assert fallback > 0 and skipped > 0


def test_no_lookahead():
    bars = walk(3)
    cut = 400
    full, part = T.prep(bars), T.prep(bars[:cut])
    a = [(p['entry_idx'], p['entry'], p['exit_idx']) for p in T.run_system(full, 1) if p['exit_idx'] and p['exit_idx'] < cut]
    b = [(p['entry_idx'], p['entry'], p['exit_idx']) for p in T.run_system(part, 1) if p['exit_idx']]
    assert a == b and a


def test_analyze_status_and_levels():
    sig = T.analyze('X', mk(FLAT + [102.6]))
    assert sig['status'] == 'signal' and sig['system'] == 2 and sig['dir'] == 1
    assert abs(sig['stop'] - (sig['cur'] - 2 * sig['n'])) < 0.01
    near = T.analyze('X', mk(FLAT + [101]))
    assert near['status'] == 'near' and near['pivot'] > near['cur'] and near['entry'] == near['pivot']
    tr = T.analyze('X', mk(FLAT + [102 + i for i in range(10)]))
    assert tr['status'] == 'trend' and tr['fc_level'] > tr['cur'] and tr['s2']['open']['units']
    down = mk(FLAT + [98 - i for i in range(10)])
    assert T.analyze('X', down)['dir'] == 1 and T.analyze('X', down, allow_short=True)['dir'] == -1


def test_monitor_position_and_signal():
    bars = mk(FLAT + [102 + i for i in range(10)])
    m = T.monitor(bars)
    assert m['source'] == 'signal' and m['monitor']['status'] == 'hold' and set(m['plans']) == {'exit10', 'exit20', 'single'}
    d = bars[82]['t']
    m = T.monitor(bars, date=d, entry=104, units=[{'price': 104, 'n': 1.5}], n0=1.5, last_date=d)
    assert m['monitor']['stop'] == 101 and m['monitor']['status'] == 'add' and m['monitor']['next_add'] == 105.5
    fall = mk(FLAT + [102, 103, 104, 99, 98, 97, 96])
    m = T.monitor(fall, date=d, entry=104, units=[{'price': 104, 'n': 1.5}], n0=1.5, last_date=d)
    assert m['monitor']['status'] == 'exit' and m['monitor']['stop_hit']


def test_reference_class_monotone_in_distance():
    data = {str(k): walk(k, 700) for k in range(12)}
    rows = T.reference_class(data, length=55, direction=1, horizon=20,
                             check=lambda c, h, v, lv, av: any(x > lv for x in h))
    rates = [r['rate'] for r in rows if r['total'] >= 20]
    assert len(rates) >= 3 and rates == sorted(rates, reverse=True)
    dn = T.reference_class(data, length=55, direction=-1, horizon=20,
                           check=lambda c, h, v, lv, av: any(x > lv for x in h))
    assert all(0 <= r['rate'] <= 100 for r in dn if r['total'])


def test_backtest_report_shape_and_accounting():
    uni = {f'S{k}': walk(k, 900) for k in range(12)}
    r = T.run_backtest(uni, {'short': True})
    assert r['events'] > 50 and set(r['comparison']) == set(T.VARIANTS)
    assert set(r['portfolio']) == {'s1', 's2', 'both', 'hold'} and r['sides']
    assert 'survivorship_bias' in r['warnings']
    assert all(t['system'] in (1, 2) for t in r['top_trades'])
    # لا تكاليف ولا قيود ووحدة واحدة: عائد المحفظة يطابق مجموع الأرباح بالدولار
    one = {'S1': walk(1, 900)}
    s = T.prep(one['S1'])
    run = [('S1', p) for p in T.run_system(s, 2, (1, -1), max_units=1)]
    port = T.simulate_portfolio(one, {'S1': s}, [(1.0, run)], {**T.DEFAULT_CFG, 'cost': 0, 'leverage': 99})
    eq = peak = 1.0
    for _, p in run:
        q = T.unit_shares(eq, 2, p['units'][0]['n'])      # تقريب: رأس المال عند الدخول
        px = p['exit'] if p['exit'] is not None else s['c'][-1]
        eq += p['dir'] * q * (px - p['entry'])
    assert abs(port['total_pct'] - (eq - 1) * 100) < 12
