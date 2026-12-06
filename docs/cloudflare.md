# راه‌اندازی Cloudflare Workers

این پروژه دو Worker جداگانه دارد و هیچ‌کدام به VPS نیاز ندارند.

## ۱. Daily dispatch

در پوشه `cloudflare/workers/daily-dispatch` مستقر می‌شود. در محیط Cloudflare، Secrets زیر را تنظیم کن:

```powershell
wrangler secret put GITHUB_APP_ID
wrangler secret put GITHUB_INSTALLATION_ID
wrangler secret put GITHUB_APP_PRIVATE_KEY
wrangler secret put GITHUB_REPOSITORY
wrangler secret put MANUAL_TRIGGER_TOKEN
wrangler secret put NOTIFICATION_WEBHOOK_URL
```

- یک GitHub App اختصاصی بساز و فقط روی مخزن `instagram-automation` نصب کن.
- مجوز مخزن App: `Actions: Read and write` و `Contents: Read`؛ دسترسی‌های اضافی لازم نیست.
- `GITHUB_APP_ID`: شناسه عددی برنامه GitHub App.
- `GITHUB_INSTALLATION_ID`: شناسه نصب App روی همین مخزن.
- `GITHUB_APP_PRIVATE_KEY`: کلید خصوصی PEM برنامه؛ فقط به‌صورت Cloudflare Secret.
- `GITHUB_REPOSITORY`: مقدار `owner/instagram-automation`.
- `MANUAL_TRIGGER_TOKEN`: حداقل ۳۲ نویسه تصادفی؛ فقط برای endpoint دستی `/dispatch`.
- `NOTIFICATION_WEBHOOK_URL`: اختیاری؛ مقصد HTTPS روی پورت استاندارد برای اعلان خطای زمان‌بند یا منطقه زمانی نامعتبر؛ فقط شناسه مخزن، نوع خطا و زمان ارسال می‌شوند و متن محتوا، پیام خطا یا کلیدها ارسال نمی‌شوند.

Worker در هر بار اجرا، JWT کوتاه‌عمر می‌سازد و Installation Token کوتاه‌عمر را از GitHub می‌گیرد؛ نیازی به PAT بلندمدت و تمدید دستی آن نیست. برای سازگاری و آزمایش، `GITHUB_DISPATCH_TOKEN` نیز پشتیبانی می‌شود، اما روش اصلی GitHub App است.

## ۲. Admin dashboard

در پوشه `cloudflare/workers/admin-dashboard` مستقر می‌شود. Secrets زیر را تنظیم کن:

```powershell
wrangler secret put ADMIN_DASHBOARD_TOKEN
wrangler secret put SUPABASE_URL
wrangler secret put SUPABASE_SERVICE_ROLE_KEY
wrangler secret put SUPABASE_MEDIA_BUCKET
wrangler secret put INSTAGRAM_ACCESS_TOKEN
wrangler secret put INSTAGRAM_USER_ID
wrangler secret put META_GRAPH_API_VERSION
```

`ADMIN_DASHBOARD_TOKEN` باید حداقل ۳۲ نویسه تصادفی باشد. Worker فقط برای نمایش وضعیت، آمار تجمیعی و مصرف ثبت‌شده برنامه از این اسرار استفاده می‌کند. هیچ کلیدی به مرورگر ارسال نمی‌شود.

## ۳. استقرار از GitHub Actions

در GitHub Secrets مخزن، این دو مقدار را ثبت کن:

- `CLOUDFLARE_API_TOKEN`: توکن Cloudflare با دسترسی Worker Scripts: Edit برای حساب موردنظر.
- `CLOUDFLARE_ACCOUNT_ID`: شناسه حساب Cloudflare.

سپس از مسیر Actions → Deploy Cloudflare Workers، Worker موردنظر را انتخاب و اجرا کن. Workflow فقط از شاخه `development` کد را مستقر می‌کند.

## ۴. بررسی پس از استقرار

- زمان‌بند باید `workflow_dispatch` را روی شاخه `development` اجرا کند.
- endpoint دستی فقط درخواست POST دارای Bearer token معتبر را می‌پذیرد.
- داشبورد روی `/` باز می‌شود و اطلاعات عملیاتی را فقط پس از اعتبارسنجی توکن نشان می‌دهد.
- `truth-trail preflight --remote` را از GitHub Actions اجرا کن تا اتصال واقعی PostgreSQL، Bucket و Meta account بررسی شود.

توجه: مقادیر Secret را در فایل Wrangler، کد، Issue یا مخزن ثبت نکن. دستور `wrangler secret put` را در محیط امنی اجرا کن که به حساب Cloudflare موردنظر متصل شده باشد.


## ۵. زمان‌بندی و اجرای پشتیبان

Cloudflare در دقیقه ۱۷ هر ساعت بیدار می‌شود و فقط وقتی ساعت محلی منطقه `TIMEZONE` برابر `08:17` باشد Workflow را اجرا می‌کند. مقدار پیش‌فرض در `wrangler.toml` برابر `Europe/Berlin` است؛ برای تغییر ساعت انتشار، تابع `shouldDispatchAtLocalTime` و تست‌هایش را نیز هماهنگ کن. این روش تغییر ساعت تابستانی/زمستانی را خودکار رعایت می‌کند. زمان‌بندی GitHub Actions در `07:53 UTC` مسیر پشتیبان است. هر دو از شناسه روزانه یکسان مبتنی بر UTC استفاده می‌کنند؛ اجرای دوم باید `already_completed` بگیرد و پست تکراری نسازد. شاخه پیش‌فرض مخزن باید `development` باشد تا GitHub فایل‌های Workflow زمان‌بندی‌شده را پیدا کند.
