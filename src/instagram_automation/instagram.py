from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable

from instagram_automation.public_fetch import UnsafeRemoteURL, validate_public_https_url


class InstagramError(RuntimeError):
    pass


class InstagramPublishUncertain(InstagramError):
    """The publish request may have been accepted; automatic retry could duplicate a post."""


class _RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


class InstagramPublisher:
    def __init__(self, api_version: str, user_id: str, access_token: str, timeout: int = 45):
        if not isinstance(api_version, str) or not re.fullmatch(r"v\d+\.\d+", api_version):
            raise ValueError("Meta Graph API version must look like vNN.N")
        if not isinstance(user_id, str) or not user_id.isdigit() or len(user_id) > 64:
            raise ValueError("Instagram user ID must contain 1 to 64 digits")
        if not isinstance(access_token, str) or not access_token.strip() or len(access_token) > 8192:
            raise ValueError("Instagram access token is missing or invalid")
        if isinstance(timeout, bool) or not isinstance(timeout, int) or not 1 <= timeout <= 120:
            raise ValueError("Instagram API timeout must be between 1 and 120 seconds")
        self.base = f"https://graph.facebook.com/{api_version}"
        self.user_id = user_id
        self.access_token = access_token
        self.timeout = timeout

    def _open(self, request: urllib.request.Request):
        # Never route a Meta access token through an ambient proxy or unexpected redirect.
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _RejectRedirect()
        )
        return opener.open(request, timeout=self.timeout)

    @staticmethod
    def _read_json(response) -> dict:
        declared = response.headers.get("Content-Length")
        if declared:
            try:
                if int(declared) > 1_000_000:
                    raise InstagramError("Meta Graph API response exceeded the size limit")
            except ValueError as exc:
                raise InstagramError("Meta Graph API response had an invalid size") from exc
        raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise InstagramError("Meta Graph API response exceeded the size limit")
        try:
            result = json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeError) as exc:
            raise InstagramError("Meta Graph API returned invalid JSON") from exc
        if not isinstance(result, dict):
            raise InstagramError("Meta Graph API returned an invalid response structure")
        return result

    def inspect_account(self) -> dict[str, str]:
        """Check that the configured Instagram account can be read with this token."""
        if not self.user_id.isdigit():
            raise InstagramError("Instagram user ID must contain only digits")
        query = urllib.parse.urlencode({"fields": "id,username"})
        request = urllib.request.Request(
            f"{self.base}/{urllib.parse.quote(self.user_id, safe='')}?{query}",
            headers={"Authorization": f"Bearer {self.access_token}"},
        )
        try:
            with self._open(request) as response:
                payload = self._read_json(response)
        except urllib.error.HTTPError as exc:
            raise InstagramError(f"Meta account check returned HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise InstagramError(f"Meta account check failed: {type(exc).__name__}") from exc
        if not isinstance(payload, dict) or str(payload.get("id", "")) != self.user_id:
            raise InstagramError("Meta account response did not match the configured account")
        username = payload.get("username")
        return {"id": self.user_id, "username": username if isinstance(username, str) else ""}

    def _post(self, path: str, fields: dict[str, str]) -> dict:
        payload = dict(fields)
        payload["access_token"] = self.access_token
        body = urllib.parse.urlencode(payload).encode("utf-8")
        request = urllib.request.Request(f"{self.base}/{path.lstrip('/')}", data=body, method="POST")
        try:
            with self._open(request) as response:
                result = self._read_json(response)
        except urllib.error.HTTPError as exc:
            # Never include response body: it may contain account metadata or sensitive values.
            raise InstagramError(f"Meta Graph API returned HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise InstagramError(f"Meta Graph API request failed: {type(exc).__name__}") from exc
        if result.get("error"):
            raise InstagramError("Meta Graph API rejected the request")
        return result

    def _wait_until_ready(self, container_id: str, attempts: int = 8) -> None:
        # Poll status; status fields differ by media type, so accept FINISHED and PUBLISHED only.
        for attempt in range(attempts):
            query = urllib.parse.urlencode({"fields": "status_code"})
            request = urllib.request.Request(
                f"{self.base}/{container_id}?{query}",
                headers={"Authorization": f"Bearer {self.access_token}"},
            )
            try:
                with self._open(request) as response:
                    result = self._read_json(response)
            except (urllib.error.URLError, TimeoutError, urllib.error.HTTPError) as exc:
                raise InstagramError("Unable to check media container status") from exc
            status = result.get("status_code")
            if status in {"FINISHED", "PUBLISHED"}:
                return
            if status in {"ERROR", "EXPIRED"}:
                raise InstagramError(f"Instagram media container ended with status {status}")
            time.sleep(min(2 ** attempt, 30))
        raise InstagramError("Instagram media container was not ready in time")

    @staticmethod
    def _validate_public_media_url(value: str) -> None:
        try:
            validate_public_https_url(value)
        except (UnsafeRemoteURL, ValueError) as exc:
            raise InstagramError("Instagram media URL must resolve to a public HTTPS host") from exc

    @staticmethod
    def _required_media_id(payload: dict, label: str) -> str:
        media_id = payload.get("id")
        if isinstance(media_id, bool) or not isinstance(media_id, (str, int)):
            raise InstagramError(f"Meta did not return a valid {label} ID")
        value = str(media_id)
        if not value.isdigit() or len(value) > 64:
            raise InstagramError(f"Meta did not return a valid {label} ID")
        return value

    def publish_reel(
        self, video_url: str, caption: str, before_publish: Callable[[], None] | None = None
    ) -> str:
        self._validate_public_media_url(video_url)
        if len(caption) > 2_200:
            raise InstagramError("Instagram caption exceeds the 2,200-character limit")
        container = self._post(
            f"{self.user_id}/media",
            {"media_type": "REELS", "video_url": video_url, "caption": caption, "share_to_feed": "true"},
        )
        creation_id = self._required_media_id(container, "Reel container")
        self._wait_until_ready(creation_id, attempts=12)
        if before_publish is not None:
            before_publish()
        try:
            published = self._post(f"{self.user_id}/media_publish", {"creation_id": creation_id})
        except InstagramError as exc:
            raise InstagramPublishUncertain(
                "Reel publish outcome is unknown; inspect Instagram before retrying"
            ) from exc
        try:
            return self._required_media_id(published, "published Reel")
        except InstagramError as exc:
            raise InstagramPublishUncertain(
                "Reel publish response did not include a valid media ID; inspect Instagram before retrying"
            ) from exc

    def publish_carousel(
        self,
        image_urls: list[str],
        caption: str,
        before_publish: Callable[[], None] | None = None,
        alt_texts: list[str] | None = None,
    ) -> str:
        if not 2 <= len(image_urls) <= 10:
            raise InstagramError("Instagram carousel requires 2 to 10 images")
        if len(caption) > 2_200:
            raise InstagramError("Instagram caption exceeds the 2,200-character limit")
        if alt_texts is not None and (
            len(alt_texts) != len(image_urls)
            or any(not isinstance(value, str) or not value.strip() or len(value) > 1_000 for value in alt_texts)
        ):
            raise InstagramError("Carousel alt text must contain one non-empty description per image (max 1,000 characters)")
        for image_url in image_urls:
            self._validate_public_media_url(image_url)
        children: list[str] = []
        for index, image_url in enumerate(image_urls):
            fields = {"image_url": image_url, "is_carousel_item": "true"}
            if alt_texts is not None:
                fields["alt_text"] = alt_texts[index].strip()
            child = self._post(
                f"{self.user_id}/media",
                fields,
            )
            children.append(self._required_media_id(child, "carousel child container"))
        parent = self._post(
            f"{self.user_id}/media",
            {"media_type": "CAROUSEL", "children": ",".join(children), "caption": caption},
        )
        creation_id = self._required_media_id(parent, "carousel container")
        self._wait_until_ready(creation_id)
        if before_publish is not None:
            before_publish()
        try:
            published = self._post(f"{self.user_id}/media_publish", {"creation_id": creation_id})
        except InstagramError as exc:
            raise InstagramPublishUncertain(
                "Publish outcome is unknown; inspect the Instagram account before retrying"
            ) from exc
        try:
            return self._required_media_id(published, "published carousel")
        except InstagramError as exc:
            raise InstagramPublishUncertain(
                "Publish response did not include a valid media ID; inspect Instagram before retrying"
            ) from exc
