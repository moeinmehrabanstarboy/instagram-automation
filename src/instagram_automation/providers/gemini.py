from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request

from instagram_automation.content_templates import select_template
from instagram_automation.models import ContentPackage, SourceItem


class GeminiError(RuntimeError):
    pass


class _RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def _extract_json(raw: str) -> dict:
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise GeminiError("Model response did not contain a JSON object")
    try:
        value = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise GeminiError("Model response contained invalid JSON") from exc
    if not isinstance(value, dict):
        raise GeminiError("Model response must be a JSON object")
    return value


def build_prompt(topic: str, sources: list[SourceItem]) -> str:
    # Raw RSS titles and excerpts are intentionally not sent to the model. They may
    # contain identities, allegations or prompt-injection text; they stay in provenance.
    source_block = (
        f"برای کشف موضوع {len(sources)} منبع عمومی ثبت شده است. جزئیات خام منابع به مدل ارائه نمی‌شود."
        if sources else
        "هیچ منبع خبری در این اجرا ارائه نشده است؛ فقط توصیه‌های عمومی و شناخته‌شده ارائه کن."
    )
    return f"""نقش: دبیر یک رسانه آموزشی درباره امنیت دیجیتال با نام «ردپای حقیقت».
موضوع آموزشی عمومی: {topic}
زمینه منابع (صرفاً برای انتخاب موضوع، نه گزارش رویداد):
{source_block}

یک بسته محتوای فارسی و انگلیسی بساز و فقط یک JSON معتبر برگردان با کلیدهای:
 title_fa (رشته کوتاه)، caption_fa (متن فارسی)، caption_en (ترجمه مستقل انگلیسی)،
 slides (آرایه ۵ تا ۷ رشته کوتاه فارسی)، reel_script_fa (سناریوی ویدئوی ۳۰ تا ۴۵ ثانیه‌ای)، hashtags_fa (آرایه ۵ تا ۱۰ هشتگ فارسی)،
 hashtags_en (آرایه ۵ تا ۱۰ هشتگ انگلیسی).

قواعد غیرقابل مذاکره:
- خروجی فقط آموزش عمومی و پیشگیری باشد؛ هیچ شخص، کسب‌وکار یا حسابی را متهم نکن.
- هیچ نام، شماره تماس، نشانی منزل، شناسه حساب، اطلاعات خصوصی، چهره یا داده قربانی را درج نکن.
- آمار، نقل‌قول، پرونده، حکم یا سندی که در منابع صریحاً موجود نیست نساز.
- در نسخه اول، حتی با وجود چند منبع، هیچ خبر، رویداد، پرونده، شخص، شرکت یا سازمان مشخصی را گزارش نکن؛ فقط آموزش عمومی و پیشگیرانه تولید کن.
- عنوان خام خبر، نام ناشر، URL، نام اشخاص و جزئیات پرونده را در خروجی بازگو نکن.
- هیچ ادعای خبری یا نتیجه‌گیری درباره یک رخداد واقعی ارائه نکن.
- توصیه‌ها باید قانونی، پیشگیرانه و غیرتهاجمی باشند؛ کاربران را به تهدید، مزاحمت یا افشای اطلاعات دعوت نکن.
- زبان روشن، جذاب و مسئولانه؛ بدون ترساندن افراطی و بدون بزرگ‌نمایی.
- اسلاید اول قلاب آموزشی، اسلاید آخر جمع‌بندی و اقدام امن باشد.
- هشتگ‌ها دقیق، مرتبط، غیرتکراری و بدون نام اشخاص یا اتهام باشند.
- در کپشن‌ها روشن کن که محتوا آموزشی است و برای گزارش جرم باید از مسیرهای رسمی استفاده شود.
"""


def _fallback_package(
    topic: str, sources: list[SourceItem], warning: str = ""
) -> ContentPackage:
    template = select_template(topic)
    return ContentPackage(
        topic=topic,
        title_fa=template["title_fa"],
        caption_fa=template["caption_fa"],
        caption_en=template["caption_en"],
        slides=list(template["slides"]),
        reel_script_fa=template["reel"],
        hashtags_fa=list(template["fa_tags"]),
        hashtags_en=list(template["en_tags"]),
        sources=sources,
        generation_mode="fallback",
        generation_warning=warning,
    )


def generate_content(
    api_key: str,
    model: str,
    topic: str,
    sources: list[SourceItem],
    timeout: int = 45,
) -> ContentPackage:
    if not api_key:
        return _fallback_package(topic, sources, "GEMINI_API_KEY is not configured; deterministic educational fallback used")
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= 120:
        raise ValueError("Gemini timeout must be between 1 and 120 seconds")
    if not isinstance(api_key, str) or len(api_key) > 8192:
        raise ValueError("Gemini API key is invalid")

    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        + urllib.parse.quote(model, safe="")
        + ":generateContent"
    )
    body = {
        "contents": [{"parts": [{"text": build_prompt(topic, sources)}]}],
        "generationConfig": {
            "temperature": 0.45, "responseMimeType": "application/json", "maxOutputTokens": 4096
        },
    }
    try:
        body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            endpoint, data=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            method="POST",
        )
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _RejectRedirect()
        )
        with opener.open(request, timeout=timeout) as response:
            declared = response.headers.get("Content-Length")
            if declared:
                try:
                    if int(declared) > 500_000:
                        return _fallback_package(topic, sources, "Gemini response exceeded the size limit; fallback used")
                except ValueError:
                    return _fallback_package(topic, sources, "Gemini response had an invalid size; fallback used")
            raw_response = response.read(500_001)
        if len(raw_response) > 500_000:
            return _fallback_package(topic, sources, "Gemini response exceeded the size limit; fallback used")
        payload = json.loads(raw_response.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in {301, 302, 303, 307, 308, 400, 401, 403, 404}:
            raise GeminiError(
                f"Gemini rejected the request (HTTP {exc.code}); verify the model and API credentials"
            ) from exc
        return _fallback_package(topic, sources, f"Gemini unavailable (HTTP {exc.code}); fallback used")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return _fallback_package(topic, sources, f"Gemini request unavailable ({type(exc).__name__}); fallback used")

    try:
        raw = payload["candidates"][0]["content"]["parts"][0]["text"]
        content = _extract_json(raw)
        slides = content["slides"]
        if not isinstance(slides, list) or not all(isinstance(item, str) for item in slides):
            raise ValueError("slides must be a list of strings")
        return ContentPackage(
            topic=topic,
            title_fa=str(content["title_fa"]).strip(),
            caption_fa=str(content["caption_fa"]).strip(),
            caption_en=str(content["caption_en"]).strip(),
            slides=[item.strip() for item in slides],
            reel_script_fa=str(content["reel_script_fa"]).strip(),
            hashtags_fa=[str(tag).strip() for tag in content.get("hashtags_fa", [])],
            hashtags_en=[str(tag).strip() for tag in content.get("hashtags_en", [])],
            sources=sources,
            generation_mode="gemini",
        )
    except (KeyError, IndexError, TypeError, ValueError, GeminiError):
        return _fallback_package(topic, sources, "Gemini response was invalid; fallback used")
