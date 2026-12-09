"""Futuribles pipeline used by the SEPA forecast endpoints."""
import hashlib
import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from uuid import uuid4

import forecast as F

FACTS_CACHE = F.RUNS_DIR / "_facts_cache"
JOBS = {}
LOCK = threading.Lock()
_JOBS_INDEX_PATH = F.RUNS_DIR / "_jobs_index.json"


def _load_jobs_index():
    """يقرأ فهرس job_id → run_id من القرص."""
    try:
        if _JOBS_INDEX_PATH.exists():
            return json.loads(_JOBS_INDEX_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def _save_jobs_index(index):
    try:
        _JOBS_INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
        _JOBS_INDEX_PATH.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _register_job_run(jid, run_id):
    """يسجّل الربط job_id → run_id على القرص فور معرفة run_id."""
    with LOCK:
        index = _load_jobs_index()
        index[jid] = run_id
        _save_jobs_index(index)


def run_id_for_job(jid):
    """يُعيد run_id من الذاكرة أو القرص."""
    job = JOBS.get(jid)
    if job and job.get("run_id"):
        return job["run_id"]
    return _load_jobs_index().get(jid)


def latest_run_id():
    """يُعيد آخر run_id مكتمل (من فهرس القرص أو مجلد runs)."""
    index = _load_jobs_index()
    if index:
        # آخر إدخال بالترتيب الزمني (run_id هو طابع زمني)
        sorted_runs = sorted(index.values(), reverse=True)
        for rid in sorted_runs:
            result_path = F.RUNS_DIR / rid / "result.json"
            if result_path.exists():
                return rid
    # بحث مباشر في مجلد runs
    try:
        candidates = sorted(
            [d for d in F.RUNS_DIR.iterdir() if d.is_dir() and not d.name.startswith("_")],
            key=lambda d: d.name, reverse=True
        )
        for d in candidates:
            if (d / "result.json").exists():
                return d.name
    except Exception:
        pass
    return None

ROLE_EN = {"A": "Outside view", "B": "Decomposition & actors",
           "C": "News & updating", "D": "Skeptic"}

SYNTH = """أنت مشرف على فريق تنبؤ. مهمتك تقييم جودة الحجج وتنظيمها، لا البحث من جديد.

السؤال وشروط حسمه:
{question}

{interp}

ملف الوقائع المدقق:
{facts}

إجابات أربعة متنبئين (A، B، C، D):
{answers}

المطلوب:
١. اكتشف الأخطاء الوقائعية أو الحسابية، أو الدليل المحتسب مرتين. أي واقعة استعملها متنبئ وليست في الملف
   ولا يرافقها رابط: اعتبرها غير موثوقة، واذكرها في errors، وخفّف وزن تقدير ذلك المتنبئ بقدرها.
   التزم بمذكرة التفسير المعتمدة.
٢. حدّد أين تتفق المداخل الأربعة وأين تختلف، وسبب الخلاف الأكبر.
٣. أعطِ احتمالك الموفَّق، دون حساب المتوسط آليًا، ودون دفع الاحتمال نحو الطرفين لمجرد الاتفاق.
٤. ابنِ من ٣ إلى ٥ سيناريوهات متمايزة تغطي كل المآلات الممكنة. مجموع احتمالاتها 100،
   ومرتبة من الأعلى إلى الأدنى. لكل سيناريو: هل يُحسم به السؤال بنعم (yes) أم بلا (no)،
   والعوامل التي ترجّحه (up) أو تضعفه (down) مع وزن كل عامل (3 قوي، 2 متوسط، 1 ضعيف)،
   ومؤشرات مبكرة تدل على أنه يتحقق.
   يجب أن يساوي مجموع احتمالات سيناريوهات yes احتمالك الموفَّق.
٥. استخرج الفئة المرجعية الأنسب من حجج المتنبئين ومعدلها، ومراحل السؤال إن كان مركّبًا.

أخرج JSON فقط، داخل ```json ... ```، بهذا الشكل تمامًا.
كل نص يُكتب مرتين: بالعربية في "ar" وبالإنجليزية في "en". الأرقام بأرقام لاتينية.
{{
  "supervisor_probability": 37,
  "summary": {{"ar": "...", "en": "..."}},
  "resolution_date": "YYYY-MM-DD",
  "reference_class": {{"name": {{"ar": "", "en": ""}}, "base_rate": 20, "cases": "8/40",
                       "note": {{"ar": "", "en": ""}}}},
  "stages": [{{"name": {{"ar": "", "en": ""}}, "probability": 60}}],
  "scenarios": [
    {{"name": {{"ar": "", "en": ""}}, "probability": 45, "resolves": "yes",
      "description": {{"ar": "", "en": ""}},
      "drivers": [{{"text": {{"ar": "", "en": ""}}, "direction": "up", "weight": 3}}],
      "signposts": [{{"ar": "", "en": ""}}]}}
  ],
  "disagreement": {{"ar": "", "en": ""}},
  "key_unknown": {{"ar": "", "en": ""}},
  "errors": [{{"ar": "", "en": ""}}]
}}
إن لم توجد فئة مرجعية فاجعل base_rate قيمة null. إن لم يكن السؤال مركّبًا فاجعل stages قائمة فارغة.
"""

FIX_JSON = """حوّل النص التالي إلى JSON صالح فقط، بالبنية نفسها، دون أي شرح:

{text}"""

def qkey(question):
    return hashlib.sha1(" ".join((question or "").split()).encode("utf-8")).hexdigest()[:16]

def parse_json(text):
    if not text:
        return None
    m = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    cands = m[::-1] if m else []
    if "{" in text and "}" in text:
        cands.append(text[text.find("{"): text.rfind("}") + 1])
    for c in cands:
        try:
            return json.loads(c)
        except Exception:
            continue
    return None

def fake_synth(med):
    """بيانات تجريبية لوضع التشغيل بلا كلفة."""
    yes1 = round((med or 40) * 0.6)
    yes2 = round((med or 40)) - yes1
    rest = 100 - yes1 - yes2
    no1, no2 = round(rest * 0.65), rest - round(rest * 0.65)
    L = lambda a, e: {"ar": a, "en": e}
    return {
        "supervisor_probability": yes1 + yes2,
        "summary": L("هذه بيانات تجريبية لاختبار الواجهة دون اتصال بالنماذج.",
                     "Demo data to test the interface without calling any model."),
        "resolution_date": "",
        "reference_class": {"name": L("حالات تكليف مشابهة", "Similar mandate cases"),
                            "base_rate": 30, "cases": "9/30",
                            "note": L("رقم تجريبي.", "Demo figure.")},
        "stages": [{"name": L("إعلان التشكيل", "Coalition announced"), "probability": 55},
                   {"name": L("نيل الثقة", "Wins confidence vote"), "probability": 80}],
        "scenarios": [
            {"name": L("فشل التكليف وتمريره لمرشح آخر", "Mandate fails, passed on"),
             "probability": no1, "resolves": "no",
             "description": L("لا يجمع المكلَّف ٦١ صوتًا في المهلة.", "No 61-seat bloc within the deadline."),
             "drivers": [{"text": L("رفض علني من حزبين", "Two parties publicly refuse"), "direction": "up", "weight": 3},
                         {"text": L("ضغط أمريكي للتسوية", "US pressure for a deal"), "direction": "down", "weight": 2}],
             "signposts": [L("طلب تمديد المهلة", "Request to extend the deadline")]},
            {"name": L("حكومة أقلية بدعم خارجي", "Minority government, outside support"),
             "probability": yes1, "resolves": "yes",
             "description": L("ائتلاف ضيق مع امتناع حزب عن التصويت.", "Narrow coalition with one party abstaining."),
             "drivers": [{"text": L("مفاوضات سرية متقدمة", "Advanced back-channel talks"), "direction": "up", "weight": 2}],
             "signposts": [L("اتفاق مكتوب مع حزب صغير", "Signed deal with a small party")]},
            {"name": L("انتخابات مبكرة", "Snap elections"), "probability": no2, "resolves": "no",
             "description": L("حل الكنيست قبل الحسم.", "Knesset dissolves first."),
             "drivers": [{"text": L("انسداد كامل", "Total deadlock"), "direction": "up", "weight": 1}],
             "signposts": [L("مشروع قانون حل الكنيست", "Dissolution bill tabled")]},
            {"name": L("ائتلاف واسع مفاجئ", "Surprise broad coalition"), "probability": yes2, "resolves": "yes",
             "description": L("انضمام حزب كبير بعد تنازلات.", "A major party joins after concessions."),
             "drivers": [{"text": L("تنازل في ملف التجنيد", "Concession on the draft law"), "direction": "up", "weight": 2}],
             "signposts": [L("لقاء ثنائي معلن", "Announced bilateral meeting")]},
        ],
        "disagreement": L("المشكّك أكثر تشاؤمًا بسبب قراءة مختلفة للأرقام.", "The skeptic reads the numbers differently."),
        "key_unknown": L("موقف الحزب المتردد في التصويت.", "How the swing party will vote."),
        "errors": [],
    }

def to_float(v):
    try:
        return float(v)
    except Exception:
        return None

def resolve_date_from_text(text):
    m = re.search(r"(20\d\d-\d\d-\d\d)", text or "")
    return m.group(1) if m else ""

def job_set(job, node, status, msg=None, error_detail=None):
    with LOCK:
        job["nodes"][node] = status
        if msg:
            job["log"].append({"t": datetime.now().strftime("%H:%M:%S"), "msg": msg})
        job["cost"] = round(F.COST["usd"], 4)
        if error_detail:
            job["node_errors"][node] = error_detail

def run_job(job, question, fname, review, dry, samples=1, reuse_facts=True, low_temp=False):
    try:
        F.DRY_RUN = dry
        F.TEMPERATURE = 0.3 if low_temp else None
        F.COST["usd"] = 0.0
        samples = max(1, min(3, int(samples or 1)))
        if not dry:
            F.api_key()  # يتوقف هنا إن لم يوجد المفتاح
        base = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_id, n = base, 2
        while (F.RUNS_DIR / run_id).exists():
            run_id, n = f"{base}_{n}", n + 1
        run_dir = F.RUNS_DIR / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        # سجّل الربط job→run على القرص فوراً حتى يمكن الاستئناف بعد إعادة النشر
        _register_job_run(job["id"], run_id)
        F.save(run_dir, "0_question.md", question)
        today = date.today()
        texts = {}

        key = qkey(question)
        cache = FACTS_CACHE / f"{key}_{today}.md"
        icache = FACTS_CACHE / f"{key}_interp.md"
        FACTS_CACHE.mkdir(parents=True, exist_ok=True)
        facts_reused = False

        # مذكرة التفسير: تُكتب مرة لكل سؤال وتُعاد في كل تشغيل
        if icache.exists() and not dry:
            interp = icache.read_text(encoding="utf-8")
        else:
            job_set(job, "interpret", "running", "interp")
            interp = F.ask("checker", F.INTERPRET.format(question=question))
            if not dry:
                icache.write_text(interp, encoding="utf-8")
        job_set(job, "interpret", "done")
        texts["interp"] = interp
        F.save(run_dir, "0_interpretation.md", interp)

        if reuse_facts and not dry and cache.exists():
            facts = cache.read_text(encoding="utf-8")
            facts_reused = True
            job_set(job, "facts", "done", "facts_reused")
            job_set(job, "check", "done")
        else:
            job_set(job, "facts", "running", "facts")
            with ThreadPoolExecutor(max_workers=2) as ex:
                a = ex.submit(F.ask, "facts", F.FACTS.format(question=question, today=today))
                b = ex.submit(F.ask, "facts2", F.FACTS2.format(question=question, today=today))
                f1 = a.result()
                try:
                    f2 = b.result()
                except Exception as e:
                    f2 = ""
                    job_set(job, "facts", "running", f"fc_err:facts2:{e}")
            texts["facts_raw1"], texts["facts_raw2"] = f1, f2
            F.save(run_dir, "1a_facts_search1.md", f1)
            F.save(run_dir, "1b_facts_search2.md", f2)
            job_set(job, "facts", "done", "facts_done")
            job_set(job, "check", "running", "check")
            try:
                facts = F.ask("checker", F.CHECK.format(question=question, f1=f1, f2=f2 or "(لا يوجد)"))
                job_set(job, "check", "done", "check_done")
            except Exception as e:
                facts = f1 + ("\n\n---\n\n" + f2 if f2 else "")
                job_set(job, "check", "error", f"fc_err:check:{e}")
            if not dry and job["nodes"]["check"] == "done" and f2:
                cache.write_text(facts, encoding="utf-8")
        texts["facts"] = facts
        F.save(run_dir, "1_facts.md", facts)

        common = F.COMMON.format(question=question, today=today, facts=facts,
                                 interpretation="\n" + interp.strip() + "\nالتزم بهذا التفسير في تقديرك.\n")
        prompt = {k: common + F.ROLES[k] + F.TEMPLATE + "\n" + F.LANG for k in F.ROLES}
        done_count = {k: 0 for k in F.ROLES}

        def one(k, i):
            job_set(job, k, "running")
            try:
                txt = F.call(k, [{"role": "user", "content": prompt[k]}])
                with LOCK:
                    done_count[k] += 1
                job_set(job, k, "running", f"fc_sample:{k}:{done_count[k]}/{samples}")
                return txt
            except Exception as e:
                err_str = str(e)
                # استخراج رمز HTTP إن وُجد في رسالة الخطأ
                http_m = re.search(r'\b([4-5]\d\d)\b', err_str)
                http_code = int(http_m.group(1)) if http_m else None
                detail = {"agent": k, "model": F.MODELS.get(k, {}).get("id", "?"),
                          "error": err_str, "http_status": http_code,
                          "error_type": "http_error" if http_code else "request_error"}
                job_set(job, k, "running", f"fc_err:{k}:{e}", error_detail=detail)
                return ""

        with ThreadPoolExecutor(max_workers=min(12, 4 * samples)) as ex:
            futs = {(k, i): ex.submit(one, k, i) for k in F.ROLES for i in range(samples)}
            raw = {ki: f.result() for ki, f in futs.items()}

        sample_probs, first, convs = {}, {}, {}
        for k in F.ROLES:
            outs = [raw[(k, i)] for i in range(samples) if raw[(k, i)]]
            probs = [F.parse_prob(o) for o in outs]
            pairs = [(p, o) for p, o in zip(probs, outs) if p is not None]
            sample_probs[k] = [p for p, _ in pairs]
            if pairs:
                med = F.median([p for p, _ in pairs])
                # النص الممثِّل: العيّنة الأقرب إلى الوسيط
                first[k] = min(pairs, key=lambda x: abs(x[0] - med))[1]
                job_set(job, k, "done", f"fc_done:{k}")
            else:
                first[k] = outs[0] if outs else ""
                detail = {"agent": k, "model": F.MODELS.get(k, {}).get("id", "?"),
                          "error": "لم يُستخرج احتمال من الرد", "error_type": "no_verdict", "http_status": None}
                job_set(job, k, "error", f"fc_err:{k}:no probability", error_detail=detail)
            for i, o in enumerate(outs):
                texts[f"{k}_s{i+1}" if samples > 1 else k] = o
                F.save(run_dir, f"2_{k}_{F.ROLE_NAMES[k]}" + (f"_{i+1}" if samples > 1 else "") + ".md", o)
            if samples > 1:
                texts[k] = first[k]
            convs[k] = [{"role": "user", "content": prompt[k]}, {"role": "assistant", "content": first[k]}]
        initial = {k: (F.median(sample_probs[k]) if sample_probs[k] else None) for k in F.ROLES}

        final = dict(initial)
        if review:
            job_set(job, "review", "running", "review")
            with ThreadPoolExecutor(max_workers=4) as ex:
                ext = {k: ex.submit(F.ask, "extractor", F.EXTRACT.format(text=first[k]))
                       for k in F.ROLES if initial[k] is not None}
                points = {}
                for k, future in ext.items():
                    try:
                        points[k] = future.result()
                    except Exception:
                        job_set(job, "review", "running", f"fc_err:extractor:{k}")

            def do_review(k):
                others = "\n\n".join(f"— متنبئ آخر:\n{points[o]}" for o in points if o != k)
                return F.call(k, convs[k] + [{"role": "user",
                                              "content": F.REVIEW.format(points=others) + "\n" + F.LANG}])

            with ThreadPoolExecutor(max_workers=4) as ex:
                futs = {k: ex.submit(do_review, k) for k in F.ROLES if initial[k] is not None}
                for k, f in futs.items():
                    try:
                        txt = f.result()
                        texts[f"{k}_review"] = txt
                        F.save(run_dir, f"4_{k}_review.md", txt)
                        p = F.parse_prob(txt)
                        final[k] = p if p is not None else initial[k]
                    except Exception as e:
                        job_set(job, "review", "running", f"fc_err:{k}:{e}")
            job_set(job, "review", "done", "review_done")
        else:
            job_set(job, "review", "skipped")

        med_i, med_f = F.median(initial.values()), F.median(final.values())
        job_set(job, "median", "done", f"median:{med_f}")

        job_set(job, "synth", "running", "synth")
        answers = "\n\n".join(f"=== {k}: {F.ROLE_NAMES[k]} ===\n{texts.get(f'{k}_review') or first[k]}"
                              for k in F.ROLES)
        F.MODELS["supervisor"].setdefault("max_tokens", F.SYNTH_MAX_TOKENS)
        try:
            raw = F.call("supervisor", [{"role": "user", "content":
                         SYNTH.format(question=question, facts=facts, answers=answers, interp=interp)}])
        except Exception as e:
            raw = ""
            err_str = str(e)
            http_m = re.search(r'\b([4-5]\d\d)\b', err_str)
            http_code = int(http_m.group(1)) if http_m else None
            detail = {"agent": "supervisor", "model": F.MODELS.get("supervisor", {}).get("id", "?"),
                      "error": err_str, "http_status": http_code,
                      "error_type": "http_error" if http_code else "request_error"}
            job_set(job, "synth", "error", f"fc_err:supervisor:{e}", error_detail=detail)
        texts["synth"] = raw
        F.save(run_dir, "5_synthesis.md", raw)
        synth = fake_synth(med_f) if dry else parse_json(raw)
        if synth is None and not dry and raw:
            try:
                fixed = F.call("supervisor", [{"role": "user", "content": FIX_JSON.format(text=raw)}])
                synth = parse_json(fixed)
            except Exception:
                pass
        if not isinstance(synth, dict):
            synth = {}
            job_set(job, "synth", "error", "synth_err")
        else:
            synth["scenarios"] = sorted(synth.get("scenarios") or [],
                                        key=lambda s: -(to_float(s.get("probability")) or 0))
            job_set(job, "synth", "done", "synth_done")
        sup = to_float(synth.get("supervisor_probability"))
        if sup is not None:
            sup = max(F.PROB_MIN, min(F.PROB_MAX, sup))

        irow = None
        crowd = to_float(irow.get("crowd_prob")) if irow else None
        rdate = (irow or {}).get("resolve_date") or synth.get("resolution_date") or resolve_date_from_text(question)
        title = question.strip().splitlines()[0][:200]

        missing = [k for k in F.ROLES if initial[k] is None]
        incomplete = bool(missing) or not synth or job["nodes"]["check"] == "error" or not facts_reused and not f2
        if incomplete:
            job_set(job, "median", "done", "incomplete:" + ",".join(missing or ["synth"]))
        finals = [v for v in final.values() if v is not None]
        spread = round(max(finals) - min(finals), 1) if finals else None
        result = {
            "version": 2, "incomplete": incomplete, "missing": missing,
            "qkey": key, "run_id": run_id, "date": str(today), "title": title, "question": question,
            "source_file": fname or "", "source_url": (irow or {}).get("url", ""),
            "crowd": crowd, "resolve_date": rdate, "review": review, "dry_run": dry,
            "samples": samples, "facts_reused": facts_reused, "low_temp": bool(low_temp),
            "spread": spread, "unstable": spread is not None and spread > 25,
            "forecasters": {k: {"role_ar": F.ROLE_NAMES[k], "role_en": ROLE_EN[k],
                                "model": F.MODELS[k]["id"], "initial": initial[k], "final": final[k],
                                "samples": sample_probs[k]}
                            for k in F.ROLES},
            "median_initial": med_i, "median_final": med_f if not missing else None,
            "partial_median": med_f if missing else None, "supervisor": sup,
            "synth": synth, "texts": texts, "cost": round(F.COST["usd"], 4),
        }
        F.save(run_dir, "result.json", json.dumps(result, ensure_ascii=False, indent=2))
        F.append_log({
            "run_id": run_id, "date": str(today), "question": title[:150],
            **{f"{k}_initial": initial[k] for k in F.ROLES},
            **{f"{k}_final": final[k] for k in F.ROLES},
            "median_initial": med_i, "median_final": med_f if not missing else None,
            "partial_median": med_f if missing else None, "supervisor": sup,
            "outcome": "", "cost_usd": result["cost"],
            "models": json.dumps({k: v["id"] for k, v in F.MODELS.items()}, ensure_ascii=False),
        })
        with LOCK:
            job["status"] = "done"
            job["run_id"] = run_id
            job["cost"] = result["cost"]
            job["log"].append({"t": datetime.now().strftime("%H:%M:%S"), "msg": "done"})
    except BaseException as e:  # يشمل sys.exit من api_key
        with LOCK:
            job["status"] = "error"
            job["error"] = str(e) or e.__class__.__name__
            job["log"].append({"t": datetime.now().strftime("%H:%M:%S"), "msg": f"error:{job['error']}"})
    finally:
        with LOCK:
            if F.PAUSE.is_set():
                job["paused"] = F.PAUSE_REASON["why"] or "user"
        F.DRY_RUN = False
        F.TEMPERATURE = None

def start_job(question, fname, review, dry, samples=1, reuse_facts=True, low_temp=False):
    with LOCK:
        if any(j["status"] == "running" for j in JOBS.values()):
            return None, "busy"
        jid = uuid4().hex
        job = {"id": jid, "status": "running", "run_id": None, "error": None, "cost": 0,
               "review": review, "dry_run": dry, "log": [],
               "nodes": {n: "pending" for n in ["interpret", "facts", "check", "A", "B", "C", "D", "review", "median", "synth"]},
               "node_errors": {}}
        JOBS[jid] = job
        F.PAUSE.clear()
    threading.Thread(target=run_job, args=(job, question, fname, review, dry, samples, reuse_facts, low_temp), daemon=True).start()
    return jid, None


def run_resume(job, prev_run_id, failed_nodes):
    """يُعيد تشغيل المراحل المتعثرة فقط ويحتفظ بنتائج الناجحة."""
    try:
        F.DRY_RUN = False
        F.TEMPERATURE = None
        F.COST["usd"] = 0.0

        prev_dir = F.RUNS_DIR / prev_run_id
        result_path = prev_dir / "result.json"
        if not result_path.exists():
            with LOCK:
                job["status"] = "error"
                job["error"] = f"نتيجة التشغيل السابق غير موجودة: {prev_run_id}"
            return

        prev_result = json.loads(result_path.read_text(encoding="utf-8"))
        question = prev_result["question"]
        texts = dict(prev_result.get("texts", {}))
        initial = {k: prev_result["forecasters"][k]["initial"] for k in F.ROLES}
        final = {k: prev_result["forecasters"][k]["final"] for k in F.ROLES}
        sample_probs = {k: prev_result["forecasters"][k].get("samples", []) for k in F.ROLES}

        # تاريخ وأفضل run_dir جديد
        base = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_id, n = f"{base}_resume", 2
        while (F.RUNS_DIR / run_id).exists():
            run_id, n = f"{base}_resume_{n}", n + 1
        run_dir = F.RUNS_DIR / run_id
        run_dir.mkdir(parents=True, exist_ok=True)

        # إعادة استخدام السياق المحفوظ
        facts = texts.get("facts", "")
        interp = texts.get("interp", "")
        today = date.today()
        review = prev_result.get("review", False)

        # تحديد المراحل الأربع المتعثرة (A/B/C/D)
        failed_roles = [k for k in F.ROLES if k in failed_nodes]
        ok_roles = [k for k in F.ROLES if k not in failed_roles]
        synth_failed = "synth" in failed_nodes

        # تحديث حالة العقد: الناجحة → done، المتعثرة → pending
        for k in F.ROLES:
            if k in failed_roles:
                job_set(job, k, "pending")
            else:
                job_set(job, k, "done")
        job_set(job, "interpret", "done")
        job_set(job, "facts", "done")
        job_set(job, "check", "done")
        job_set(job, "review", "done" if review else "skipped")
        job_set(job, "median", "pending")
        job_set(job, "synth", "pending" if synth_failed or failed_roles else "done")

        if failed_roles:
            common = F.COMMON.format(question=question, today=today, facts=facts,
                                     interpretation="\n" + interp.strip() + "\nالتزم بهذا التفسير في تقديرك.\n")
            prompt = {k: common + F.ROLES[k] + F.TEMPLATE + "\n" + F.LANG for k in failed_roles}

            def one_retry(k):
                job_set(job, k, "running")
                try:
                    txt = F.call(k, [{"role": "user", "content": prompt[k]}])
                    return k, txt
                except Exception as e:
                    err_str = str(e)
                    http_m = re.search(r'\b([4-5]\d\d)\b', err_str)
                    http_code = int(http_m.group(1)) if http_m else None
                    detail = {"agent": k, "model": F.MODELS.get(k, {}).get("id", "?"),
                              "error": err_str, "http_status": http_code,
                              "error_type": "http_error" if http_code else "request_error"}
                    job_set(job, k, "error", f"fc_err:{k}:{e}", error_detail=detail)
                    return k, ""

            with ThreadPoolExecutor(max_workers=4) as ex:
                futs = [ex.submit(one_retry, k) for k in failed_roles]
                for fut in futs:
                    k, txt = fut.result()
                    if not txt:
                        continue
                    p = F.parse_prob(txt)
                    if p is not None:
                        initial[k] = p
                        final[k] = p
                        sample_probs[k] = [p]
                        texts[k] = txt
                        F.save(run_dir, f"2_{k}_{F.ROLE_NAMES[k]}_retry.md", txt)
                        job_set(job, k, "done", f"fc_done:{k}")
                    else:
                        detail = {"agent": k, "model": F.MODELS.get(k, {}).get("id", "?"),
                                  "error": "لم يُستخرج احتمال من الرد", "error_type": "no_verdict", "http_status": None}
                        job_set(job, k, "error", f"fc_err:{k}:no probability", error_detail=detail)

        # حساب الوسيط من القيم المتاحة
        valid_finals = [v for v in final.values() if v is not None]
        med_f = F.median(valid_finals) if valid_finals else None
        job_set(job, "median", "done", f"median:{med_f}")

        missing = [k for k in F.ROLES if initial[k] is None]

        # تشغيل المشرف إن لم يوجد متعثر أو إن كان synth_failed
        if not missing and (synth_failed or failed_roles):
            job_set(job, "synth", "running", "synth")
            answers = "\n\n".join(f"=== {k}: {F.ROLE_NAMES[k]} ===\n{texts.get(f'{k}_review') or texts.get(k, '')}"
                                  for k in F.ROLES)
            F.MODELS["supervisor"].setdefault("max_tokens", F.SYNTH_MAX_TOKENS)
            try:
                raw_synth = F.call("supervisor", [{"role": "user", "content":
                                   SYNTH.format(question=question, facts=facts, answers=answers, interp=interp)}])
                texts["synth"] = raw_synth
                F.save(run_dir, "5_synthesis_retry.md", raw_synth)
                synth = parse_json(raw_synth)
                if synth is None and raw_synth:
                    try:
                        fixed = F.call("supervisor", [{"role": "user", "content": FIX_JSON.format(text=raw_synth)}])
                        synth = parse_json(fixed)
                    except Exception:
                        pass
                if isinstance(synth, dict):
                    synth["scenarios"] = sorted(synth.get("scenarios") or [],
                                                key=lambda s: -(to_float(s.get("probability")) or 0))
                    job_set(job, "synth", "done", "synth_done")
                else:
                    synth = {}
                    job_set(job, "synth", "error", "synth_err")
            except Exception as e:
                synth = {}
                err_str = str(e)
                http_m = re.search(r'\b([4-5]\d\d)\b', err_str)
                http_code = int(http_m.group(1)) if http_m else None
                detail = {"agent": "supervisor", "model": F.MODELS.get("supervisor", {}).get("id", "?"),
                          "error": err_str, "http_status": http_code,
                          "error_type": "http_error" if http_code else "request_error"}
                job_set(job, "synth", "error", f"fc_err:supervisor:{e}", error_detail=detail)
        else:
            synth = prev_result.get("synth", {})

        sup = to_float(synth.get("supervisor_probability"))
        if sup is not None:
            sup = max(F.PROB_MIN, min(F.PROB_MAX, sup))

        incomplete = bool(missing) or not synth
        finals_list = [v for v in final.values() if v is not None]
        spread = round(max(finals_list) - min(finals_list), 1) if len(finals_list) > 1 else None

        result = {
            **prev_result,
            "run_id": run_id, "date": str(today),
            "incomplete": incomplete, "missing": missing,
            "forecasters": {k: {"role_ar": F.ROLE_NAMES[k], "role_en": ROLE_EN[k],
                                "model": F.MODELS[k]["id"], "initial": initial[k], "final": final[k],
                                "samples": sample_probs[k]}
                            for k in F.ROLES},
            "median_final": med_f if not missing else None,
            "partial_median": med_f if missing else None,
            "supervisor": sup, "synth": synth,
            "spread": spread, "unstable": spread is not None and spread > 25,
            "texts": texts, "cost": round(F.COST["usd"], 4),
            "resumed_from": prev_run_id,
        }
        F.save(run_dir, "result.json", json.dumps(result, ensure_ascii=False, indent=2))
        _register_job_run(job["id"], run_id)

        with LOCK:
            job["status"] = "done"
            job["run_id"] = run_id
            job["cost"] = result["cost"]
            job["log"].append({"t": datetime.now().strftime("%H:%M:%S"), "msg": "resume_done"})
    except BaseException as e:
        with LOCK:
            job["status"] = "error"
            job["error"] = str(e) or e.__class__.__name__
            job["log"].append({"t": datetime.now().strftime("%H:%M:%S"), "msg": f"resume_error:{job['error']}"})
    finally:
        with LOCK:
            if F.PAUSE.is_set():
                job["paused"] = F.PAUSE_REASON["why"] or "user"
        F.DRY_RUN = False
        F.TEMPERATURE = None


def start_resume(prev_job_id, failed_nodes=None):
    """يبدأ job استئناف جديد بناءً على job_id سابق (من الذاكرة أو القرص)."""
    with LOCK:
        # البحث في الذاكرة أولاً، ثم فهرس القرص
        prev_job = JOBS.get(prev_job_id)
        if any(j["status"] == "running" for j in JOBS.values()):
            return None, "busy"

        if prev_job:
            if prev_job["status"] == "running":
                return None, "busy"
            prev_run_id = prev_job.get("run_id")
            prev_nodes = dict(prev_job["nodes"])
            prev_review = prev_job.get("review", False)
            if failed_nodes is None:
                failed_nodes = [n for n, s in prev_job["nodes"].items() if s == "error"]
        else:
            # job ليس في الذاكرة — نحاول عبر فهرس القرص
            prev_run_id = _load_jobs_index().get(prev_job_id)
            if not prev_run_id:
                return None, "job_not_found"
            prev_nodes = None  # سيُكتشف من result.json
            prev_review = False

        if not prev_run_id:
            return None, "no_run_id"

        result_path = F.RUNS_DIR / prev_run_id / "result.json"
        if not result_path.exists():
            return None, "no_run_id"

        # إذا لم تُحدَّد العقد المتعثرة ولم نجد prev_job: اكتشافها من result.json
        if failed_nodes is None:
            prev_res = json.loads(result_path.read_text(encoding="utf-8"))
            failed_nodes = prev_res.get("missing", [])
            if not prev_res.get("synth"):
                failed_nodes = list(set(failed_nodes + ["synth"]))

        jid = uuid4().hex
        node_init = prev_nodes or {n: "done" for n in ["interpret", "facts", "check", "A", "B", "C", "D", "review", "median", "synth"]}
        job = {"id": jid, "status": "running", "run_id": None, "error": None, "cost": 0,
               "review": prev_review, "dry_run": False, "log": [],
               "nodes": node_init,
               "node_errors": {}, "resumed_from": prev_job_id}
        JOBS[jid] = job
        F.PAUSE.clear()
    threading.Thread(target=run_resume, args=(job, prev_run_id, failed_nodes), daemon=True).start()
    return jid, None


def start_resume_by_run_id(prev_run_id, failed_nodes=None):
    """استئناف مباشر من run_id — يعمل بعد إعادة النشر بدون job_id."""
    result_path = F.RUNS_DIR / prev_run_id / "result.json"
    if not result_path.exists():
        return None, "no_run_id"

    with LOCK:
        if any(j["status"] == "running" for j in JOBS.values()):
            return None, "busy"

        if failed_nodes is None:
            prev_res = json.loads(result_path.read_text(encoding="utf-8"))
            failed_nodes = prev_res.get("missing", [])
            if not prev_res.get("synth"):
                failed_nodes = list(set(failed_nodes + ["synth"]))

        jid = uuid4().hex
        node_init = {n: "done" for n in ["interpret", "facts", "check", "A", "B", "C", "D", "review", "median", "synth"]}
        for n in failed_nodes:
            if n in node_init:
                node_init[n] = "error"
        job = {"id": jid, "status": "running", "run_id": None, "error": None, "cost": 0,
               "review": False, "dry_run": False, "log": [],
               "nodes": node_init,
               "node_errors": {}, "resumed_from": prev_run_id}
        JOBS[jid] = job
        F.PAUSE.clear()
    threading.Thread(target=run_resume, args=(job, prev_run_id, failed_nodes), daemon=True).start()
    return jid, None
