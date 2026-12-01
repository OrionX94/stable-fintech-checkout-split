"""Small REST client shared by Infrai flags and user lookup."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from types import SimpleNamespace
from typing import Any, Callable

import requests

BASE_URL = os.environ.get("INFRAI_BASE_URL", "https://api.infrai.cc")


@dataclass(slots=True)
class InfraiError(Exception):
    code: str
    detail: dict[str, Any]
    status_code: int

    def __str__(self) -> str:
        return f"{self.code}: {self.detail.get('message') or self.detail.get('hint') or 'request rejected'}"


class InfraiTransportError(RuntimeError):
    """The service could not obtain a readable Infrai envelope."""


def _retry_delay(response: requests.Response, attempt: int) -> float:
    retry_after = response.headers.get("Retry-After")
    if retry_after:
        try:
            return max(0.0, float(retry_after))
        except ValueError:
            try:
                return max(0.0, (parsedate_to_datetime(retry_after).timestamp() - time.time()))
            except (TypeError, ValueError, OverflowError):
                pass
    return 0.25 * (2**attempt)


def call(
    method: str,
    path: str,
    *,
    attempts: int = 3,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    api_key = os.environ["INFRAI_API_KEY"]
    for attempt in range(attempts):
        try:
            response = requests.request(
                method=method,
                url=f"{BASE_URL}{path}",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=10,
            )
            envelope = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise InfraiTransportError("Infrai response was not available") from exc

        if response.status_code == 429 and attempt + 1 < attempts:
            sleep(_retry_delay(response, attempt))
            continue

        if not envelope.get("ok"):
            error = envelope.get("error") or {}
            raise InfraiError(
                code=str(error.get("code") or "unknown"),
                detail=error,
                status_code=response.status_code,
            )
        if response.status_code >= 500:
            raise InfraiTransportError(f"Infrai transport status {response.status_code}")
        return envelope.get("data") or {}

    raise InfraiTransportError("Infrai retry budget exhausted")


infrai = SimpleNamespace(
    flags=SimpleNamespace(
        get=lambda key: call("GET", f"/v1/flags/get/{requests.utils.quote(key, safe='')}")
    ),
    auth=SimpleNamespace(
        user=SimpleNamespace(
            get=lambda user_id: call(
                "GET", f"/v1/auth/user/get/{requests.utils.quote(user_id, safe='')}"
            )
        )
    ),
)
