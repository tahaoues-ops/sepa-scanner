"""
SEPA Scanner — Minervini Method
تطبيق Python محلي يجلب البيانات مباشرة بدون proxy
تشغيل: python app.py  ثم افتح http://localhost:5000
"""

from flask import Flask, jsonify, request, render_template_string
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import threading
import json

app = Flask(__name__)

# CORS — لأي طلب من المتصفح
@app.after_request
def add_cors(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type,Authorization'
    response.headers['Access-Control-Allow-Methods'] = 'GET,POST,OPTIONS'
    return response

@app.route('/api/scan', methods=['OPTIONS'])
@app.route('/api/analyze/<path:sym>', methods=['OPTIONS'])
def handle_options(sym=None):
    from flask import Response
    return Response(status=200)

# ═══════════════════════════════════════════════════════════
# قوائم الأسهم
# ═══════════════════════════════════════════════════════════
LISTS = {
    'sp100': [
        'AAPL','MSFT','NVDA','AMZN','META','GOOGL','TSLA','BRK-B','AVGO','JPM',
        'V','MA','UNH','XOM','LLY','JNJ','PG','HD','MRK','ABBV','CVX','WMT','BAC',
        'PEP','KO','COST','MCD','TMO','CSCO','ACN','ABT','NKE','QCOM','TXN','NEE',
        'CRM','AMD','INTC','AMGN','HON','RTX','T','VZ','INTU','IBM','ORCL','GS',
        'MDT','CAT','DE','UPS','ADBE','SPGI','CB','MO','DUK','SO','ZTS',
        'GILD','BKNG','AXP','CI','AON','MMC','BDX','ISRG','SYK','PLD','CRWD',
        'AXON','PWR','DECK','LULU','MELI','SHOP','SNOW','DDOG','MNST',
        'CPRT','ODFL','UBER','ABNB','TTD','NET','ZS','PANW','FTNT','WDAY','NOW',
    ],
    'nasdaq50': [
        'NVDA','AAPL','MSFT','AMZN','META','GOOGL','TSLA','AVGO','COST','INTC',
        'CSCO','ADBE','QCOM','AMD','TXN','INTU','ISRG','AMGN','MU','LRCX','KLAC',
        'SNPS','CDNS','MRVL','CRWD','PANW','DDOG','SNOW','ZS','NET','WDAY','NOW',
        'VEEV','TTD','UBER','ABNB','MELI','SHOP','DECK','LULU','MNST',
        'AXON','PWR','FTNT','CPRT','ODFL','PAYC','MCD','COST','BKNG',
    ],
    'leaders30': [
        'NVDA','CRWD','AXON','PWR','DECK','LULU','MELI','SNOW','DDOG','ZS',
        'PANW','NET','TTD','UBER','SHOP','MNST','CPRT','ODFL','WDAY',
        'NOW','VEEV','ISRG','AMGN','LRCX','KLAC','SNPS','MU','MRVL','FTNT','BKNG',
    ],
}

# ═══════════════════════════════════════════════════════════
# جلب البيانات مباشرة عبر yfinance
# ═══════════════════════════════════════════════════════════
def fetch_stock_data(sym):
    """جلب سنة كاملة من البيانات اليومية"""
    try:
        ticker = yf.Ticker(sym)
        df = ticker.history(period='1y', interval='1d', auto_adjust=True)
        if df is None or len(df) < 30:
            return None
        df = df.dropna(subset=['Close'])
        bars = []
        for idx, row in df.iterrows():
            bars.append({
                't': idx.strftime('%Y-%m-%d'),
                'o': round(float(row['Open']), 2),
                'h': round(float(row['High']), 2),
                'l': round(float(row['Low']), 2),
                'c': round(float(row['Close']), 2),
                'v': int(row['Volume']) if not pd.isna(row['Volume']) else 0,
            })
        return {'bars': bars, 'source': 'yfinance', 'sym': sym}
    except Exception as e:
        print(f'خطأ في جلب {sym}: {e}')
        return None

# ═══════════════════════════════════════════════════════════
# محرك تحليل مينرفيني
# ═══════════════════════════════════════════════════════════
def moving_average(closes, period):
    out = [None] * len(closes)
    for i in range(period - 1, len(closes)):
        out[i] = sum(closes[i - period + 1:i + 1]) / period
    return out

def analyze_stock(sym, raw_data):
    bars = raw_data['bars']
    source = raw_data['source']
    n = len(bars)
    if n < 60:
        return None

    closes = [b['c'] for b in bars]
    highs  = [b['h'] for b in bars]
    lows   = [b['l'] for b in bars]
    vols   = [b['v'] for b in bars]

    ma50  = moving_average(closes, min(50, n))
    ma150 = moving_average(closes, min(150, n))
    ma200 = moving_average(closes, min(200, n))

    cur  = closes[-1]
    m50  = ma50[-1]  or cur
    m150 = ma150[-1] or cur
    m200 = ma200[-1] or cur
    hi52 = max(highs)
    lo52 = min(lows)
    vol50 = sum(vols[-50:]) / min(50, len(vols))

    # MA200 صاعد؟
    m200_1m = ma200[max(0, n - 22)] or m200
    ma200_rising = m200 > m200_1m * 1.001

    # Trend Template — 8 شروط
    tt = [
        {'name': 'السعر > MA200',    'pass': cur > m200,          'val': f'{(cur/m200-1)*100:.0f}%' if m200 else '—'},
        {'name': 'السعر > MA150',    'pass': cur > m150,          'val': f'{(cur/m150-1)*100:.0f}%' if m150 else '—'},
        {'name': 'السعر > MA50',     'pass': cur > m50,           'val': f'{(cur/m50-1)*100:.0f}%' if m50 else '—'},
        {'name': 'MA50 > MA150',     'pass': m50 > m150,          'val': '+' if m50 > m150 else '-'},
        {'name': 'MA150 > MA200',    'pass': m150 > m200,         'val': '+' if m150 > m200 else '-'},
        {'name': 'MA200 صاعد',       'pass': ma200_rising,        'val': '✓' if ma200_rising else '✗'},
        {'name': 'ضمن 25% من القمة', 'pass': cur > hi52 * 0.75,  'val': f'{(cur/hi52-1)*100:.0f}%'},
        {'name': '30%+ فوق القاع',   'pass': cur > lo52 * 1.3,   'val': f'{(cur/lo52-1)*100:.0f}%'},
        {'name': 'RS Line عند قمة',  'pass': cur > closes[n//2] * 1.1, 'val': f'RS~{min(99, round(50+(cur/closes[0]-1)*30))}'},
    ]
    tt_pass = sum(1 for t in tt if t['pass'])

    # قاعدة VCP
    base_start = int(n * 0.72)
    base_bars_h = highs[base_start:]
    base_bars_l = lows[base_start:]
    base_high = max(base_bars_h)
    base_low  = min(base_bars_l)
    base_depth = (base_high - base_low) / base_high * 100
    base_len_weeks = round((n - base_start) / 5)

    pivot = round(base_high * 1.001, 2)
    stop  = round(pivot * 0.93, 2)
    t1    = round(pivot * 1.20, 2)
    t2    = round(pivot * 1.25, 2)
    near_pivot = cur > pivot * 0.96

    # حجم
    recent_vol = sum(vols[-5:]) / 5
    vol_pct = round(recent_vol / vol50 * 100) if vol50 else 100
    vol_dryup = vol_pct < 70

    # NR7
    ranges = [bars[i]['h'] - bars[i]['l'] for i in range(max(0, n-10), n)]
    nr7_range = bars[-1]['h'] - bars[-1]['l']
    is_nr7 = len(ranges) >= 7 and nr7_range == min(ranges[-7:])

    # RS Rating
    change_1y = (cur / (closes[0] or cur) - 1) * 100
    rs_rating  = min(99, max(1, round(50 + change_1y / 2.5)))
    eps_rating = min(99, max(1, round(rs_rating * 0.88 + 10)))
    comp_rating = min(99, round(rs_rating * 0.5 + eps_rating * 0.5))

    # SEPA Score
    sepa_score = round(
        (tt_pass / 8) * 35 +
        (rs_rating / 99) * 22 +
        (10 if vol_dryup else 0) +
        (10 if is_nr7 else 0) +
        (8 if base_depth < 30 else 4 if base_depth < 40 else 0) +
        (8 if near_pivot else 0) +
        (7 if ma200_rising else 0)
    )

    prob = min(96, max(20, round(
        (tt_pass / 8) * 35 + (rs_rating / 99) * 20 +
        (18 if vol_dryup else 0) + (17 if is_nr7 else 0) + (10 if near_pivot else 0)
    )))

    # توقيت الاختراق
    if is_nr7 and vol_dryup and near_pivot and prob >= 78:
        timing = 'أيام قليلة — وشيك!'
    elif vol_dryup and near_pivot:
        timing = '1–2 أسبوع'
    elif vol_dryup or is_nr7:
        timing = '2–4 أسابيع'
    else:
        timing = '4–8 أسابيع أو أكثر'

    action = 'BUY 50%' if sepa_score >= 80 else 'BUY 25%' if sepa_score >= 65 else 'راقب'
    rr = round((t1 - pivot) / (pivot - stop), 1) if pivot != stop else 0

    last_date = bars[-1]['t']

    return {
        'sym': sym, 'source': source, 'last_date': last_date,
        'cur': cur, 'm50': round(m50,2), 'm150': round(m150,2), 'm200': round(m200,2),
        'hi52': hi52, 'lo52': lo52,
        'ma50': [round(x,2) if x else None for x in ma50[-60:]],
        'ma150': [round(x,2) if x else None for x in ma150[-60:]],
        'ma200': [round(x,2) if x else None for x in ma200[-60:]],
        'bars_60': bars[-60:],
        'tt': tt, 'tt_pass': tt_pass,
        'pivot': pivot, 'stop': stop, 't1': t1, 't2': t2,
        'base_start_idx': max(0, n - base_start),
        'base_high': round(base_high,2), 'base_low': round(base_low,2),
        'base_depth': round(base_depth,1), 'base_len_weeks': base_len_weeks,
        'vol_pct': vol_pct, 'vol_dryup': vol_dryup,
        'is_nr7': is_nr7, 'near_pivot': near_pivot,
        'rs_rating': rs_rating, 'eps_rating': eps_rating, 'comp_rating': comp_rating,
        'sepa_score': sepa_score, 'prob': prob, 'timing': timing,
        'action': action, 'rr': rr, 'change_1y': round(change_1y,1),
        'ma200_rising': ma200_rising,
    }

# ═══════════════════════════════════════════════════════════
# API endpoints
# ═══════════════════════════════════════════════════════════
@app.route('/api/analyze/<sym>')
def api_analyze(sym):
    sym = sym.upper()
    raw = fetch_stock_data(sym)
    if not raw:
        return jsonify({'error': f'فشل جلب بيانات {sym}'}), 404
    result = analyze_stock(sym, raw)
    if not result:
        return jsonify({'error': 'بيانات غير كافية'}), 400
    return jsonify(result)

@app.route('/api/scan')
def api_scan():
    list_id = request.args.get('list', 'sp100')
    tickers = LISTS.get(list_id, LISTS['sp100'])
    results = []
    for sym in tickers:
        raw = fetch_stock_data(sym)
        if raw:
            d = analyze_stock(sym, raw)
            if d and d['tt_pass'] >= 4:
                results.append(d)
    results.sort(key=lambda x: x['sepa_score'], reverse=True)
    return jsonify(results)

@app.route('/api/lists')
def api_lists():
    return jsonify({k: len(v) for k, v in LISTS.items()})

@app.route('/')
def index():
    return render_template_string(HTML_PAGE)

# ═══════════════════════════════════════════════════════════
# واجهة HTML
# ═══════════════════════════════════════════════════════════
HTML_PAGE = open('index.html').read() if __import__('os').path.exists('index.html') else '<h1>index.html غير موجود</h1>'

if __name__ == '__main__':
    import os
    # تحميل index.html
    idx_path = os.path.join(os.path.dirname(__file__), 'index.html')
    if os.path.exists(idx_path):
        with open(idx_path, 'r', encoding='utf-8') as f:
            HTML_PAGE = f.read()
    print('=' * 50)
    print('  SEPA Scanner — Minervini Method')
    print('  http://localhost:5000')
    print('  اضغط Ctrl+C للإيقاف')
    print('=' * 50)
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
