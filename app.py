"""
SEPA Scanner — Minervini Method
تطبيق Python محلي يجلب البيانات مباشرة بدون proxy
تشغيل: python app.py  ثم افتح http://localhost:5000
"""

from flask import Flask, jsonify, request, render_template_string
from concurrent.futures import ThreadPoolExecutor
import futuribles_pipeline as pipeline
import sepa_engine as E
import turtle_engine as TT
import swan_engine as SW
import compare_engine as CMP
import market_data as D
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import threading
import time
import json
import os
import re
import hmac

app = Flask(__name__)

# ─── الحماية ───
# الواجهة تُخدَم من الخادم نفسه، فلا حاجة لفتح CORS لكل المواقع.
# إن ضبطت ALLOWED_ORIGIN فقط يُسمح لذلك الأصل.
ALLOWED_ORIGIN = os.environ.get('ALLOWED_ORIGIN', '')
# إن ضبطت APP_TOKEN تصبح مسارات الذكاء الاصطناعي (التي تستهلك رصيد OpenRouter)
# محمية برمز. افتح الواجهة مرة واحدة بـ ?token=الرمز فيُحفظ في المتصفح.
APP_TOKEN = os.environ.get('APP_TOKEN', '')
_PROTECTED = ('/api/ai-', '/api/balance')


@app.before_request
def require_token():
    if not APP_TOKEN or request.method == 'OPTIONS':
        return None
    if request.path.startswith(_PROTECTED):
        got = request.headers.get('X-Access-Token') or request.args.get('token', '')
        if not hmac.compare_digest(got, APP_TOKEN):
            return jsonify(error='رمز الدخول مطلوب (APP_TOKEN).'), 401
    return None


@app.after_request
def add_cors(response):
    if ALLOWED_ORIGIN:
        response.headers['Access-Control-Allow-Origin'] = ALLOWED_ORIGIN
        response.headers['Access-Control-Allow-Headers'] = 'Content-Type,X-Access-Token'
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
# قائمة واسعة من كل القطاعات (نفس كون RS) — أقل انحيازاً للقادة المعروفين
LISTS['broad'] = D.RS_UNIVERSE

# ═══════════════════════════════════════════════════════════
# التحليل — يعتمد على sepa_engine (حسابات) و market_data (بيانات)
# ═══════════════════════════════════════════════════════════
def fetch_stock_data(sym):
    """سنتان من البيانات اليومية (لقياس صعود MA200 لأربعة أشهر)."""
    bars = D.history(sym, '2y')
    return {'bars': bars, 'source': 'yfinance', 'sym': sym} if bars else None


def analyze_stock(sym, raw_data, with_fundamentals=True):
    bars = raw_data['bars']
    aligned = D.aligned_bench(bars, D.bench_bars())
    # خط RS يحتاج محاذاة تامة بالتواريخ مع SPY
    bench_closes = aligned[1] if aligned and len(aligned[0]) == len(bars) else None
    fund = D.fundamentals(sym) if with_fundamentals else None
    res = E.analyze(sym, bars, bench_closes=bench_closes,
                    rs_universe=D.rs_universe_values(), fundamentals=fund,
                    market=D.market(), source=raw_data.get('source', 'yfinance'))
    if res is not None and bench_closes is None and aligned:
        # تواريخ ناقصة: نحسب خط RS على التواريخ المشتركة فقط
        res['rs_line'] = E.rs_line_stats(aligned[0], aligned[1])
    return res


# ═══════════════════════════════════════════════════════════
# اختيار النظام: مينرفيني (الافتراضي) أو السلاحف أو البجعات السوداء
# كل مسار يقبل system=turtle أو system=swan. وبدونه يبقى سلوك مينرفيني كما كان.
# ═══════════════════════════════════════════════════════════
def is_turtle(args):
    return args.get('system') == 'turtle'


def is_swan(args):
    return args.get('system') == 'swan'


_swan_ratios = {}      # نسب فاوستمان لمن تجاوز 100% في آخر مسح، لترتيب سهم يُطلب وحده


def swan_scan(list_id, progress=lambda x: None):
    """عائد رأس المال ونسبة فاوستمان لكل سهم في القائمة، ثم الترتيب. ما فشل جلبه يُعدّ ولا يُخفى."""
    tickers = list(dict.fromkeys(LISTS.get(list_id, LISTS['sp100'])))
    data = D.history_many(tickers, '2y')
    progress(0.25)
    need = [s for s in data if s not in SW.FINANCIALS]
    fund = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        for k, (sym, f) in enumerate(zip(need, ex.map(D.balance, need)), 1):
            fund[sym] = f
            progress(0.25 + 0.75 * k / len(need))
    items = [d for d in (SW.analyze(sym, bars, fund.get(sym)) for sym, bars in data.items()) if d]
    out = SW.rank(items)
    ratios = {d['sym']: d['faustmann'] for d in out if d['rank']}
    if ratios:
        _swan_ratios.clear()
        _swan_ratios.update(ratios)
    return {'items': out, 'scanned': len(tickers), 'missing': [t for t in tickers if t not in data or (t in fund and not fund[t])]}


def swan_analyze(sym):
    bars = D.history(sym, '2y')
    if not bars:
        return None
    f = None if sym in SW.FINANCIALS else D.balance(sym, check_currency=True)
    d = SW.analyze(sym, bars, f)
    if d and f and f.get('currency'):
        d['why'] = 'currency'
    return SW.place(d, [v for s, v in _swan_ratios.items() if s != sym]) if d else None


def turtle_scan(list_id, allow_short):
    """كل سهم فيه إشارة أو اتجاه قائم أو مستوى دخول ضمن 3N. الإشارات أولاً، ثم الأقرب."""
    tickers = list(dict.fromkeys(LISTS.get(list_id, LISTS['sp100'])))
    out = []
    for sym, bars in D.history_many(tickers, '2y').items():
        d = TT.analyze(sym, bars, allow_short=allow_short)
        if d and d['status'] != 'none':
            out.append(d)
    return sorted(out, key=TT.sort_key)


# ═══════════════════════════════════════════════════════════
# API endpoints
# ═══════════════════════════════════════════════════════════
@app.route('/api/analyze/<sym>')
def api_analyze(sym):
    sym = sym.upper()
    if is_swan(request.args):
        d = swan_analyze(sym)
        return jsonify(d) if d else (jsonify({'error': f'فشل جلب بيانات {sym}'}), 404)
    if is_turtle(request.args):
        bars = D.history(sym, '2y')
        if not bars:
            return jsonify({'error': f'فشل جلب بيانات {sym}'}), 404
        d = TT.analyze(sym, bars, allow_short=request.args.get('short') == '1')
        return jsonify(d) if d else (jsonify({'error': 'بيانات غير كافية'}), 400)
    raw = fetch_stock_data(sym)
    if not raw:
        return jsonify({'error': f'فشل جلب بيانات {sym}'}), 404
    result = analyze_stock(sym, raw)
    if not result:
        return jsonify({'error': 'بيانات غير كافية'}), 400
    return jsonify(result)


@app.route('/api/scan')
def api_scan():
    """
    مسح قائمة كاملة بجلب جماعي واحد.
    min_tt: أدنى عدد من شروط Trend Template للعرض (افتراضي 6).
    'qualified' = اجتاز الشروط الثمانية كلها، وهو شرط مينيرفيني للشراء.
    الأرباح تُجلب فقط للأسهم التي اجتازت 7 شروط فأكثر (توفيراً للوقت).
    """
    list_id = request.args.get('list', 'sp100')
    if is_turtle(request.args):
        return jsonify(turtle_scan(list_id, request.args.get('short') == '1'))
    try:
        min_tt = max(0, min(8, int(request.args.get('min_tt', 6))))
    except ValueError:
        min_tt = 6
    tickers = list(dict.fromkeys(LISTS.get(list_id, LISTS['sp100'])))
    data = D.history_many(tickers, '2y')
    D.rs_universe_values()  # تسخين الكاش مرة واحدة
    prelim = {}
    for sym, bars in data.items():
        d = analyze_stock(sym, {'bars': bars, 'source': 'yfinance'}, with_fundamentals=False)
        if d and d['tt_pass'] >= min_tt:
            prelim[sym] = d
    strong = [s for s, d in prelim.items() if d['tt_pass'] >= 7]
    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(D.fundamentals, strong))
    results = []
    for sym, d in prelim.items():
        if sym in strong:
            d = analyze_stock(sym, {'bars': data[sym], 'source': 'yfinance'}, with_fundamentals=True)
        results.append(d)
    results.sort(key=lambda x: (x['qualified'], x['sepa_score']), reverse=True)
    return jsonify(results)


@app.route('/api/swan/market')
def api_swan_market():
    """مقياس التشوّه وعقد التحوّط اليوم. كل جزء قد يغيب وحده."""
    ms = D.distortion()
    return jsonify({'ms': {**ms, 'rows': [[r['t'], r['ms'], r['quartile']] for r in ms['rows']]}, 'hedge': D.hedge_market()})


@app.route('/api/swan/risk')
def api_swan_risk():
    r = D.risk()
    return jsonify(r) if r else (jsonify({'error': 'تعذّر جلب مقاييس السوق'}), 503)


@app.route('/api/swan/put')
def api_swan_put():
    try:
        strike, expiry = float(request.args['strike']), datetime.strptime(request.args['expiry'], '%Y-%m-%d').date().isoformat()
        if not 0 < strike < 1e6:
            raise ValueError
    except (KeyError, ValueError):
        return jsonify({'error': 'عقد غير صالح'}), 400
    v = D.put_value(strike, expiry)
    return jsonify(v) if v else (jsonify({'error': 'تعذّر جلب السعر'}), 503)


@app.route('/api/swan/scan/start', methods=['POST'])
def api_swan_scan():
    """قراءة الميزانيات بطيئة، فيعمل المسح في الخلفية. تُقرأ حالته من مسار حالة الاختبار نفسه."""
    import uuid
    list_id = (request.get_json(silent=True) or {}).get('list')
    list_id = list_id if list_id in LISTS else 'sp100'
    with _bt_lock:
        busy = next((k for k, j in _BT_JOBS.items() if j.get('scan') == list_id and j['status'] == 'computing'), None)
        if busy:
            return jsonify({'job': busy})
        jid = uuid.uuid4().hex[:12]
        job = _BT_JOBS[jid] = {'status': 'computing', 'progress': 0, 'scan': list_id}

    def work():
        try:
            job.update(result=swan_scan(list_id, lambda x: job.update(progress=x)), progress=1)
            job['status'] = 'done'
        except Exception as e:
            print(f'فشل مسح البجعات: {e}')
            job.update(status='error', error=str(e)[:200])

    threading.Thread(target=work, daemon=True).start()
    return jsonify({'job': jid})


@app.route('/api/market')
def api_market():
    return jsonify(D.market() or {'market_ok': None, 'market_label': 'غير معروف'})


@app.route('/api/market-env')
def api_market_env():
    """البوابة الخامسة: بيئة السوق ونسبة التعرّض المقترحة."""
    try:
        env = D.market_env()
    except Exception as e:
        print(f'تعذّر حساب بيئة السوق: {e}')
        env = None
    if not env:
        return jsonify({'error': 'تعذّر حساب بيئة السوق'}), 503
    return jsonify(env)


@app.route('/api/monitor/<sym>')
def api_monitor(sym):
    """
    محركا المراقبة والخروج (ورقي فقط).
    date/entry/stop: من سجل الصفقات إن وُجد مركز. وإلا نبحث عن آخر اختراق خلال 30 جلسة.
    target: نسبة هدف البيع الجزئي (افتراضياً 20%).
    """
    import trade_engine as T
    sym = sym.upper()
    bars = D.history(sym, '2y')
    if not bars or len(bars) < 80:
        return jsonify({'error': 'بيانات غير كافية'}), 404

    def num(k):
        try:
            v = float(request.args.get(k, ''))
            return v if v > 0 else None
        except ValueError:
            return None

    if is_turtle(request.args):
        try:
            # الوحدات من السجل: "سعر:N,سعر:N"
            units = [{'price': float(a), 'n': float(b)} for a, b in
                     (u.split(':') for u in request.args.get('units', '').split(',') if u)][:TT.MAX_UNITS]
            if any(not (0 < x < 1e9) for u in units for x in u.values()):
                raise ValueError
        except ValueError:
            return jsonify({'error': 'وحدات غير صالحة'}), 400
        res = TT.monitor(bars, date=request.args.get('date') or None, entry=num('entry'), n0=num('n'),
                         direction=-1 if request.args.get('dir') == '-1' else 1,
                         system=1 if request.args.get('sys') == '1' else 2,
                         units=units, stop=num('stop'), last_date=request.args.get('last_date'))
        return jsonify({'sym': sym, **res}), 400 if res.get('error') else 200

    date = request.args.get('date') or None
    entry, stop, pivot = num('entry'), num('stop'), num('pivot')
    target = num('target') or 20.0
    source = 'position'
    bo = None
    if date:
        idx = T.index_of_date(bars, date)
        if idx is None:
            return jsonify({'error': 'تاريخ الدخول بعد آخر بيانات متاحة'}), 400
    else:
        bo = T.find_breakout(bars)
        if not bo:
            return jsonify({'breakout': None, 'source': 'none'})
        idx, source = bo['idx'], 'breakout'
        pivot = pivot or bo['pivot']
    entry = entry or bars[idx]['c']
    pivot = pivot or entry
    stop = stop if stop and stop < entry else round(entry * 0.925, 2)
    return jsonify({
        'sym': sym, 'source': source, 'breakout': bo,
        'monitor': T.monitor(bars, idx, entry, pivot, stop),
        'exits': T.simulate_exits(bars, idx, entry, stop, target_pct=target),
    })


# ═══════════════════════════════════════════════════════════
# الاختبار التاريخي والتعلّم (ورقي فقط) — يعمل في خيط مستقل لأن جلب 5 سنوات يأخذ وقتاً
# ═══════════════════════════════════════════════════════════
_BT_JOBS = {}
_BT_CACHE = {}
_bt_lock = threading.Lock()


def _bt_cfg(args):
    def f(k, lo, hi, d):
        try:
            return max(lo, min(hi, float(args.get(k, d))))
        except (TypeError, ValueError):
            return d
    if is_swan(args):
        return {'system': 'swan', 'budget': f('budget', 0.1, 3, 0.5), 'otm': f('otm', 10, 40, 30),
                'iv_shift': f('iv_shift', -10, 20, 0), 'cost': f('cost', 0, 50, 10)}
    if is_turtle(args):
        return {
            'system': 'turtle', 'list': args.get('list') if args.get('list') in LISTS else 'leaders30',
            'years': int(f('years', 3, 10, 5)), 'short': args.get('short') in (True, '1', 'on'),
            'risk': f('risk', 0.25, 2, 2), 'cost': f('cost', 0, 2, 0.2), 'leverage': f('leverage', 1, 4, 1),
        }
    return {
        'list': args.get('list') if args.get('list') in LISTS else 'leaders30',
        'years': int(f('years', 3, 10, 5)),
        'target': f('target', 3, 50, 10), 'stop': f('stop', 2, 10, 5),
        'horizon': int(f('horizon', 5, 60, 20)), 'cost': f('cost', 0, 2, 0.2),
        'trail_pct': f('trail_pct', 5, 25, 10),
    }


def swan_backtest(cfg, job):
    """المؤشر وحده مقابل المؤشر المتحوّط. SPY بالتوزيعات منذ 1993، ومؤشر S&P 500 الأقدم لاختبار الكتاب."""
    ms = D.distortion()
    spy, vix = D.history('SPY', 'max'), D.history('^VIX', 'max')
    job.update(progress=0.3)
    havens = {k: D.history(t, 'max') for k, (t, _) in SW.HAVENS.items()}
    old = D.history('^GSPC', 'max')
    job.update(status='computing', progress=0.6)
    res = SW.run_backtest(spy, vix, havens, ms, cfg)
    res['book'] = SW.book_test([b for b in old or [] if b['t'] >= '1945-10-01'], ms, cfg)
    res['ms_source'] = ms['source']
    res['run_at'] = datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ')
    return res


@app.route('/api/backtest/start', methods=['POST'])
def api_backtest_start():
    import backtest_engine as B
    import uuid
    cfg = _bt_cfg(request.get_json(silent=True) or request.args)
    key = json.dumps(cfg, sort_keys=True)
    with _bt_lock:
        hit = _BT_CACHE.get(key)
        if hit and time.time() - hit[0] < 6 * 3600:
            jid = uuid.uuid4().hex[:12]
            _BT_JOBS[jid] = {'status': 'done', 'progress': 1, 'result': hit[1], 'cached': True}
            return jsonify({'job': jid})
    jid = uuid.uuid4().hex[:12]
    _BT_JOBS[jid] = {'status': 'fetching', 'progress': 0}

    def work():
        job = _BT_JOBS[jid]
        try:
            if is_swan(cfg):
                res = swan_backtest({k: v for k, v in cfg.items() if k != 'system'}, job)
                if not res.get('error'):
                    with _bt_lock:
                        _BT_CACHE[key] = (time.time(), res)
                job.update(status='done', progress=1, result=res)
                return
            tickers = list(dict.fromkeys(LISTS[cfg['list']]))
            data = D.history_many(tickers, f"{cfg['years']}y")
            job.update(status='computing', progress=0.3)
            step = lambda x: job.update(progress=0.3 + 0.6 * x)
            if is_turtle(cfg):
                res = TT.run_backtest(data, {k: cfg[k] for k in ('short', 'risk', 'cost', 'leverage')}, progress=step)
            else:
                res = B.run_backtest(data, {k: cfg[k] for k in ('target', 'stop', 'horizon', 'cost', 'trail_pct')},
                                     progress=step)
            res['universe'] = cfg['list']
            res['lookback_years'] = cfg['years']
            res['run_at'] = datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ')
            with _bt_lock:
                _BT_CACHE[key] = (time.time(), res)
            job.update(status='done', progress=1, result=res)
        except Exception as e:
            print(f'فشل الاختبار التاريخي: {e}')
            job.update(status='error', error=str(e)[:200])

    threading.Thread(target=work, daemon=True).start()
    return jsonify({'job': jid})


@app.route('/api/backtest/status/<jid>')
def api_backtest_status(jid):
    job = _BT_JOBS.get(jid)
    if not job:
        return jsonify({'error': 'not_found'}), 404
    return jsonify(job)


@app.route('/api/compare', methods=['POST'])
def api_compare():
    """المحفظة الورقية مقابل SPY من يوم بدء المقارنة. السجل في المتصفح، ولا نحفظ منه شيئاً هنا."""
    try:
        capital, start, after, trades = CMP.parse(request.get_json(silent=True) or {})
    except ValueError:
        return jsonify({'error': 'bad_request'}), 400
    # أسبوعان قبل البداية، حتى نجد آخر إغلاق قبلها مهما طالت العطلة
    since = (datetime.strptime(start, '%Y-%m-%d') - timedelta(days=14)).strftime('%Y-%m-%d')
    puts = [t for t in trades if t['kind'] == 'put']
    want = {t['sym'] for t in trades if t['kind'] == 'stock'} | {D.BENCH} | ({'^VIX'} if puts else set())
    if len(want) > 150:
        return jsonify({'error': 'bad_request'}), 400
    prices = D.raw_history(sorted(want), since)
    if not prices.get(D.BENCH):
        return jsonify({'error': 'no_index'}), 503
    for t in puts:
        if not t['exit']:
            v = D.put_value(t['strike'], t['expiry'])
            t['quote'] = v and v['price']
    res = CMP.compare(capital, start, after, trades, prices[D.BENCH], prices, prices.get('^VIX') or [])
    return jsonify(res), 503 if res.get('error') else 200


@app.route('/compare.js')
def compare_js():
    from flask import send_file
    resp = send_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'compare.js'), mimetype='application/javascript')
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


@app.route('/api/lists')
def api_lists():
    return jsonify({k: len(v) for k, v in LISTS.items()})

@app.route('/i18n.js')
@app.route('/turtle.js')
@app.route('/swan.js')
@app.route('/reports.js')
def i18n_js():
    # قاموس الترجمة (الإنجليزية والفرنسية)، وواجهتا السلاحف والبجعات السوداء، والتقارير
    from flask import send_file
    name = request.path.strip('/')
    resp = send_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), mimetype='application/javascript')
    resp.headers['Cache-Control'] = 'no-cache'
    return resp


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
        'model': os.environ.get('AGENT_MODEL_1', 'anthropic/claude-haiku-4.5'),
        'prompt_template': """أنت محلل تقني متخصص في منهجية مينرفيني SEPA.
مهمتك: تقييم جودة القاعدة والنمط التقني فقط.
تجاهل تماماً: الأخبار، المشاعر، التقييمات الأخرى.
ركز على: هل القاعدة صحيحة؟ هل العمق مناسب؟ هل الحجم جاف؟ هل السعر قريب من الـ Pivot؟
بيانات السهم:
{data}
اكتب 3 نقاط تقنية محددة. ثم اكتب في السطر الأخير وحده كلمة واحدة بهذه الصيغة بالضبط:\nالحكم: <شراء|انتظار|تجنب>"""
    },
    {
        'name': 'محلل الزخم والسوق',
        'model': os.environ.get('AGENT_MODEL_2', 'openai/gpt-5-mini'),
        'prompt_template': """أنت محلل زخم متشدد. تبحث عن الأسهم الأقوى في السوق فقط.
مهمتك: هل هذا السهم يتفوق على السوق والقطاع؟
تجاهل: الأنماط التقنية التفصيلية، اهتم فقط بـ: RS Rating (ترتيب مئوي حقيقي)، خط RS مقابل SPY، المسافة من القمة 52 أسبوع، قوة الترند، اتجاه السوق.
قاعدتك الذهبية: إذا كان RS Rating أقل من 90 (أي ليس في أعلى 10%)، الجواب انتظار أو تجنب.
بيانات السهم:
{data}
اكتب 3 نقاط عن الزخم والقوة النسبية. ثم اكتب في السطر الأخير وحده كلمة واحدة بهذه الصيغة بالضبط:\nالحكم: <شراء|انتظار|تجنب>"""
    },
    {
        'name': 'محلل المخاطر المشكك',
        'model': os.environ.get('AGENT_MODEL_3', 'google/gemini-3.6-flash'),
        'prompt_template': """أنت محلل مخاطر متشكك بطبيعتك. مهمتك إيجاد كل الأسباب التي قد تجعل هذا السهم يفشل.
تجاهل الإيجابيات، ابحث عن: هل القاعدة عميقة جداً؟ هل السهم بعيد عن الـ Pivot؟ هل MA200 تتراجع؟ هل هناك مخاطر؟
قاعدتك: الشراء يتطلب أدلة قوية جداً، وإلا فالجواب انتظار أو تجنب.
بيانات السهم:
{data}
اكتب 3 نقاط عن المخاطر والمحاذير. ثم اكتب في السطر الأخير وحده كلمة واحدة بهذه الصيغة بالضبط:\nالحكم: <شراء|انتظار|تجنب>"""
    },
]

# كاش نتائج AI — يوم واحد لكل سهم
_ai_cache = {}  # {sym: {'date': 'YYYY-MM-DD', 'result': {...}}}

_VERDICT_RE = re.compile(r'الحكم\s*[:：]\s*\**\s*(شراء|انتظار|تجنب)')


def parse_verdict(text):
    """
    يقرأ الحكم من آخر سطر "الحكم: ..." فقط.
    النسخة القديمة كانت تبحث عن كلمة "شراء" في النص كله أولاً،
    فتنحاز للشراء كلما ذكر النموذج الكلمة في تحليله.
    """
    hits = _VERDICT_RE.findall(text or '')
    if hits:
        return hits[-1]
    # احتياط: آخر سطر غير فارغ إن احتوى كلمة واحدة فقط من الثلاث
    lines = [l for l in (text or '').strip().splitlines() if l.strip()]
    if lines:
        found = [w for w in ('شراء', 'انتظار', 'تجنب') if w in lines[-1]]
        if len(found) == 1:
            return found[0]
    return None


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
                  'max_tokens': 1200 if forecast_prompt else 700, 'temperature': temperature,
                  # النماذج المفكّرة قد تستهلك الحد في التفكير فيأتي الرد فارغاً
                  'reasoning': {'effort': 'low'}},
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
            verdict = parse_verdict(text)
            if verdict is None:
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
    """
    لقطة كاملة لمحرك SEPA تُرسل للوكلاء.
    النسخة القديمة لم ترسل pivot ولا RS ولا عمق القاعدة ولا الحجم،
    رغم أن الوكلاء مطالبون بتقييمها، فكانوا يخمّنون.
    """
    raw = fetch_stock_data(sym)
    if not raw:
        return None
    d = analyze_stock(sym, raw)
    if not d:
        return None
    fund = d.get('fundamentals') or {}
    rsl = d.get('rs_line') or {}
    return {
        'symbol': sym,
        'latest_session': d['last_date'],
        'price': d['cur'],
        'ma50': d['m50'], 'ma150': d['m150'], 'ma200': d['m200'],
        'ma200_rising_1m': d['ma200_rising'], 'ma200_rising_4m': d.get('ma200_up_4m'),
        'high_52w': d['hi52'], 'low_52w': d['lo52'],
        'pct_from_high': round((d['cur'] / d['hi52'] - 1) * 100, 1),
        'pct_from_low': round((d['cur'] / d['lo52'] - 1) * 100, 1),
        'trend_template_passed': f"{d['tt_pass']}/8",
        'trend_template_failed': [t['name'] for t in d['tt'] if not t['pass']],
        'rs_rating_percentile': d['rs_rating'],
        'rs_line_at_52w_high': rsl.get('rs_line_new_high'),
        'outperformance_vs_spy_1y_pct': rsl.get('vs_spy_1y'),
        'market': (d.get('market') or {}).get('market_label'),
        'base_status': d['base_status'], 'vcp_valid': d['vcp_valid'],
        'base_length_weeks': d['base_len_weeks'], 'base_depth_pct': d['base_depth'],
        'contractions_depth_pct': [c['depth'] for c in d['contractions']],
        'vcp_issues': d['vcp_reasons'],
        'pivot': d['pivot'], 'pct_below_pivot': d['pivot_dist'], 'extended_above_pivot': d['extended'],
        'stop': d['stop'], 'risk_pct': d['risk_pct'],
        'volume_5d_vs_50d_pct': d['vol_pct'], 'progressive_volume_dryup': d['progressive_dryup'],
        'tight_closes_10d_pct': d['tight_closes_pct'], 'nr7': d['is_nr7'],
        'eps_growth_last_q_pct': fund.get('eps_growth_q'),
        'eps_growth_prev_q_pct': fund.get('eps_growth_prev_q'),
        'sales_growth_last_q_pct': fund.get('rev_growth_q'),
        'eps_accelerating': fund.get('eps_accelerating'),
        'annual_eps_up': fund.get('annual_eps_up'),
        'sepa_score': d['sepa_score'], 'engine_action': d['action'],
    }


def compute_reference_class(sym, pivot, horizon, rule='close', volume_pct=0,
                             universe='sp100', near_pct=4.0):
    """
    تحسب الفئة المرجعية من بيانات تاريخية فعلية (3 سنوات).

    إصلاحات مقارنة بالنسخة السابقة:
    - أحداث غير متداخلة: بعد احتساب حالة لسهم ما، لا تُحتسب حالة جديدة له
      قبل مرور horizon جلسة. كانت النسخة القديمة تعدّ كل يوم حالة مستقلة،
      فتتكرر الحالة الواحدة عشرات المرات وتتضخم N.
    - شرط Trend Template إلزامي في الفئة الضيقة: الحالات التي لا تملك 200 جلسة
      سابقة تُستبعد بدل أن تُقبل تلقائياً.
    - المتوسطات تشمل يوم الإشارة نفسه (كما في الماسح).
    - جلب جماعي متوازٍ مع تخزين مؤقت، والأمثلة تُختار من الأحدث لا من أول الأسهم.

    يُرجع dict بالبنية نفسها التي يتوقعها reference_class_to_text، أو None.
    """
    tickers = [t for t in dict.fromkeys(LISTS.get(universe, LISTS['sp100'])) if t != sym.upper()]
    data = D.history_many(tickers, '3y')

    wide_hits = wide_total = 0
    narrow_hits = narrow_total = 0
    vn_hits = vn_total = 0
    cases = []

    for t, bars in data.items():
        closes = np.array([b['c'] for b in bars], dtype=float)
        highs = np.array([b['h'] for b in bars], dtype=float)
        vols = np.array([b['v'] for b in bars], dtype=float)
        dates = [b['t'] for b in bars]
        n = len(closes)
        if n < horizon + 260:
            continue
        csum = np.concatenate([[0.0], np.cumsum(closes)])

        def ma(i, p):
            return (csum[i + 1] - csum[i + 1 - p]) / p

        next_wide = next_narrow = 0
        for i in range(200, n - horizon):
            base_high_i = highs[max(0, i - 65):i + 1].max()
            pivot_i = round(base_high_i * 1.001, 2)
            cur_i = closes[i]
            if not (pivot_i * 0.85 <= cur_i < pivot_i):
                continue

            in_narrow = cur_i >= pivot_i * (1 - near_pct / 100)
            tt_ok = False
            if in_narrow:
                m50, m150, m200 = ma(i, 50), ma(i, 150), ma(i, 200)
                tt_ok = cur_i > m50 > m150 > m200 and ma(i - 21, 200) < m200

            count_wide = i >= next_wide
            count_narrow = in_narrow and tt_ok and i >= next_narrow
            if not (count_wide or count_narrow):
                continue

            avg_vol = float(vols[i - 50:i].mean())
            result = _check_breakout(closes[i + 1:i + 1 + horizon], highs[i + 1:i + 1 + horizon],
                                     vols[i + 1:i + 1 + horizon], pivot_i, rule, volume_pct, avg_vol)
            if count_wide:
                wide_total += 1; wide_hits += result; next_wide = i + horizon
            if count_narrow:
                narrow_total += 1; narrow_hits += result; next_narrow = i + horizon
                if cur_i >= pivot_i * 0.98:
                    vn_total += 1; vn_hits += result
                cases.append({
                    'sym': t, 'date': dates[i], 'pivot_i': pivot_i, 'price_i': round(float(cur_i), 2),
                    'pct_from_pivot': round((cur_i / pivot_i - 1) * 100, 1),
                    'broke_out': bool(result), 'horizon': horizon,
                })

    if wide_total == 0 and narrow_total == 0:
        return None

    def pct(h, t):
        return round(h / t * 100, 1) if t else None

    cases.sort(key=lambda c: c['date'], reverse=True)
    return {
        'wide': {'name': f'أسهم {universe.upper()} أسفل pivot بـ ≤15%',
                 'hits': wide_hits, 'total': wide_total, 'rate': pct(wide_hits, wide_total)},
        'narrow': {'name': f'أسهم {universe.upper()} ضمن {near_pct}% من pivot مع Trend Template',
                   'hits': narrow_hits, 'total': narrow_total, 'rate': pct(narrow_hits, narrow_total)},
        'tiers': {
            'very_near': {'label': 'ضمن 2% من pivot مع TT', 'hits': vn_hits, 'total': vn_total,
                          'rate': pct(vn_hits, vn_total)},
            'near': {'label': f'ضمن {near_pct}% من pivot مع TT', 'hits': narrow_hits,
                     'total': narrow_total, 'rate': pct(narrow_hits, narrow_total)},
            'wide': {'label': 'ضمن 15% من pivot (بدون TT)', 'hits': wide_hits,
                     'total': wide_total, 'rate': pct(wide_hits, wide_total)},
        },
        'near_pct': near_pct,
        'horizon': horizon,
        'rule': rule,
        'cases': cases[:20],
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
        f'الشرط: {rule_ar} خلال {horizon} جلسة | المصدر: بيانات 3 سنوات (قائمة الأسهم المرجعية)',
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


def turtle_snapshot(sym, direction):
    """لقطة السلاحف التي تُرسل للمتنبئين: السعر وN والقنوات فقط، بلا أرباح ولا أخبار من المحرك."""
    bars = D.history(sym, '2y')
    d = TT.analyze(sym, bars, allow_short=direction < 0) if bars else None
    if not d:
        return None
    return {
        'symbol': sym, 'latest_session': d['last_date'], 'price': d['cur'], 'method': 'Turtle trend following',
        'direction': 'short' if direction < 0 else 'long',
        'N_atr20': d['n'], 'N_pct_of_price': d['n_pct'], 'N_vs_1y_average': d['n_ratio'],
        'high_20d': d['s1']['long_level'], 'low_20d': d['s1']['short_level'],
        'high_55d': d['s2']['long_level'], 'low_55d': d['s2']['short_level'],
        'high_52w': d['hi52'], 'low_52w': d['lo52'], 'change_1y_pct': d['change_1y'],
        'status': d['status'], 'avg_dollar_volume_20d': d['dollar_vol'],
    }


def turtle_reference_text(sym, level, cur, n, direction, horizon, rule, volume):
    """معدلات أساسية من 3 سنوات: كم مرة كُسرت قناة 55 يوماً خلال المدة، حسب البعد عنها بـN."""
    data = D.history_many([t for t in LISTS['sp100'] if t != sym], '3y')
    rows = TT.reference_class(data, length=55, direction=direction, horizon=horizon,
                              check=lambda c, h, v, lv, av: _check_breakout(c, h, v, lv, rule, volume, av))
    dist = direction * (level - cur) / n
    pick = next((r for r in rows if dist <= r['max_n'] and r['total'] >= 20), None)
    side = 'قمة' if direction > 0 else 'قاع'
    lines = [f'\n\n══ الفئة المرجعية المحسوبة آلياً — {sym} @ {level:.2f} ══',
             f'الحالات: أسهم S&P 100 القريبة من {side} 55 يوماً، خلال 3 سنوات. هل كُسر المستوى خلال {horizon} جلسة؟']
    lo = 0
    for r in rows:
        if r['total']:
            lines.append(f"  • على بعد {lo:g} إلى {r['max_n']:g}N → {r['rate']}%  ({r['hits']}/{r['total']} حالة)"
                         + (f'  ← وضع {sym} الآن ({dist:.1f}N)' if r is pick else ''))
        lo = r['max_n']
    if pick:
        lines.append(f"★ نقطة الانطلاق الإلزامية: {pick['rate']}% (N={pick['total']})")
        lines.append('  الحد الأقصى للتعديل: ±12 نقطة بدليل ملموس.')
    else:
        lines.append('لا توجد حالات كافية على هذا البعد. قدّر بحذر وابتعد عن الأطراف.')
    lines.append('⚠ القرب من المستوى والتقلب (N) داخلان في هذه المعدلات، فلا تُضفهما مرة ثانية.')
    return '\n'.join(lines)


def swan_snapshot():
    """لقطة المؤشر لسؤال الهبوط: السعر وVIX ومقياس التشوّه."""
    bars, vix, ms = D.bench_bars(), D.history('^VIX', '2y'), D.distortion()
    if not bars:
        return None
    c, risk = [b['c'] for b in bars], D.risk()
    gauges = {x['k']: x['value'] for x in risk['dear'] + risk['weak']} if risk else {}
    return {
        'buffett_equities_to_gdp_pct': gauges.get('buffett'), 'shiller_cape': gauges.get('cape'),
        'yield_curve_10y_3m': gauges.get('curve'), 'baa_10y_spread': gauges.get('credit'), 'index_vs_10m_average_pct': gauges.get('trend'),
        'symbol': 'SPY', 'latest_session': bars[-1]['t'], 'price': c[-1], 'method': 'Spitznagel tail hedging (index drop)',
        'direction': 'down', 'VIX': vix[-1]['c'] if vix else None,
        'high_52w': max(b['h'] for b in bars[-252:]), 'low_52w': min(b['l'] for b in bars[-252:]),
        'ma200': round(sum(c[-200:]) / len(c[-200:]), 2), 'change_1y_pct': round((c[-1] / c[-252 if len(c) >= 252 else 0] - 1) * 100, 1),
        'tobin_q': ms['last']['q'], 'distortion_index': ms['last']['ms'], 'distortion_quartile': ms['last']['quartile'],
        'q_quarter': ms['last']['t'],
    }


def swan_reference_text(level, price, horizon, rule):
    """كم مرة هبط SPY بهذا القدر خلال المدة، منذ 1993، ومنذ 2010."""
    bars, ratio = D.history('SPY', 'max') or [], level / price
    check = lambda c, l, lv: _check_breakout([-x for x in c], [-x for x in l], [0] * len(c), -lv, rule, 0, 0)
    lines = [f'\n\n══ الفئة المرجعية المحسوبة آلياً — SPY @ {level:.2f} (هبوط {(1 - ratio) * 100:.1f}%) ══',
             f'هل بلغ المؤشر هذا الهبوط من نقطة البداية خلال {horizon} جلسة؟ نوافذ متتابعة غير متداخلة:']
    rows = [SW.drop_base_rate(bars, ratio, horizon, check, since) for since in (None, '2010-01-01')] if len(bars) > horizon + 1 else []
    for r in rows:
        lines.append(f"  • منذ {r['from']}: {r['rate']}%  (نحو {r['hits']} من {r['windows']} نافذة)")
    if rows:
        lines.append(f"★ نقطة الانطلاق الإلزامية: {rows[0]['rate']}%")
        lines.append('  الحد الأقصى للتعديل: ±8 نقاط بدليل ملموس، مثل VIX مرتفع جداً أو هبوط بدأ فعلاً.')
        lines.append('⚠ الحدث نادر، فالنسبة الصغيرة هي الأصل. وارتفاع مقياس التشوّه لا يحدد التوقيت.')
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
    turtle, swan = is_turtle(options), is_swan(options)
    if swan:
        sym, volume = 'SPY', 0.0      # السؤال عن المؤشر دائماً، ولا شرط على الحجم
    direction = -1 if swan or (turtle and options.get('direction') == -1) else 1
    if direction < 0:
        rules = {
            'touch': 'أدنى سعر أثناء الجلسة يساوي المستوى أو ينزل تحته',
            'close': 'إغلاق جلسة تحت المستوى',
            'two_closes': 'إغلاق جلستين متتاليتين تحت المستوى',
        }
    checkpoints = [day for day in (5, 10, 20, 40) if day <= horizon]
    if options.get('preview') is True:
        return jsonify(preview=True, checkpoints=checkpoints)
    if not OPENROUTER_API_KEY:
        return jsonify(error='مفتاح OpenRouter غير مضبوط على الخادم.'), 503

    try:
        stock_data = swan_snapshot() if swan else turtle_snapshot(sym, direction) if turtle else get_ai_stock_data(sym)
    except Exception:
        return jsonify(error='تعذّر جلب بيانات السهم.'), 502
    if stock_data is None:
        return jsonify(error='بيانات السهم غير متاحة.'), 404
    if swan and pivot >= stock_data['price']:
        return jsonify(error='مستوى الهبوط يجب أن يكون تحت سعر المؤشر الآن.'), 400

    volume_rule = (
        f' في جلسة التأكيد يجب أن يتجاوز الحجم متوسط الجلسات الخمسين السابقة بنسبة {volume:g}٪.'
        if volume else ''
    )

    # ── حساب الفئة المرجعية آلياً من بيانات SEPA ──
    try:
        if swan:
            rc_text = swan_reference_text(pivot, stock_data['price'], horizon, rule)
        elif turtle:
            rc_text = turtle_reference_text(sym, pivot, stock_data['price'], stock_data['N_atr20'],
                                            direction, horizon, rule, volume)
        else:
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
        f'{"هل يكسر" if direction < 0 else "هل يخترق"} {sym} مستوى {pivot:.2f}{" نزولاً" if direction < 0 else ""} خلال {horizon} جلسة تداول؟\n'
        f'شروط الحسم: {rules[rule]}.{volume_rule} '
        f'تبدأ النافذة بأول جلسة بعد {stock_data["latest_session"]} وتغلق بنهاية الجلسة رقم {horizon}. '
        'تُحسم بنعم عند تحقق الشرط داخل النافذة، وإلا فلا. '
        'في شرط الإغلاق مرتين يجب أن يقع الإغلاقان داخل النافذة وفي جلستين متتاليتين. '
        'الجلسات المغلقة رسميًا لا تُعد. يُرجع إلى سجل OHLCV اليومي في Yahoo Finance، '
        'مع تعديل مستوى الحسم وسلسلة الأسعار على أساس متسق في حال تجزئة السهم.\n'
        f'لقطة {"المؤشر" if swan else "السلاحف" if turtle else "SEPA"} عند البدء (Yahoo Finance): {json.dumps(stock_data, ensure_ascii=False)}'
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
        # إيقاف مؤقت (بطلب أو عند نفاد الرصيد): المراحل المكتملة محفوظة ويمكن الاستئناف
        data['paused'] = job.get('paused') or (pipeline.F.PAUSE_REASON['why'] or 'user'
                                                if status == 'running' and pipeline.F.PAUSE.is_set() else None)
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


@app.post('/api/ai-forecast-control/pause')
def ai_forecast_pause():
    """إيقاف مؤقت للتنبؤ الجاري: لا تُرسل طلبات جديدة، وتُحفظ المراحل المكتملة."""
    with pipeline.LOCK:
        running = any(j['status'] == 'running' for j in pipeline.JOBS.values())
    if not running:
        return jsonify(error='لا يوجد تنبؤ جارٍ.'), 409
    pipeline.F.pause('user')
    return jsonify(paused=True)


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
    # محلياً: 127.0.0.1 فقط. على خادم سحابي (PORT مضبوط) أو HOST صريح: 0.0.0.0
    host = os.environ.get('HOST') or ('0.0.0.0' if os.environ.get('PORT') else '127.0.0.1')
    if host == '0.0.0.0' and not APP_TOKEN:
        print('⚠ الخادم مكشوف على الشبكة بلا APP_TOKEN — أي زائر يستطيع استهلاك رصيد OpenRouter.')
    app.run(debug=False, host=host, port=port)
