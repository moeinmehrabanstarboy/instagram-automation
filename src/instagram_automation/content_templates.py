"""Deterministic bilingual educational packs for zero-cost/offline operation."""

from __future__ import annotations

from typing import Any


TEMPLATES: dict[str, dict[str, Any]] = {
    "phishing": {
        "keywords": ("فیشینگ", "پیامک جعلی", "لینک", "پیام مشکوک", "phish", "sms"),
        "title_fa": "قبل از کلیک، نشانه‌های فیشینگ را بشناس",
        "caption_fa": (
            "پیام‌هایی که با عجله، جایزه یا هشدار فوری شما را به بازکردن لینک دعوت می‌کنند، "
            "ارزش بررسی دوباره دارند. فرستنده را از مسیری مستقل بررسی کنید و نشانی سایت را خودتان "
            "از منبع رسمی وارد کنید. این مطلب آموزشی است؛ در صورت وقوع جرم، شواهد را خصوصی نگه دارید "
            "و از مسیر رسمی گزارش دهید."
        ),
        "caption_en": (
            "Messages that pressure you with urgent warnings or unexpected rewards deserve a second look. "
            "Verify the sender through an independent channel and type the official website address yourself. "
            "This is general educational guidance. Keep evidence private and report incidents through official channels."
        ),
        "slides": [
            "قبل از کلیک، یک لحظه مکث کن",
            "فرستنده را از راهی مستقل بررسی کن",
            "به وعده جایزه یا هشدار فوری اعتماد نکن",
            "نشانی سایت را خودت از منبع رسمی وارد کن",
            "پیام مشکوک را بازنشر نکن؛ گزارش امن بده",
        ],
        "reel": (
            "یک پیام فوری با لینک ناشناس دریافت کرده‌اید؟ عجله نکنید. "
            "فرستنده را از مسیری مستقل بررسی کنید. نشانی سایت را خودتان از منبع رسمی وارد کنید. "
            "پیام مشکوک را بازنشر نکنید و از ابزار گزارش همان سرویس استفاده کنید."
        ),
        "fa_tags": ["#فیشینگ", "#امنیت_دیجیتال", "#پیامک_جعلی", "#آگاهی_دیجیتال", "#پیشگیری"],
        "en_tags": ["#Phishing", "#CyberSafety", "#OnlineSafety", "#ScamAwareness", "#DigitalLiteracy"],
    },
    "fake_job": {
        "keywords": ("استخدام", "کاریابی", "آگهی شغلی", "job", "employment"),
        "title_fa": "آگهی استخدام را پیش از ارسال مدارک بررسی کن",
        "caption_fa": (
            "فرصت شغلی معتبر باید شرح وظایف، روش ارتباط و روند جذب روشن داشته باشد. "
            "درخواست پرداخت فوری، ارسال مدارک حساس در گفت‌وگوی ناشناس یا وعده درآمد قطعی را "
            "بدون بررسی مستقل نپذیرید. اطلاعات شرکت را از وب‌سایت و راه ارتباطی رسمی بررسی کنید. "
            "این محتوا آموزش عمومی است؛ اطلاعات شخصی را برای افراد ناشناس نفرستید."
        ),
        "caption_en": (
            "A legitimate job opportunity should explain the role, contact method, and hiring process. "
            "Pause before paying an upfront fee or sharing sensitive documents in an unverified chat. "
            "Check the organization through its official website and contact channels. This is general educational guidance."
        ),
        "slides": [
            "پیش از ارسال رزومه، آگهی را بررسی کن",
            "شرح وظایف و هویت سازمان باید روشن باشد",
            "برای استخدام، پرداخت عجولانه انجام نده",
            "مدارک حساس را در گفت‌وگوی ناشناس نفرست",
            "اطلاعات تماس را از وب‌سایت رسمی تطبیق بده",
        ],
        "reel": (
            "یک آگهی با درآمد بالا و استخدام فوری دیده‌اید؟ ابتدا شرح وظایف و نام سازمان را بررسی کنید. "
            "برای دریافت کار، پرداخت عجولانه انجام ندهید. مدارک حساس را فقط از مسیر امن و معتبر ارسال کنید."
        ),
        "fa_tags": ["#استخدام_امن", "#کاریابی", "#امنیت_دیجیتال", "#آگاهی_آنلاین", "#پیشگیری_از_کلاهبرداری"],
        "en_tags": ["#JobScamAwareness", "#SafeJobSearch", "#OnlineSafety", "#ScamPrevention", "#DigitalSafety"],
    },
    "otp": {
        "keywords": ("رمز یکبارمصرف", "رمز یک‌بارمصرف", "کد ورود", "otp", "one-time", "verification code"),
        "title_fa": "کد ورود فقط برای خودت است",
        "caption_fa": (
            "کد یک‌بارمصرف، رمز ورود یا کد بازیابی را حتی برای فردی که خود را پشتیبانی معرفی می‌کند "
            "ارسال نکنید. درخواست این کد در تماس یا پیام غیرمنتظره، نشانه‌ای برای توقف و بررسی مستقل است. "
            "برای پیگیری، خودتان برنامه یا وب‌سایت رسمی را باز کنید. این مطلب آموزشی و پیشگیرانه است."
        ),
        "caption_en": (
            "Never share a one-time passcode, login code, or recovery code—even with someone claiming to be support. "
            "An unexpected request is a reason to stop and verify independently. Open the official app or website yourself. "
            "This is general preventive guidance."
        ),
        "slides": [
            "کد ورود، کلید دسترسی حساب توست",
            "آن را برای هیچ‌کس ارسال نکن",
            "پشتیبانی واقعی نباید کد محرمانه بخواهد",
            "درخواست غیرمنتظره را از مسیر رسمی بررسی کن",
            "در صورت افشای کد، حساب را از مسیر رسمی ایمن کن",
        ],
        "reel": (
            "کسی برای کمک به شما کد ورود می‌خواهد؟ آن را ارسال نکنید. "
            "کد یک‌بارمصرف فقط برای ورود خود شماست. برنامه رسمی را خودتان باز کنید و درخواست را بررسی کنید."
        ),
        "fa_tags": ["#رمز_یکبارمصرف", "#امنیت_حساب", "#امنیت_دیجیتال", "#حفاظت_از_حساب", "#آگاهی_دیجیتال"],
        "en_tags": ["#OTP", "#AccountSecurity", "#CyberSafety", "#OnlineSecurity", "#StaySafeOnline"],
    },
    "fake_store": {
        "keywords": ("فروشگاه", "خرید اینترنتی", "پرداخت", "store", "shopping", "marketplace"),
        "title_fa": "پیش از پرداخت، فروشگاه اینترنتی را بررسی کن",
        "caption_fa": (
            "ظاهر حرفه‌ای یک صفحه به‌تنهایی اعتبار فروشگاه را ثابت نمی‌کند. راه‌های تماس، شرایط بازگشت، "
            "سابقه و نشانی دامنه را از منابع مستقل بررسی کنید. از پرداخت به حساب‌های نامرتبط یا لینک‌های "
            "ناشناس خودداری کنید و رسید را در محل امن نگه دارید. این محتوا آموزش عمومی خرید امن است."
        ),
        "caption_en": (
            "A polished page alone does not prove that an online store is trustworthy. Check its contact details, "
            "return policy, independent reputation, and domain spelling. Avoid unrelated payment accounts or unknown links, "
            "and keep receipts securely. This is general safe-shopping guidance."
        ),
        "slides": [
            "پیش از پرداخت، فروشگاه را بررسی کن",
            "نام دامنه را با دقت بخوان",
            "شرایط بازگشت و راه تماس را پیدا کن",
            "روش پرداخت را با اطلاعات فروشنده تطبیق بده",
            "رسید را امن نگه دار و لینک ناشناس را باز نکن",
        ],
        "reel": (
            "قبل از خرید آنلاین، فقط به عکس و ظاهر صفحه اعتماد نکنید. "
            "دامنه، راه تماس و شرایط بازگشت را بررسی کنید. پرداخت را فقط از مسیر مطمئن انجام دهید "
            "و رسید را نگه دارید."
        ),
        "fa_tags": ["#خرید_امن", "#فروشگاه_اینترنتی", "#امنیت_پرداخت", "#آگاهی_دیجیتال", "#خرید_آنلاین"],
        "en_tags": ["#SafeShopping", "#OnlineShopping", "#PaymentSecurity", "#ScamPrevention", "#CyberSafety"],
    },
    "evidence": {
        "keywords": ("شواهد", "مدرک", "گزارش جرم", "evidence", "reporting"),
        "title_fa": "شواهد دیجیتال را امن و بدون بازنشر نگه دار",
        "caption_fa": (
            "اگر با یک اتفاق مشکوک روبه‌رو شدید، پیام‌ها و رسیدهای مرتبط را در محل امن نگه دارید و "
            "زمان و مسیر وقوع را برای پیگیری یادداشت کنید. اطلاعات خصوصی افراد را در شبکه‌های اجتماعی "
            "منتشر نکنید و فایل حساس را برای افراد ناشناس نفرستید. گزارش را از مسیر رسمی و معتبر ثبت کنید."
        ),
        "caption_en": (
            "If you encounter a suspicious incident, preserve relevant messages and receipts securely and note "
            "the timeline for a formal report. Do not publish private information or send sensitive files to strangers. "
            "Use an official and trusted reporting channel."
        ),
        "slides": [
            "شواهد را در محل امن حفظ کن",
            "زمان و مسیر رخداد را یادداشت کن",
            "نسخه اصلی پیام‌ها و رسیدها را نگه دار",
            "اطلاعات خصوصی را در شبکه‌های اجتماعی منتشر نکن",
            "گزارش را از مسیر رسمی پیگیری کن",
        ],
        "reel": (
            "در صورت مواجهه با یک اتفاق مشکوک، پیام‌ها و رسیدهای مرتبط را امن نگه دارید. "
            "زمان رخداد را یادداشت کنید و از انتشار عمومی اطلاعات خصوصی خودداری کنید. "
            "برای پیگیری از مسیر رسمی استفاده کنید."
        ),
        "fa_tags": ["#حفظ_شواهد", "#امنیت_دیجیتال", "#گزارش_امن", "#حریم_خصوصی", "#آگاهی_دیجیتال"],
        "en_tags": ["#DigitalEvidence", "#PrivacyFirst", "#OnlineSafety", "#CyberAwareness", "#SafeReporting"],
    },
    "impersonation": {
        "keywords": ("جعل هویت", "حساب جعلی", "سرقت حساب", "impersonation", "identity"),
        "title_fa": "پیش از اعتماد، هویت حساب را بررسی کن",
        "caption_fa": (
            "پیام از طرف یک آشنای آنلاین یا حساب شناخته‌شده همیشه قابل اعتماد نیست. "
            "درخواست پول، کد ورود یا اطلاعات محرمانه را از یک مسیر مستقل بررسی کنید. "
            "برای ورود، از لینک ارسالی استفاده نکنید و تنظیمات امنیتی حساب خود را مرور کنید. "
            "این مطلب برای افزایش آگاهی و پیشگیری تهیه شده است."
        ),
        "caption_en": (
            "A message from a familiar online account is not automatically trustworthy. Verify requests for money, "
            "login codes, or confidential information through an independent channel. Avoid login links sent in messages "
            "and review your account security settings. This content is preventive education."
        ),
        "slides": [
            "ظاهر آشنا همیشه به معنی هویت واقعی نیست",
            "درخواست پول را از راهی دیگر بررسی کن",
            "کد ورود و اطلاعات محرمانه را نفرست",
            "ورود را فقط از برنامه یا سایت رسمی انجام بده",
            "احراز هویت دومرحله‌ای را فعال نگه دار",
        ],
        "reel": (
            "اگر از حساب آشنایی درخواست فوری پول یا کد ورود دریافت کردید، مکث کنید. "
            "از راهی مستقل تماس بگیرید. روی لینک ورود پیام کلیک نکنید و تنظیمات امنیتی حساب را مرور کنید."
        ),
        "fa_tags": ["#جعل_هویت", "#امنیت_حساب", "#احراز_هویت", "#امنیت_دیجیتال", "#پیشگیری"],
        "en_tags": ["#Impersonation", "#AccountSafety", "#IdentityProtection", "#CyberSafety", "#ScamAwareness"],
    },
    "investment": {
        "keywords": ("سود تضمینی", "سرمایه گذاری", "سرمایه‌گذاری", "رمزارز", "investment", "profit"),
        "title_fa": "وعده سود تضمینی را با دقت بررسی کن",
        "caption_fa": (
            "پیشنهادهایی که سود بالا و بدون ریسک را تضمین می‌کنند، نیازمند بررسی مستقل و دقیق هستند. "
            "مجوزها و هویت ارائه‌دهنده را از مراجع رسمی بررسی کنید، برای تصمیم عجله نکنید و پولی را "
            "که توان از دست‌دادنش را ندارید در معرض ریسک قرار ندهید. این محتوا توصیه سرمایه‌گذاری نیست؛ "
            "آموزش عمومی درباره نشانه‌های هشدار است."
        ),
        "caption_en": (
            "Offers promising high, risk-free returns deserve careful independent scrutiny. Verify the provider and "
            "its authorization through official sources, avoid pressure to act quickly, and never risk money you cannot afford "
            "to lose. This is general risk-awareness education, not investment advice."
        ),
        "slides": [
            "سود بالا و بدون ریسک را قطعی فرض نکن",
            "برای تصمیم‌گیری عجله نکن",
            "مجوز و هویت ارائه‌دهنده را مستقل بررسی کن",
            "واریز به حساب نامرتبط را نپذیر",
            "پیش از تصمیم، ریسک و شرایط را کامل بخوان",
        ],
        "reel": (
            "وعده سود بالا و تضمینی شنیده‌اید؟ پیش از هر اقدامی مکث کنید. "
            "مجوز و هویت ارائه‌دهنده را از مراجع رسمی بررسی کنید، جزئیات ریسک را بخوانید "
            "و اجازه ندهید فشار زمانی جای بررسی را بگیرد."
        ),
        "fa_tags": ["#سواد_مالی", "#سرمایه_گذاری_آگاهانه", "#سود_تضمینی", "#پیشگیری_از_کلاهبرداری", "#آگاهی_دیجیتال"],
        "en_tags": ["#FinancialLiteracy", "#InvestmentAwareness", "#RiskAwareness", "#ScamPrevention", "#OnlineSafety"],
    },
    "youth_safety": {
        "keywords": ("کودک", "نوجوان", "حساب‌های کودکان", "child", "children", "minor"),
        "title_fa": "حریم خصوصی نوجوانان را در فضای آنلاین جدی بگیریم",
        "caption_fa": (
            "امنیت آنلاین با گفت‌وگوی آرام و تنظیمات درست شروع می‌شود. حساب‌ها را همراه با نوجوان "
            "مرور کنید، درخواست‌های ناشناس را با احتیاط بررسی کنید و راه گزارش و مسدودسازی را بشناسید. "
            "فضایی امن برای مطرح‌کردن نگرانی‌ها ایجاد کنید و اطلاعات خصوصی را در فضای عمومی منتشر نکنید."
        ),
        "caption_en": (
            "Online safety starts with calm conversations and thoughtful privacy settings. Review account controls together, "
            "treat unknown requests carefully, and learn how to report or block unwanted contact. Make it easy to discuss "
            "concerns without blame, and keep private information out of public spaces."
        ),
        "slides": [
            "امنیت آنلاین با گفت‌وگوی امن شروع می‌شود",
            "تنظیمات حریم خصوصی حساب را مرور کنید",
            "درخواست‌های ناشناس را با احتیاط بررسی کنید",
            "راه گزارش و مسدودسازی را بشناسید",
            "برای مطرح‌کردن نگرانی‌ها فضایی امن بسازید",
        ],
        "reel": (
            "برای امنیت نوجوانان در فضای آنلاین، گفت‌وگوی بدون سرزنش داشته باشید. "
            "تنظیمات حریم خصوصی را مرور کنید، راه گزارش و مسدودسازی را بشناسید "
            "و نشان دهید که درخواست کمک همیشه پذیرفته است."
        ),
        "fa_tags": ["#امنیت_نوجوانان", "#حریم_خصوصی", "#ایمنی_آنلاین", "#سواد_دیجیتال", "#والدین_آگاه"],
        "en_tags": ["#YouthOnlineSafety", "#DigitalWellbeing", "#PrivacyFirst", "#OnlineSafety", "#DigitalLiteracy"],
    },
}


def select_template(topic: str) -> dict[str, Any]:
    normalized = (topic or "").casefold()
    for template in TEMPLATES.values():
        if any(keyword.casefold() in normalized for keyword in template["keywords"]):
            return template
    return TEMPLATES["phishing"]
