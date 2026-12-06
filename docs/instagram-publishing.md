# انتشار رسمی Instagram

## مسیر API پشتیبانی‌شده در نسخه اول

نسخه فعلی از Instagram Graph API با **Facebook Login** و میزبان `graph.facebook.com` استفاده می‌کند. مسیر Instagram Login با میزبان و مجوزهای متفاوت در این نسخه پیاده‌سازی نشده است؛ توکن دو مسیر را با یکدیگر جایگزین نکن.

پیش‌نیازهای مسیر Facebook Login:

- حساب Instagram از نوع Professional (Business یا Creator) باشد.
- حساب Instagram به یک Facebook Page متصل باشد.
- برنامه Meta و توکن از مسیر رسمی همان Page/Instagram account ایجاد شده باشند.
- مجوزهای لازم برای عملیات مورد استفاده اعطا شده باشند؛ در راهنمای جاری Meta برای مسیر Facebook Login، مجوزهای پایه شامل `pages_show_list`، `instagram_basic`، `instagram_content_publish` و `pages_read_engagement` هستند. برای Insights رسانه، مجوز و دسترسی مرتبط با `instagram_manage_insights` را نیز طبق مستندات جاری برنامه بررسی کن.
- اگر برنامه برای کاربران/حساب‌هایی خارج از نقش‌های توسعه‌دهنده یا تست‌کننده استفاده شود، سطح دسترسی و App Review موردنیاز Meta را بررسی کن.

مقدار `INSTAGRAM_ACCESS_TOKEN` باید توکن Page معتبر و مرتبط با Page متصل باشد و `INSTAGRAM_USER_ID` شناسه حساب حرفه‌ای Instagram باشد؛ شناسه Page را به‌جای IG User ID وارد نکن. توکن منقضی یا لغوشده باعث توقف امن انتشار می‌شود. این نسخه فعلاً توکن را خودکار تمدید نمی‌کند؛ در صورت انقضا، پیش‌بررسی خطا می‌دهد و سیستم محتوای تازه را بدون تأیید مجدد منتشر نمی‌کند.

## رسانه

- Carousel: بین ۲ تا ۱۰ تصویر HTTPS عمومی؛ هر تصویر باید هنگام درخواست Meta قابل دریافت باشد. خروجی پروژه ۱۰۸۰×۱۳۵۰ JPEG تولید و پیش از آپلود اعتبارسنجی می‌شود. متن هر اسلاید به‌عنوان `alt_text` همان تصویر برای دسترس‌پذیری ارسال می‌شود.
- Reels: ویدئوی MP4 با H.264 عمودی ۱۰۸۰×۱۹۲۰، به‌همراه ترک AAC استریو ۴۸ کیلوهرتز (ترک سکوت در نسخه اول). خروجی با `ffprobe` اعتبارسنجی می‌شود.
- پس از ساخت Container، وضعیت آن Poll می‌شود و فقط پس از آماده‌شدن به `media_publish` می‌رسد.
- اگر پاسخ `media_publish` مبهم باشد، صف به `manual_review` می‌رود تا پست تکراری نسازد.

## کنترل انتشار

انتشار تنها وقتی فعال می‌شود که `PUBLISH_ENABLED=true` و `DRY_RUN=false` باشند، همه Secrets لازم موجود باشند و Preflight زنده موفق شود. دسترسی خواندن حساب به معنی داشتن مجوز انتشار نیست؛ قبل از فعال‌سازی روزانه، یک انتشار آزمایشی کنترل‌شده با محتوای عمومی و غیرحساس لازم است.

محدودیت‌های حساب، احراز هویت، سن، سیاست‌ها و الزامات تجاری Meta باید رعایت شوند؛ هیچ محدودیتی را دور نزن. کلیدها و توکن‌ها را در GitHub Secrets نگه دار، نه در مخزن یا Issue.

## منابع رسمی

- [Meta — Instagram Platform: Content Publishing](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-facebook-login/content-publishing)
- [Meta — Insights API overview](https://developers.facebook.com/docs/insights/overview)
- [Meta Instagram API collection: Facebook Login requirements and permissions](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api)
