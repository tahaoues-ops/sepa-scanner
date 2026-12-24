"""
محرك السلاحف — منهج ريتشارد دينيس وويليام إكهارت
================================================
القواعد مأخوذة من الفصل الخامس (The Rules) في كتاب مايكل كوفل
The Complete TurtleTrader. دوال خالصة بلا شبكة:

  - N: متوسط المدى الحقيقي لـ 20 يوماً.
  - النظام الأول S1: دخول عند كسر قمة 20 يوماً (أو قاعها)، وخروج عند كسر 10 أيام عكسية.
    المرشّح: نتجاهل الإشارة إذا كانت إشارة الـ 20 يوماً السابقة رابحة، ولو نظرياً، وأياً كان اتجاهها.
    وإذا فاتتنا بسبب المرشّح ندخل عند كسر 55 يوماً.
  - النظام الثاني S2: دخول عند كسر 55 يوماً، وخروج عند كسر 20 يوماً عكسية.
  - الوقف: 2N من سعر الدخول.
  - التعزيز: وحدة جديدة كل 1N في اتجاه الربح، حتى 5 وحدات، ووقف الكل يتبع آخر وحدة.
  - الحجم: 2% من رأس المال ÷ (2N). وكل تراجع 10% في الحساب يخفّض المخاطرة 20%.

ما لا يحدده الكتاب وحددناه نحن (مذكور في الواجهة أيضاً):
  - إذا وقع الوقف والتعزيز في اليوم نفسه نفترض الوقف أولاً.
  - حد السيولة، وسقف مجموع الوحدات في محاكاة المحفظة.
  - يذكر الكتاب وقف ½N في يوم الدخول الأول، لكن مثاله المحسوب يستعمل 2N من البداية. اتبعنا المثال.
"""

from backtest_engine import wilson, mean_ci, data_version

RULES_VERSION = 'turtle-1.0'
N_LEN = 20
STOP_N = 2.0
ADD_N = 1.0
MAX_UNITS = 5
SYSTEMS = {1: (20, 10), 2: (55, 20)}
MIN_BARS = 80
MIN_DOLLAR_VOL = 20e6      # حد السيولة: اختيارنا، والكتاب يقول «أسواق سائلة» بلا رقم


# ═══════════════════════════════════════════════════════════
# القنوات وN
# ═══════════════════════════════════════════════════════════

def prep(bars):
    """قنوات كل يوم i محسوبة من الأيام السابقة له فقط. وn[i] يشمل اليوم i."""
    o, h, l, c = ([b[k] for b in bars] for k in 'ohlc')
    size = len(bars)
    tr = [h[0] - l[0]] if size else []
    for i in range(1, size):
        tr.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    n = [None] * size
    run = 0.0
    for i in range(size):
        run += tr[i]
        if i >= N_LEN:
            run -= tr[i - N_LEN]
        if i >= N_LEN - 1:
            n[i] = run / N_LEN
    s = {'o': o, 'h': h, 'l': l, 'c': c, 'v': [b['v'] for b in bars], 't': [b['t'] for b in bars], 'n': n}
    for k in (10, 20, 55):
        s[f'hi{k}'] = [max(h[i - k:i]) if i >= k else None for i in range(size)]
        s[f'lo{k}'] = [min(l[i - k:i]) if i >= k else None for i in range(size)]
    return s


def breakout_at(s, i, length):
    """كسر قناة length يوماً في الجلسة i: (الاتجاه، سعر التنفيذ) أو None. الفجوة تُنفَّذ بالافتتاح."""
    hi, lo = s[f'hi{length}'][i], s[f'lo{length}'][i]
    if hi is None or not s['n'][i - 1]:
        return None
    up, dn = s['h'][i] > hi, s['l'][i] < lo
    if up and dn:                       # يوم كسر الطرفين: نأخذ اتجاه الإغلاق
        up = s['c'][i] >= s['o'][i]
        dn = not up
    if up:
        return 1, max(s['o'][i], hi)
    if dn:
        return -1, min(s['o'][i], lo)
    return None


# ═══════════════════════════════════════════════════════════
# حركة مركز واحد
# ═══════════════════════════════════════════════════════════

def open_position(s, i, d, price, system):
    n = s['n'][i - 1]
    return {'dir': d, 'system': system, 'entry_idx': i, 'entry': price, 'n0': n,
            'units': [{'price': price, 'n': n, 'idx': i}], 'stop': price - d * STOP_N * n,
            'exit_idx': None, 'exit': None, 'reason': None, 'ambiguous': False}


def next_add(p):
    u = p['units'][-1]
    return u['price'] + p['dir'] * ADD_N * u['n']


def _close(p, i, price, reason):
    p.update(exit_idx=i, exit=price, reason=reason)


def _after_fill(s, p, i):
    """بعد دخول أو تعزيز داخل اليوم: الإغلاق وراء الوقف يعني أنه ضُرب بعد التنفيذ يقيناً."""
    d = p['dir']
    worst = s['l'][i] if d > 0 else s['h'][i]
    if d * (s['c'][i] - p['stop']) <= 0:
        _close(p, i, p['stop'], 'stop')
    elif d * (worst - p['stop']) <= 0:
        p['ambiguous'] = True


def step(s, p, i, exit_len, max_units=MAX_UNITS):
    """جلسة واحدة لمركز مفتوح: الخروج أولاً (الوقف أو القناة، أيهما أقرب)، ثم التعزيز."""
    d = p['dir']
    chan = s[f'lo{exit_len}'][i] if d > 0 else s[f'hi{exit_len}'][i]
    worst = s['l'][i] if d > 0 else s['h'][i]
    best = s['h'][i] if d > 0 else s['l'][i]
    hit_stop = d * (worst - p['stop']) <= 0
    hit_chan = chan is not None and d * (worst - chan) < 0
    if hit_stop or hit_chan:
        level, reason = p['stop'], 'stop'
        if hit_chan and (not hit_stop or d * (chan - p['stop']) > 0):
            level, reason = chan, 'channel'
        if len(p['units']) < max_units and d * (best - next_add(p)) >= 0:
            p['ambiguous'] = True
        # الفجوة وراء المستوى تُنفَّذ بالافتتاح
        _close(p, i, min(s['o'][i], level) if d > 0 else max(s['o'][i], level), reason)
        return
    while len(p['units']) < max_units and d * (best - next_add(p)) >= 0:
        lvl = next_add(p)
        price = max(s['o'][i], lvl) if d > 0 else min(s['o'][i], lvl)
        n = s['n'][i - 1]
        p['units'].append({'price': price, 'n': n, 'idx': i})
        stop = price - d * STOP_N * n
        p['stop'] = max(p['stop'], stop) if d > 0 else min(p['stop'], stop)
        _after_fill(s, p, i)
        if p['exit_idx'] is not None:
            return


def result_r(p, last=None, cost=0.0):
    """النتيجة بوحدة R: خسارة وحدة واحدة عند وقف 2N = 1R. الوحدات متساوية المخاطرة."""
    px = p['exit'] if p['exit'] is not None else last
    r = 0.0
    for u in p['units']:
        risk = STOP_N * u['n']
        r += (p['dir'] * (px - u['price']) - cost / 100 * u['price']) / risk
    return r


# ═══════════════════════════════════════════════════════════
# النظامان
# ═══════════════════════════════════════════════════════════

def theoretical_s1(s):
    """
    سلسلة إشارات الـ 20 يوماً النظرية (وحدة واحدة، وفي الاتجاهين) لأجل المرشّح.
    state[i]: آخر إشارة كما كانت معروفة قبل الجلسة i، وstate[-1] بعد آخر جلسة.
    """
    size = len(s['c'])
    state = [None] * (size + 1)
    p = last = None
    for i in range(size):
        state[i] = last
        if i <= N_LEN:
            continue
        if p:
            step(s, p, i, 10, 1)
            if p['exit_idx'] is not None:
                last = p
                p = None
        if not p:
            b = breakout_at(s, i, 20)
            # إشارة جديدة في يوم الخروج نفسه مسموحة في الاتجاه المعاكس فقط
            if b and not (last and last['exit_idx'] == i and last['dir'] == b[0]):
                p = open_position(s, i, b[0], b[1], 1)
                _after_fill(s, p, i)
                last = p
                if p['exit_idx'] is not None:
                    p = None
    state[size] = last
    return state


def last_signal_won(sig, i, price):
    """هل كانت آخر إشارة رابحة كما نعرفها قبل الجلسة i؟ المفتوحة تُقاس بالسعر الحالي."""
    if not sig:
        return False
    closed = sig['exit_idx'] is not None and sig['exit_idx'] < i
    px = sig['exit'] if closed else price
    return sig['dir'] * (px - sig['entry']) > 0


def run_system(s, system, dirs=(1, -1), *, use_filter=True, max_units=MAX_UNITS, theo=None):
    """
    يُرجع كل المراكز بالترتيب، والأخير قد يكون مفتوحاً (exit_idx=None).
    النظام الأول يدخل عند 55 يوماً إذا منعه المرشّح، ويُدار ذلك المركز بخروج 20 يوماً.
    """
    size = len(s['c'])
    out, p = [], None
    if system == 1 and use_filter:
        theo = theo or theoretical_s1(s)
    for i in range(56, size):
        if p:
            step(s, p, i, SYSTEMS[p['managed']][1], max_units)
            if p['exit_idx'] is None:
                continue
            p = None
            if out[-1]['reason'] == 'stop':
                continue                 # لا دخول جديد في يوم ضرب الوقف
        entry_len = SYSTEMS[system][0]
        b = breakout_at(s, i, entry_len)
        managed = system
        if system == 1 and use_filter and b and last_signal_won(theo[i], i, b[1]):
            b, managed = breakout_at(s, i, 55), 2
        if not b or b[0] not in dirs or (out and out[-1]['exit_idx'] == i and out[-1]['dir'] == b[0]):
            continue
        p = open_position(s, i, b[0], b[1], system)
        p['managed'] = managed
        _after_fill(s, p, i)
        out.append(p)
        if p['exit_idx'] is not None:
            p = None
    return out


# ═══════════════════════════════════════════════════════════
# حجم الوحدة
# ═══════════════════════════════════════════════════════════

def drawdown_risk(base_risk, equity, peak):
    """كل 10% تراجع من القمة تخفّض المخاطرة 20%: ‏2% ثم 1.6% ثم 1.28%."""
    if not peak or equity >= peak:
        return base_risk
    steps = int((1 - equity / peak) * 100 / 10 + 1e-9)
    return base_risk * 0.8 ** steps


def unit_shares(equity, risk_pct, n):
    return equity * risk_pct / 100 / (STOP_N * n) if n and n > 0 else 0


def ladder(entry, n, d=1, units=MAX_UNITS):
    """درجات التعزيز، ووقف الكل، والمخاطرة الكلية بوحدة R إن ضُرب الوقف بعد كل درجة."""
    rows = []
    for k in range(units):
        price = entry + d * k * ADD_N * n
        stop = price - d * STOP_N * n
        risk = sum(d * (entry + d * j * ADD_N * n - stop) for j in range(k + 1)) / (STOP_N * n)
        rows.append({'unit': k + 1, 'price': round(price, 2), 'stop': round(stop, 2), 'risk_r': round(risk, 2)})
    return rows


# ═══════════════════════════════════════════════════════════
# تحليل سهم
# ═══════════════════════════════════════════════════════════

def _pub(s, p):
    """نسخة من المركز صالحة لـ JSON."""
    last = s['c'][-1]
    out = {
        'dir': p['dir'], 'system': p['system'], 'managed': p.get('managed', p['system']),
        'entry_date': s['t'][p['entry_idx']], 'entry': round(p['entry'], 2), 'n0': round(p['n0'], 2),
        'units': [{'price': round(u['price'], 2), 'n': round(u['n'], 2), 'date': s['t'][u['idx']]} for u in p['units']],
        'stop': round(p['stop'], 2), 'r': round(result_r(p, last), 2), 'open': p['exit_idx'] is None,
        'days': (p['exit_idx'] if p['exit_idx'] is not None else len(s['c']) - 1) - p['entry_idx'],
        'exit': round(p['exit'], 2) if p['exit'] is not None else None,
        'exit_date': s['t'][p['exit_idx']] if p['exit_idx'] is not None else None, 'reason': p['reason'],
    }
    if out['open']:
        out['next_add'] = round(next_add(p), 2) if len(p['units']) < MAX_UNITS else None
    return out


RANK = {'signal': 0, 'near': 1, 'trend': 2, 'watch': 3, 'none': 4}


def analyze(sym, bars, *, allow_short=False, source='yfinance', chart_bars=130):
    """
    status: signal (كسر صالح في آخر جلسة) · near (مستوى الدخول ضمن 1N) · trend (مركز نظري مفتوح)
            · watch (ضمن 3N) · none.
    """
    if len(bars) < MIN_BARS:
        return None
    s = prep(bars)
    size = len(bars)
    cur, n = s['c'][-1], s['n'][-1]
    if not n or cur <= 0:
        return None
    dirs = (1, -1) if allow_short else (1,)
    theo = theoretical_s1(s)
    runs = {k: run_system(s, k, dirs, theo=theo) for k in SYSTEMS}
    opened = {k: (r[-1] if r and r[-1]['exit_idx'] is None else None) for k, r in runs.items()}

    # مستويات الجلسة القادمة (تشمل آخر جلسة)
    hi, lo = (lambda k: max(s['h'][-k:])), (lambda k: min(s['l'][-k:]))
    blocked = {d: last_signal_won(theo[size], size, hi(20) if d > 0 else lo(20)) for d in (1, -1)}
    level = lambda d, k: hi(k) if d > 0 else lo(k)

    def options():
        """مستويات الدخول الصالحة لمن لا مركز له: (المسافة بـN، الاتجاه، النظام، المستوى)."""
        for d in dirs:
            for k in SYSTEMS:
                if opened[k] or (k == 1 and blocked[d]):
                    continue
                lv = level(d, SYSTEMS[k][0])
                yield d * (lv - cur) / n, d, k, lv

    fresh = [p for p in (opened[2], opened[1]) if p and p['entry_idx'] == size - 1]
    live = [p for p in (opened[2], opened[1]) if p]
    wait = min(options(), default=None)
    if fresh:
        p = fresh[0]
        status, d, system, pivot = 'signal', p['dir'], p['system'], p['entry']
    elif live:
        p = live[0]
        status, d, system, pivot = 'trend', p['dir'], p['system'], p['entry']
    elif wait:
        dist, d, system, pivot = wait
        status = 'near' if dist <= 1 else 'watch' if dist <= 3 else 'none'
    else:
        d, system, pivot, status = 1, 2, level(1, 55), 'none'

    in_market = status in ('signal', 'trend')
    entry = cur if in_market else pivot          # من ليس في الصفقة يدخل الآن بسعر السوق
    stop = entry - d * STOP_N * n
    # مستوى سؤال التنبؤ: مستوى لم يُكسر بعد
    fc_level = pivot if not in_market else level(d, 55)
    n_year = [x for x in s['n'][-252:] if x]
    n_ratio = n / (sum(n_year) / len(n_year))
    dollar_vol = sum(c * v for c, v in zip(s['c'][-20:], s['v'][-20:])) / 20

    def side(k):
        length, ex = SYSTEMS[k]
        q = opened[k]
        return {
            'system': k, 'entry_len': length, 'exit_len': ex,
            'long_level': round(hi(length), 2), 'short_level': round(lo(length), 2),
            'exit_long': round(lo(ex), 2), 'exit_short': round(hi(ex), 2),
            'open': _pub(s, q) if q else None,
            'exited_today': bool(runs[k] and runs[k][-1]['exit_idx'] == size - 1),
            'blocked': blocked[d] if k == 1 else False,
        }

    sig = theo[size]
    checks = [
        {'key': 'breakout', 'pass': in_market, 'level': round(pivot, 2), 'len': SYSTEMS[system][0]},
        {'key': 'filter', 'pass': not blocked[d], 'info': True},
        {'key': 'exit1', 'pass': d * (cur - (lo(10) if d > 0 else hi(10))) > 0, 'level': round(lo(10) if d > 0 else hi(10), 2)},
        {'key': 'exit2', 'pass': d * (cur - (lo(20) if d > 0 else hi(20))) > 0, 'level': round(lo(20) if d > 0 else hi(20), 2)},
        {'key': 'calm', 'pass': n_ratio <= 1, 'ratio': round(n_ratio, 2)},
        {'key': 'liquid', 'pass': dollar_vol >= MIN_DOLLAR_VOL, 'dollar_vol': round(dollar_vol)},
    ]
    past = sorted((p for r in runs.values() for p in r if p['exit_idx'] is not None), key=lambda p: p['exit_idx'], reverse=True)
    k = min(chart_bars, size)
    rnd = lambda xs: [round(x, 2) if x is not None else None for x in xs[-k:]]
    return {
        'engine': 'turtle', 'rules_version': RULES_VERSION, 'sym': sym, 'source': source,
        'last_date': s['t'][-1], 'cur': cur, 'n': round(n, 4), 'n_pct': round(n / cur * 100, 2),
        'n_ratio': round(n_ratio, 2), 'dollar_vol': round(dollar_vol),
        'status': status, 'dir': d, 'system': system, 'allow_short': allow_short,
        'pivot': round(pivot, 2), 'pivot_dist': round(d * (pivot - cur) / pivot * 100, 1),
        'dist_n': round(d * (pivot - cur) / n, 2), 'entry': round(entry, 2), 'stop': round(stop, 2),
        'risk_pct': round(STOP_N * n / entry * 100, 1), 'fc_level': round(fc_level, 2),
        'exit1': round(lo(10) if d > 0 else hi(10), 2), 'exit2': round(lo(20) if d > 0 else hi(20), 2),
        'ladder': ladder(entry, n, d), 's1': side(1), 's2': side(2), 'checks': checks,
        'last_s1': {'dir': sig['dir'], 'date': s['t'][sig['entry_idx']], 'entry': round(sig['entry'], 2),
                    'open': sig['exit_idx'] is None, 'won': last_signal_won(sig, size, cur)} if sig else None,
        'history': [_pub(s, p) for p in past[:10]], 'history_n': len(past),
        'history_r': round(sum(result_r(p) for p in past), 2),
        'hi52': max(s['h'][-252:]), 'lo52': min(s['l'][-252:]),
        'change_1y': round((cur / s['c'][max(0, size - 252)] - 1) * 100, 1),
        'bars_60': bars[-k:], 'hi20': rnd(s['hi20']), 'hi55': rnd(s['hi55']), 'lo10': rnd(s['lo10']),
        'lo20': rnd(s['lo20']), 'lo55': rnd(s['lo55']), 'hi10': rnd(s['hi10']),
    }


def sort_key(d):
    return RANK[d['status']], abs(d['dist_n']) if d['status'] != 'trend' else -d['dist_n']


# ═══════════════════════════════════════════════════════════
# المتابعة والخروج
# ═══════════════════════════════════════════════════════════

def monitor(bars, *, date=None, entry=None, direction=1, system=2, n0=None, units=None, stop=None, last_date=None):
    """
    بلا تاريخ: نتابع آخر مركز نظري للنظام المختار.
    بتاريخ (من السجل): وحداتك ووقفك كما سجّلتها، ونفحص الجلسات بعد آخر وحدة.
    ومعها مقارنة ثلاث طرق خروج على الجلسات الفعلية نفسها.
    """
    s = prep(bars)
    size = len(bars)
    ex = SYSTEMS[system][1]
    src = 'position' if date else 'signal'
    if date:
        i0 = next((i for i, b in enumerate(bars) if b['t'] >= date), None)
        if i0 is None or i0 < N_LEN:
            return {'error': 'date_out_of_range'}
        n0 = n0 or s['n'][i0 - 1]
        entry = entry or s['c'][i0]
        d = direction
    else:
        run = run_system(s, system, (1, -1) if direction < 0 else (1,))
        run = [p for p in run if p['dir'] == direction]
        if not run:
            return {'source': 'none', 'monitor': None}
        i0, entry, n0, d = run[-1]['entry_idx'], run[-1]['entry'], run[-1]['n0'], direction

    def play(exit_len, max_units):
        p = {'dir': d, 'system': system, 'entry_idx': i0, 'entry': entry, 'n0': n0, 'exit_idx': None, 'exit': None,
             'reason': None, 'ambiguous': False, 'units': [{'price': entry, 'n': n0, 'idx': i0}],
             'stop': entry - d * STOP_N * n0}
        for i in range(i0 + 1, size):
            step(s, p, i, exit_len, max_units)
            if p['exit_idx'] is not None:
                break
        return p

    plans = {'exit10': play(10, MAX_UNITS), 'exit20': play(20, MAX_UNITS), 'single': play(ex, 1)}
    main = plans['exit10' if ex == 10 else 'exit20']
    cur = s['c'][-1]
    exits = {k: (min(s['l'][-k:]) if d > 0 else max(s['h'][-k:])) for k in (10, 20)}
    if src == 'position' and units:
        last_u = units[-1]
        stop_now = stop if stop else last_u['price'] - d * STOP_N * last_u['n']
        nxt = last_u['price'] + d * ADD_N * last_u['n'] if len(units) < MAX_UNITS else None
        i1 = next((i for i, b in enumerate(bars) if b['t'] >= (last_date or date)), size)
        after = range(i1 + 1, size)
        stop_hit = any((s['l'][i] <= stop_now) if d > 0 else (s['h'][i] >= stop_now) for i in after)
        chan = 'lo' if d > 0 else 'hi'
        chan_hit = any((s['l'][i] < s[f'{chan}{ex}'][i]) if d > 0 else (s['h'][i] > s[f'{chan}{ex}'][i])
                       for i in range(i0 + 1, size))
        r = sum(d * (cur - u['price']) / (STOP_N * u['n']) for u in units)
        add_hit = nxt is not None and any((s['h'][i] >= nxt) if d > 0 else (s['l'][i] <= nxt) for i in after)
        exited = None
    else:
        stop_now, nxt = main['stop'], (next_add(main) if len(main['units']) < MAX_UNITS else None)
        stop_hit, chan_hit = main['reason'] == 'stop', main['reason'] == 'channel'
        r = result_r(main, cur)
        add_hit = False
        units = main['units']
        exited = {'date': s['t'][main['exit_idx']], 'price': round(main['exit'], 2)} if main['exit_idx'] is not None else None
    closed = stop_hit or chan_hit
    hi_after = max(s['h'][i0 + 1:], default=entry)
    lo_after = min(s['l'][i0 + 1:], default=entry)
    fav, adv = (hi_after, lo_after) if d > 0 else (lo_after, hi_after)
    return {
        'source': src, 'system': system, 'exit_len': ex,
        'monitor': {
            'status': 'exit' if closed else 'add' if add_hit else 'hold', 'dir': d,
            'entry_date': s['t'][i0], 'entry': round(entry, 2), 'n0': round(n0, 2), 'n': round(s['n'][-1], 2),
            'days': size - 1 - i0, 'last': cur, 'units': len(units), 'r': round(r, 2),
            'gain_pct': round(d * (cur / entry - 1) * 100, 1),
            'mfe_n': round(d * (fav - entry) / n0, 1), 'mae_n': round(d * (adv - entry) / n0, 1),
            'stop': round(stop_now, 2), 'stop_hit': stop_hit, 'exit_level': round(exits[ex], 2),
            'exit10': round(exits[10], 2), 'exit20': round(exits[20], 2), 'chan_hit': chan_hit,
            'next_add': round(nxt, 2) if nxt is not None else None, 'add_hit': add_hit, 'exited': exited,
        },
        'plans': {k: {'r': round(result_r(p, cur), 2), 'units': len(p['units']), 'open': p['exit_idx'] is None,
                      'exit': round(p['exit'], 2) if p['exit'] is not None else None, 'reason': p['reason'],
                      'exit_date': s['t'][p['exit_idx']] if p['exit_idx'] is not None else None,
                      'ambiguous': p['ambiguous']} for k, p in plans.items()},
    }


# ═══════════════════════════════════════════════════════════
# الفئة المرجعية للتنبؤ
# ═══════════════════════════════════════════════════════════

TIERS = (0.5, 1.0, 2.0, 4.0)


def reference_class(data, *, length, direction, horizon, check):
    """
    حالات تاريخية: السعر تحت مستوى قناة length يوماً (أو فوقه في البيع)، على بعد معلوم بـN.
    check(closes, highs, vols, level, avg_vol) يقرر هل كُسر المستوى خلال horizon جلسة.
    الحالات غير متداخلة داخل كل شريحة. في البيع نعكس إشارة الأسعار فتبقى الدالة واحدة.
    """
    out = {t: [0, 0] for t in TIERS}
    d = direction
    for bars in data.values():
        if len(bars) < length + horizon + 30:
            continue
        s = prep(bars)
        size = len(bars)
        nxt = dict.fromkeys(TIERS, 0)
        far = s['h'] if d > 0 else [-x for x in s['l']]
        cl = s['c'] if d > 0 else [-x for x in s['c']]
        for i in range(length, size - horizon):
            n = s['n'][i]
            if not n:
                continue
            level = max(far[i - length + 1:i + 1])
            dist = (level - cl[i]) / n
            tier = next((t for t in TIERS if dist <= t), None)
            if tier is None or i < nxt[tier]:
                continue
            j = slice(i + 1, i + 1 + horizon)
            hit = check(cl[j], far[j], s['v'][j], level, sum(s['v'][max(0, i - 49):i + 1]) / min(50, i + 1))
            out[tier][0] += bool(hit)
            out[tier][1] += 1
            nxt[tier] = i + horizon
    return [{'max_n': t, 'hits': h, 'total': k, 'rate': round(h / k * 100, 1) if k else None} for t, (h, k) in out.items()]


# ═══════════════════════════════════════════════════════════
# الاختبار التاريخي
# ═══════════════════════════════════════════════════════════

DEFAULT_CFG = {'short': False, 'risk': 2.0, 'cost': 0.2, 'leverage': 1.0, 'max_total_units': 12}
VARIANTS = {
    's1': {'system': 1},
    's2': {'system': 2},
    's1_nofilter': {'system': 1, 'use_filter': False},
    's2_single': {'system': 2, 'max_units': 1},
}


def r_metrics(trades):
    n = len(trades)
    if not n:
        return {'n': 0}
    rs = [t['r'] for t in trades]
    wins, losses = [x for x in rs if x > 0], [x for x in rs if x <= 0]
    m, lo, hi = mean_ci(rs)
    rd = lambda x: round(x, 2) if x is not None else None
    top = sorted(rs, reverse=True)[:max(1, n // 20)]
    return {
        'n': n, 'win_rate': round(len(wins) / n * 100, 1), 'win_ci': list(wilson(len(wins), n)),
        'avg_win': rd(sum(wins) / len(wins)) if wins else None, 'avg_loss': rd(sum(losses) / len(losses)) if losses else None,
        'expectancy': round(m, 3), 'expectancy_ci': [rd(lo), rd(hi)], 'total_r': rd(sum(rs)), 'best': rd(max(rs)),
        'worst': rd(min(rs)), 'avg_days': round(sum(t['days'] for t in trades) / n, 1),
        'avg_units': round(sum(t['units'] for t in trades) / n, 1),
        'without_top5': round((sum(rs) - sum(top)) / n, 3),     # العائد المتوقع لو فاتتنا أفضل 5% من الصفقات
        'open_end': sum(t['open'] for t in trades), 'ambiguous': sum(t['ambiguous'] for t in trades),
    }


def simulate_portfolio(universe, series, books, cfg):
    """
    محفظة واحدة بالدولار. books: [(قائمة (sym, مركز)، نصيب النظام من المخاطرة)].
    كل وحدة = المخاطرة ÷ 2N من رأس المال يومها، مع قاعدة التراجع وسقف التمويل وسقف الوحدات.
    عند تزاحم الإشارات نقدّم الأقل تقلباً (N ÷ السعر). هذا الترتيب والسقفان اختيارنا.
    """
    entries, exits = {}, {}
    for share, book in books:
        for sym, p in book:
            t = series[sym]['t']
            for k, u in enumerate(p['units']):
                entries.setdefault(t[u['idx']], []).append((k > 0, u['n'] / u['price'], sym, id(p), p, u, share))
            if p['exit_idx'] is not None:
                exits.setdefault(t[p['exit_idx']], []).append((sym, p))
    dates = sorted({b['t'] for bars in universe.values() for b in bars})
    close = {sym: dict(zip(s['t'], s['c'])) for sym, s in series.items()}
    cash = peak = equity = 1.0
    held, last_px, curve = {}, {}, []
    mdd, taken, skipped = 0.0, 0, 0
    fee = cfg['cost'] / 200                       # نصف التكلفة عند كل طرف

    def leave(p, dt_exits):
        nonlocal cash
        for d, q, _, _ in held.pop(id(p), []):
            cash += d * q * p['exit'] - q * p['exit'] * fee

    for dt in dates:
        todays = exits.get(dt, [])
        same_day = set()
        for sym, p in todays:
            if id(p) in held:
                leave(p, todays)
            else:
                same_day.add(id(p))
        for is_add, _, sym, pid, p, u, share in sorted(entries.get(dt, []), key=lambda e: e[:4]):
            if is_add and pid not in held:
                continue
            total_units = sum(len(v) for v in held.values())
            gross = sum(q * last_px.get(sy, pr) for v in held.values() for _, q, sy, pr in v)
            risk = drawdown_risk(cfg['risk'], equity, peak) * share
            want = unit_shares(equity, risk, u['n'])
            room = max(0.0, equity * cfg['leverage'] - gross) / u['price']
            q = min(want, room)
            if q < want * 0.25 or total_units >= cfg['max_total_units']:
                skipped += 1
                continue
            taken += 1
            cash -= p['dir'] * q * u['price'] + q * u['price'] * fee
            held.setdefault(pid, []).append((p['dir'], q, sym, u['price']))
            last_px[sym] = u['price']
        for sym, p in todays:                    # دخول وخروج في اليوم نفسه
            if id(p) in same_day and id(p) in held:
                leave(p, todays)
        for v in held.values():
            for _, _, sym, _ in v:
                if dt in close[sym]:
                    last_px[sym] = close[sym][dt]
        equity = cash + sum(d * q * last_px[sym] for v in held.values() for d, q, sym, _ in v)
        peak = max(peak, equity)
        mdd = min(mdd, equity / peak - 1)
        curve.append((dt, equity))
        if equity <= 0:
            break
    years = max(len(curve) / 252, 1e-9)
    step_ = max(1, len(curve) // 160)
    pts = curve[::step_] + ([curve[-1]] if curve and (len(curve) - 1) % step_ else [])
    return {'total_pct': round((equity - 1) * 100, 1), 'cagr': round((max(equity, 1e-9) ** (1 / years) - 1) * 100, 1),
            'max_drawdown': round(mdd * 100, 1), 'units_taken': taken, 'units_skipped': skipped,
            'curve': [[d, round(v, 4)] for d, v in pts]}


def buy_hold(universe, start):
    """شراء كل الأسهم بالتساوي والاحتفاظ بها، للمقارنة."""
    first, px = {}, {}
    by_date = {}
    for sym, bars in universe.items():
        for b in bars:
            if b['t'] >= start:
                by_date.setdefault(b['t'], {})[sym] = b['c']
    dates = sorted(by_date)
    if not dates:
        return None
    syms = list(by_date[dates[0]])
    peak = eq = 1.0
    mdd = 0.0
    curve = []
    for dt in dates:
        for sym in syms:
            if sym in by_date[dt]:
                px[sym] = by_date[dt][sym]
                first.setdefault(sym, px[sym])
        eq = sum(px[x] / first[x] for x in syms) / len(syms)
        peak = max(peak, eq)
        mdd = min(mdd, eq / peak - 1)
        curve.append((dt, eq))
    st = max(1, len(curve) // 160)
    return {'total_pct': round((eq - 1) * 100, 1), 'cagr': round((eq ** (252 / len(curve)) - 1) * 100, 1),
            'max_drawdown': round(mdd * 100, 1), 'curve': [[d, round(v, 4)] for d, v in curve[::st]]}


def run_backtest(universe, cfg=None, progress=None):
    cfg = {**DEFAULT_CFG, **(cfg or {})}
    universe = {k: b for k, b in universe.items() if b and len(b) > 260}
    record = {'engine': 'turtle', 'rules_version': RULES_VERSION, 'config': cfg, 'symbols': len(universe),
              'data_version': data_version(universe)}
    if not universe:
        return {**record, 'error': 'no_events', 'events': 0}
    dirs = (1, -1) if cfg['short'] else (1,)
    series, runs = {}, {v: [] for v in VARIANTS}
    for k, (sym, bars) in enumerate(universe.items()):
        s = series[sym] = prep(bars)
        theo = theoretical_s1(s)
        for v, o in VARIANTS.items():
            runs[v] += [(sym, p) for p in run_system(s, o['system'], dirs, theo=theo, use_filter=o.get('use_filter', True),
                                                     max_units=o.get('max_units', MAX_UNITS))]
        if progress and k % 10 == 0:
            progress(0.7 * k / len(universe))

    def rows(v):
        out = []
        for sym, p in runs[v]:
            s = series[sym]
            end = p['exit_idx'] if p['exit_idx'] is not None else len(s['c']) - 1
            out.append({'sym': sym, 'dir': p['dir'], 'date': s['t'][p['entry_idx']], 'exit_date': s['t'][end],
                        'r': result_r(p, s['c'][-1], cfg['cost']), 'days': end - p['entry_idx'], 'units': len(p['units']),
                        'open': p['exit_idx'] is None, 'ambiguous': p['ambiguous']})
        return sorted(out, key=lambda t: t['date'])

    trades = {v: rows(v) for v in VARIANTS}
    events = len(trades['s1']) + len(trades['s2'])
    if not events:
        return {**record, 'error': 'no_events', 'events': 0}
    years = []
    for y in sorted({t['date'][:4] for v in ('s1', 's2') for t in trades[v]}):
        years.append({'year': y, **{v: {k: x for k, x in r_metrics([t for t in trades[v] if t['date'][:4] == y]).items()
                                        if k in ('n', 'win_rate', 'expectancy', 'expectancy_ci')} for v in ('s1', 's2')}})
    portfolio = {}
    for name, books in {'s1': [(1.0, runs['s1'])], 's2': [(1.0, runs['s2'])],
                        'both': [(0.5, runs['s1']), (0.5, runs['s2'])]}.items():
        portfolio[name] = simulate_portfolio(universe, series, books, cfg)
        if progress:
            progress(0.7 + 0.1 * len(portfolio))
    first = min(t['date'] for v in ('s1', 's2') for t in trades[v])
    portfolio['hold'] = buy_hold(universe, first)
    sides = {v: {name: r_metrics([t for t in trades[v] if t['dir'] == d]) for name, d in (('long', 1), ('short', -1))}
             for v in ('s1', 's2')} if cfg['short'] else None
    both = [{**t, 'system': k} for k in (1, 2) for t in trades[f's{k}']]
    top = sorted(both, key=lambda t: t['r'], reverse=True)[:5]
    warnings = ['survivorship_bias', 'adjusted_prices_only', 'paper_only', 'stocks_not_futures']
    if min(len(trades['s1']), len(trades['s2'])) < 100:
        warnings.append('small_sample')
    if cfg['short']:
        warnings.append('short_costs')
    return {**record, 'events': events, 'period': [first, max(s['t'][-1] for s in series.values())],
            'comparison': {v: r_metrics(t) for v, t in trades.items()}, 'years': years, 'portfolio': portfolio,
            'sides': sides, 'top_trades': [{**t, 'r': round(t['r'], 1)} for t in top], 'warnings': warnings}
