"""
طبقة البيانات: جلب من yfinance مع تخزين مؤقت في الذاكرة.
- جلب جماعي (yf.download) بدل سهم سهم، فالمسح أسرع بكثير.
- كون RS واسع من أسهم S&P 500 من كل القطاعات (لا القادة فقط)،
  حتى يكون الترتيب المئوي قريباً من فكرة IBD.
"""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import yfinance as yf

import sepa_engine as E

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
