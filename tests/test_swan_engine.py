"""اختبارات محرك البجعات السوداء. الأرقام المرجعية من مثال The Felder Report (أغسطس 2016)."""
import math
import os
import random
import sys
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import swan_engine as S


def quarters(vals, start=1950):
    ts = [f'{start + i // 4}-{i % 4 * 3 + 1:02d}-01' for i in range(len(vals))]
    return dict(zip(ts, vals)), {t: 1.0 for t in ts}


def bars(closes, start=date(2000, 1, 3), vol=1e6):
    out, d = [], start
    for c in closes:
        while d.weekday() > 4:
            d += timedelta(days=1)
        out.append({'t': d.isoformat(), 'o': c, 'h': c, 'l': c, 'c': c, 'v': vol})
        d += timedelta(days=1)
    return out


def walk(n=2600, seed=3, vol=.01):
    random.seed(seed)
    p, out = 100.0, []
    for _ in range(n):
        p *= math.exp(random.gauss(.0004, vol))
        out.append(p)
    return out


# ── مقياس التشوّه ──
def test_ms_index_divides_by_running_geometric_mean():
    ms = S.ms_index(*quarters([1.0, 4.0] * 20 + [2.0]))
    assert ms['rows'][1]['ms'] == 2.0                       # 4 ÷ متوسط 1 و4 الهندسي
    assert abs(ms['last']['ms'] - 1) < .001


def test_ms_index_has_no_look_ahead():
    v = [1 + .3 * math.sin(i / 5) for i in range(120)]
    short, long = S.ms_index(*quarters(v[:80])), S.ms_index(*quarters(v[:80] + [9.0] * 40))
    assert short['rows'] == long['rows'][:80]


def test_hedge_only_in_top_quartile():
    up = S.ms_index(*quarters([1.0 + i / 100 for i in range(60)]))
    down = S.ms_index(*quarters([2.0 - i / 100 for i in range(60)]))
    assert up['hedge'] and up['last']['quartile'] == 4
    assert not down['hedge'] and down['last']['quartile'] == 1


def test_short_series_is_refused():
    assert S.ms_index(*quarters([1.0] * 39)) is None


def test_quartile_known_waits_for_publication():
    ms = S.ms_index(*quarters([1.0] * 39 + [5.0]))          # آخر ربع يبدأ 1959-10-01
    assert ms['last']['quartile'] == 4
    end = date(1959, 10, 1) + timedelta(days=92)
    assert S.quartile_known(ms, end.isoformat()) == ms['rows'][-2]['quartile']
    assert S.quartile_known(ms, (end + timedelta(days=75)).isoformat()) == 4


# ── عقود البيع ──
def test_felder_contract_after_twenty_percent_fall():
    # SPY عند 219.4، وتنفيذ 155، وبقي 35 يوماً بتقلب 55%. حسب فيلدر 3.28، وحسابنا أعلى قليلاً.
    assert 3.0 < S.bs_put(219.4 * .8, 155, 35 / 365, .55) < 4.0


def test_felder_contract_counts():
    assert int(100_000 * .5 / 100 / 9) == 55                # ميزانية 500 دولار وعقد بتسعة
    assert math.ceil(20_000 / 328.10) == 61                 # ما يعوّض هبوط 20%


def test_put_call_parity_and_expiry():
    assert S.bs_put(80, 100, 0, .3) == 20
    assert S.bs_put(120, 100, 0, .3) == 0
    assert S.bs_put(100, 90, .2, .4) < S.bs_put(100, 95, .2, .4) < S.bs_put(100, 95, .2, .5)


def test_implied_vol_round_trip():
    assert abs(S.implied_vol(S.bs_put(600, 420, .17, .4), 600, 420, .17) - .4) < 1e-3
    assert S.implied_vol(.5, 80, 100, .2) is None           # أقل من قيمته الذاتية


def test_pick_put_prefers_live_ask_near_target():
    rows = [{'strike': 70, 'ask': 0, 'last': .2}, {'strike': 71, 'ask': .3, 'last': .2}, {'strike': 72, 'ask': .4, 'last': 1}, {'strike': 90, 'ask': 2}]
    p = S.pick_put(rows, 100)
    assert (p['strike'], p['quote'], p['price']) == (71, 'ask', .3)
    assert S.pick_put(rows[:1], 100)['quote'] == 'last'
    assert S.pick_put(rows[3:], 100) is None


def test_hedge_quote_falls_back_to_model():
    q = S.hedge_quote(600, None, None, '2026-12-25')
    assert q['quote'] == 'model' and q['strike'] == 420 and q['expiry'] == '2027-02-24' and q['price'] > 0


def test_scenarios_pay_only_in_a_crash():
    v = {x['move']: x for x in S.scenarios(S.hedge_quote(600, None, None, '2026-12-25'), 600, '2026-12-25')}
    assert v[0]['mult'] < .3 and v[-20]['mult'] > 3
    assert v[-20]['iv'] == 55
    assert v[5]['value'] <= v[0]['value'] < v[-10]['value'] < v[-20]['value'] < v[-30]['value'] < v[-40]['value']


# ── الشركات ──
def books(ebit=150, equity=120, debt=30, cash=40, intangibles=10, shares=10, years=2):
    n = [None] * years
    return {'years': [2025 - i for i in range(years)], 'ebit': [ebit] * years, 'equity': [equity] * years, 'debt': [debt] * years,
            'preferred': n, 'minority': n, 'cash': [cash] * years, 'intangibles': [intangibles] * years, 'shares': shares}


def test_roic_and_faustmann():
    c = S.company(books(), 55)
    assert c['ic'] == 100 and c['roic'] == 150              # 120 + 30 − 40 − 10
    h = c['history'][0]
    assert c['net_worth'] == h['ic'] + h['cash'] - h['debt'] == 110
    assert c['faustmann'] == 5                              # 550 ÷ 110


def test_unmeasurable_companies_say_why():
    assert S.company(None, 10)['why'] == 'nodata'
    assert S.company(books(cash=200), 10)['why'] == 'ic'
    assert S.company(books(cash=200, ebit=-5), 10)['why'] == 'loss'
    assert S.company(books(equity=5, debt=100, cash=0), 10)['why'] == 'networth'
    assert S.analyze('JPM', bars([50] * 40), books())['why'] == 'bank'


def item(sym, f, ebit=150, vol=1e6):
    return S.analyze(sym, bars([55] * 40, vol=vol), books(ebit=ebit, shares=10 * f))


def test_rank_takes_cheapest_quarter_of_high_roic():
    items = [item(f'S{i}', i) for i in range(1, 9)] + [item('NEAR', .1, ebit=60), item('LOW', .1, ebit=10), item('THIN', .1, vol=10)]
    r = {d['sym']: d for d in S.rank(items)}
    assert [s for s, d in r.items() if d['status'] == 'pick'] == ['S1', 'S2']
    assert r['S3']['status'] == 'pricey' and r['S3']['rank'] == 3 and r['S3']['peers'] == 8
    assert r['NEAR']['status'] == 'near' and r['LOW']['status'] == 'low'
    assert r['THIN']['status'] == 'pricey' and r['THIN']['rank'] is None       # رخيص لكن تداوله قليل


def test_place_agrees_with_rank():
    items = [item(f'S{i}', i) for i in range(1, 9)]
    ranked = {d['sym']: (d['status'], d['rank'], d['peers'], d['cut']) for d in S.rank(items)}
    ratios = {f'S{i}': item(f'S{i}', i)['faustmann'] for i in range(1, 9)}
    for i in range(1, 9):
        s = f'S{i}'
        d = S.place(item(s, i), [v for k, v in ratios.items() if k != s])
        assert (d['status'], d['rank'], d['peers'], d['cut']) == ranked[s]
    assert S.place(item('X', 1), [1, 2])['status'] == 'unranked'


# ── التنبؤ والاختبار التاريخي ──
def test_drop_base_rate():
    flat, touch = bars([100] * 300), lambda c, l, lv: min(l) <= lv
    assert S.drop_base_rate(flat, .9, 20, touch)['rate'] == 0
    assert S.drop_base_rate(bars([100 * .99 ** i for i in range(300)]), .9, 20, touch)['rate'] == 100


def run(closes, vix=16.0, **cfg):
    b = bars(closes)
    return S.run_backtest(b, [{**x, 'c': vix} for x in b], ms=None, cfg=cfg)


def test_backtest_calm_market_costs_the_premium():
    r = run(walk(vol=.004))
    a = r['results']['always']
    assert a['cagr'] < a['spy']['cagr'] and r['put_loss_months'] == 100
    assert 'q4' not in r['results'] and 'no_q' in r['warnings']


def test_backtest_sudden_crash_pays():
    c = walk(vol=.004)
    c = c[:1300] + [x * .65 for x in c[1300:]]              # هبوط 35% في جلسة واحدة
    b = bars(c)
    vix = [{**x, 'c': 60.0 if 1300 <= i < 1330 else 16.0} for i, x in enumerate(b)]
    r = S.run_backtest(b, vix)
    assert r['worst'][0]['mix'] > r['worst'][0]['spy'] and r['worst'][0]['put'] > 10


def test_backtest_refuses_missing_data():
    assert S.run_backtest(None, None)['error'] == 'no_data'
    assert S.run_backtest(bars([100] * 100), bars([15] * 100))['error'] == 'no_data'


def test_book_test_uses_only_known_quartiles():
    ms = S.ms_index(*quarters([1 + i / 100 for i in range(120)], start=1980))
    r = S.book_test(bars(walk(4000)), ms)
    assert [q['quartile'] for q in r['quartiles']] == [4]


def test_stored_q_ratio_file():
    import csv
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'q_ratio.csv')
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    ms = S.ms_index(*({r['quarter']: float(r[k]) for r in rows} for k in ('NCBEILQ027S', 'TNWMVBSNNCB')))
    assert ms['since'].startswith('1945') and ms['n'] == len(rows)
    q = {r['t'][:7]: r['quartile'] for r in ms['rows']}
    assert q['2000-01'] == 4 and q['1982-04'] == 1


# ── الغلاء وعلامات الضعف ──
def risk_inputs(years=12, start=1990, q=lambda i: 1.0, spread=lambda i: 1.0, credit=lambda i: 2.0, price=lambda i: 100.0):
    """سلاسل شهرية وفصلية، ومؤشر يومي سعره يتبع رقم الشهر."""
    months = [f'{start + i // 12}-{i % 12 + 1:02d}-01' for i in range(years * 12)]
    qs = months[::3]
    eq, one = {t: q(i) * 1000 for i, t in enumerate(qs)}, {t: 1000.0 for t in qs}
    n = {m: i for i, m in enumerate(months)}
    days, d = [], date(start, 1, 1)
    while d < date(start + years, 1, 1):
        if d.weekday() < 5:
            days.append(d.isoformat())
        d += timedelta(days=1)
    index = [{'t': t, 'c': price(n[t[:7] + '-01'])} for t in days]
    return dict(equity=eq, networth=one, gdp={t: 1.0 for t in qs}, cape={m: q(i // 3) * 15 for m, i in n.items()},
                gs10={m: 5.0 for m in months}, tb3={m: 5.0 - spread(i) for m, i in n.items()}, baa={m: 5.0 + credit(i) for m, i in n.items()}, index=index)


def on(r, group):
    return {x['k'] for x in r[group] if x['on']}


def test_risk_levels():
    up, down = lambda i: 1 + i / 100, lambda i: 2 - i / 200
    r = S.risk_gauges(**risk_inputs(q=up, price=lambda i: 100 + i))
    assert r['level'] == 'dear' and on(r, 'dear') == {'buffett', 'cape', 'tobin'} and not on(r, 'weak')
    r = S.risk_gauges(**risk_inputs(q=up, price=lambda i: 300 - i, credit=lambda i: 2.0 if i < 140 else 2.6))
    assert r['level'] == 'high' and on(r, 'weak') == {'credit', 'trend'}
    r = S.risk_gauges(**risk_inputs(q=down, price=lambda i: 300 - i, spread=lambda i: -.1 if i == 136 else 1.0))
    assert r['level'] == 'weak' and on(r, 'weak') == {'curve', 'trend'}
    assert S.risk_gauges(**risk_inputs(q=down, price=lambda i: 100 + i))['level'] == 'calm'


def test_one_sign_is_not_weakness():
    r = S.risk_gauges(**risk_inputs(q=lambda i: 1 + i / 100, price=lambda i: 300 - i))
    assert on(r, 'weak') == {'trend'} and r['level'] == 'dear'


def test_curve_sign_expires_after_a_year():
    r = S.risk_gauges(**risk_inputs(spread=lambda i: -.1 if i == 131 else 1.0))
    assert 'curve' not in on(r, 'weak')
    assert 'curve' in on(S.risk_gauges(**risk_inputs(spread=lambda i: -.1 if i == 132 else 1.0)), 'weak')


def test_quarterly_gauges_wait_for_publication():
    r = S.risk_gauges(**risk_inputs(q=lambda i: 1 + i / 100))
    assert {x['k']: x['t'] for x in r['dear']} == {'buffett': '2001-07-01', 'tobin': '2001-07-01', 'cape': '2001-12-01'}


def test_history_counts_one_crash_once():
    r = S.risk_gauges(**risk_inputs(price=lambda i: 100.0 if i < 60 else 70.0))
    assert r['all']['crashes'] == 1
    assert r['all']['drop20'] == round(12 / r['all']['months'] * 100, 1)
    assert sum(x['months'] for x in r['history']) == r['all']['months']


def test_risk_needs_every_series():
    assert S.risk_gauges(**{**risk_inputs(), 'cape': {}}) is None
