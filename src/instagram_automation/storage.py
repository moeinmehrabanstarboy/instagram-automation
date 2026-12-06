from __future__ import annotations

import json
import mimetypes
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from urllib.parse import urlparse


class StorageError(RuntimeError):
    pass


class _SameHostHTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, expected_host: str):
        super().__init__()
        self.expected_host = expected_host.casefold()

    def redirect_request(self, request, fp, code, message, headers, new_url):
        parsed = urlparse(new_url)
        try:
            safe_port = parsed.port in (None, 443)
        except ValueError:
            safe_port = False
        if (
            parsed.scheme != "https"
            or (parsed.hostname or "").casefold() != self.expected_host
            or parsed.username
            or parsed.password
            or not safe_port
        ):
            raise StorageError("Supabase Storage redirect was rejected")
        return super().redirect_request(request, fp, code, message, headers, new_url)


class SupabaseStorage:
    def __init__(self, base_url: str, service_key: str, bucket: str):
        parsed = urlparse(base_url)
        try:
            safe_port = parsed.port in (None, 443)
        except ValueError:
            safe_port = False
        if (
            parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path not in {"", "/"} or not safe_port
        ):
            raise StorageError("Supabase URL must be a root HTTPS URL without credentials or custom port")
        if not service_key:
            raise StorageError("Supabase Storage credentials are not configured")
        if not re.fullmatch(r"[a-zA-Z0-9._-]{3,63}", bucket):
            raise StorageError("Supabase bucket name is invalid")
        self.base_url = base_url.rstrip("/")
        self.service_key = service_key
        self.bucket = bucket
        self.host = parsed.hostname
        self._public_bucket_confirmed = False

    def _open(self, request: urllib.request.Request, *, timeout: int):
        # Do not forward service-role headers through an unexpected host redirect
        # or use ambient proxy settings for authenticated Storage API requests.
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _SameHostHTTPSRedirect(self.host)
        )
        return opener.open(request, timeout=timeout)

    def inspect_public_bucket(self) -> dict[str, bool]:
        """Confirm that the configured media bucket exists and is publicly readable."""
        if not self.service_key:
            raise StorageError("Supabase Storage credentials are not configured")
        endpoint = f"{self.base_url}/storage/v1/bucket/{urllib.parse.quote(self.bucket, safe='')}"
        request = urllib.request.Request(
            endpoint,
            headers={
                "Authorization": f"Bearer {self.service_key}",
                "apikey": self.service_key,
                "Accept": "application/json",
            },
        )
        try:
            with self._open(request, timeout=20) as response:
                declared = response.headers.get("Content-Length")
                if declared:
                    try:
                        if int(declared) > 64_000:
                            raise StorageError("Supabase bucket response exceeded the size limit")
                    except ValueError as exc:
                        raise StorageError("Supabase bucket response had an invalid size") from exc
                raw = response.read(64_001)
                if len(raw) > 64_000:
                    raise StorageError("Supabase bucket response exceeded the size limit")
                payload = json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise StorageError(f"Supabase bucket check failed with HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, ValueError, UnicodeError) as exc:
            raise StorageError(f"Supabase bucket check failed: {type(exc).__name__}") from exc
        if not isinstance(payload, dict):
            raise StorageError("Supabase bucket check returned an invalid response")
        result = {"exists": True, "public": payload.get("public") is True}
        self._public_bucket_confirmed = result["public"]
        return result

    def upload_public(self, path: Path, object_name: str) -> str:
        if not self.service_key:
            raise StorageError("Supabase Storage credentials are not configured")
        parts = object_name.split("/")
        if not object_name or any(part in {"", ".", ".."} for part in parts):
            raise StorageError("Storage object path is invalid")
        if any(not re.fullmatch(r"[A-Za-z0-9._-]+", part) for part in parts):
            raise StorageError("Storage object path contains unsupported characters")
        if not path.is_file():
            raise StorageError("Storage upload source file does not exist")
        size = path.stat().st_size
        if size <= 0 or size > 100 * 1024 * 1024:
            raise StorageError("Storage upload file must be between 1 byte and 100 MB")
        mime = mimetypes.guess_type(path.name)[0]
        with path.open("rb") as stream:
            signature = stream.read(16)
        if mime == "image/jpeg":
            valid_media = path.suffix.casefold() in {".jpg", ".jpeg"} and signature.startswith(b"\xff\xd8\xff")
        elif mime == "video/mp4":
            valid_media = path.suffix.casefold() == ".mp4" and len(signature) >= 8 and signature[4:8] == b"ftyp"
        else:
            valid_media = False
        if not valid_media:
            raise StorageError("Only verified JPEG images and MP4 videos can enter the public media bucket")
        if not self._public_bucket_confirmed:
            bucket = self.inspect_public_bucket()
            if not bucket["exists"] or not bucket["public"]:
                raise StorageError("Final media can only be uploaded to a confirmed public bucket")
        safe_name = "/".join(urllib.parse.quote(part, safe="") for part in parts)
        endpoint = f"{self.base_url}/storage/v1/object/{self.bucket}/{safe_name}"
        request = urllib.request.Request(
            endpoint,
            data=path.read_bytes(),
            headers={
                "Authorization": f"Bearer {self.service_key}",
                "apikey": self.service_key,
                "Content-Type": mime,
                "Cache-Control": "3600",
                "x-upsert": "true",
            },
            method="POST",
        )
        try:
            with self._open(request, timeout=45) as response:
                if response.status not in (200, 201):
                    raise StorageError(f"Storage upload returned HTTP {response.status}")
        except urllib.error.HTTPError as exc:
            raise StorageError(f"Storage upload failed with HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise StorageError(f"Storage upload failed: {type(exc).__name__}") from exc
        return f"{self.base_url}/storage/v1/object/public/{self.bucket}/{safe_name}"
