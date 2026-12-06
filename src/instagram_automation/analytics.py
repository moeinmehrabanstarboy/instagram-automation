from __future__ import annotations

import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request


class AnalyticsError(RuntimeError):
    pass


class _RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


class InstagramAnalytics:
    def __init__(self, api_version: str, access_token: str, timeout: int = 30):
        if not isinstance(api_version, str) or not re.fullmatch(r"v\d+\.\d+", api_version):
            raise ValueError("Meta Graph API version must look like vNN.N")
        if not isinstance(access_token, str) or not access_token.strip() or len(access_token) > 8192:
            raise ValueError("Instagram access token is missing or invalid")
        if isinstance(timeout, bool) or not isinstance(timeout, int) or not 1 <= timeout <= 120:
            raise ValueError("Instagram analytics timeout must be between 1 and 120 seconds")
        self.base = f"https://graph.facebook.com/{api_version}"
        self.access_token = access_token
        self.timeout = timeout

    def _open(self, request: urllib.request.Request):
        # Never route a Meta access token through an ambient proxy or unexpected redirect.
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _RejectRedirect()
        )
        return opener.open(request, timeout=self.timeout)

    def fetch_metrics(self, media_id: str, metric_names: tuple[str, ...]) -> dict[str, float]:
        if not isinstance(media_id, str) or not media_id.isdigit() or len(media_id) > 64:
            raise ValueError("Instagram media ID must contain 1 to 64 digits")
        if not isinstance(metric_names, tuple) or len(metric_names) > 20:
            raise ValueError("Instagram metric names must be a tuple of at most 20 items")
        if any(not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,40}", name) for name in metric_names):
            raise ValueError("Instagram metric names contain an invalid identifier")
        if len(set(metric_names)) != len(metric_names):
            raise ValueError("Instagram metric names must be unique")
        if not metric_names:
            return {}
        query = urllib.parse.urlencode({"metric": ",".join(metric_names)})
        request = urllib.request.Request(
            f"{self.base}/{urllib.parse.quote(media_id, safe='')}/insights?{query}",
            headers={"Authorization": f"Bearer {self.access_token}"},
        )
        try:
            with self._open(request) as response:
                declared = response.headers.get("Content-Length")
                if declared:
                    try:
                        if int(declared) > 256_000:
                            raise AnalyticsError("Instagram insights response exceeded the size limit")
                    except ValueError as exc:
                        raise AnalyticsError("Instagram insights response had an invalid size") from exc
                raw = response.read(256_001)
            if len(raw) > 256_000:
                raise AnalyticsError("Instagram insights response exceeded the size limit")
            payload = json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise AnalyticsError(f"Instagram insights returned HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, UnicodeError) as exc:
            raise AnalyticsError(f"Instagram insights failed: {type(exc).__name__}") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("data", []), list):
            raise AnalyticsError("Instagram insights returned an invalid response structure")
        result: dict[str, float] = {}
        for item in payload.get("data", []):
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            values = item.get("values", [])
            if not isinstance(values, list):
                continue
            first = values[0] if values else None
            raw_value = first.get("value") if isinstance(first, dict) else item.get("value")
            if name in metric_names and isinstance(raw_value, (int, float)) and not isinstance(raw_value, bool):
                numeric = float(raw_value)
                if math.isfinite(numeric):
                    result[str(name)] = numeric
        return result
