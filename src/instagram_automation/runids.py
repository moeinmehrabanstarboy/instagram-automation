from __future__ import annotations

import hashlib
from datetime import date, datetime, timezone
from uuid import UUID


def daily_run_id(day: date | None = None) -> str:
    day = day or datetime.now(timezone.utc).date()
    digest = bytearray(hashlib.sha256(f"truth-trail:{day.isoformat()}".encode("utf-8")).digest()[:16])
    digest[6] = (digest[6] & 0x0F) | 0x50
    digest[8] = (digest[8] & 0x3F) | 0x80
    return str(UUID(bytes=bytes(digest)))
