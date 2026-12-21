"""Per-source telemetry for ingestion connectors and scrapers.

Connectors are synchronous and called one source at a time by the runner. A
context variable lets the HTTP helpers record the status code, page count, and
error details for whichever source is currently executing without changing the
integer-returning connector signatures.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
import threading
from typing import Any, Iterator


@dataclass
class SourceTelemetry:
    pages: int = 0
    requests: int = 0
    http_statuses: list[int] = field(default_factory=list)
    http_errors: list[dict[str, Any]] = field(default_factory=list)
    last_http_status: int | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def record_http(
        self,
        status_code: int | None,
        *,
        page: bool = False,
        url: str | None = None,
        error: str | None = None,
    ) -> None:
        with self._lock:
            code: int | None = None
            if status_code is not None:
                try:
                    code = int(status_code)
                except (TypeError, ValueError):
                    code = None
            if page:
                self.pages += 1
            self.requests += 1
            if code is not None:
                self.last_http_status = code
                self.http_statuses.append(code)
            failed = bool(error) or (code is not None and code >= 400)
            if failed:
                self.http_errors.append(
                    {
                        "url": url,
                        "status": code,
                        "error": error or f"HTTP {code}",
                    }
                )
                # Keep payloads bounded for long-running scrapes.
                if len(self.http_errors) > 50:
                    del self.http_errors[:-50]

    @property
    def has_http_errors(self) -> bool:
        with self._lock:
            return bool(self.http_errors)

    @property
    def all_http_failed(self) -> bool:
        with self._lock:
            if not self.http_errors:
                return False
            if not self.http_statuses:
                return True
            return all(status >= 400 for status in self.http_statuses)


_current_telemetry: ContextVar[SourceTelemetry | None] = ContextVar(
    "nextstep_ingestion_telemetry", default=None
)


def current_telemetry() -> SourceTelemetry | None:
    return _current_telemetry.get()


@contextmanager
def collect_source_telemetry() -> Iterator[SourceTelemetry]:
    telemetry = SourceTelemetry()
    token = _current_telemetry.set(telemetry)
    try:
        yield telemetry
    finally:
        _current_telemetry.reset(token)


def record_http_status(
    status_code: int | None,
    *,
    page: bool = False,
    url: str | None = None,
    error: str | None = None,
) -> None:
    telemetry = current_telemetry()
    if telemetry is not None:
        telemetry.record_http(status_code, page=page, url=url, error=error)


def record_http_error(url: str | None, error: str) -> None:
    telemetry = current_telemetry()
    if telemetry is not None:
        telemetry.record_http(None, url=url, error=error)


def record_response(
    response: Any,
    *,
    page: bool = False,
    url: str | None = None,
    check: bool = True,
) -> int | None:
    """Record a response's status and optionally raise on HTTP errors.

    Works with httpx responses, requests responses, and test doubles that only
    expose ``status_code`` and/or ``raise_for_status``.
    """
    status_code = getattr(response, "status_code", None)
    code: int | None = None
    if status_code is not None:
        try:
            code = int(status_code)
        except (TypeError, ValueError):
            code = None

    if code is not None and code >= 400:
        record_http_status(code, page=page, url=url, error=f"HTTP {code}")
        if check:
            raiser = getattr(response, "raise_for_status", None)
            if callable(raiser):
                raiser()
            raise RuntimeError(f"HTTP {code}" + (f" for {url}" if url else ""))

    record_http_status(code, page=page, url=url)
    return code
