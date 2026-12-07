# ردپای حقیقت — Instagram Automation

سامانه ماژولار تولید محتوای آموزشی درباره امنیت دیجیتال و پیشگیری از کلاهبرداری اینترنتی؛ طراحی‌شده برای اجرای Serverless با GitHub Actions، Cloudflare Workers و PostgreSQL/Supabase، بدون نیاز به VPS.

> وضعیت فعلی (۷ دسامبر ۲۰۲۶): اصلاح پیش‌بررسی استقرار داشبورد، همگام‌سازی وضعیت عملیاتی و مسیر سلامت زمان‌بند Cloudflare در `main` ادغام شده‌اند (Commit: `d441392895623ab6330c982b4c94c8750ee73e7a`). CI و ممیزی وابستگی‌ها موفق‌اند؛ ۱۸۵ تست Python با پوشش ۷۴٪، تست‌های PostgreSQL 16 و ۱۸ تست Cloudflare Worker تأیید شده‌اند. شاخه `development` دقیقاً با `main` همگام است. هر دو Worker مسیر `/healthz` فقط‌خواندنی دارند؛ این مسیر فقط زنده‌بودن Runtime را نشان می‌دهد و اتصال سرویس‌ها را اثبات نمی‌کند. پیش‌بررسی داشبورد Meta را اختیاری می‌داند. Supabase در منطقه West EU (Ireland) ایجاد شده، اما Secrets، Bucketها، Migration و Backup زنده هنوز مستقلاً تأیید نشده‌اند. Workerها هنوز روی حساب Cloudflare مستقر نشده‌اند؛ اتصال رسمی Meta نیز راه‌اندازی نشده و انتشار واقعی با `PUBLISH_ENABLED=false` و `DRY_RUN=true` خاموش است؛ هیچ پست واقعی منتشر نشده است.

## اصول محصول

- محتوای آموزشی و پیشگیرانه می‌تواند پس از عبور از کنترل‌های خودکار منتشر شود.
- پرونده دارای اتهام یا هویت شخص مشخص در مسیر انتشار خودکار قرار نمی‌گیرد.
- نام، نشانی، تلفن، اطلاعات هویتی و داده خصوصی قربانیان منتشر نمی‌شود.
- هیچ آمار، سند یا نقل‌قولی جعل نمی‌شود.
- انتشار از مسیر رسمی Meta Graph API انجام می‌شود؛ از مرورگرربات، جمع‌آوری غیرمجاز داده یا دور زدن محدودیت‌های Instagram استفاده نمی‌شود.
- کد Public است؛ کلیدها و داده‌های پرونده خصوصی باقی می‌مانند.
- GitHub Actions artifacts عمداً غیرفعال است؛ پیش‌نویس مسدودشده، متن RSS، URLهای پرونده و خروجی خام در مخزن/Artifact عمومی منتشر نمی‌شوند. اعلان خطاها فقط نام Workflow، مخزن، شناسه اجرا، تلاش و وضعیت را می‌فرستد؛ متن محتوا، URLهای منبع، جزئیات خطا و اعتبارنامه‌ها در اعلان قرار نمی‌گیرند.
- RSSهای ورودی فقط از HTTPS عمومی و پورت استاندارد دریافت می‌شوند؛ DNS خصوصی/محلی و Redirect به میزبان دیگر رد می‌شود. فیدهای معتبر باید به نشانی نهایی HTTPS خودشان تنظیم شوند.
- هیچ سرویس پولی بدون تصمیم صریح مدیر فعال نمی‌شود. پلن‌های رایگان سهمیه و محدودیت دارند و رایگان‌بودن دائمی تضمین نمی‌شود.

## معماری

```text
Cloudflare Cron Worker
       │ workflow_dispatch
       ▼
GitHub Actions (main)
       │
       ├── Content Discovery (RSS/Atom allowlist + evergreen topics)
       ├── Gemini provider (optional; local educational fallback available)
       ├── Safety / privacy gate
       ├── Pillow graphics (1080 × 1350 carousel, per-slide accessibility alt text)
       ├── ffmpeg vertical H.264/AAC Reel rendering + official Reels publishing mode
       ├── PostgreSQL checkpoints, recovery state and audit records
       ├── Supabase Storage (public image URLs required by Instagram)
       ├── Instagram Graph API (carousel and Reels publishing)
       └── Protected Cloudflare admin dashboard (queue, errors, runs, analytics)
```

GitHub Actions schedule runs only from the repository's **default branch**. شاخه `main` را به‌عنوان Default branch مخزن انتخاب کن؛ زمان‌بندی، Dispatch و اجرای همه Workflowهای این نسخه روی `main` انجام می‌شود. انتشار واقعی تا تکمیل اتصال سرویس‌ها و بررسی نهایی خاموش می‌ماند.

## اجرای محلی

نیازمندی‌ها: Python 3.11 یا جدیدتر، PostgreSQL/Supabase برای checkpoint دائمی و ffmpeg برای ساخت ویدئوی Reels. خروجی Reels شامل ویدئوی H.264 عمودی و ترک صوتی سکوت AAC استریو با نرخ ۴۸ کیلوهرتز است؛ سناریوی گویندگی جداگانه ذخیره می‌شود.

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

فایل `.env.example` را به `.env` کپی کن و متغیرها را در محیط سیستم تنظیم کن. برنامه خودش `.env` را بارگذاری نمی‌کند؛ در GitHub Actions متغیرها از Secrets/Variables تزریق می‌شوند.

```bash
truth-trail check-config
truth-trail preflight
truth-trail preflight --remote
truth-trail run
pytest
ruff check .
python scripts/validate_public_repo.py
```

`preflight` هیچ محتوایی منتشر نمی‌کند. حالت `--remote` اتصال زنده PostgreSQL و کامل‌بودن Migrationها، Bucket عمومی Supabase و دسترسی خواندن حساب Instagram را بررسی می‌کند. خروجی هرگز توکن یا رشته اتصال را چاپ نمی‌کند. `ready_for_test_publish=true` فقط وقتی صادر می‌شود که پیش‌نیازهای زنده برقرار باشند و انتشار با تنظیمات صریح روشن باشد. مجوز واقعی انتشار Meta و کل مسیر رسانه فقط با یک انتشار آزمایشی کنترل‌شده تأیید می‌شوند؛ پیش‌بررسی به‌تنهایی آمادگی تولید را تضمین نمی‌کند.

بدون `GEMINI_API_KEY` بسته‌های آموزشی آفلاین و موضوع‌محور ساخته می‌شوند؛ نسخه اول برای فیشینگ، استخدام جعلی، کد یک‌بارمصرف، خرید امن، حفظ شواهد، جعل هویت، وعده سود تضمینی و ایمنی نوجوانان قالب‌های فارسی/انگلیسی مستقل دارد. کلید Gemini برای تولید محتوای آموزشی پایه اجباری نیست. بدون دیتابیس، خروجی فقط در `.artifacts/` نگهداری می‌شود و بازیابی بین اجراها تضمین نمی‌شود.

## راه‌اندازی Supabase

1. یک پروژه رایگان Supabase ایجاد کن؛ دیتابیس PostgreSQL آماده است.
2. از بخش Storage دو Bucket بساز: `truth-trail-media` به‌صورت Public فقط برای تصاویر نهایی پالایش‌شده؛ و `truth-trail-private-backups` به‌صورت Private فقط برای Backup رمزگذاری‌شده. فایل مدرک، شکایت، RSS خام یا اطلاعات قربانی را هرگز در Bucket عمومی قرار نده.
3. در GitHub Secret با نام `DATABASE_URL`، رشته اتصال PostgreSQL با SSL قرار بده. برای GitHub Actions از اتصال Pooler مناسب محیط CI استفاده کن.
4. مقادیر `SUPABASE_URL` و `SUPABASE_SERVICE_ROLE_KEY` را فقط در GitHub Secrets قرار بده. Service Role Key هرگز نباید در کد مرورگر یا فایل عمومی باشد.
5. فرمان `truth-trail migrate` به‌صورت پیش‌فرض فقط وضعیت Migrationها را می‌خواند (`--check`). برای اعمال واقعی از Workflow دستی **Apply versioned PostgreSQL migrations** استفاده کن؛ Workflow فقط روی `main` اجرا می‌شود، Backup را واقعاً اعتبارسنجی می‌کند و برای اعمال به `confirm_apply=true` و `backup_verified=true` نیاز دارد. گزینه `--apply` در CLI خارج از همین محیط GitHub Actions رد می‌شود. جزئیات در [`docs/database-migrations.md`](docs/database-migrations.md) آمده است.

RLS برای جداول اپلیکیشن فعال است و در این نسخه هیچ Policy عمومی برای anon/authenticated تعریف نشده است. دسترسی Backend از محیط امن سرور/CI انجام می‌شود. داشبورد عمومی نباید Service Role Key را به مرورگر ارسال کند.

## Migrationهای نسخه‌بندی‌شده

تغییر Schema فقط با فایل‌های جدید `migrations/NNN_description.sql` انجام می‌شود. Runner برای هر نسخه SHA-256 ثبت می‌کند، با قفل تراکنشی PostgreSQL از اجرای هم‌زمان جلوگیری می‌کند و فایل Migration اعمال‌شده را در صورت تغییر رد می‌کند.

- بررسی فقط‌خواندنی (پیش‌فرض فرمان هم همین است): `truth-trail migrate --check`
- `truth-trail migrate --apply` خارج از Workflow تأییدشده GitHub Actions روی `main` اجرا نمی‌شود.
- اجرای کنترل‌شده: GitHub Actions → **Apply versioned PostgreSQL migrations**؛ هر دو گزینه `confirm_apply` و `backup_verified` به‌صورت پیش‌فرض خاموش‌اند؛ Workflow فقط روی `main` اجرا می‌شود و قبل از اعمال، Backup را واقعاً اعتبارسنجی می‌کند.
- برای ظاهرشدن Workflow دستی، ابتدا باید Pull Request شاخه توسعه بازبینی و پس از تأیید روی شاخه پیش‌فرض ادغام شده باشد.

جزئیات: [راهنمای Migration دیتابیس](docs/database-migrations.md).

## راه‌اندازی GitHub

1. مخزن عمومی `moeinmehrabanstarboy/instagram-automation` از قبل ایجاد شده است؛ مطمئن شو شاخه پیش‌فرض آن `main` است.
2. شاخه `main` را به‌عنوان Default branch انتخاب کن؛ تغییرات این نسخه مستقیماً در همین شاخه ثبت می‌شوند.
3. CI با Pull Request و Push به main اجرا می‌شود.
4. Workflow زمان‌بندی‌شده `content-pipeline.yml` روزانه اجرا می‌شود و ورودی `run_id` امکان Resume دستی را فراهم می‌کند.
5. Secrets و Variables زیر را تنظیم کن:

### GitHub Secrets

| Secret | توضیح |
|---|---|
| `DATABASE_URL` | اتصال SSL دیتابیس PostgreSQL |
| `GEMINI_API_KEY` | اختیاری؛ بدون آن تولیدکننده آموزشی محلی فعال می‌شود و انتشار آموزشی همچنان ممکن است |
| `SUPABASE_URL` | نشانی پروژه Supabase |
| `SUPABASE_SERVICE_ROLE_KEY` | کلید محرمانه برای عملیات سروری Supabase و Backup؛ فقط در GitHub Secrets و Worker Secrets |
| `BACKUP_ENCRYPTION_PASSPHRASE` | عبارت عبور تصادفی حداقل ۳۲ نویسه برای رمزگذاری Backup؛ فقط در GitHub Secrets |
| `INSTAGRAM_USER_ID` | شناسه حساب Instagram Professional |
| `INSTAGRAM_ACCESS_TOKEN` | توکن دسترسی رسمی Meta |
| `NOTIFICATION_WEBHOOK_URL` | اختیاری؛ HTTPS webhook برای اعلان شکست Workflowها، فقط فراداده عملیاتی و بدون متن محتوا/کلیدها |

### GitHub Variables

| Variable | مقدار |
|---|---|
| `GEMINI_MODEL` | شناسه مدل فعال در پروژه Gemini؛ پیش‌فرض در کد `gemini-2.5-flash` است و باید در زمان راه‌اندازی بررسی شود |
| `SUPABASE_MEDIA_BUCKET` | `truth-trail-media` |
| `SUPABASE_BACKUP_BUCKET` | `truth-trail-private-backups` |
| `META_GRAPH_API_VERSION` | نسخه Graph API پشتیبانی‌شده در برنامه Meta |
| `RSS_FEEDS` | فهرست URL فیدهای معتبر HTTPS با جداکننده ویرگول |
| `PUBLISH_ENABLED` | تا پایان تست فقط `false`؛ پس از آماده‌شدن اتصال `true` |
| `PUBLISH_FORMAT` | `carousel` برای اسلاید یا `reel` برای ویدئوی MP4 عمودی H.264 با ترک AAC سکوت |
| `DRY_RUN` | تا پایان راه‌اندازی `true`؛ برای انتشار واقعی باید `false` شود |
| `MAX_POSTS_PER_RUN` | در نسخه اول دقیقاً `1`؛ هر اجرا یک محتوای کامل می‌سازد |

پیاده‌سازی فعلی از مسیر Instagram Graph API با Facebook Login استفاده می‌کند؛ بنابراین حساب Instagram باید Professional (Business یا Creator) و به یک Facebook Page متصل باشد. مجوزهای پایه این مسیر شامل `pages_show_list`، `instagram_basic`، `instagram_content_publish` و `pages_read_engagement` است. برای Insights نیز دسترسی/مجوز مناسب `instagram_manage_insights` و دسترسی Advanced در صورت نیاز برنامه لازم می‌شود. حساب مصرفی شخصی در این مسیر پشتیبانی نمی‌شود. توکن باید از نوع Page Access Token مرتبط با همان حساب باشد. نسخه API را حدس نزن؛ از مستندات جاری Meta انتخاب کن و تمام الزامات سنی، هویتی و پلتفرمی را رعایت کن؛ هیچ محدودیتی را دور نزن. پیش‌بررسی صرفاً خواندن شناسه حساب را تأیید می‌کند؛ مجوز انتشار فقط با انتشار آزمایشی کنترل‌شده قابل اثبات است. جزئیات در [`docs/instagram-publishing.md`](docs/instagram-publishing.md) است.

## زمان‌بند Cloudflare Worker

در پوشه `cloudflare/workers/daily-dispatch`، ابتدا یک GitHub App اختصاصی بساز و فقط روی مخزن پروژه نصب کن. مجوزهای App را به `Actions: Read and write` و `Contents: Read` محدود کن. سپس:

```powershell
npm install --global wrangler
wrangler login
wrangler secret put GITHUB_APP_ID
wrangler secret put GITHUB_INSTALLATION_ID
wrangler secret put GITHUB_APP_PRIVATE_KEY
wrangler secret put GITHUB_REPOSITORY
wrangler secret put MANUAL_TRIGGER_TOKEN
wrangler secret put NOTIFICATION_WEBHOOK_URL
wrangler deploy
```

- `GITHUB_APP_ID`: شناسه عددی برنامه.
- `GITHUB_INSTALLATION_ID`: شناسه نصب برنامه روی این مخزن.
- `GITHUB_APP_PRIVATE_KEY`: کلید PEM برنامه، فقط در Cloudflare Secret.
- `GITHUB_REPOSITORY`: مقدار `owner/instagram-automation`.
- `MANUAL_TRIGGER_TOKEN`: کلید تصادفی با حداقل ۳۲ نویسه.

Worker برای هر اجرا JWT و Installation Token کوتاه‌عمر می‌سازد؛ نیازی به PAT بلندمدت و تمدید دستی آن نیست. برای سازگاری و آزمایش، `GITHUB_DISPATCH_TOKEN` به‌صورت مسیر جایگزین پشتیبانی می‌شود. Cloudflare Worker در دقیقه ۱۷ هر ساعت بیدار می‌شود و فقط ساعت `08:17` منطقه زمانی `Europe/Berlin` را dispatch می‌کند؛ با تغییر ساعت تابستانی/زمستانی زمان محلی ثابت می‌ماند. GitHub Actions در `07:53 UTC` زمان‌بندی پشتیبان دارد. هر دو از شناسه روزانه UTC یکسان استفاده می‌کنند و concurrency و deduplication از اجرای دوباره جلوگیری می‌کنند.

## بازیابی و اجرای مجدد

- شناسه هر اجرا در `automation_runs` ذخیره می‌شود.
- اگر GitHub Actions روی یک Runner تازه ادامه پیدا کند، فایل‌های رندرشده‌ای که دیگر در دیسک Runner وجود ندارند از بسته محتوای ذخیره‌شده دوباره ساخته می‌شوند؛ Checkpoint مسیر محلی قدیمی باعث توقف Resume نخواهد شد.
- مراحل discovery، generation، persistence، rendering، upload و publishing به‌صورت checkpoint ثبت می‌شوند.
- اجرای بعدی ابتدا آخرین run شکست‌خورده/متوقف‌شده یا اجرای stale را پیدا می‌کند و مرحله‌های تکمیل‌شده را تکرار نمی‌کند.
- اجرای مجدد دستی: Actions → Content pipeline → Run workflow → وارد کردن `run_id`.
- بازیابی خودکار جدا از تولید روزانه است؛ هر بار فقط یک Run واجد شرایط بازیابی می‌شود و سقف Resume رعایت می‌شود.
- اگر Run به مرحله Upload/Publishing رسیده باشد اما انتشار خاموش یا Dry Run فعال شود، بازیابی آن را `paused` می‌کند؛ با خاموش‌بودن انتشار، مرحله نهایی هرگز به‌اشتباه completed اعلام نمی‌شود. پس از فعال‌سازی امن انتشار، Runهای paused دوباره واجد بازیابی می‌شوند.
- هر اجرای GitHub Actions سه تلاش محدود دارد و هر Run در دیتابیس حداکثر پنج Resume خودکار می‌پذیرد؛ retry بدون سقف و حلقه بی‌نهایت ممنوع است.
- انتشار در صف با حالت‌های queued/preparing/processing ثبت می‌شود. خطای پیش از فراخوانی نهایی قابل retry است؛ قطع ارتباط پس از ارسال درخواست انتشار به manual_review می‌رود تا قبل از هر retry حساب Instagram بررسی شود. API خارجی تضمین exactly-once نمی‌دهد.

## تست و امنیت

- انتشار فقط وقتی فعال می‌شود که `PUBLISH_ENABLED=true` و `DRY_RUN=false` باشند، همه اسرار لازم حاضر باشند و اتصال PostgreSQL با SSL باشد.
- URLهای رسانه برای ارسال به Meta باید HTTPS باشند؛ مسیرهای فایل خروجی و مسیرهای Storage در برابر path traversal بررسی می‌شوند.
- کپشن دوزبانه با هشتگ‌ها پیش از ارسال از سقف داخلی ۲۱۰۰ نویسه کنترل می‌شود؛ هشتگ تکراری یا نامعتبر باعث توقف می‌شود.
- لینک، شماره/شناسه طولانی، ایمیل و handle شبکه اجتماعی در متن خروجی باعث ارجاع به وضعیت مسدودشده می‌شود.
- اجرای روزانه و بازیابی از یک گروه concurrency استفاده می‌کنند تا وظایف انتشار هم‌زمان نشوند.

```bash
pytest --cov=instagram_automation --cov-report=term-missing
ruff check .
python scripts/validate_public_repo.py
```

اسکن Secret در پروژه یک بررسی heuristic است و جایگزین Secret Scanning خود GitHub یا بررسی دستی نیست. لاگ‌ها نباید کلیدها، توکن‌ها، اطلاعات تماس یا محتوای خصوصی را چاپ کنند.

راهنمای گام‌به‌گام راه‌اندازی، Secrets، اتصال Meta، استقرار Cloudflare و بازیابی در [`docs/operations-runbook.md`](docs/operations-runbook.md) قرار دارد.

## وضعیت توسعه

جزئیات آخرین مرحله و گام بعدی در [`PROJECT_STATE.md`](PROJECT_STATE.md) نگهداری می‌شود. معیار تکمیل نهایی فقط تست موفق نیست؛ نیازمند اجرای Migration واقعی روی PostgreSQL، اتصال Storage، استقرار Worker، اتصال حساب مجاز و انتشار آزمایشی کنترل‌شده نیز هست. گزارش منبع مدل نیز در `generation_mode` و `generation_warning` ثبت می‌شود.

## داشبورد مدیریتی خصوصی

یک Cloudflare Worker جداگانه در `cloudflare/workers/admin-dashboard` وجود دارد. داشبورد فقط آمار عملیاتی و آخرین شناسه/وضعیت اجراها را نمایش می‌دهد و متن محتوا، اسناد پرونده یا اطلاعات قربانیان را برنمی‌گرداند. وضعیت اتصال پایگاه داده و Bucket عمومی را بررسی می‌کند و در صورت تنظیم Secrets مربوط به Meta، دسترسی حساب Instagram را نیز آزمایش می‌کند. تعداد درخواست‌های ارسال‌شده به Gemini حتی در صورت استفاده از fallback، تعداد تولیدهای محلی جایگزین، حجم بایت و تعداد رسانه‌های آپلودشده و تعداد رسانه‌های منتشرشده ثبت می‌شود. مصرف ۳۰ روز اخیر نمایش داده می‌شود؛ این مقادیر سهمیه باقیمانده یا صورتحساب سرویس‌دهنده نیستند.

```bash
cd cloudflare/workers/admin-dashboard
wrangler secret put ADMIN_DASHBOARD_TOKEN
wrangler secret put SUPABASE_URL
wrangler secret put SUPABASE_SERVICE_ROLE_KEY
wrangler secret put INSTAGRAM_ACCESS_TOKEN
wrangler secret put INSTAGRAM_USER_ID
wrangler secret put META_GRAPH_API_VERSION
wrangler secret put SUPABASE_MEDIA_BUCKET
wrangler deploy
```

برای `ADMIN_DASHBOARD_TOKEN` یک مقدار تصادفی بلند بساز و آن را فقط در اختیار مدیر قرار بده. این توکن را در Issue، Commit یا پیام عمومی قرار نده. داشبورد تا زمان ایجاد Secrets پیکربندی‌شده، اطلاعاتی نمایش نمی‌دهد.

برای بررسی اتصال زنده بدون انتشار، Workflow دستی **Check live publishing readiness (no publishing)** را اجرا کن. این Workflow `PUBLISH_ENABLED=false` و `DRY_RUN=true` را تحمیل می‌کند و فقط PostgreSQL، Bucket و دسترسی خواندن Meta را بررسی می‌کند.

## استقرار خودکار Cloudflare از GitHub

Workflow دستی `cloudflare-deploy.yml` امکان استقرار Worker زمان‌بندی و داشبورد را از شاخه `main` دارد. ابتدا Secrets لازم Cloudflare را در مخزن GitHub بساز: `CLOUDFLARE_API_TOKEN` و `CLOUDFLARE_ACCOUNT_ID`. سپس Actions → Deploy Cloudflare Workers را اجرا کن. راهنمای ساخت Secrets اختصاصی هر Worker در [`docs/cloudflare.md`](docs/cloudflare.md) است.

## گردآوری تحلیل‌ها و اعلان‌ها

- `INSTAGRAM_INSIGHT_METRICS` را فقط با metric nameهایی پر کن که برای نوع رسانه، مجوزها و نسخه فعلی Graph API حساب تو پشتیبانی می‌شوند.
- `NOTIFICATION_WEBHOOK_URL` اختیاری است؛ مقصد باید HTTPS روی پورت استاندارد باشد. فقط شناسه اجرا/مخزن، نام رویداد، نوع خطا و زمان ارسال می‌شود؛ متن محتوا، متن منبع، پیام خام خطا و کلیدها ارسال نمی‌شوند. خطای Workflow، Dispatch و پیکربندی منطقه زمانی نیز اعلان می‌شوند.

## پشتیبان‌گیری رمزگذاری‌شده

1. در Supabase یک Bucket خصوصی با نام `truth-trail-private-backups` بساز؛ آن را Public نکن.
2. GitHub Secret با نام `BACKUP_ENCRYPTION_PASSPHRASE` بساز؛ مقدار باید حداقل ۳۲ نویسه تصادفی داشته باشد و خارج از GitHub نگهداری شود.
3. GitHub Variable اختیاری `SUPABASE_BACKUP_BUCKET` را می‌توان روی نام Bucket خصوصی تنظیم کرد.
4. Workflow `database-backup.yml` هر روز PostgreSQL را با `pg_dump` پشتیبان می‌گیرد، با AES-256 رمز می‌کند و دو فایل Snapshot تغییرناپذیر را در Bucket خصوصی آپلود می‌کند؛ فایل `latest.json` فقط پس از تکمیل هر دو آپلود به Snapshot جدید اشاره می‌کند. هیچ Dump خامی در مخزن یا Artifact عمومی ذخیره نمی‌شود.
5. اعتبارسنجی هفتگی آخرین Backup از طریق Workflow `backup-verify.yml` انجام می‌شود؛ بررسی شامل SHA-256، رمزگشایی و اعتبارسنجی آرشیو PostgreSQL است.
6. راهنمای کامل بررسی و بازیابی امن در [`docs/backup-restore.md`](docs/backup-restore.md) و ابزار اجرایی در `scripts/backup_tool.py` قرار دارد. بازیابی باید ابتدا روی دیتابیس خالی جداگانه انجام شود.

این سازوکار فقط از دیتابیس پشتیبان می‌گیرد و به ایجاد Bucket خصوصی و Secrets نیاز دارد. فضای ذخیره‌سازی Bucket و سهمیه رایگان Supabase همچنان محدود است. پس از معتبرشدن Manifest جدید، Snapshot قبلی حذف می‌شود؛ اگر حذف شکست بخورد ممکن است فایل رمزگذاری‌شده قدیمی باقی بماند. Workflow اعتبارسنجی هفتگی Snapshot فعلی را بدون تغییر دیتابیس مقصد بررسی می‌کند.
- فرمان گردآوری تحلیل‌ها: `truth-trail analytics --limit 20`.


The repository default branch must be `main` for scheduled workflows to run. Cloudflare dispatch targets 08:17 Europe/Berlin; GitHub Actions provides a delayed 07:53 UTC fallback. Both use the same deterministic UTC daily run ID to avoid duplicate content and publication.
