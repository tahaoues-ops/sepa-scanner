import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import compare_engine as C


def bars(rows):
    return [{'t': t, 'c': c, 'h': c * 1.01, 'l': c * .99, 'div': 0, 'split': 0, **(x[0] if x else {})} for t, c, *x in rows]


D = ['2026-01-02', '2026-01-05', '2026-01-06', '2026-01-07', '2026-01-08']
SPY = bars(zip(D, [100, 100, 101, 102, 110]))


def stock(sym='X', price=50, shares=10, day=D[1], exit=None, dir=1):
    return {'kind': 'stock', 'sym': sym, 'dir': dir, 'lots': [{'price': price, 'shares': shares, 'date': day}], 'exit': exit}


def run(trades, prices=None, start=D[1], after=False, spy=SPY, cap=1000, vix=()):
    return C.compare(cap, start, after, trades, spy, prices or {}, vix)


def test_idle_cash_counts():
    # نصف المال في سهم صعد 10%: الحساب كله +5%، لا +10%
    r = run([stock()], {'X': bars(zip(D, [50, 50, 50, 50, 55]))})
    assert r['you']['pct'] == 5.0 and r['index']['pct'] == 10.0
    assert 49 < r['used'] < 53


def test_both_start_equal_on_last_close_before_start():
    r = run([stock()], {'X': bars(zip(D, [50, 50, 50, 50, 55]))})
    assert r['points'][0] == [D[0], 1000, 1000]
    assert run([], start=D[1], after=True)['from'] == D[1]
    assert run([], start='2026-01-04')['from'] == D[0]     # عطلة


def test_closed_trade_uses_logged_price_and_stops_moving():
    r = run([stock(exit={'price': 60, 'date': D[2]})], {'X': bars(zip(D, [50, 50, 58, 20, 10]))})
    assert [p[1] for p in r['points']] == [1000, 1000, 1100, 1100, 1100]


def test_later_lot_counts_only_from_its_day():
    t = stock()
    t['lots'].append({'price': 52, 'shares': 10, 'date': D[3]})
    r = run([t], {'X': bars(zip(D, [50, 50, 51, 52, 55]))})
    assert [p[1] for p in r['points']] == [1000, 1000, 1010, 1020, 1080]


def test_short_gains_when_price_falls():
    assert run([stock(dir=-1)], {'X': bars(zip(D, [50, 50, 50, 50, 45]))})['you']['value'] == 1050


def test_split_does_not_look_like_a_crash():
    # تجزئة 2 مقابل 1 في اليوم الرابع: ياهو يعدّل الأسعار السابقة
    px = {'X': bars([(D[0], 25), (D[1], 25), (D[2], 25), (D[3], 25, {'split': 2}), (D[4], 26)])}
    assert run([stock()], px)['you']['value'] == 1020
    assert run([stock()], px)['odd'] == []
    # البيع بعد التجزئة بالسعر الجديد
    assert run([stock(exit={'price': 26, 'date': D[4]})], px)['you']['value'] == 1020
    # البيع قبل التجزئة بالسعر القديم
    assert run([stock(exit={'price': 52, 'date': D[2]})], px)['you']['value'] == 1020


def test_dividends_on_both_sides():
    px = {'X': bars([(D[0], 50), (D[1], 50, {'div': 9}), (D[2], 49, {'div': 1}), (D[3], 49), (D[4], 49)])}
    r = run([stock()], px, spy=bars([(D[0], 100), (D[1], 99, {'div': 1})] + [(d, 99) for d in D[2:]]))
    assert r['you']['value'] == 1000                       # توزيع يوم الشراء ليس له، والتالي له
    assert r['index']['pct'] == 0.0


def test_trade_after_last_session_and_missing_prices():
    r = run([stock('Y', day='2026-01-10')], {})
    assert r['to'] == '2026-01-10' and r['you']['value'] == 1000 and r['missing'] == ['Y']


def test_logged_price_the_market_never_reached():
    px = {'X': bars(zip(D, [50, 50, 50, 50, 50]))}
    assert run([stock(price=60)], px)['odd'] == ['X']
    assert run([stock(price=50.8)], px)['odd'] == []
    assert run([stock(day='2026-01-04')], px)['odd'] == []


def put(**k):
    return {'kind': 'put', 'sym': 'SPY', 'dir': 1, 'lots': [{'price': 1, 'shares': 2, 'date': D[1]}], 'exit': None,
            'strike': 105, 'expiry': '2026-03-20', **k}


def test_put_uses_live_quote_at_the_end():
    r = run([put(quote=2.5)], vix=bars(zip(D, [20] * 5)))
    assert r['you']['value'] == 1000 + 1.5 * 200


def test_expired_put_is_worth_what_it_was_at_expiry():
    # عند الاستحقاق كان SPY على 102، فالعقد يساوي 3. وصعوده بعد ذلك لا يغيّر شيئاً
    r = run([put(expiry=D[3])], vix=bars(zip(D, [20] * 5)))
    assert r['points'][-1][1] == 1000 + 2 * 200


def long_run(n, edge, trades):
    from datetime import date, timedelta
    days = [(date(2024, 1, 1) + timedelta(days=i)).isoformat() for i in range(n)]
    spy = bars([(d, 100) for d in days])
    px = [50 * (1 + edge * i + (.02 if i % 2 else 0)) for i in range(n)]
    tr = [stock(day=days[1], price=px[1], shares=.1) for _ in range(trades)]
    return C.compare(1000, days[1], False, tr, spy, {'X': bars(zip(days, px))})


def test_verdict_needs_time_and_trades():
    assert run([])['state'] == 'early'
    assert C.compare(1000, D[4], True, [], SPY, {})['state'] == 'wait'
    assert long_run(400, .01, 5)['state'] == 'early'
    assert long_run(100, .01, 40)['state'] == 'early'
    assert long_run(400, 0, 40)['state'] == 'luck'
    assert long_run(400, .01, 40)['state'] == 'clear'


def test_max_drop():
    assert run([], spy=bars(zip(D, [100, 120, 90, 100, 130])))['index']['drop'] == -25.0


@pytest.mark.parametrize('bad', [
    {}, {'trades': 5}, {'capital': 0, 'start': D[0], 'trades': []}, {'capital': 'nan', 'start': D[0], 'trades': []},
    {'capital': 1000, 'start': 'x', 'trades': []},
    {'capital': 1000, 'start': D[0], 'trades': [{'sym': '<b>', 'lots': [{'price': 1, 'shares': 1, 'date': D[0]}]}]},
    {'capital': 1000, 'start': D[0], 'trades': [{'sym': 'X', 'lots': []}]},
    {'capital': 1000, 'start': D[0], 'trades': [None]},
])
def test_parse_rejects_bad_input(bad):
    with pytest.raises(ValueError):
        C.parse(bad)
