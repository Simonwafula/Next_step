from __future__ import annotations

import logging
import os
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .config import settings

logger = logging.getLogger(__name__)

_RELEASE_LOCK_LUA = """
if redis.call("get", KEYS[1]) == ARGV[1] then
  return redis.call("del", KEYS[1])
end
return 0
"""


def pipeline_lock_path() -> Path:
    """Path of the cross-process pipeline lock file.

    ``NEXTSTEP_PIPELINE_LOCK_PATH`` overrides the default location so tests
    and side-by-side deployments can isolate their locks.
    """
    configured = os.getenv("NEXTSTEP_PIPELINE_LOCK_PATH")
    if configured:
        return Path(configured)
    return Path(tempfile.gettempdir()) / "nextstep-pipeline.lock"


@contextmanager
def file_lock(path: str | Path, *, blocking: bool = False) -> Iterator[bool]:
    """Advisory cross-process lock backed by ``fcntl.flock``.

    Yields ``True`` when the lock is held for the duration of the context and
    ``False`` when another process (or another open file description in this
    process) already holds it. The file descriptor is always closed, releasing
    the lock, even when the guarded block raises.
    """
    import fcntl

    lock_path = Path(path)
    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass

    handle = open(lock_path, "a+")
    acquired = False
    try:
        flags = fcntl.LOCK_EX
        if not blocking:
            flags |= fcntl.LOCK_NB
        try:
            fcntl.flock(handle.fileno(), flags)
            acquired = True
        except BlockingIOError:
            acquired = False
        except OSError as exc:
            # EAGAIN/EACCES are POSIX ways of reporting a held non-blocking lock.
            if getattr(exc, "errno", None) in (11, 13):
                acquired = False
            else:
                raise

        if acquired:
            try:
                handle.seek(0)
                handle.truncate()
                handle.write(f"{os.getpid()}\n")
                handle.flush()
            except OSError:
                pass

        yield acquired
    finally:
        if acquired:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        handle.close()


@contextmanager
def redis_lock(key: str, *, ttl_seconds: int) -> Iterator[bool]:
    """Best-effort distributed lock using Redis.

    Yields True if the lock was acquired, False if another worker holds it.
    If Redis is unavailable, yields True (fail-open) and logs a warning.
    """
    token = uuid.uuid4().hex
    try:
        import redis  # Imported lazily to keep import-time side effects minimal.

        client = redis.Redis.from_url(settings.REDIS_URL)
        acquired = bool(client.set(key, token, nx=True, ex=int(ttl_seconds)))
        if not acquired:
            yield False
            return
        try:
            yield True
        finally:
            try:
                client.eval(_RELEASE_LOCK_LUA, 1, key, token)
            except Exception as exc:  # pragma: no cover
                logger.warning("Failed to release redis lock %s: %s", key, exc)
    except Exception as exc:  # pragma: no cover
        logger.warning("Redis unavailable; proceeding without lock (%s): %s", key, exc)
        yield True
