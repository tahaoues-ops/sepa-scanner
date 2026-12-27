"""
طبقة البيانات: جلب من yfinance مع تخزين مؤقت في الذاكرة.
- جلب جماعي (yf.download) بدل سهم سهم، فالمسح أسرع بكثير.
- كون RS واسع من أسهم S&P 500 من كل القطاعات (لا القادة فقط)،
  حتى يكون الترتيب المئوي قريباً من فكرة IBD.
"""

import csv
import os
import threading
import time
from datetime import date
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests
import yfinance as yf

import sepa_engine as E
import swan_engine as SW

BENCH = 'SPY'

# كون RS: عيّنة واسعة من S&P 500 تغطي كل القطاعات، فيها الأقوياء والضعفاء
RS_UNIVERSE = sorted(set("""
AAPL MSFT NVDA AMZN META GOOGL TSLA BRK-B AVGO JPM V MA UNH XOM LLY JNJ PG HD MRK ABBV CVX WMT BAC
PEP KO COST MCD TMO CSCO ACN ABT NKE QCOM TXN NEE CRM AMD INTC AMGN HON RTX T VZ INTU IBM ORCL GS
MDT CAT DE UPS ADBE SPGI CB MO DUK SO ZTS GILD BKNG AXP CI AON MMC BDX ISRG SYK PLD CRWD AXON PWR
DECK LULU UBER ABNB NOW PANW FTNT WDAY CPRT ODFL MNST MU LRCX KLAC SNPS CDNS MRVL ADI AMAT
PFE BMY CVS ELV HUM MCK CAH REGN VRTX BIIB DHR IQV A MTD IDXX EW BSX ZBH BAX HCA
WFC C MS SCHW BLK PNC USB TFC COF ICE CME MCO AIG MET PRU TRV ALL PGR AFL HIG
LIN APD SHW ECL NEM FCX DOW DD NUE VMC MLM IP PKG BALL
GE LMT NOC GD BA MMM EMR ETN ITW PH ROK CMI PCAR FDX CSX NSC UNP WM RSG URI FAST GWW
LOW TGT TJX ROST DG DLTR SBUX CMG YUM DRI MAR HLT RCL CCL F GM EBAY ORLY AZO BBY
PM KHC GIS K HSY MDLZ CL KMB CLX CHD SYY KR STZ TAP KDP
COP EOG OXY SLB HAL MPC PSX VLO KMI WMB OKE DVN FANG HES APA
D AEP EXC SRE XEL ED PEG WEC ES EIX PCG AWK
AMT CCI EQIX PSA O SPG WELL DLR AVB EQR VTR ARE
NFLX DIS CMCSA CHTR TMUS EA TTWO WBD PARA OMC
HPQ HPE DELL ANET APH TEL GLW STX WDC NTAP KEYS ZBRA FFIV AKAM JNPR ENPH FSLR
PYPL FIS FISV GPN ADP PAYX CTAS VRSK EFX
""".split()))

_cache = {}
_lock = threading.Lock()


def _cached(key, ttl, fn):
    now = time.time()
    with _lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
    val = fn()
    if val is not None:
        with _lock:
            _cache[key] = (now, val)
    return val


def _df_to_bars(df):
    if df is None or df.empty:
        return None
    df = df.dropna(subset=['Close'])
    if len(df) < 30:
        return None
    bars = []
    for idx, row in df.iterrows():
        bars.append({
            't': idx.strftime('%Y-%m-%d'),
            'o': round(float(row['Open']), 2), 'h': round(float(row['High']), 2),
            'l': round(float(row['Low']), 2), 'c': round(float(row['Close']), 2),
            'v': int(row['Volume']) if not pd.isna(row['Volume']) else 0,
        })
    return bars


def history(sym, period='2y'):
    """بيانات يومية معدّلة. سنتان حتى نقيس صعود MA200 لأربعة أشهر."""
    def load():
        try:
            df = yf.Ticker(sym).history(period=period, interval='1d', auto_adjust=True)
            return _df_to_bars(df)
        except Exception as e:
            print(f'خطأ في جلب {sym}: {e}')
            return None
    return _cached(('h', sym, period), 900, load)


def history_many(tickers, period='2y'):
    """جلب جماعي. يُرجع {sym: bars}. ما فشل يُعاد جلبه منفرداً."""
    out, missing = {}, []
    with _lock:
        for t in tickers:
            hit = _cache.get(('h', t, period))
            if hit and time.time() - hit[0] < 900:
                out[t] = hit[1]
            else:
                missing.append(t)
    if missing:
        try:
            df = yf.download(missing, period=period, interval='1d', auto_adjust=True,
                             group_by='ticker', threads=True, progress=False)
            for t in missing:
                try:
                    sub = df[t] if isinstance(df.columns, pd.MultiIndex) else df
                    bars = _df_to_bars(sub)
                except Exception:
                    bars = None
                if bars:
                    out[t] = bars
                    with _lock:
                        _cache[('h', t, period)] = (time.time(), bars)
        except Exception as e:
            print(f'فشل الجلب الجماعي: {e}')
        # إعادة محاولة منفردة لما فشل
        rest = [t for t in missing if t not in out]
        if rest:
            with ThreadPoolExecutor(max_workers=8) as ex:
                for t, bars in zip(rest, ex.map(lambda s: history(s, period), rest)):
                    if bars:
                        out[t] = bars
    return out


def bench_bars():
    return history(BENCH, '2y')


def raw_history(tickers, start):
    """أسعار كما تُداول (معدّلة للتجزئة فقط) مع التوزيعات والتجزئة، من start إلى الآن. {sym: bars}، وما فشل يغيب."""
    out, missing = {}, []
    with _lock:
        for t in tickers:
            hit = _cache.get(('raw', t, start))
            if hit and time.time() - hit[0] < 900:
                out[t] = hit[1]
            else:
                missing.append(t)
    if not missing:
        return out
    try:
        df = yf.download(missing, start=start, interval='1d', auto_adjust=False, actions=True,
                         group_by='ticker', threads=True, progress=False)
    except Exception as e:
        print(f'خطأ في جلب الأسعار للمقارنة: {e}')
        return out
    num = lambda v: 0.0 if v is None or pd.isna(v) else float(v)
    for t in missing:
        try:
            sub = (df[t] if isinstance(df.columns, pd.MultiIndex) else df).dropna(subset=['Close'])
            bars = [{'t': i.strftime('%Y-%m-%d'), 'h': float(r['High']), 'l': float(r['Low']), 'c': float(r['Close']),
                     'div': num(r.get('Dividends')), 'split': num(r.get('Stock Splits'))} for i, r in sub.iterrows()]
        except Exception:
            bars = []
        if bars:
            out[t] = bars
            with _lock:
                _cache[('raw', t, start)] = (time.time(), bars)
    return out


def aligned_bench(bars, bench):
    """إغلاقات SPY بمحاذاة تواريخ السهم (لحساب خط RS)."""
    if not bench:
        return None
    m = {b['t']: b['c'] for b in bench}
    pairs = [(b['c'], m[b['t']]) for b in bars if b['t'] in m]
    if len(pairs) < 60:
        return None
    return [p[0] for p in pairs], [p[1] for p in pairs]


def rs_universe_values():
    """قيم RS الخام لكون الأسهم، مرتبة تصاعدياً. تُحسب مرة كل 6 ساعات."""
    def load():
        data = history_many(RS_UNIVERSE, '2y')
        vals = [E.rs_raw([b['c'] for b in bars]) for bars in data.values()]
        vals = sorted(v for v in vals if v is not None)
        return vals if len(vals) >= 30 else None
    return _cached(('rs_universe',), 6 * 3600, load)


def market():
    def load():
        b = bench_bars()
        return E.market_state([x['c'] for x in b]) if b else None
    return _cached(('market',), 1800, load)


def _row(df, names):
    if df is None or getattr(df, 'empty', True):
        return []
    for name in names:
        if name in df.index:
            s = df.loc[name]
            # الأعمدة تواريخ؛ نرتبها من الأحدث إلى الأقدم
            s = s.sort_index(ascending=False)
            return [None if pd.isna(x) else float(x) for x in s.values]
    return []


def fundamentals(sym):
    """أرباح ومبيعات حقيقية من القوائم المالية الربعية والسنوية في Yahoo."""
    def load():
        try:
            tk = yf.Ticker(sym)
            q = tk.quarterly_income_stmt
            a = tk.income_stmt
            f = {
                'eps_q': _row(q, ['Diluted EPS', 'Basic EPS']),
                'rev_q': _row(q, ['Total Revenue', 'Operating Revenue']),
                'eps_y': _row(a, ['Diluted EPS', 'Basic EPS']),
            }
            # tk.info طلب ثقيل ويُحظر كثيراً على الخوادم السحابية،
            # فلا نطلبه إلا إن لم تكفِ القوائم الربعية لحساب النمو السنوي (5 أرباع)
            if len(f['eps_q']) < 5 or len(f['rev_q']) < 5:
                try:
                    info = tk.info or {}
                    f['eps_growth_info'] = info.get('earningsQuarterlyGrowth')
                    f['rev_growth_info'] = info.get('revenueGrowth')
                except Exception:
                    pass
            return E.evaluate_fundamentals(f)
        except Exception as e:
            print(f'تعذّر جلب الأرباح لـ {sym}: {e}')
            return E.evaluate_fundamentals(None)
    return _cached(('fund', sym), 12 * 3600, load)


ENV_INDEXES = ('SPY', 'QQQ')


def market_env():
    """
    بيئة السوق والتعرّض التدريجي: أيام التوزيع على SPY وQQQ،
    ونجاح الاختراقات واتساع القيادة داخل كون RS نفسه (نحو 250 سهماً).
    تُحسب مرة كل 30 دقيقة، وتعيد استعمال بيانات كون RS المخزّنة.
    """
    def load():
        idx = {s: history(s, '2y') for s in ENV_INDEXES}
        idx = {k: v for k, v in idx.items() if v}
        if 'SPY' not in idx:
            return None
        uni = history_many(RS_UNIVERSE, '2y')
        return E.market_environment(idx, uni)
    return _cached(('market_env',), 1800, load)


# ═══════════════════════════════════════════════════════════
# بيانات البجعات السوداء: نسبة Q، وعقود البيع على SPY، والميزانيات السنوية
# ═══════════════════════════════════════════════════════════
Q_SERIES = ('NCBEILQ027S', 'TNWMVBSNNCB')   # قيمة أسهم الشركات غير المالية، وصافي أصولها (جداول Z.1)


def _fred(series):
    r = requests.get('https://fred.stlouisfed.org/graph/fredgraph.csv', params={'id': series}, timeout=20)
    r.raise_for_status()
    out = {}
    for row in list(csv.reader(r.text.splitlines()))[1:]:
        try:
            out[row[0]] = float(row[1])
        except (IndexError, ValueError):
            continue                        # أرباع بلا قراءة
    return out


def _q_snapshot():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'q_ratio.csv')
    with open(path, encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    return tuple({r['quarter']: float(r[k]) for r in rows} for k in Q_SERIES)


def distortion():
    """مقياس التشوّه من FRED. فإن تعذّر الاتصال فمن النسخة المخزّنة مع المنصة، ونقول ذلك."""
    def live():
        try:
            ms = SW.ms_index(*(_fred(s) for s in Q_SERIES))
            return {**ms, 'source': 'fred'} if ms else 'down'
        except Exception as e:
            print(f'تعذّر جلب نسبة Q من FRED: {e}')
            return 'down'
    ms = _cached(('ms',), 24 * 3600, live)
    if ms != 'down':
        return ms
    with _lock:                             # نعيد المحاولة بعد ربع ساعة، لا مع كل طلب
        if time.time() - _cache[('ms',)][0] > 900:
            del _cache[('ms',)]
    return _cached(('ms_stored',), 24 * 3600, lambda: {**SW.ms_index(*_q_snapshot()), 'source': 'stored'})


CAPE_URL = 'https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv'   # نسخة عامة من بيانات روبرت شيلر


def _cape():
    r = requests.get(CAPE_URL, timeout=20)
    r.raise_for_status()
    out = {}
    for row in csv.DictReader(r.text.splitlines()):
        try:
            v = float(row['PE10'])
        except (KeyError, TypeError, ValueError):
            continue
        if v > 0:
            out[row['Date'][:7] + '-01'] = v
    if len(out) < 1000:
        raise ValueError('بيانات شيلر ناقصة')
    return out


def _risk_snapshot():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'risk_data.csv')
    with open(path, encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    return {k: {r['month']: float(r[k]) for r in rows if r[k]} for k in ('GDP', 'PE10', 'GS10', 'TB3MS', 'BAA')}


def risk():
    """غلاء السوق وعلامات الضعف. كل سلسلة تعذّر جلبها تُؤخذ من النسخة المخزّنة، ويُذكر اسمها في stored."""
    def load():
        index = history('^GSPC', 'max')
        if not index:
            return None
        snap, (eq, nw), stored = _risk_snapshot(), _q_snapshot(), []
        def live(name, fn, old):
            try:
                return fn() or old
            except Exception as e:
                print(f'تعذّر جلب {name}: {e}')
                stored.append(name)
                return old
        jobs = [(s, lambda s=s: _fred(s), old) for s, old in zip(Q_SERIES, (eq, nw))]
        jobs += [(s, lambda s=s: _fred(s), snap[s]) for s in ('GDP', 'GS10', 'TB3MS', 'BAA')] + [('PE10', _cape, snap['PE10'])]
        with ThreadPoolExecutor(max_workers=4) as ex:
            eq, nw, gdp, gs10, tb3, baa, cape = ex.map(lambda j: live(*j), jobs)
        r = SW.risk_gauges(eq, nw, gdp, cape, gs10, tb3, baa, index)
        return {**r, 'stored': stored} if r else None
    return _cached(('risk',), 6 * 3600, load)


def _puts(expiry):
    def load():
        try:
            df = yf.Ticker(BENCH).option_chain(expiry).puts
            num = lambda v: None if pd.isna(v) else float(v)
            return [{'strike': float(r['strike']), 'bid': num(r['bid']), 'ask': num(r['ask']), 'last': num(r['lastPrice']),
                     'oi': num(r['openInterest'])} for _, r in df.iterrows()] or None
        except Exception as e:
            print(f'تعذّر جلب عقود البيع {expiry}: {e}')
            return None
    return _cached(('puts', expiry), 900, load)


def hedge_market():
    """سعر SPY وVIX وعقد التحوّط لهذا اليوم: استحقاق أقرب إلى شهرين، وسعر تنفيذ أدنى بـ30%."""
    spy, vix = bench_bars(), history('^VIX', '2y')
    if not spy:
        return None
    today, spot = date.today().isoformat(), spy[-1]['c']
    def expiries():
        try:
            return list(yf.Ticker(BENCH).options) or None
        except Exception as e:
            print(f'تعذّر جلب تواريخ الاستحقاق: {e}')
            return None
    days = lambda x: (date.fromisoformat(x) - date.fromisoformat(today)).days
    near = sorted((x for x in _cached(('expiries',), 3600, expiries) or [] if 45 <= days(x) <= 80), key=lambda x: abs(days(x) - 61))
    exp = near[0] if near else None
    q = SW.hedge_quote(spot, _puts(exp) if exp else None, exp, today)
    return {'today': today, 'spot': spot, 'spot_date': spy[-1]['t'], 'vix': vix[-1]['c'] if vix else None,
            'quote': q, 'scenarios': SW.scenarios(q, spot, today)}


def put_value(strike, expiry):
    """قيمة عقد سجّله المستخدم: سعر المشتري الآن، أو آخر صفقة، أو سعر نظري."""
    today, spy = date.today(), bench_bars()
    if not spy:
        return None
    left, spot = (date.fromisoformat(expiry) - today).days, spy[-1]['c']
    if left < 0:
        return {'price': None, 'quote': 'expired', 'spot': spot, 'days_left': left}
    row = next((r for r in _puts(expiry) or [] if abs(r['strike'] - strike) < .005), None)
    for k in ('bid', 'last'):
        if row and row[k]:
            return {'price': row[k], 'quote': k, 'spot': spot, 'days_left': left}
    return {'price': round(SW.bs_put(spot, strike, max(left, 0) / 365, .40), 3), 'quote': 'model', 'spot': spot, 'days_left': left}


def balance(sym, check_currency=False):
    """قوائم سنوية من الأحدث إلى الأقدم لحساب عائد رأس المال ونسبة فاوستمان. None إن فشل الجلب."""
    def load():
        try:
            tk = yf.Ticker(sym)
            inc, bal = tk.income_stmt, tk.balance_sheet
            if inc is None or inc.empty or bal is None or bal.empty:
                return None
            cols = sorted((c for c in inc.columns if c in bal.columns), reverse=True)
            if not cols:
                return None
            def pick(df, names):
                for n in names:
                    if n in df.index:
                        s = df.loc[n]
                        vals = [None if pd.isna(s.get(c)) else float(s.get(c)) for c in cols]
                        if any(v is not None for v in vals):
                            return vals
                return [None] * len(cols)
            f = {'years': [c.year for c in cols],
                 'ebit': pick(inc, ['EBIT', 'Operating Income']),
                 'equity': pick(bal, ['Common Stock Equity', 'Stockholders Equity']),
                 'debt': pick(bal, ['Total Debt']),
                 'preferred': pick(bal, ['Preferred Stock Equity', 'Preferred Stock']),
                 'minority': pick(bal, ['Minority Interest']),
                 'cash': pick(bal, ['Cash Cash Equivalents And Short Term Investments', 'Cash And Cash Equivalents']),
                 'intangibles': pick(bal, ['Goodwill And Other Intangible Assets', 'Goodwill'])}
            # عدد الأسهم في الميزانية يشمل كل الفئات لكنه قديم، والعدد السريع حديث وقد يخص فئة واحدة
            old = next((v for v in pick(bal, ['Ordinary Shares Number', 'Share Issued']) if v), None)
            try:
                new = float(tk.fast_info['shares'] or 0) or None
            except Exception:
                new = None
            f['shares'] = new if new and (not old or .8 < new / old < 1.25) else max(new or 0, old or 0) or None
            return f
        except Exception as e:
            print(f'تعذّر جلب ميزانية {sym}: {e}')
            return None

    def extra():
        """للسهم المفرد فقط: الإنفاق الرأسمالي وعملة القوائم، وهما طلبان إضافيان."""
        tk, out = yf.Ticker(sym), {'capex': {}, 'currency': None}
        try:
            cf = tk.cashflow
            out['capex'] = {c.year: abs(float(cf.loc['Capital Expenditure'][c])) for c in cf.columns
                            if not pd.isna(cf.loc['Capital Expenditure'][c])}
        except Exception:
            pass
        try:
            out['currency'] = (tk.info or {}).get('financialCurrency')
        except Exception:
            pass
        return out

    f = _cached(('bal', sym), 12 * 3600, load)
    if f and check_currency:
        x = _cached(('bal2', sym), 12 * 3600, extra)
        f = {**f, 'capex': [x['capex'].get(y) for y in f['years']]}
        if x['currency'] not in (None, 'USD'):
            return {'years': [], 'currency': x['currency']}
    return f
