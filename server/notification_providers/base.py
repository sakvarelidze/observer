from __future__ import annotations
import re
from typing import Any, Dict

import httpx

_URL_RE = re.compile(r"https?://\S+")

class NotificationProvider:
    name: str = "base"

    async def send(
        self,
        notification: Dict[str, Any],
        message: str,
        monitor: Dict[str, Any] | None = None,
        heartbeat: Dict[str, Any] | None = None,
    ) -> str:
        raise NotImplementedError

    def throw_general_http_error(self, exc: Exception) -> None:
        # Webhook URLs and bot tokens live in the request URL, and httpx puts
        # that URL in its error text, which ends up in logs and the UI.
        if isinstance(exc, httpx.HTTPStatusError):
            detail = f"HTTP {exc.response.status_code}: {exc.response.text[:200]}"
        else:
            detail = str(exc) or type(exc).__name__
        raise RuntimeError(f"Error: {_URL_RE.sub('<url>', detail)}")
