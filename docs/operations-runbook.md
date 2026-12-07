# راهنمای عملیات و راه‌اندازی — ردپای حقیقت

این راهنما ترتیب ایمن راه‌اندازی نسخه اول را مشخص می‌کند. کد عمومی است؛ دیتابیس، پرونده‌ها، توکن‌ها، Backupها و فایل‌های منبع خصوصی می‌مانند. هیچ مرحله‌ای نیازمند VPS یا روشن‌ماندن کامپیوتر مدیر نیست.

## ۱. مخزن GitHub و شاخه فعال

1. مخزن عمومی `moeinmehrabanstarboy/instagram-automation` از قبل ایجاد شده و کد نسخه اول روی آن قرار دارد.
2. شاخه `main` شاخه پیش‌فرض انتشار و زمان‌بندی است؛ آن را تا تأیید نهایی تغییر نده.
3. توسعه جاری در شاخه `development` انجام می‌شود و پس از بازبینی از طریق Pull Request به `main` می‌رسد. شاخه‌های دیگر را بدون درخواست مشخص حذف یا بازنویسی نکن.
4. زمان‌بندی‌های روزانه و Dispatchهای عملیاتی همچنان از `main` پیش‌فرض اجرا می‌شوند. CI روی Push به `main` و `development` و Pull Request اجرا می‌شود.
5. در تنظیمات Actions، اجرای Workflowها را فعال نگه دار. CI برای Pull Request دسترسی نوشتن یا Secrets عملیاتی ندارد.

## ۲. ساخت Supabase

دو Bucket مستقل بساز:

| نام | دسترسی | محتوا |
|---|---|---|
| `truth-trail-media` | Public | فقط JPEG و MP4 نهایی که قرار است Meta از URL آن بخواند |
| `truth-trail-private-backups` | Private | فقط Dump رمزگذاری‌شده، checksum و manifest |

- هیچ سند پرونده، RSS خام، پیش‌نویس مسدودشده یا اطلاعات قربانی در Bucket عمومی قرار نده.
- کلید `service_role` فقط در GitHub Secrets و محیط Worker مجاز نگهداری شود؛ در مرورگر، مخزن، Issue یا لاگ قرار نگیرد.
- اتصال PostgreSQL باید TLS داشته باشد (`sslmode=require` یا سخت‌گیرانه‌تر).
- وضعیت Migrationها را بدون تغییر دیتابیس با `truth-trail migrate --check` بررسی کن. برای مسیر کنترل‌شده اجرای واقعی، فقط از Workflow دستی **Apply versioned PostgreSQL migrations** استفاده کن؛ پیش‌فرض آن check-only است و کل Job فقط از شاخه `main` و با Checkout صریح `main` اجرا می‌شود. برای اعمال، `confirm_apply=true` و `backup_verified=true` لازم است؛ Workflow پیش از اجرای SQL آخرین Backup رمزگذاری‌شده را واقعاً بررسی می‌کند.
- برای اجرای واقعی علاوه بر `DATABASE_URL` باید Secrets مربوط به Backup (`SUPABASE_URL`، `SUPABASE_SERVICE_ROLE_KEY` و `BACKUP_ENCRYPTION_PASSPHRASE`) در GitHub ثبت باشند؛ Workflow قبل از اجرای Migration، Snapshot رمزگذاری‌شده را واقعاً بررسی می‌کند. قرارداد نسخه‌بندی و checksum در [`database-migrations.md`](database-migrations.md) آمده است.
- برای دسترسی مستقیم از مرورگر، هیچ Policy عمومی برای جدول‌ها اضافه نکن. داشبورد از سمت Worker و با کلید سروری فقط داده‌های تجمیعی را می‌خواند.

## ۳. تنظیم GitHub Secrets و Variables

### Secrets لازم

| Secret | محل مصرف |
|---|---|
| `DATABASE_URL` | PostgreSQL با SSL |
| `SUPABASE_URL` | ریشه HTTPS پروژه |
| `SUPABASE_SERVICE_ROLE_KEY` | آپلود رسانه و عملیات سروری Supabase |
| `INSTAGRAM_USER_ID` | شناسه Professional Instagram |
| `INSTAGRAM_ACCESS_TOKEN` | Page Access Token مجاز Meta |
| `BACKUP_ENCRYPTION_PASSPHRASE` | رمزگذاری Backup؛ حداقل ۳۲ نویسه تصادفی |
| `CLOUDFLARE_API_TOKEN` | استقرار Workerها؛ فقط مجوز Worker Scripts موردنیاز |
| `CLOUDFLARE_ACCOUNT_ID` | شناسه حساب Cloudflare |

اختیاری:
- `GEMINI_API_KEY`: بدون این کلید، محتوای آموزشی قالب‌محور محلی فعال است.
- `NOTIFICATION_WEBHOOK_URL`: مقصد HTTPS برای اعلان وضعیت شکست، فقط با فراداده عملیاتی.

### Variables لازم/اختیاری

| Variable | مقدار |
|---|---|
| `META_GRAPH_API_VERSION` | نسخه Graph API پشتیبانی‌شده در برنامه Meta |
| `SUPABASE_MEDIA_BUCKET` | `truth-trail-media` |
| `SUPABASE_BACKUP_BUCKET` | `truth-trail-private-backups` |
| `GEMINI_MODEL` | شناسه مدل فعال و قابل استفاده در حساب |
| `RSS_FEEDS` | فیدهای معتبر HTTPS، با ویرگول جدا شوند؛ اختیاری |
| `PUBLISH_ENABLED` | در راه‌اندازی `false` |
| `DRY_RUN` | در راه‌اندازی `true` |
| `PUBLISH_FORMAT` | `carousel` یا `reel` |
| `INSTAGRAM_INSIGHT_METRICS` | فقط metricهای مجاز برای نسخه API/نوع رسانه |

هرگز مقادیر Secret را در فایل `.env.example`، Commit، Issue یا گزارش Workflow قرار نده.

## ۴. استقرار زمان‌بند Cloudflare

برای Worker زمان‌بندی، یک GitHub App اختصاصی بساز و فقط روی همین مخزن نصب کن. حداقل مجوزهای لازم آن `Actions: Read and write` و `Contents: Read` است. مقادیر زیر را در GitHub → Settings → Secrets and variables → Actions → Secrets ثبت کن؛ Workflow استقرار آن‌ها را پس از Deploy به‌صورت امن و از طریق ورودی استاندارد به Worker منتقل می‌کند. لازم نیست مقادیر را در چت یا فایل مخزن وارد کنی:

- `TRUTH_TRAIL_GITHUB_APP_ID`
- `TRUTH_TRAIL_GITHUB_INSTALLATION_ID`
- `TRUTH_TRAIL_GITHUB_APP_PRIVATE_KEY`
- `MANUAL_TRIGGER_TOKEN` با حداقل ۳۲ نویسه تصادفی

نام مخزن از Context امن GitHub Actions (`github.repository`) گرفته می‌شود و نیازی به Secret جداگانه ندارد. پیشوند `GITHUB_` برای نام Secret رزرو شده است؛ بنابراین از نام‌های بالا استفاده کن.
- در صورت نیاز `NOTIFICATION_WEBHOOK_URL`

این مقادیر را نیز در GitHub Actions Secrets ثبت کن تا Workflow آن‌ها را پس از Deploy به Worker داشبورد منتقل کند:

- `ADMIN_DASHBOARD_TOKEN` با حداقل ۳۲ نویسه تصادفی
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`

اتصال Meta/Instagram برای نمایش داشبورد الزامی نیست. فقط پس از آماده‌شدن حساب Professional و مجوز رسمی، هر دو Secret زیر را همراه با نسخه API تنظیم کن؛ یا هر سه مقدار را خالی بگذار تا وضعیت Instagram در داشبورد `not_configured` بماند:
- `INSTAGRAM_USER_ID`
- `INSTAGRAM_ACCESS_TOKEN`

این دو مورد Secret نیستند؛ آن‌ها را در بخش **Actions Variables** ثبت کن:
- `META_GRAPH_API_VERSION` (فقط همراه دو Secret اتصال Meta)
- `SUPABASE_MEDIA_BUCKET` (در صورت حذف، مقدار پیش‌فرض `truth-trail-media` استفاده می‌شود)

برای استقرار، GitHub Actions → **Deploy Cloudflare Workers** را با `target=all` اجرا کن. Workflow پیش از Deploy وجود و قالب Secrets لازم برای مقصد انتخابی را بررسی می‌کند؛ پس از Deploy آن‌ها را با `wrangler secret put` به Worker مربوط منتقل می‌کند و مقدار محرمانه را در خروجی چاپ نمی‌کند. توکن داشبورد را در اختیار افراد دیگر قرار نده. این داشبورد صرفاً مانیتورینگ خواندنی است و Endpoint مدیریتی برای تغییر صف یا انتشار دستی ندارد. پس از Deploy، URL هر Worker را از Cloudflare Dashboard بردار و مسیر `/healthz` را با درخواست GET بررسی کن؛ پاسخ `200` و `{"status":"ok"}` فقط زنده‌بودن Runtime را تأیید می‌کند، نه اتصال GitHub App، Supabase یا Meta. مسیر `/dispatch` همچنان فقط با توکن دستی معتبر و درخواست POST بدون Body کار می‌کند.

## ۵. اتصال مجاز اینستاگرام

- حساب باید Professional از نوع Business یا Creator باشد و به Facebook Page مربوط متصل باشد.
- از Facebook Login و Page Access Token با مجوزهای لازم استفاده کن؛ توکن یا رمز عبور حساب را در چت یا مخزن وارد نکن.
- دسترسی خواندن حساب به‌تنهایی مجوز انتشار را ثابت نمی‌کند.
- قبل از انتشار واقعی، Preflight را اجرا کن و سپس فقط یک محتوای آموزشی بی‌خطر و قابل‌حذف را به‌عنوان انتشار آزمایشی کنترل‌شده بفرست.
- اگر Meta انتشار را مبهم گزارش کرد، سیستم به‌جای Retry کور آن آیتم را برای تطبیق دستی نگه می‌دارد تا پست تکراری نسازد.

## ۶. ترتیب راه‌اندازی و روشن‌کردن انتشار

1. تمام Secrets/Variables لازم را ثبت کن.
2. ابتدا وضعیت Migration را در Workflow دستی بررسی کن. برای Apply باید `confirm_apply=true` و `backup_verified=true` باشد؛ Workflow خودش Backup فعلی را اعتبارسنجی می‌کند و در صورت شکست بررسی هیچ SQLای اجرا نمی‌شود.
3. در GitHub Actions، Workflowهای CI و Security Audit را اجرا کن.
4. Workerها را Deploy کن.
5. Workflow دستی **Check live publishing readiness (no publishing)** را اجرا کن؛ این Workflow فقط بررسی خواندنی انجام می‌دهد و انتشار را خاموش نگه می‌دارد.
6. Workflow **Content pipeline** را با `PUBLISH_ENABLED=false` و `DRY_RUN=true` اجرا کن.
7. خروجی Carousel و Reel را بررسی کن؛ پیش‌نمایش‌ها در فضای Runner هستند و به‌عنوان Artifact عمومی ذخیره نمی‌شوند.
8. گزارش Preflight باید PostgreSQL، Bucket و دسترسی خواندن حساب Meta را آماده نشان دهد.
9. انتشار آزمایشی مجاز را جداگانه انجام بده و نتیجه را در Meta تأیید کن.
10. فقط پس از تکمیل مراحل فوق، `PUBLISH_ENABLED=true` و `DRY_RUN=false` را تنظیم کن. در نسخه اول سقف هر Run یک بسته محتوا است.

اگر هر بررسی ناقص بود، انتشار را خاموش نگه دار. آماده‌بودن Preflight به‌تنهایی تضمین نمی‌کند که Meta انتشار را بپذیرد.

## ۷. بازیابی و پاسخ به رخداد

- برای Run شکست‌خورده، ابتدا داشبورد خصوصی و `PROJECT_STATE.md` را بررسی کن.
- `recovery.yml` هر ۳۰ دقیقه یک اجرای قابل Resume را برمی‌گزیند؛ تعداد تلاش‌ها محدود است.
- اگر Run در مرحله نهایی انتشار متوقف شده باشد، وضعیت `manual_review` را بررسی کن و قبل از Resume، شناسه رسانه را در Instagram تطبیق بده.
- برای بازگشت از Backup، ابتدا Snapshot را با Workflow `backup-verify.yml` تأیید کن.
- Restore فقط روی دیتابیس خالی و جداگانه انجام شود. Backup را روی دیتابیس عملیاتی فعلی Restore نکن.
- در صورت افشای هر Secret، آن را فوراً در سرویس صادرکننده Rotate کن، Secret قبلی را باطل کن و لاگ دسترسی را بازبینی کن. حذف Secret از Git به‌تنهایی کافی نیست.

## ۸. هزینه، سهمیه و محدودیت‌ها

- عمومی بودن GitHub به‌تنهایی محدودیت Supabase، Cloudflare، Gemini یا Meta را حذف نمی‌کند.
- سهمیه‌های رایگان ممکن است تغییر کنند، پروژه Supabase رایگان ممکن است در دوره عدم فعالیت متوقف شود و اجرای زمان‌بندی‌شده تضمین زمان دقیق ندارد.
- هیچ هزینه یا سهمیه نامحدودی تضمین نشده است. در صورت اتمام سهمیه، اجرای محتوا باید با وضعیت کنترل‌شده متوقف شود؛ سیستم نباید سرویس پولی را خودکار فعال کند.
- `usage_events` مصرف مشاهده‌شده برنامه را ثبت می‌کند و مقدار سهمیه باقیمانده یا صورتحساب واقعی ارائه‌دهنده نیست.

## ۹. فرمان‌های نگهداری

```bash
truth-trail check-config
truth-trail preflight
truth-trail preflight --remote
truth-trail migrate --check
truth-trail recover
truth-trail analytics --limit 20
python scripts/validate_public_repo.py
```

تست‌های جامع و ممیزی نهایی را قبل از فعال‌سازی انتشار واقعی اجرا کن. هیچ تست اجرا‌نشده‌ای را موفق گزارش نکن.
