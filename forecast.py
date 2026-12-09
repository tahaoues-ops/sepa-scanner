#!/usr/bin/env python3
"""
نظام تنبؤ متعدد النماذج عبر OpenRouter.

الأوامر:
  python forecast.py models [كلمة]          عرض النماذج المتاحة وأسعارها
  python forecast.py draft "الموضوع"         الخطوة ٠: صياغة سؤال وتدقيقه
  python forecast.py run question.txt        تشغيل التنبؤ كاملًا
        --review       تفعيل جولة المراجعة المتبادلة
        --supervisor   تفعيل المشرف الدمّاج
        --dry-run      تشغيل تجريبي بلا اتصال ولا كلفة
  python forecast.py resolve RUN_ID 1|0     تسجيل نتيجة سؤال محسوم
  python forecast.py score                  حساب درجات Brier

المفتاح: ضع OPENROUTER_API_KEY في متغيرات البيئة أو في ملف .env بجانب السكربت.
"""

import csv
import json
import os
import random
import re
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

# ============================================================
# الإعدادات: عدّل أسماء النماذج هنا
# تحقق من الأسماء الصحيحة بالأمر:  python forecast.py models gemini
# إضافة ":online" لاسم النموذج تمنحه بحثًا في الويب عبر OpenRouter.
# ============================================================
MODELS = {
    # الخطوة ٠
    "drafter":    {"id": "openai/gpt-5.6-sol:online", "reasoning": "high"},
    "verifier":   {"id": "google/gemini-3.6-flash:online"},
    # الخطوة ١: ملف الوقائع (بحث واحد مشترك = أكبر توفير)
    "facts":      {"id": "google/gemini-3.6-flash:online"},
    # الخطوة ٢: المتنبئون الأربعة (عائلات مختلفة)
    "A":          {"id": "anthropic/claude-opus-5.5", "reasoning": "high"},
    "B":          {"id": "openai/gpt-5.6-sol", "reasoning": "high"},
    "C":          {"id": "google/gemini-3.6-flash:online"},
    "D":          {"id": "x-ai/grok-4.5", "reasoning": "high"},
    # أدوات مساعدة رخيصة
    "extractor":  {"id": "google/gemini-3.6-flash"},
    # بحث ثانٍ عن الوقائع من عائلة أخرى، ومدقق يدمج الملفين ويحذف ما بلا مصدر
    "facts2":     {"id": "x-ai/grok-4.5:online"},
    "checker":    {"id": "openai/gpt-5.6-sol"},
    # الخطوة ٥
    "supervisor": {"id": "anthropic/claude-opus-5.5", "reasoning": "high"},
    # تقارير الشرح المبسّط في الواجهة (ليست جزءاً من التنبؤ)
    "reporter":   {"id": "google/gemini-3.6-flash", "max_tokens": 4000},
}

PROB_MIN, PROB_MAX = 3, 97          # حصر الاحتمالات
MAX_DRAFT_ROUNDS = 2                # جولات الصياغة والتدقيق
HERE = Path(__file__).resolve().parent
RUNS_DIR = HERE / "runs"
LOG_CSV = HERE / "log.csv"
API_URL = "https://openrouter.ai/api/v1/chat/completions"
LANG = "اكتب إجابتك بالعربية."

ROLE_NAMES = {
    "A": "النظرة الخارجية",
    "B": "التفكيك والأطراف",
    "C": "الأخبار والتحديث",
    "D": "المشكّك",
}

# ============================================================
# النصوص (منقولة من دليل التنبؤ اليدوي)
# ============================================================
DRAFTER = """أنت خبير في صياغة أسئلة التنبؤ.

الموضوع الذي أريد التنبؤ به: {topic}
تاريخ اليوم: {today}

ابحث أولًا في الوضع الحالي، ثم اكتب سؤالًا واحدًا يتضمن:
١. نص السؤال: جملة واحدة جوابها نعم أو لا.
٢. شروط الحسم: متى يُعد "نعم" بالضبط، ومتى "لا".
٣. مصدر الحسم: جهة رسمية أو مصدر موثوق موجود فعلًا.
٤. المهلة: تاريخ وساعة واضحان.
٥. حالات خاصة: ماذا لو تأجل الحدث، أو وقع جزئيًا، أو أُلغي، أو تغيّر الإطار القانوني؟
٦. هل السؤال مركّب؟ إذا كان كذلك فاذكر مراحله بوضوح.

تجنّب: الكلمات المبهمة ("كبير"، "قريبًا"، "نجاح")، والأسئلة المحسومة شبه يقينيًا (أقل من ٥٪ أو أكثر من ٩٥٪).
{feedback}"""

VERIFIER = """أنت مدقق أسئلة تنبؤ. مهمتك الوحيدة إيجاد الثغرات، لا التنبؤ ولا المجاملة.

السؤال المقترح:
{question}

افحصه على هذه المعايير، ولكل معيار اكتب "سليم" أو الثغرة مع اقتراح تصحيح:
١. الالتباس: هل يمكن أن يختلف شخصان منصفان على النتيجة؟ اكتب سيناريو محددًا لذلك.
٢. قابلية الحسم: هل مصدر الحسم موجود فعلًا وسينشر المعلومة في الوقت؟ تحقق بالبحث.
٣. الحالات الحدية: أي سيناريو لا تغطيه الشروط (تأجيل، تمديد، استقالة، نتيجة جزئية)؟
٤. المهلة: هل هي محددة بالتاريخ والساعة والمنطقة الزمنية؟
٥. الفائدة: هل السؤال محسوم تقريبًا من الآن، أو بعيد عن الموضوع الذي يهمنا فعلًا؟

في السطر الأخير اكتب حرفيًا: VERDICT: READY  أو  VERDICT: REVISE"""

FACTS = """أنت باحث وقائع فقط. لا تحلل ولا تتنبأ ولا تعطِ أي احتمال.

السؤال الذي سيُبنى على هذه الوقائع:
{question}

تاريخ اليوم: {today}. لا تستعمل أي معلومة بعد هذا التاريخ.

ابحث في أكثر من مصدر واجمع ما يلي:
١. الأرقام الأساسية (مقاعد، أصوات، توصيات، مؤشرات...).
٢. الأطراف المعنية ومواقفها المعلنة بنصها وتاريخها.
٣. المواعيد والمهل القانونية والإجرائية.
٤. أحداث سابقة مشابهة وما انتهت إليه.

القواعد:
- لكل واقعة مصدر وتاريخ.
- إذا تعارض مصدران فاذكر الروايتين معًا ولا ترجّح.
- ميّز بين المؤكد وما هو "حسب تقارير".
- تحقق من الحساب: هل تتطابق المجاميع مع أجزائها؟ واذكر أي تناقض.
- اكتب في النهاية قائمة بالمعلومات الناقصة التي لم تجدها."""

FACTS2 = """أنت باحث وقائع مستقل. لا تحلل ولا تتنبأ ولا تعطِ أي احتمال.

السؤال:
{question}

تاريخ اليوم: {today}. لا تستعمل أي معلومة بعد هذا التاريخ.

ركّز خصوصًا على ما قد يفوت باحثًا آخر:
١. أحدث التطورات في آخر أسبوعين، بتواريخها الدقيقة.
٢. الشروط والتحفظات المرفقة بالعروض والتصريحات (لا العناوين فقط).
٣. المسارات البديلة الممكنة، وأرقام كل مسار.
٤. التقارير المتعارضة، مع ذكر الروايتين.
لكل واقعة: مصدر (اسم ورابط) وتاريخ.
اكتب في النهاية ما لم تستطع التحقق منه."""

CHECK = """أنت مدقق وقائع. أمامك ملفا وقائع جمعهما باحثان مستقلان عن السؤال نفسه.
مهمتك دمجهما في ملف واحد موثوق. لا تحلل ولا تتنبأ.

السؤال:
{question}

الملف الأول:
{f1}

الملف الثاني:
{f2}

اكتب الملف المدمج بثلاثة أقسام، بهذه العناوين حرفيًا:

## وقائع مؤكدة
كل واقعة لها مصدر واضح (اسم أو رابط) وتاريخ، أو وردت في الملفين دون تعارض. اذكر المصدر.

## وقائع مختلف عليها
كل واقعة تعارض فيها الملفان أو المصادر: اذكر الروايتين ومصدر كل منهما، دون ترجيح.

## حُذف لغياب المصدر
قائمة قصيرة بما حُذف لأنه بلا مصدر أو يبدو مختلقًا.

تحقق كذلك من الحساب: هل تتطابق المجاميع مع أجزائها؟ واذكر أي تناقض.
لا تضف أي معلومة غير موجودة في الملفين."""

INTERPRET = """أنت محكّم أسئلة تنبؤ. اقرأ السؤال وشروط حسمه، وحدد النقاط الغامضة التي قد يفسرها
متنبئان بطريقتين مختلفتين فيصلان إلى احتمالين مختلفين.

السؤال:
{question}

لكل نقطة غامضة (اثنتان إلى أربع على الأكثر، وإن لم يوجد غموض فقل ذلك):
- النقطة.
- التفسير المعتمد: الأقرب إلى نص الشروط وروحها، مع سطر يبرره.

اكتب النتيجة مختصرة، تبدأ بعنوان: «مذكرة التفسير المعتمدة». لا تتنبأ ولا تعطِ احتمالًا."""

COMMON = """أنت متنبئ محترف. مطلوب منك احتمال واحد للسؤال كاملًا، لا لجزء منه.

السؤال وشروط حسمه:
{question}

تاريخ اليوم: {today}

ملف الوقائع المتحقق منها:
{facts}

{interpretation}
قاعدة صارمة: اعتمد على ملف الوقائع. يمكنك البحث لإضافة معلومة جديدة، لكن كل معلومة غير موجودة في الملف
يجب أن يرافقها رابط مصدرها وتاريخه، وإلا فلا تستعملها في تقديرك. لا تخترع أرقامًا أو تصريحات أو مواعيد.
الوقائع الموسومة «مختلف عليها» في الملف: قدّر أثر كل رواية، ولا تختر واحدة دون سبب.

"""

ROLES = {
    "A": """دورك: النظرة الخارجية (Outside View) — الفئة المرجعية المحسوبة هي نقطة انطلاقك الإلزامية.

إذا كانت الوقائع تتضمن قسم "الفئة المرجعية المحسوبة آلياً" فاستخدمه مباشرةً:
١. اقرأ جدول المعدلات المتدرجة واختر نقطة الانطلاق المناسبة لوضع هذا السهم (فئة very_near إن توفرت بحجم كافٍ، وإلا الفئة الضيقة).
٢. طبّق صيغة Shrinkage: التقدير المُعدَّل = نقطة الانطلاق + 0.3 × (تقديرك الخاص − نقطة الانطلاق).
   بمعنى آخر: لا تبتعد أكثر من ±12 نقطة عن نقطة الانطلاق إلا بدليل استثنائي وموثق.
٣. العوامل المشروعة للتعديل (لم تدخل في الفئة المرجعية): قوة القطاع، وجود حدث أرباح وشيك، بيئة السوق العامة.
٤. العوامل المحظورة: لا تُعدّل بـ"Trend Template" أو "القرب من pivot" — فقد دخلا في الفئة الضيقة مسبقاً.

إذا لم تتوفر فئة مرجعية محسوبة، اقترح فئتين بنفسك مع ذكر الحالات بالاسم والسنة والنتيجة.
لا تذكر معدلاً لا تستطيع تسمية حالاته الفردية.
اذكر صراحةً مقدار التعديل وسببه لكل خطوة.""",

    "B": """دورك: التفكيك والسيناريوهات — ابنِ الاحتمال من مساراته الممكنة.

١. قسّم مسار الاختراق إلى شروط متتابعة: (أ) استمرار الزخم حتى مستوى pivot، (ب) كسر المستوى بالشرط المحدد، (ج) عدم الانهيار قبل انتهاء النافذة الزمنية.
٢. لكل شرط: احتماله المشروط، والعوامل المؤثرة فيه (قوة القطاع، السيولة، الأخبار القادمة).
٣. ابنِ سيناريوهين رئيسيين: سيناريو النجاح وسيناريو الإخفاق، مع قصة مقنعة لكل منهما.
٤. اضرب الاحتمالات للوصول إلى تقدير كلي.

تحقق من توافق نتيجتك مع الفئة المرجعية الواردة في الوقائع:
- إذا ابتعدت عنها أكثر من 15 نقطة، فاذكر السبب صراحةً وأثبت أنه عامل لم يدخل في الفئة المرجعية.""",

    "C": """دورك: الأخبار والتحديث — ابدأ من نقطة الانطلاق التاريخية وحدّثها بالمستجدات.

١. اقرأ نقطة الانطلاق من الفئة المرجعية (إن وُجدت في الوقائع)، واعتبرها تقديرك المبدئي.
٢. ابحث في أحدث الأخبار (آخر أسبوعين) عن السهم والقطاع والسوق العام.
٣. لكل خبر: هل يرفع الاحتمال أم يخفضه؟ بكم نقطة؟ ولماذا؟ — اذكر التاريخ والمصدر.
٤. الحد الموصى به: الخبر الواحد لا يستحق أكثر من 8 نقاط تعديل (نادراً 12 لأخبار جوهرية).
٥. ميّز بين الخبر الذي يغيّر الواقع والضجيج الإعلامي.

الناتج: سلسلة تعديلات موثّقة تبدأ من نقطة الانطلاق وتصل إلى تقديرك النهائي.""",

    "D": """دورك: المشكّك — افحص الفئة المرجعية والتقديرات من الزاوية المعاكسة.

١. اقرأ نقطة الانطلاق من الفئة المرجعية. تساءل: هل الفئة المختارة حقاً الأنسب؟ هل تخفي تحيزاً انتقائياً؟
٢. افترض أن النتيجة ستكون "لا اختراق". اكتب أقوى قصة معقولة لذلك.
٣. ابحث عن أدلة تدعم سيناريو الفشل: أرقام في الوقائع قد تُقرأ بشكل مختلف، مقاومات تقنية، أخبار سلبية.
٤. فحص الازدواجية: هل أي وكيل آخر استخدم Trend Template أو القرب من pivot كتعديل فوق الفئة الضيقة؟ إذا نعم، هذا خطأ منهجي يجب الإشارة إليه.
٥. قدّر بنزاهة: ما الاحتمال بعد هذا الفحص؟

إذا صمد التقدير البديهي أمام الفحص فقل ذلك بوضوح.""",
}

TEMPLATE = """

اكتب إجابتك بهذا الترتيب تمامًا:

١. نقطة الانطلاق (Outside View):
   - إذا وُجدت فئة مرجعية محسوبة في الوقائع، اذكر نقطة الانطلاق المختارة ومصدرها (فئة very_near أو ضيقة أو واسعة).
   - إذا لم توجد، اذكر الفئة التي تبني عليها والحالات التي تعدّها (بالاسم والسنة).
   - لا تنتقل للخطوة التالية قبل تثبيت نقطة الانطلاق.

٢. التعديلات (Inside View):
   لكل تعديل اذكر: (أ) العامل، (ب) الاتجاه، (ج) المقدار بالنقاط، (د) أنه لم يدخل في الفئة المرجعية.
   مجموع التعديلات لا يتجاوز ±15 نقطة إلا بدليل استثنائي موثّق.

٣. المراحل (إن كان السؤال مركّباً): احتمال كل مرحلة وحاصل الضرب.

٤. أقوى ٣ أدلة ترفع الاحتمال، مع مصدر كل دليل.

٥. أقوى ٣ أدلة تخفضه، مع مصدر كل دليل.

٦. الافتراضات الحاسمة: ما الذي لو ثبت خطؤه لتغيّر تقديرك كثيرًا؟

٧. مؤشرات مستقبلية: حدث لو وقع لرفعت الاحتمال إلى كذا، وحدث لو وقع لخفضته إلى كذا.

ميّز بين الأرقام المحسوبة من بيانات والأرقام التقديرية.
لا تحتسب الدليل نفسه مرتين.
لا تنزل عن ٣٪ ولا تزد على ٩٧٪.

في السطر الأخير اكتب حرفيًا وبأرقام لاتينية:
FINAL_PROBABILITY: <رقم بين 3 و97>
"""

EXTRACT = """فيما يلي تحليل متنبئ. استخرج منه:
- أقوى دليلين قدّمهما (مع مصادرهما).
- أقوى اعتراضين أو مخاطر ذكرها.
لا تذكر أي رقم احتمال ولا أي نسبة مئوية تخص التقدير النهائي. اكتب ٤ نقاط مختصرة فقط.

التحليل:
{text}"""

REVIEW = """هذه أدلة واعتراضات طرحها متنبئون آخرون بمداخل مختلفة:

{points}

المطلوب:
١. لكل نقطة: هل هي جديدة عليك، أم أخذتها في الحسبان من قبل؟
٢. هل فيها خطأ وقائعي أو حسابي؟
٣. هل تكشف خطأً في تقديرك أنت؟
٤. اكتب احتمالك المحدّث (أو نفس الاحتمال إن لم يتغيّر)، مع سبب كل تغيير ومقداره.

لا تغيّر تقديرك لأن الحجة بليغة أو لأن آخرين يرون غير ذلك. غيّره فقط إذا كانت النقطة معلومة جديدة أو تصحح خطأً.

في السطر الأخير اكتب حرفيًا وبأرقام لاتينية:
FINAL_PROBABILITY: <رقم بين 3 و97>"""

SUPERVISOR = """أنت مشرف على فريق تنبؤ. مهمتك تقييم جودة الحجج وضمان الالتزام بمنهجية الفئة المرجعية.

السؤال وشروط حسمه:
{question}

ملف الوقائع:
{facts}

إجابات أربعة متنبئين (أ، ب، ج، د):
{answers}

المطلوب:
١. فحص الفئة المرجعية:
   أ. هل استخدم الوكيل (أ) نقطة الانطلاق من الفئة المرجعية المحسوبة؟
   ب. هل ابتعد أي وكيل أكثر من ±15 نقطة عن نقطة الانطلاق؟ إذا نعم، هل المبرر كافٍ؟
   ج. هل احتسب أي وكيل Trend Template أو القرب من pivot كتعديل إضافي (وقد دخلا في الفئة الضيقة)؟ هذا خطأ ازدواجية يجب تصحيحه.

٢. الأخطاء الوقائعية والحسابية: أي خطأ أو دليل احتُسب مرتين؟

٣. الاتفاق والخلاف: أين تتفق المداخل الأربعة، وأين تختلف؟ ما السبب الجوهري للخلاف الأكبر؟

٤. الاحتمال الموفَّق:
   - يجب أن يكون قريباً من نقطة الانطلاق التاريخية ما لم تكن هناك أسباب موثّقة للانحراف.
   - اشرح في جملتين لماذا تختار هذا الرقم بالذات.

٥. المعلومة الحاسمة: ما الواحدة التي لو عرفناها لحسمت أكبر جزء من الخلاف؟

لا تحسب المتوسط آلياً. لا تدفع الاحتمال نحو الطرفين لأن المتنبئين متفقون.

في السطر الأخير اكتب حرفيًا وبأرقام لاتينية:
FINAL_PROBABILITY: <رقم بين 3 و97>"""

# ============================================================
# أدوات
# ============================================================
DRY_RUN = False
COST = {"usd": 0.0}
MAX_TOKENS = 16000   # حد طول الإجابة (يشمل التفكير). يقلل الحجز المسبق للرصيد
SYNTH_MAX_TOKENS = 20000
TEMPERATURE = None   # مثلًا 0.3 لتقليل العشوائية؛ None = إعداد النموذج الافتراضي


def load_env():
    env = HERE / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def api_key():
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        sys.exit("لم أجد OPENROUTER_API_KEY. ضعه في ملف .env بجانب السكربت.")
    return key


# إيقاف مؤقت: يُضبط بطلب المستعمل أو تلقائياً عند نفاد الرصيد (402).
# لا يغيّر منطق التنبؤ؛ يمنع فقط إرسال طلبات جديدة، فتُسجَّل المراحل التالية متعثرة
# وتبقى المكتملة محفوظة، ثم يعيد الاستئناف تشغيل المتعثرة وحدها.
PAUSE = threading.Event()
PAUSE_REASON = {"why": ""}


def pause(why):
    PAUSE_REASON["why"] = why
    PAUSE.set()


def call(role, messages, ignore_pause=False, meta=None):
    """استدعاء نموذج. messages قائمة رسائل بصيغة OpenAI. يعيد النص.
    meta (اختياري): قاموس يُملأ بكلفة هذا الطلب وحده."""
    cfg = MODELS[role]
    if PAUSE.is_set() and not ignore_pause:
        raise RuntimeError(f"PAUSED ({PAUSE_REASON['why'] or 'user'}): أُوقف التنبؤ مؤقتاً قبل استدعاء {role}")
    if DRY_RUN:
        time.sleep(0.05)
        p = random.randint(15, 70)
        return f"[تشغيل تجريبي: {role} / {cfg['id']}]\nدليل ١... دليل ٢... اعتراض...\nVERDICT: READY\nFINAL_PROBABILITY: {p}"

    import requests
    body = {"model": cfg["id"], "messages": messages, "usage": {"include": True},
            "max_tokens": cfg.get("max_tokens") or MAX_TOKENS}
    if cfg.get("reasoning"):
        body["reasoning"] = {"effort": cfg["reasoning"]}
    if TEMPERATURE is not None:
        body["temperature"] = TEMPERATURE
    headers = {"Authorization": f"Bearer {api_key()}", "Content-Type": "application/json",
               "X-Title": "multi-model-forecaster"}
    last_err = None
    for attempt in range(3):
        try:
            r = requests.post(API_URL, headers=headers, json=body, timeout=600)
            if r.status_code == 200:
                data = r.json()
                usage = data.get("usage") or {}
                COST["usd"] += float(usage.get("cost") or 0)
                if meta is not None:
                    meta["cost"] = float(usage.get("cost") or 0)
                    meta["tokens"] = usage.get("total_tokens")
                return data["choices"][0]["message"]["content"] or ""
            last_err = f"{r.status_code}: {r.text[:300]}"
            if r.status_code == 400 and "temperature" in body:
                body.pop("temperature")   # بعض النماذج لا تقبل الحرارة: نعيد بدونها
                continue
            if r.status_code == 402:
                m = re.search(r"can only afford (\d+)", r.text)
                afford = int(m.group(1)) if m else 0
                if afford >= 6000 and afford < body["max_tokens"]:
                    body["max_tokens"] = int(afford * 0.9)   # نعيد بطلب أصغر يناسب الرصيد
                    continue
                last_err = ("الرصيد غير كافٍ في OpenRouter (402). اشحن رصيدًا من صفحة Credits. "
                            f"Insufficient OpenRouter credits. {r.text[:200]}")
                pause("402")   # أوقف بقية الطلبات حتى لا تتعثر واحداً تلو الآخر
                break
            if r.status_code in (400, 401, 404):
                break  # أخطاء لن تُحل بالإعادة
        except Exception as e:  # شبكة أو مهلة
            last_err = str(e)
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"فشل استدعاء {role} ({cfg['id']}): {last_err}")


def ask(role, prompt):
    return call(role, [{"role": "user", "content": prompt + "\n\n" + LANG}])


def balance():
    """الرصيد المتاح: الأقل بين رصيد الحساب والمتبقي من سقف المفتاح. None إن تعذّر."""
    import requests
    h = {"Authorization": f"Bearer {api_key()}"}
    vals = {}
    try:
        d = requests.get("https://openrouter.ai/api/v1/credits", headers=h, timeout=20).json().get("data") or {}
        if "total_credits" in d:
            vals["account"] = round(float(d["total_credits"]) - float(d.get("total_usage") or 0), 2)
    except Exception:
        pass
    try:
        d = requests.get("https://openrouter.ai/api/v1/key", headers=h, timeout=20).json().get("data") or {}
        if d.get("limit_remaining") is not None:
            vals["key"] = round(float(d["limit_remaining"]), 2)
    except Exception:
        pass
    if not vals:
        return None
    return {"available": min(vals.values()), **vals}


ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def parse_prob(text):
    t = text.translate(ARABIC_DIGITS)
    m = re.findall(r"FINAL_PROBABILITY\s*[:：]\s*(\d+(?:\.\d+)?)", t)
    if not m:
        return None
    p = float(m[-1])
    if p <= 1:  # كتبها ككسر
        p *= 100
    return max(PROB_MIN, min(PROB_MAX, p))


def median(vals):
    vals = [v for v in vals if v is not None]
    return round(statistics.median(vals), 1) if vals else None


def save(run_dir, name, text):
    (run_dir / name).write_text(text, encoding="utf-8")


# ============================================================
# الأوامر
# ============================================================
def cmd_models(keyword=""):
    import requests
    r = requests.get("https://openrouter.ai/api/v1/models", timeout=60)
    r.raise_for_status()
    rows = []
    for m in r.json()["data"]:
        if keyword.lower() in m["id"].lower():
            pr = m.get("pricing", {})
            inp = float(pr.get("prompt", 0)) * 1e6
            out = float(pr.get("completion", 0)) * 1e6
            rows.append((m["id"], inp, out))
    for mid, inp, out in sorted(rows):
        print(f"{mid:55s}  دخل ${inp:7.2f}  خرج ${out:7.2f}  (لكل مليون رمز)")


def cmd_draft(topic):
    feedback = ""
    question = ""
    for rnd in range(1, MAX_DRAFT_ROUNDS + 1):
        print(f"\n— جولة الصياغة {rnd} …")
        question = ask("drafter", DRAFTER.format(topic=topic, today=date.today(), feedback=feedback))
        print(question)
        print(f"\n— التدقيق {rnd} …")
        review = ask("verifier", VERIFIER.format(question=question))
        print(review)
        if "VERDICT: READY" in review.upper():
            break
        feedback = ("\n\nهذه ملاحظات المدقق على صياغتك السابقة. عالجها كلها:\n"
                    f"صياغتك السابقة:\n{question}\n\nالملاحظات:\n{review}")
    out = HERE / f"question_{datetime.now():%Y%m%d_%H%M}.txt"
    out.write_text(question, encoding="utf-8")
    print(f"\nحُفظ السؤال في: {out.name}  (راجعه بنفسك قبل التشغيل)")
    print(f"الكلفة التقريبية: ${COST['usd']:.3f}")


def cmd_run(qfile, review=False, supervisor=False):
    question = Path(qfile).read_text(encoding="utf-8").strip()
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    save(run_dir, "0_question.md", question)
    today = date.today()

    print("١. ملف الوقائع …")
    facts = ask("facts", FACTS.format(question=question, today=today))
    save(run_dir, "1_facts.md", facts)

    print("٢. أربعة متنبئين بالتوازي …")
    common = COMMON.format(question=question, today=today, facts=facts, interpretation="")
    convs = {k: [{"role": "user", "content": common + ROLES[k] + TEMPLATE + "\n" + LANG}] for k in ROLES}
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = {k: ex.submit(call, k, convs[k]) for k in ROLES}
        first = {}
        for k, f in futs.items():
            try:
                first[k] = f.result()
            except Exception as e:
                print(f"   ! {k}: {e}")
                first[k] = ""
    initial = {k: parse_prob(first[k]) for k in ROLES}
    for k in ROLES:
        convs[k].append({"role": "assistant", "content": first[k]})
        save(run_dir, f"2_{k}_{ROLE_NAMES[k]}.md", first[k])
        print(f"   {k} {ROLE_NAMES[k]}: {initial[k]}%")

    final = dict(initial)
    if review:
        print("٤. المراجعة المتبادلة …")
        with ThreadPoolExecutor(max_workers=4) as ex:
            ext = {k: ex.submit(ask, "extractor", EXTRACT.format(text=first[k])) for k in ROLES if first[k]}
            points = {k: f.result() for k, f in ext.items()}
        def do_review(k):
            others = "\n\n".join(f"— متنبئ آخر:\n{points[o]}" for o in points if o != k)
            msgs = convs[k] + [{"role": "user", "content": REVIEW.format(points=others) + "\n" + LANG}]
            return call(k, msgs)
        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = {k: ex.submit(do_review, k) for k in ROLES if first[k]}
            for k, f in futs.items():
                try:
                    txt = f.result()
                    save(run_dir, f"4_{k}_review.md", txt)
                    p = parse_prob(txt)
                    final[k] = p if p is not None else initial[k]
                except Exception as e:
                    print(f"   ! {k}: {e}")
                print(f"   {k}: {initial[k]}% ← {final[k]}%")

    med_init = median(initial.values())
    med_final = median(final.values())
    print(f"٥. الوسيط: {med_final}%" + (f"  (قبل المراجعة {med_init}%)" if review else ""))

    sup = None
    if supervisor:
        print("   المشرف …")
        answers = "\n\n".join(f"=== {k}: {ROLE_NAMES[k]} ===\n{first[k]}" for k in ROLES)
        txt = ask("supervisor", SUPERVISOR.format(question=question, facts=facts, answers=answers))
        save(run_dir, "5_supervisor.md", txt)
        sup = parse_prob(txt)
        print(f"   المشرف: {sup}%")

    row = {
        "run_id": run_id, "date": str(today),
        "question": question.splitlines()[0][:150],
        **{f"{k}_initial": initial[k] for k in ROLES},
        **{f"{k}_final": final[k] for k in ROLES},
        "median_initial": med_init, "median_final": med_final,
        "supervisor": sup, "outcome": "", "cost_usd": round(COST["usd"], 4),
        "models": json.dumps({k: v["id"] for k, v in MODELS.items()}, ensure_ascii=False),
    }
    append_log(row)
    save(run_dir, "summary.json", json.dumps(row, ensure_ascii=False, indent=2))
    print(f"\nتم. المجلد: runs/{run_id}   الكلفة: ${COST['usd']:.3f}")
    print(f"عند الحسم:  python forecast.py resolve {run_id} 1   (أو 0)")


FIELDS = (["run_id", "date", "question"]
          + [f"{k}_initial" for k in "ABCD"] + [f"{k}_final" for k in "ABCD"]
          + ["median_initial", "median_final", "supervisor", "outcome", "cost_usd", "models"])


def read_log():
    if not LOG_CSV.exists():
        return []
    with open(LOG_CSV, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_log(rows):
    with open(LOG_CSV, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in FIELDS})


def append_log(row):
    rows = read_log()
    rows.append(row)
    write_log(rows)


def cmd_resolve(run_id, outcome):
    if outcome not in ("0", "1"):
        sys.exit("النتيجة يجب أن تكون 1 (حدث) أو 0 (لم يحدث).")
    rows = read_log()
    for r in rows:
        if r["run_id"] == run_id:
            r["outcome"] = outcome
            write_log(rows)
            print(f"سُجّلت النتيجة {outcome} للتشغيل {run_id}.")
            return
    sys.exit(f"لم أجد التشغيل {run_id} في log.csv")


def cmd_score():
    rows = [r for r in read_log() if r.get("outcome") in ("0", "1")]
    if not rows:
        sys.exit("لا توجد أسئلة محسومة بعد.")
    cols = ([f"{k}_initial" for k in "ABCD"] + [f"{k}_final" for k in "ABCD"]
            + ["median_initial", "median_final", "supervisor"])
    print(f"عدد الأسئلة المحسومة: {len(rows)}"
          + ("   (أقل من ٣٠: النتائج مؤشرات أولية فقط)" if len(rows) < 30 else ""))
    print(f"{'العمود':20s} {'Brier':>8s} {'العدد':>6s}")
    for c in cols:
        scores = []
        for r in rows:
            if r.get(c) not in (None, ""):
                p = float(r[c]) / 100
                scores.append((p - int(r["outcome"])) ** 2)
        if scores:
            print(f"{c:20s} {sum(scores)/len(scores):8.4f} {len(scores):6d}")
    print("الأقل أفضل. التقدير الثابت ٥٠٪ يعطي 0.2500.")
    total = sum(float(r.get("cost_usd") or 0) for r in read_log())
    print(f"إجمالي الإنفاق المسجل: ${total:.2f}")


def main():
    global DRY_RUN
    load_env()
    args = sys.argv[1:]
    if "--dry-run" in args:
        DRY_RUN = True
        args.remove("--dry-run")
    flags = {a for a in args if a.startswith("--")}
    args = [a for a in args if not a.startswith("--")]
    if not args:
        print(__doc__)
        return
    cmd, rest = args[0], args[1:]
    if cmd == "models":
        cmd_models(rest[0] if rest else "")
    elif cmd == "draft" and rest:
        cmd_draft(" ".join(rest))
    elif cmd == "run" and rest:
        cmd_run(rest[0], review="--review" in flags, supervisor="--supervisor" in flags)
    elif cmd == "resolve" and len(rest) == 2:
        cmd_resolve(rest[0], rest[1])
    elif cmd == "score":
        cmd_score()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
