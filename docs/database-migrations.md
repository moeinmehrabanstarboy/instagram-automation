# Versioned database migrations

این راهنما مسیر امن تغییر Schema در PostgreSQL/Supabase را تعریف می‌کند. اتصال مستقیم ChatGPT به Supabase لازم نیست؛ GitHub Actions و فایل‌های SQL نسخه‌بندی‌شده مسیر اجرایی هستند.

## قرارداد فایل‌ها

- هر تغییر Schema جدید باید فایل جدیدی با قالب `NNN_short_description.sql` در `migrations/` داشته باشد.
- Migration اعمال‌شده را ویرایش یا حذف نکن. برای اصلاح آن، نسخه بعدی بساز.
- نسخه‌ها عددی و یکتا هستند و به ترتیب صعودی اجرا می‌شوند.
- از نام‌گذاری غیرنسخه‌ای یا SQL خالی استفاده نکن.

## رفتار Runner

Runner جدول `public.schema_migrations` را با ستون‌های version، name، checksum و applied_at نگه می‌دارد. SHA-256 محتوای دقیق هر فایل پیش از اجرا محاسبه و بعد از موفقیت در همان تراکنش ثبت می‌شود.

- جدول تاریخچه RLS دارد و دسترسی `PUBLIC`، `anon` و `authenticated` به آن سلب می‌شود؛ وجود نقش‌های Supabase اجباری نیست، بنابراین PostgreSQL مستقل CI هم پشتیبانی می‌شود.
- جدول تاریخچه از طریق Supabase Data API برای کاربران عمومی/احرازشده قابل خواندن یا تغییر نیست.

- پیش از اعمال، قفل تراکنشی PostgreSQL گرفته می‌شود تا دو اجرای موازی نتوانند Migrationها را هم‌زمان اعمال کنند.
- SQL و ثبت سابقه در یک تراکنش انجام می‌شوند؛ در صورت شکست، هر دو Rollback می‌شوند.
- اجرای مجدد نسخه‌ای که قبلاً با همان نام و checksum ثبت شده، آن را دوباره اجرا نمی‌کند.
- تغییر فایل اعمال‌شده، حذف فایل تاریخی از checkout یا تکرار شماره نسخه باعث توقف می‌شود.
- Runner هیچ کلید یا رشته اتصال را چاپ نمی‌کند.

## بررسی بدون تغییر دیتابیس

محلی یا روی CI:

```bash
truth-trail migrate --check
```

این فرمان فقط وضعیت جدول تاریخچه و Migrationهای pending را می‌خواند. اجرای `truth-trail migrate` بدون گزینه نیز همین رفتار فقط‌خواندنی را دارد. اگر جدول تاریخچه هنوز وجود نداشته باشد، همه فایل‌های فعلی pending گزارش می‌شوند و هیچ جدولی ساخته نمی‌شود. گزینه `--apply` در CLI خارج از GitHub Actions روی `main` و بدون متغیر تأیید اختصاصی رد می‌شود؛ برای اجرای واقعی از Workflow استفاده کن.

## اعمال کنترل‌شده از GitHub

1. در Settings → Secrets and variables → Actions، این Secrets را ثبت کن: `DATABASE_URL` برای اتصال PostgreSQL با TLS (`sslmode=require` یا سخت‌گیرانه‌تر)، `SUPABASE_URL`، `SUPABASE_SERVICE_ROLE_KEY` و `BACKUP_ENCRYPTION_PASSPHRASE` (حداقل ۳۲ نویسه تصادفی). Bucket خصوصی را با نام `truth-trail-private-backups` بساز یا متغیر `SUPABASE_BACKUP_BUCKET` را تنظیم کن.
2. مطمئن شو Backup فعلی دیتابیس موجود است. در حالت Apply، خود Workflow ابزارهای `pg_restore` و GnuPG را نصب می‌کند و پیش از Migration، آخرین Snapshot را از Bucket خصوصی دریافت، checksum را بررسی، رمزگشایی و ساختار PostgreSQL آن را اعتبارسنجی می‌کند.
3. Workflow دستی فقط وقتی در رابط Actions قابل اجراست که فایل آن روی شاخه پیش‌فرض مخزن (`main`) موجود باشد. ابتدا Pull Request شاخه `development` را بازبینی و پس از تأیید مدیر ادغام کن؛ سپس در Actions، Workflow با نام **Apply versioned PostgreSQL migrations** را از شاخه `main` اجرا کن.
4. اجرای پیش‌فرض فقط Migration status را می‌خواند. برای اعمال واقعی باید هم `confirm_apply=true` و هم `backup_verified=true` را تنظیم کنی. کل Job (حتی بررسی فقط‌خواندنی) فقط روی `main` اجرا می‌شود و کد را صریحاً از `main` Checkout می‌کند تا Secret دیتابیس به شاخه دیگری داده نشود. Backup را خودش درست پیش از اعمال اعتبارسنجی می‌کند؛ اگر بررسی Backup شکست بخورد، Migration اجرا نمی‌شود.
5. خروجی اجرا را بررسی کن. مقدار Secret، پسورد و URL اتصال در Log چاپ نمی‌شوند.

مرحله اجرای SQL فقط `DATABASE_URL` را مصرف می‌کند و به `SUPABASE_SERVICE_ROLE_KEY` دسترسی ندارد. کلید Service Role و عبارت عبور Backup فقط در مرحله جداگانه اعتبارسنجی Backup در دسترس هستند. دسترسی مستقیم دیتابیس از GitHub Runner یک عملیات حساس است؛ دسترسی مخزن و افراد مجاز به اجرای Workflow را محدود نگه دار.

## بازیابی و اصلاح

Migrationها forward-only هستند. اگر نسخه‌ای اشتباه اعمال شد، دیتابیس را با SQL دستی ویرایش نکن و فایل تاریخی را بازنویسی نکن؛ ابتدا Backup را اعتبارسنجی کن، سپس یک Migration اصلاحی جدید طراحی و جداگانه بازبینی کن. بازیابی کامل Backup را فقط روی دیتابیس خالی و جداگانه تمرین کن.

## محدودیت تأیید

CI از PostgreSQL 16 مستقل استفاده می‌کند و رفتار Migration و Integration Testها را اعتبارسنجی می‌کند؛ موفقیت CI به‌معنی اتصال به پروژه Supabase یا اعمال روی دیتابیس واقعی نیست. اتصال واقعی فقط پس از ثبت Secret و اجرای کنترل‌شده Workflow قابل تأیید است.
