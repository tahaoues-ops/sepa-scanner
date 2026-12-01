"""
SEPA Scanner — Minervini Method
تطبيق Python محلي يجلب البيانات مباشرة بدون proxy
تشغيل: python app.py  ثم افتح http://localhost:5000
"""

from flask import Flask, jsonify, request, render_template_string
import futuribles_pipeline as pipeline
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import threading
import json
import os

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

    # RS Rating — قبل Trend Template (يُستخدم في TT8)
    change_1y = (cur / (closes[0] or cur) - 1) * 100
    rs_rating  = min(99, max(1, round(50 + change_1y / 2.5)))

    # Trend Template — 8 شروط دقيقة (Trade Like a Stock Market Wizard, Ch.5 p.79)
    tt = [
        # TT1: السعر فوق MA150 وMA200 (نص الكتاب: "above both the 150-day and 200-day")
        {'name': 'السعر > MA150 & MA200', 'pass': cur > m150 and cur > m200,
         'val': f'{(cur/m200-1)*100:.0f}%' if m200 else '—'},
        # TT2: MA150 فوق MA200
        {'name': 'MA150 > MA200',          'pass': m150 > m200,
         'val': f'{(m150/m200-1)*100:.1f}%' if m200 else '—'},
        # TT3: MA200 صاعد منذ شهر على الأقل (1 month minimum, prefer 4-5 months)
        {'name': 'MA200 صاعد ≥ 1 شهر',    'pass': ma200_rising,
         'val': '✓ صاعد' if ma200_rising else '✗ راكد'},
        # TT4: MA50 فوق MA150 وMA200 (نص الكتاب: "above both the 150-day and 200-day")
        {'name': 'MA50 > MA150 & MA200',   'pass': m50 > m150 and m50 > m200,
         'val': f'{(m50/m150-1)*100:.1f}%' if m150 else '—'},
        # TT5: السعر فوق MA50
        {'name': 'السعر > MA50',           'pass': cur > m50,
         'val': f'{(cur/m50-1)*100:.0f}%' if m50 else '—'},
        # TT6: السعر 30%+ فوق قاع 52-أسبوع (نص الكتاب: "at least 30 percent above its 52-week low")
        {'name': '30%+ فوق القاع السنوي', 'pass': cur > lo52 * 1.3,
         'val': f'{(cur/lo52-1)*100:.0f}%'},
        # TT7: السعر داخل 25% من قمة 52-أسبوع (نص الكتاب: "within at least 25 percent of its 52-week high")
        {'name': 'ضمن 25% من القمة السنوية','pass': cur > hi52 * 0.75,
         'val': f'{(cur/hi52-1)*100:.0f}%'},
        # TT8: RS Rating ≥ 70 (نص الكتاب: "no less than 70, preferably in the 80s or 90s")
        {'name': 'RS Rating ≥ 70',         'pass': rs_rating >= 70,
         'val': str(rs_rating)},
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
    stop  = round(pivot * 0.92, 2)   # 8% — نص الكتاب: "7 to 8 percent below your purchase price"
    t1    = round(pivot * 1.20, 2)
    t2    = round(pivot * 1.25, 2)
    near_pivot = cur > pivot * 0.96

    # حجم — قياس الجفاف التدريجي (أسبوع بعد أسبوع)
    recent_vol = sum(vols[-5:]) / 5
    vol_pct = round(recent_vol / vol50 * 100) if vol50 else 100
    vol_dryup = vol_pct < 70

    # جفاف تدريجي: هل الحجم يتراجع أسبوعاً بعد أسبوع؟
    w1 = sum(vols[-5:])  / 5 if len(vols) >= 5  else recent_vol
    w2 = sum(vols[-10:-5]) / 5 if len(vols) >= 10 else w1
    w3 = sum(vols[-15:-10]) / 5 if len(vols) >= 15 else w2
    progressive_dryup = w1 < w2 < w3  # حجم يتناقص 3 أسابيع متتالية

    # NR7
    ranges = [bars[i]['h'] - bars[i]['l'] for i in range(max(0, n-10), n)]
    nr7_range = bars[-1]['h'] - bars[-1]['l']
    is_nr7 = len(ranges) >= 7 and nr7_range == min(ranges[-7:])

    # قرب Pivot — مستويات أدق
    pivot_dist = (pivot - cur) / pivot * 100 if pivot > cur else 0
    very_near_pivot = cur >= pivot * 0.98   # < 2% من Pivot
    near_pivot      = cur > pivot * 0.96   # < 4% من Pivot

    # جودة عمر القاعدة (3-8 أسابيع مثالي عند مينرفيني)
    base_age_score = (
        1.0 if 3 <= base_len_weeks <= 8 else
        0.7 if base_len_weeks <= 12 else
        0.4
    )

    # جودة عمق القاعدة
    depth_score = (
        1.0 if base_depth < 15 else
        0.8 if base_depth < 20 else
        0.6 if base_depth < 30 else
        0.3 if base_depth < 40 else
        0.0
    )

    # تقييمات إضافية
    eps_rating = min(99, max(1, round(rs_rating * 0.88 + 10)))
    comp_rating = min(99, round(rs_rating * 0.5 + eps_rating * 0.5))

    # SEPA Score (لم يتغير)
    sepa_score = round(
        (tt_pass / 8) * 35 +
        (rs_rating / 99) * 22 +
        (10 if vol_dryup else 0) +
        (10 if is_nr7 else 0) +
        (8 if base_depth < 30 else 4 if base_depth < 40 else 0) +
        (8 if near_pivot else 0) +
        (7 if ma200_rising else 0)
    )

    # ═══ احتمالية الاختراق المحسّنة ═══
    # وزن كل عامل مبني على منهج مينرفيني + VCP
    p_tt        = (tt_pass / 8) * 30          # شروط Trend Template (30%)
    p_rs        = (rs_rating / 99) * 15        # قوة نسبية RS (15%)
    p_vol       = (12 if progressive_dryup     # جفاف تدريجي 3 أسابيع (15%)
                   else 8 if vol_dryup else 0)
    p_vol      += (3 if vol_pct < 50 else 0)   # جفاف حاد إضافي
    p_pivot     = (12 if very_near_pivot        # قرب Pivot (12%)
                   else 7 if near_pivot else 0)
    p_depth     = depth_score * 10             # عمق القاعدة (10%)
    p_nr7       = (8 if is_nr7 else 0)         # NR7 ضغط سعري (8%)
    p_age       = base_age_score * 5           # عمر القاعدة (5%)
    p_ma200     = (5 if ma200_rising else 0)   # MA200 صاعد (5%)

    prob = min(96, max(15, round(
        p_tt + p_rs + p_vol + p_pivot + p_depth + p_nr7 + p_age + p_ma200
    )))

    # توقيت الاختراق — أدق بناءً على المؤشرات المجتمعة
    if is_nr7 and progressive_dryup and very_near_pivot and prob >= 80:
        timing = 'أيام قليلة — وشيك!'
    elif (vol_dryup or progressive_dryup) and very_near_pivot:
        timing = '1–2 أسبوع'
    elif vol_dryup and near_pivot:
        timing = '1–3 أسابيع'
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
        'progressive_dryup': progressive_dryup, 'pivot_dist': round(pivot_dist,1),
        'very_near_pivot': very_near_pivot,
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
    # إعادة قراءة الملف في كل طلب لضمان تحديث التعديلات
    idx = os.path.join(os.path.dirname(__file__), 'index.html')
    if os.path.exists(idx):
        with open(idx, 'r', encoding='utf-8') as f:
            page = f.read()
    else:
        page = HTML_PAGE
    from flask import make_response
    resp = make_response(page)
    resp.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    resp.headers['Pragma'] = 'no-cache'
    resp.headers['Expires'] = '0'
    return resp

# ═══════════════════════════════════════════════════════════
# واجهة HTML
# ═══════════════════════════════════════════════════════════
HTML_PAGE = open('index.html', encoding='utf-8').read() if __import__('os').path.exists('index.html') else '<h1>index.html غير موجود</h1>'


# ═══════════════════════════════════════════════════════════
# تحليل الذكاء الاصطناعي متعدد الوكلاء
# ═══════════════════════════════════════════════════════════
import os, requests as _requests

OPENROUTER_API_KEY = os.environ.get('OPENROUTER_API_KEY', '')

AGENTS = [
    {
        'name': 'محلل مينرفيني',
        'model': 'anthropic/claude-3-haiku',
        'prompt_template': """أنت محلل تقني متخصص في منهجية مينرفيني SEPA.
مهمتك: تقييم جودة القاعدة والنمط التقني فقط.
تجاهل تماماً: الأخبار، المشاعر، التقييمات الأخرى.
ركز على: هل القاعدة صحيحة؟ هل العمق مناسب؟ هل الحجم جاف؟ هل السعر قريب من الـ Pivot؟
بيانات السهم:
{data}
اكتب 3 نقاط تقنية محددة، ثم في السطر الأخير فقط: الحكم: شراء أو انتظار أو تجنب"""
    },
    {
        'name': 'محلل الزخم والسوق',
        'model': 'openai/gpt-4o-mini',
        'prompt_template': """أنت محلل زخم متشدد. تبحث عن الأسهم الأقوى في السوق فقط.
مهمتك: هل هذا السهم يتفوق على السوق والقطاع؟
تجاهل: الأنماط التقنية التفصيلية، اهتم فقط بـ: RS Rating، المسافة من القمة 52 أسبوع، قوة الترند.
قاعدتك الذهبية: إذا لم يكن السهم في أعلى 10% من القوة النسبية، الجواب انتظار أو تجنب.
بيانات السهم:
{data}
اكتب 3 نقاط عن الزخم والقوة النسبية، ثم في السطر الأخير فقط: الحكم: شراء أو انتظار أو تجنب"""
    },
    {
        'name': 'محلل المخاطر المشكك',
        'model': 'google/gemini-flash-1.5',
        'prompt_template': """أنت محلل مخاطر متشكك بطبيعتك. مهمتك إيجاد كل الأسباب التي قد تجعل هذا السهم يفشل.
تجاهل الإيجابيات، ابحث عن: هل القاعدة عميقة جداً؟ هل السهم بعيد عن الـ Pivot؟ هل MA200 تتراجع؟ هل هناك مخاطر؟
قاعدتك: الشراء يتطلب أدلة قوية جداً، وإلا فالجواب انتظار أو تجنب.
بيانات السهم:
{data}
اكتب 3 نقاط عن المخاطر والمحاذير، ثم في السطر الأخير فقط: الحكم: شراء أو انتظار أو تجنب"""
    },
]

# كاش نتائج AI — يوم واحد لكل سهم
_ai_cache = {}  # {sym: {'date': 'YYYY-MM-DD', 'result': {...}}}

def call_agent(agent, stock_data, temperature=0.2, forecast_prompt=None):
    """
    استدعاء وكيل AI واحد. يُعيد dict دائماً:
      نجاح  → {'agent', 'model', 'analysis', 'temperature', 'verdict'}
      خطأ   → {'agent', 'model', 'temperature', 'error', 'error_type'}
        error_type: 'no_api_key' | 'http_error' | 'empty_response' | 'no_verdict' | 'request_error'
    """
    if not OPENROUTER_API_KEY:
        return {'agent': agent['name'], 'model': agent['model'], 'temperature': temperature,
                'error': 'مفتاح API غير موجود', 'error_type': 'no_api_key'}
    prompt = agent['prompt_template'].format(data=json.dumps(stock_data, ensure_ascii=False, indent=2))
    if forecast_prompt:
        prompt = prompt.rsplit('\n', 1)[0] + '\n\n' + forecast_prompt
    try:
        r = _requests.post('https://openrouter.ai/api/v1/chat/completions',
            headers={'Authorization': f'Bearer {OPENROUTER_API_KEY}', 'Content-Type': 'application/json'},
            json={'model': agent['model'], 'messages': [{'role': 'user', 'content': prompt}],
                  'max_tokens': 650 if forecast_prompt else 350, 'temperature': temperature},
            timeout=30)
        if r.status_code != 200:
            return {'agent': agent['name'], 'model': agent['model'], 'temperature': temperature,
                    'error': f'HTTP {r.status_code}: {r.text[:200]}', 'error_type': 'http_error',
                    'http_status': r.status_code}
        data = r.json()
        choices = data.get('choices', [])
        if not choices or not choices[0].get('message', {}).get('content', '').strip():
            return {'agent': agent['name'], 'model': agent['model'], 'temperature': temperature,
                    'error': 'الرد فارغ من OpenRouter', 'error_type': 'empty_response'}
        text = choices[0]['message']['content']
        # استخراج الحكم (للتحليل العادي فقط، ليس forecast)
        if not forecast_prompt:
            if 'شراء' in text: verdict = 'شراء'
            elif 'تجنب' in text: verdict = 'تجنب'
            elif 'انتظار' in text: verdict = 'انتظار'
            else:
                return {'agent': agent['name'], 'model': agent['model'], 'temperature': temperature,
                        'analysis': text, 'error': 'تعذّر استخراج الحكم (شراء/انتظار/تجنب)',
                        'error_type': 'no_verdict'}
        else:
            verdict = None
        return {'agent': agent['name'], 'model': agent['model'], 'analysis': text,
                'temperature': temperature, 'verdict': verdict}
    except Exception as e:
        return {'agent': agent['name'], 'model': agent['model'], 'temperature': temperature,
                'error': str(e), 'error_type': 'request_error'}

def get_ai_stock_data(sym):
    tk = yf.Ticker(sym)
    hist = tk.history(period='1y')
    if hist.empty:
        return None
    cur = float(hist['Close'].iloc[-1])
    ma50 = float(hist['Close'].rolling(50).mean().iloc[-1]) if len(hist) >= 50 else None
    ma150 = float(hist['Close'].rolling(150).mean().iloc[-1]) if len(hist) >= 150 else None
    ma200 = float(hist['Close'].rolling(200).mean().iloc[-1]) if len(hist) >= 200 else None
    hi52 = float(hist['Close'].max())
    lo52 = float(hist['Close'].min())
    avg_vol = float(hist['Volume'].tail(50).mean())
    last_vol = float(hist['Volume'].iloc[-1])
    stock_data = {
        'symbol': sym,
        'latest_session': str(hist.index[-1].date()),
        'price': round(cur, 2),
        'ma50': round(ma50, 2) if ma50 is not None else None,
        'ma150': round(ma150, 2) if ma150 else None,
        'ma200': round(ma200, 2) if ma200 else None,
        'high_52w': round(hi52, 2),
        'low_52w': round(lo52, 2),
        'pct_from_high': round((cur - hi52) / hi52 * 100, 1),
        'pct_from_low': round((cur - lo52) / lo52 * 100, 1),
        'above_ma50': cur > ma50 if ma50 is not None else None,
        'above_ma150': cur > ma150 if ma150 else None,
        'above_ma200': cur > ma200 if ma200 else None,
        'volume_ratio': round(last_vol / avg_vol, 2) if avg_vol else None,
    }
    return stock_data


def compute_reference_class(sym, pivot, horizon, rule='close', volume_pct=0,
                             universe='sp100', near_pct=4.0):
    """
    تحسب الفئة المرجعية من بيانات SEPA التاريخية الفعلية.

    المنطق:
    - تمسح قائمة universe بحثاً عن حالات تاريخية مشابهة لـ sym
    - الحالة المؤهلة: سهم كان في نطاق near_pct% أسفل pivot_i (pivot يُحسب يوم كل حالة)
      مع استيفاء شرط TT (trend template) في ذلك اليوم
    - تحسب في كل حالة: هل تحقق شرط rule خلال horizon جلسة؟
    - تُرجع dict جاهزاً للإضافة إلى facts_text

    المعاملات:
      sym        : الرمز الذي نتنبأ به (يُستبعد من الحسابات)
      pivot      : مستوى الاختراق المحدد في السؤال
      horizon    : عدد الجلسات (5 / 10 / 20 / 40)
      rule       : 'close' | 'touch' | 'two_closes'
      volume_pct : إذا > 0 يُضاف شرط الحجم (حجم ≥ avg50 × (1 + volume_pct/100))
      universe   : اسم قائمة الأسهم من LISTS
      near_pct   : نسبة القرب من pivot (افتراضي 4%)

    يُرجع:
      {
        "wide":  {"name", "rate", "hits", "total", "pct"},   # فئة واسعة: كل SP100
        "narrow":{"name", "rate", "hits", "total", "pct"},   # فئة ضيقة: near_pct + TT
        "cases": [ {sym, date, pivot, result} ]              # الحالات المفصّلة
      }
      أو None عند الفشل
    """
    tickers = [t for t in LISTS.get(universe, LISTS['sp100']) if t != sym.upper()]

    wide_hits  = wide_total  = 0
    narrow_hits = narrow_total = 0
    cases = []
    _tier_hits = {'very_near_hits': 0, 'very_near_total': 0}

    for t in tickers:
        try:
            tk = yf.Ticker(t)
            df = tk.history(period='3y', interval='1d', auto_adjust=True)
            if df is None or len(df) < horizon + 60:
                continue
            df = df.dropna(subset=['Close'])

            closes = df['Close'].values
            highs  = df['High'].values
            lows   = df['Low'].values
            vols   = df['Volume'].values
            dates  = [str(d.date()) for d in df.index]
            n = len(closes)

            # نمسح كل يوم كنقطة "بداية محتملة"
            # min_i: نحتاج 60 يوماً سابقة لحساب MA والـ pivot، و horizon مستقبلاً
            for i in range(60, n - horizon):
                # ── حساب pivot_i بما كان معروفاً يوم i فقط ──
                base_start = i - int((i - 0) * 0.28)   # آخر 28% من التاريخ حتى يوم i
                base_start = max(i - 65, i - (i - 0))  # 13 أسبوع كحد أقصى
                base_start = max(0, i - 65)
                base_high_i = max(highs[base_start:i + 1])
                pivot_i = round(base_high_i * 1.001, 2)

                cur_i = closes[i]

                # ── الفئة الواسعة: أي سهم كان أسفل pivot_i بـ ≤15% ──
                if pivot_i * 0.85 <= cur_i < pivot_i:
                    wide_total += 1

                    # هل تحقق الاختراق خلال horizon؟
                    result = _check_breakout(
                        closes[i+1:i+1+horizon],
                        highs[i+1:i+1+horizon],
                        vols[i+1:i+1+horizon],
                        pivot_i, rule, volume_pct,
                        avg_vol=float(np.mean(vols[max(0,i-50):i])) if i >= 50 else None
                    )
                    if result:
                        wide_hits += 1

                    # ── الفئة الضيقة: near_pct% + Trend Template ──
                    if cur_i >= pivot_i * (1 - near_pct / 100):
                        # TT مبسّط: MA50 > MA150 > MA200 والسعر فوقها
                        if i >= 200:
                            ma50_i  = float(np.mean(closes[i-50:i]))
                            ma150_i = float(np.mean(closes[i-150:i]))
                            ma200_i = float(np.mean(closes[i-200:i]))
                            tt_ok = (cur_i > ma50_i > ma150_i and
                                     cur_i > ma200_i and
                                     ma150_i > ma200_i)
                        else:
                            tt_ok = True  # بيانات غير كافية للـ MA200 → نقبل

                        if tt_ok:
                            narrow_total += 1
                            if result:
                                narrow_hits += 1
                            # فئة very_near: ضمن 2% من pivot مع TT
                            if cur_i >= pivot_i * 0.98:
                                _tier_hits['very_near_total'] += 1
                                if result:
                                    _tier_hits['very_near_hits'] += 1
                            if len(cases) < 20:   # نحفظ حتى 20 حالة للعرض
                                cases.append({
                                    'sym': t,
                                    'date': dates[i],
                                    'pivot_i': pivot_i,
                                    'price_i': round(cur_i, 2),
                                    'pct_from_pivot': round((cur_i / pivot_i - 1) * 100, 1),
                                    'broke_out': result,
                                    'horizon': horizon,
                                })
        except Exception:
            continue

    if wide_total == 0 and narrow_total == 0:
        return None

    def pct(h, t):
        return round(h / t * 100, 1) if t else None

    return {
        'wide': {
            'name': f'أسهم {universe.upper()} أسفل pivot بـ ≤15%',
            'hits': wide_hits, 'total': wide_total,
            'rate': pct(wide_hits, wide_total),
        },
        'narrow': {
            'name': f'أسهم {universe.upper()} ضمن {near_pct}% من pivot مع Trend Template',
            'hits': narrow_hits, 'total': narrow_total,
            'rate': pct(narrow_hits, narrow_total),
        },
        'tiers': {
            # معدلات مقسّمة حسب القرب من pivot — تُستخدم لتوجيه shrinkage
            'very_near': {
                'label': f'ضمن 2% من pivot مع TT',
                'hits': _tier_hits.get('very_near_hits', 0),
                'total': _tier_hits.get('very_near_total', 0),
                'rate': pct(_tier_hits.get('very_near_hits', 0), _tier_hits.get('very_near_total', 0)),
            },
            'near': {
                'label': f'ضمن {near_pct}% من pivot مع TT',
                'hits': narrow_hits, 'total': narrow_total,
                'rate': pct(narrow_hits, narrow_total),
            },
            'wide': {
                'label': 'ضمن 15% من pivot (بدون TT)',
                'hits': wide_hits, 'total': wide_total,
                'rate': pct(wide_hits, wide_total),
            },
        },
        'horizon': horizon,
        'rule': rule,
        'cases': cases,
    }


def _check_breakout(fut_closes, fut_highs, fut_vols, pivot, rule, volume_pct, avg_vol):
    """
    يتحقق إذا تحقق شرط الاختراق خلال النافذة المستقبلية.
    fut_* : مصفوفات الجلسات بعد يوم الإشارة
    """
    vol_ok_fn = (lambda v: v >= avg_vol * (1 + volume_pct / 100)) if (volume_pct and avg_vol) else (lambda v: True)

    if rule == 'touch':
        for h, v in zip(fut_highs, fut_vols):
            if h >= pivot and vol_ok_fn(v):
                return True

    elif rule == 'close':
        for c, v in zip(fut_closes, fut_vols):
            if c > pivot and vol_ok_fn(v):
                return True

    elif rule == 'two_closes':
        prev_above = False
        for c, v in zip(fut_closes, fut_vols):
            above = c > pivot and vol_ok_fn(v)
            if above and prev_above:
                return True
            prev_above = above

    return False


def reference_class_to_text(rc, sym, pivot, horizon):
    """
    يحوّل نتيجة compute_reference_class إلى نص عربي منهجي للوكلاء A وB وC وD.

    يطبّق منهجية Base Rate Book (Mauboussin/Credit Suisse):
    - Outside view أولاً: معدل الفئة المرجعية هو نقطة الانطلاق الإلزامية
    - جدول معدلات متدرج حسب القرب من pivot (بديل عن رقم واحد مسطّح)
    - صيغة shrinkage صريحة: التعديل بحد أقصى ±12 نقطة بدليل ملموس
    - تحذير صريح من الازدواجية (عوامل دخلت في الفئة الضيقة لا تُضاف مجدداً)
    """
    if rc is None:
        return (
            f'\n\n── الفئة المرجعية المحسوبة ({sym} @ {pivot:.2f}, {horizon} جلسة) ──\n'
            'تعذّر حساب الفئة المرجعية من البيانات التاريخية (بيانات غير كافية).\n'
            'تنبيه: في غياب الفئة المرجعية، ابدأ من 40% كمعدل افتراضي لأسهم SEPA ذات TT،\n'
            'وعدّله بحد أقصى ±10 نقاط بدليل ملموس فقط.\n'
        )

    w  = rc['wide']
    n  = rc['narrow']
    t  = rc.get('tiers', {})
    vn = t.get('very_near', {})

    rule_ar = {
        'close':      'إغلاق فوق المستوى',
        'touch':      'لمس المستوى خلال الجلسة',
        'two_closes': 'إغلاقان متتاليان فوق المستوى',
    }.get(rc['rule'], rc['rule'])

    # ── الجدول المتدرج ──────────────────────────────────────────
    tier_rows = []
    if vn.get('total', 0) >= 20:
        tier_rows.append(
            f'  • ضمن 2% من pivot + TT  → {vn["rate"]}%'
            f'  ({vn["hits"]}/{vn["total"]} حالة)  ← الأقرب لوضع {sym}'
        )
    if n.get('total', 0) >= 10:
        tier_rows.append(
            f'  • ضمن {rc.get("near_pct", 4)}% من pivot + TT → {n["rate"]}%'
            f'  ({n["hits"]}/{n["total"]} حالة)'
        )
    if w.get('total', 0) >= 10:
        tier_rows.append(
            f'  • ضمن 15% من pivot (فئة واسعة) → {w["rate"]}%'
            f'  ({w["hits"]}/{w["total"]} حالة)'
        )

    # ── نقطة الانطلاق الموصى بها ──────────────────────────────
    if vn.get('rate') is not None and vn.get('total', 0) >= 20:
        anchor = vn['rate']
        anchor_src = f'الفئة الضيقة جداً (ضمن 2% من pivot + TT)، N={vn["total"]}'
    elif n.get('rate') is not None and n.get('total', 0) >= 10:
        anchor = n['rate']
        anchor_src = f'الفئة الضيقة (ضمن {rc.get("near_pct", 4)}% من pivot + TT)، N={n["total"]}'
    else:
        anchor = w.get('rate') or 40
        anchor_src = f'الفئة الواسعة (أسفل pivot بـ ≤15%)، N={w.get("total", 0)}'

    lines = [
        f'\n\n══ الفئة المرجعية المحسوبة آلياً — {sym} @ {pivot:.2f} ══',
        f'الشرط: {rule_ar} خلال {horizon} جلسة | المصدر: بيانات 3 سنوات (SP100)',
        '',
        '┌─ جدول المعدلات المتدرجة (outside view) ─────────────',
    ]
    lines += tier_rows if tier_rows else ['  (بيانات غير كافية للتدرج)']
    lines += [
        '└──────────────────────────────────────────────────────',
        '',
        f'★ نقطة الانطلاق الإلزامية: {anchor}%',
        f'  المصدر: {anchor_src}',
        '',
        '┌─ قاعدة Shrinkage (من Base Rate Book) ───────────────',
        '│  التقدير المُعدَّل = نقطة الانطلاق + عامل_تعديل × (تقديرك الخاص − نقطة الانطلاق)',
        '│',
        '│  عامل_تعديل ≈ 0.3 لأسهم SEPA (الحظ يلعب دوراً كبيراً في الاختراق قصير المدى)',
        '│  → الحد الأقصى للتعديل: ±12 نقطة مئوية عن نقطة الانطلاق',
        '│  → لا تتجاوز ±15 نقطة مهما كانت مبررات الحالة الخاصة',
        '│',
        '│  مثال: نقطة الانطلاق 45%، تقديرك الخاص 70%',
        f'│  → المُعدَّل = {anchor}% + 0.3×(70%−{anchor}%) = {anchor + round(0.3*(70-anchor),1)}%',
        '└──────────────────────────────────────────────────────',
        '',
        '⚠ عوامل محسوبة مسبقاً (لا تُضفها ثانيةً):',
        '  • Trend Template (MA50 > MA150 > MA200) → دخل في الفئة الضيقة',
        '  • القرب من pivot (% من pivot) → دخل في الفئة الضيقة',
        '  لا تضف هذين العاملين مجدداً في تعديلاتك — ستضاعف أثرهما.',
        '',
        '✓ عوامل مشروعة للتعديل (لم تدخل في الفئة المرجعية):',
        '  • قوة القطاع النسبية (RS القطاع vs السوق)',
        '  • وجود حدث أرباح أو إعلان وشيك (earnings event)',
        '  • بيئة السوق العامة (SP500 فوق/أسفل MA200)',
        '  • سيولة السهم وحجمه النسبي',
    ]

    if rc['cases']:
        lines += ['', '── أمثلة من الفئة (pivot مثبَّت بما كان معروفاً يوم كل حالة) ──']
        for c in rc['cases'][:6]:
            outcome = '✓' if c['broke_out'] else '✗'
            lines.append(
                f'  {outcome} {c["sym"]} {c["date"]}: '
                f'pivot={c["pivot_i"]}، سعر={c["price_i"]} ({c["pct_from_pivot"]:+.1f}%)'
            )

    return '\n'.join(lines)


def _ai_result_path(sym):
    d = os.path.join(os.path.dirname(__file__), '_ai_results')
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, f'{sym}.json')

def _load_saved_result(sym):
    p = _ai_result_path(sym)
    if os.path.exists(p):
        with open(p, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None

def _save_result(sym, result):
    p = _ai_result_path(sym)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

def _build_agents_summary(raw_runs):
    """تجميع 6 نتائج خام في قائمة agents_grouped"""
    agents_grouped = []
    for i, agent in enumerate(AGENTS):
        r1 = raw_runs[i * 2]
        r2 = raw_runs[i * 2 + 1]
        ok1 = 'error_type' not in r1
        ok2 = 'error_type' not in r2
        v1 = r1.get('verdict') if ok1 else None
        v2 = r2.get('verdict') if ok2 else None
        if ok1 and ok2:
            final_verdict = v1 if v1 == v2 else 'انتظار'
            confidence = 'واثق' if v1 == v2 else 'متردد'
        else:
            final_verdict = None
            confidence = 'متعثر'
        agents_grouped.append({
            'agent': agent['name'], 'model': agent['model'],
            'run1': {'text': r1.get('analysis',''), 'error': r1.get('error'), 'error_type': r1.get('error_type'), 'http_status': r1.get('http_status'), 'ok': ok1},
            'run2': {'text': r2.get('analysis',''), 'error': r2.get('error'), 'error_type': r2.get('error_type'), 'http_status': r2.get('http_status'), 'ok': ok2},
            'verdict1': v1, 'verdict2': v2,
            'final_verdict': final_verdict, 'confidence': confidence,
        })
    return agents_grouped

def _compute_consensus(agents_grouped):
    votes = {'شراء': 0, 'انتظار': 0, 'تجنب': 0}
    for ag in agents_grouped:
        if ag['verdict1']: votes[ag['verdict1']] = votes.get(ag['verdict1'], 0) + 1
        if ag['verdict2']: votes[ag['verdict2']] = votes.get(ag['verdict2'], 0) + 1
    valid = {k: v for k, v in votes.items() if v > 0}
    return (max(valid, key=valid.get) if valid else 'انتظار'), votes

@app.route('/api/ai-analyze/<sym>')
def ai_analyze(sym):
    sym = sym.upper()
    today = datetime.now().strftime('%Y-%m-%d')

    # كاش اليوم — فقط إذا كان ناجحاً كاملاً
    if sym in _ai_cache and _ai_cache[sym]['date'] == today:
        cached = dict(_ai_cache[sym]['result'])
        cached['cached'] = True
        return jsonify(cached)

    try:
        stock_data = get_ai_stock_data(sym)
        if stock_data is None:
            return jsonify({'error': 'No data'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

    from concurrent.futures import ThreadPoolExecutor
    tasks = []
    for agent in AGENTS:
        tasks.append((agent, stock_data, 0.1))
        tasks.append((agent, stock_data, 0.7))

    with ThreadPoolExecutor(max_workers=6) as ex:
        raw_runs = list(ex.map(lambda t: call_agent(t[0], t[1], t[2]), tasks))

    agents_grouped = _build_agents_summary(raw_runs)
    consensus, votes = _compute_consensus(agents_grouped)
    failed_count = sum(1 for ag in agents_grouped if ag['confidence'] == 'متعثر')

    result = {
        'symbol': sym, 'date': today, 'stock_data': stock_data,
        'raw_runs': raw_runs,
        'agents': agents_grouped,
        'consensus': consensus, 'votes': votes,
        'failed_count': failed_count, 'cached': False,
    }

    # حفظ على disk دائماً (حتى لو فيه أخطاء — للاستئناف لاحقاً)
    _save_result(sym, result)
    if failed_count == 0:
        _ai_cache[sym] = {'date': today, 'result': result}

    return jsonify(result)


@app.route('/api/ai-resume/<sym>', methods=['POST'])
def ai_resume(sym):
    """استئناف المراحل المتعثرة فقط"""
    sym = sym.upper()
    saved = _load_saved_result(sym)
    if not saved:
        return jsonify({'error': 'لا توجد نتيجة محفوظة — شغّل التحليل أولاً'}), 404

    stock_data = saved.get('stock_data')
    raw_runs = saved.get('raw_runs', [])
    if not stock_data or len(raw_runs) != len(AGENTS) * 2:
        return jsonify({'error': 'النتيجة المحفوظة غير مكتملة، شغّل التحليل من جديد'}), 400

    retry_indices = [i for i, r in enumerate(raw_runs) if 'error_type' in r]
    skipped = len(raw_runs) - len(retry_indices)

    if not retry_indices:
        saved['cached'] = True
        saved['resume_note'] = 'لا توجد مراحل متعثرة'
        return jsonify(saved)

    from concurrent.futures import ThreadPoolExecutor
    retry_tasks = [(idx, AGENTS[idx // 2], stock_data, 0.1 if idx % 2 == 0 else 0.7) for idx in retry_indices]

    with ThreadPoolExecutor(max_workers=6) as ex:
        new_results = list(ex.map(lambda t: (t[0], call_agent(t[1], t[2], t[3])), retry_tasks))

    for idx, new_r in new_results:
        raw_runs[idx] = new_r

    agents_grouped = _build_agents_summary(raw_runs)
    consensus, votes = _compute_consensus(agents_grouped)
    failed_count = sum(1 for ag in agents_grouped if ag['confidence'] == 'متعثر')
    today = datetime.now().strftime('%Y-%m-%d')

    result = {
        'symbol': sym, 'date': today, 'stock_data': stock_data,
        'raw_runs': raw_runs, 'agents': agents_grouped,
        'consensus': consensus, 'votes': votes,
        'failed_count': failed_count, 'cached': False,
        'resume_note': f'أُعيد تشغيل {len(retry_indices)} مرحلة، احتُفظ بـ {skipped} ناجحة',
    }

    _save_result(sym, result)
    if failed_count == 0:
        _ai_cache[sym] = {'date': today, 'result': result}

    return jsonify(result)


@app.post('/api/ai-forecast/<sym>')
def ai_forecast(sym):
    import math
    from concurrent.futures import ThreadPoolExecutor
    from statistics import median

    options = request.get_json(silent=True)
    if not isinstance(options, dict):
        return jsonify(error='أرسل إعدادات التنبؤ بصيغة JSON.'), 400
    try:
        pivot = float(options['pivot'])
        volume = float(options.get('volume', 0))
    except (KeyError, ValueError, TypeError, OverflowError):
        return jsonify(error='تحقق من مستوى الاختراق وحجم التداول.'), 400
    horizon = options.get('horizon')
    runs = options.get('runs')
    rule = options.get('rule')
    rules = {
        'touch': 'أعلى سعر أثناء الجلسة يساوي المستوى أو يتجاوزه',
        'close': 'إغلاق جلسة فوق المستوى',
        'two_closes': 'إغلاق جلستين متتاليتين فوق المستوى',
    }
    if (not math.isfinite(pivot) or pivot <= 0 or not 0 <= volume <= 500
            or type(horizon) is not int or horizon not in (5, 10, 20, 40)
            or type(runs) is not int or runs not in (1, 2, 3)
            or not isinstance(rule, str) or rule not in rules):
        return jsonify(error='خيارات التنبؤ خارج النطاق المسموح.'), 400

    sym = sym.upper()
    checkpoints = [day for day in (5, 10, 20, 40) if day <= horizon]
    if options.get('preview') is True:
        return jsonify(preview=True, checkpoints=checkpoints)
    if not OPENROUTER_API_KEY:
        return jsonify(error='مفتاح OpenRouter غير مضبوط على الخادم.'), 503

    try:
        stock_data = get_ai_stock_data(sym)
    except Exception:
        return jsonify(error='تعذّر جلب بيانات السهم.'), 502
    if stock_data is None:
        return jsonify(error='بيانات السهم غير متاحة.'), 404

    volume_rule = (
        f' في جلسة التأكيد يجب أن يتجاوز الحجم متوسط الجلسات الخمسين السابقة بنسبة {volume:g}٪.'
        if volume else ''
    )

    # ── حساب الفئة المرجعية آلياً من بيانات SEPA ──
    try:
        rc = compute_reference_class(
            sym=sym, pivot=pivot, horizon=horizon,
            rule=rule, volume_pct=volume,
            universe='sp100',   # يشمل V وMA وكبار القطاع
            near_pct=4.0,
        )
        rc_text = reference_class_to_text(rc, sym, pivot, horizon)
    except Exception as _rc_err:
        rc_text = f'\n\n── الفئة المرجعية ──\nتعذّر الحساب: {_rc_err}\n'

    question = (
        f'هل يخترق {sym} مستوى {pivot:.2f} خلال {horizon} جلسة تداول؟\n'
        f'شروط الحسم: {rules[rule]}.{volume_rule} '
        f'تبدأ النافذة بأول جلسة بعد {stock_data["latest_session"]} وتغلق بنهاية الجلسة رقم {horizon}. '
        'تُحسم بنعم عند تحقق الشرط داخل النافذة، وإلا فلا. '
        'في شرط الإغلاق مرتين يجب أن يقع الإغلاقان داخل النافذة وفي جلستين متتاليتين. '
        'الجلسات المغلقة رسميًا لا تُعد. يُرجع إلى سجل OHLCV اليومي في Yahoo Finance، '
        'مع تعديل مستوى الحسم وسلسلة الأسعار على أساس متسق في حال تجزئة السهم.\n'
        f'لقطة SEPA عند البدء (Yahoo Finance): {json.dumps(stock_data, ensure_ascii=False)}'
        f'{rc_text}'
    )
    jid, error = pipeline.start_job(
        question, None, options.get('review') is True, False,
        samples=runs, reuse_facts=options.get('reuse') is True,
        low_temp=options.get('stable') is True,
    )
    if error:
        return jsonify(error='يوجد تنبؤ جارٍ. انتظر اكتماله.'), 409
    return jsonify(job_id=jid, symbol=sym, latest_session=stock_data['latest_session']), 202


@app.get('/api/ai-forecast/jobs/<job_id>')
def ai_forecast_status(job_id):
    with pipeline.LOCK:
        job = pipeline.JOBS.get(job_id)
        if job is None:
            return jsonify(error='التنبؤ غير متاح.'), 404
        status = job['status']
        data = dict(status=status, nodes=dict(job['nodes']), cost=job['cost'],
                    node_errors=dict(job.get('node_errors', {})))
        run_id = job['run_id']
    if status == 'error':
        data['error'] = 'تعذر إكمال التنبؤ. راجع سجل الخادم وإعدادات OpenRouter.'
        app.logger.warning('Futuribles job failed: %s', job['error'])
    if status == 'done':
        result = json.loads((pipeline.F.RUNS_DIR / run_id / 'result.json').read_text(encoding='utf-8'))
        data['result'] = {key: result[key] for key in (
            'incomplete', 'missing', 'facts_reused', 'forecasters', 'median_final',
            'partial_median', 'supervisor', 'synth', 'spread',
        )}
        data['result']['run_id'] = run_id  # لحفظه في localStorage بالواجهة
    return jsonify(data)


@app.post('/api/ai-forecast/resume/<job_id>')
def ai_forecast_resume(job_id):
    """يستأنف المراحل المتعثرة في تنبؤ سابق (بـ job_id من الذاكرة أو فهرس القرص)."""
    body = request.get_json(silent=True) or {}
    failed_nodes = body.get('failed_nodes')  # قائمة اختيارية — None يعني كل المتعثرين
    new_jid, error = pipeline.start_resume(job_id, failed_nodes)
    if error == 'job_not_found':
        return jsonify(error='التنبؤ الأصلي غير متاح.'), 404
    if error == 'no_run_id':
        return jsonify(error='لا توجد نتيجة محفوظة للتنبؤ الأصلي.'), 409
    if error == 'busy':
        return jsonify(error='يوجد تنبؤ جارٍ. انتظر اكتماله.'), 409
    return jsonify(job_id=new_jid, resumed_from=job_id), 202


@app.post('/api/ai-forecast/resume-run/<run_id>')
def ai_forecast_resume_by_run(run_id):
    """استئناف مباشر من run_id — يعمل بعد إعادة النشر حتى لو ضاع job_id من الذاكرة."""
    body = request.get_json(silent=True) or {}
    failed_nodes = body.get('failed_nodes')
    new_jid, error = pipeline.start_resume_by_run_id(run_id, failed_nodes)
    if error == 'no_run_id':
        return jsonify(error='لا توجد نتيجة محفوظة لهذا التشغيل.'), 404
    if error == 'busy':
        return jsonify(error='يوجد تنبؤ جارٍ. انتظر اكتماله.'), 409
    return jsonify(job_id=new_jid, resumed_from=run_id), 202


_balance_badge_lock = threading.Lock()
_balance_badge_cache = (0, None)


@app.get('/api/balance')
def api_balance():
    """Read balance metadata without making a model request."""
    from time import monotonic
    global _balance_badge_cache
    with _balance_badge_lock:
        expires, payload = _balance_badge_cache
        if monotonic() >= expires:
            payload = _read_balance_badge()
            _balance_badge_cache = (monotonic() + 60, payload)
    response = jsonify(payload)
    response.headers['Cache-Control'] = 'no-store'
    return response


def _read_balance_badge():
    from math import isfinite

    management_key = os.environ.get('OPENROUTER_MANAGEMENT_KEY')

    def read_data(endpoint, key):
        if not key:
            return {}
        try:
            response = _requests.get(
                f'https://openrouter.ai/api/v1/{endpoint}',
                headers={'Authorization': f'Bearer {key}'},
                timeout=8,
            )
            response.raise_for_status()
            data = response.json().get('data')
            return data if isinstance(data, dict) else {}
        except (ValueError, _requests.RequestException):
            return {}

    def amount(value):
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if isfinite(number) else None

    credits = read_data('credits', management_key or OPENROUTER_API_KEY)
    total = amount(credits.get('total_credits'))
    used = amount(credits.get('total_usage'))
    account = round(total - used, 4) if total is not None and used is not None else None
    remaining = amount(read_data('key', OPENROUTER_API_KEY).get('limit_remaining'))
    if account is not None:
        spendable = min(account, remaining) if remaining is not None else account
        return {'available': round(spendable, 2), 'scope': 'available'}
    return {'available': round(remaining, 2) if remaining is not None else None,
            'scope': 'key_limit' if remaining is not None else None}


@app.get('/api/ai-forecast/latest-run')
def ai_forecast_latest_run():
    """يُعيد معلومات آخر تشغيل مكتمل — مفيد بعد إعادة النشر لاستعادة run_id."""
    run_id = pipeline.latest_run_id()
    if not run_id:
        return jsonify(error='لا يوجد تشغيل سابق.'), 404
    result_path = pipeline.F.RUNS_DIR / run_id / 'result.json'
    try:
        result = json.loads(result_path.read_text(encoding='utf-8'))
        return jsonify(
            run_id=run_id,
            incomplete=result.get('incomplete', False),
            missing=result.get('missing', []),
            title=result.get('title', '')[:120],
            date=result.get('date', ''),
            median_final=result.get('median_final'),
            partial_median=result.get('partial_median'),
            supervisor=result.get('supervisor'),
        )
    except Exception as e:
        return jsonify(error=f'تعذّر قراءة النتيجة: {e}'), 500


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
