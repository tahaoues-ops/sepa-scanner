"""اختبارات محركي المراقبة والخروج ومثلث التداول. شغّلها بـ: python -m pytest tests"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import trade_engine as T


def bars_from(closes, vols=None, gap_open=None):
    vols = vols or [1_000_000] * len(closes)
    out = []
    for i, c in enumerate(closes):
        prev = closes[i - 1] if i else c
        o = gap_open.get(i, prev) if gap_open else prev
        out.append({'t': f'2026-01-{i + 1:03d}', 'o': o, 'h': max(o, c) * 1.005, 'l': min(o, c) * 0.995, 'c': c, 'v': vols[i]})
    return out


BASE = [100 + i * 0.2 for i in range(120)] + [124 + ((i % 6) - 3) * 0.4 for i in range(40)]


def test_find_breakout_prefers_volume():
    cs = BASE + [127, 128, 129]
    vs = [1_000_000] * len(cs); vs[160] = 3_000_000
    bo = T.find_breakout(bars_from(cs, vs))
    assert bo and bo['idx'] == 160 and bo['volume_ok']


def test_monitor_healthy_breakout():
    cs = BASE + [127] + [128 + i for i in range(10)]
    vs = [1_000_000] * len(cs); vs[160] = 3_000_000
    m = T.monitor(bars_from(cs, vs), 160, 127, 125.6, 117.5)
    st = {c['key']: c['status'] for c in m['checks']}
    assert m['status'] == 'healthy' and st['follow_through'] == 'ok' and st['hold_pivot'] == 'ok'


def test_monitor_return_to_base_is_violation():
    cs = BASE + [127, 126, 124, 121, 120, 119]
    m = T.monitor(bars_from(cs), 160, 127, 125.6, 110)
    assert m['status'] == 'exit'
    assert {c['key']: c['status'] for c in m['checks']}['hold_pivot'] == 'bad'


def test_tiered_stop_loses_eight_percent():
    cs = [100] * 60 + [100, 99, 95, 93, 89, 85]
    r = T.simulate_exits(bars_from(cs), 60, 100, 92.5)
    assert r['plans']['tiered']['closed']
    # نصف عند 94 ونصف عند 90، والافتتاح فوق الوقف في الحالتين
    assert abs(r['plans']['tiered']['realized_pct'] - (-8.0)) < 0.01
    assert r['plans']['tiered']['planned_loss_pct'] == -8.0


def test_gap_below_stop_fills_at_open():
    cs = [100] * 60 + [100, 101, 85]
    r = T.simulate_exits(bars_from(cs, gap_open={62: 85}), 60, 100, 92.5)
    assert abs(r['plans']['full']['realized_pct'] - (-15.0)) < 0.01


def test_partial_sale_then_breakeven_stop():
    # مثال الحزمة: دخول 20، بيع النصف عند 24 (+20%)، ثم عودة للدخول
    cs = [20] * 60 + [20, 22, 24.2, 23, 21, 19.9]
    r = T.simulate_exits(bars_from(cs), 60, 20, 16, target_pct=20)
    p = r['plans']['partial']
    assert p['closed'] and p['events'][0]['kind'] == 'partial'
    assert abs(p['realized_pct'] - 10.0) < 0.01          # نصف بربح 20%، ونصف عند التعادل
    assert p['worst_after_partial_pct'] == 10.0


def test_same_bar_target_and_stop_assumes_stop_first():
    cs = [100] * 61
    b = bars_from(cs)
    b.append({'t': 'x', 'o': 100, 'h': 125, 'l': 90, 'c': 100, 'v': 1})
    r = T.simulate_exits(b, 60, 100, 92.5)
    assert r['plans']['partial']['ambiguous'] and r['plans']['partial']['realized_pct'] < 0


def test_expectancy_matches_package_table():
    assert T.expectancy(70, 3, 8)['gross'] == -0.3
    assert T.expectancy(50, 10, 5)['gross'] == 2.5
    assert T.expectancy(40, 15, 5)['gross'] == 3.0
    assert T.expectancy(30, 20, 4)['gross'] == 3.2
    e = T.expectancy(50, 10, 5, cost=0.5)
    assert e['net'] == 2.0 and e['breakeven_gross'] == 33.3 and e['breakeven_net'] == 36.7
