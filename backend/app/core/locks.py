from __future__ import annotations

import logging
import os
import re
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


def lock_dir() -> Path:
    """Directory containing scheduler lock files.

    ``NEXTSTEP_LOCK_DIR`` lets tests and side-by-side deployments isolate all
    scheduler locks from the production defaults in ``/tmp``.
    """
    configured = os.getenv("NEXTSTEP_LOCK_DIR")
    if configured:
        return Path(configured)
    return Path(tempfile.gettempdir())


def pipeline_lock_path() -> Path:
    """Path of the cross-process pipeline lock file.

    ``NEXTSTEP_PIPELINE_LOCK_PATH`` overrides the default location so tests
    and side-by-side deployments can isolate their locks.
    """
    configured = os.getenv("NEXTSTEP_PIPELINE_LOCK_PATH")
    if configured:
        return Path(configured)
    return lock_dir() / "nextstep-pipeline.lock"


def _normalize_job_name(job: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", str(job).strip().lower()).strip("_")
    if not normalized:
        raise ValueError("job name must not be empty")
    return normalized


def job_lock_path(job: str) -> Path:
    """Return the per-job lock path for a scheduled job.

    Each job has its own lock (``NEXTSTEP_<JOB>_LOCK_PATH`` can override it),
    so two invocations of the same job can never overlap. The existing
    pipeline lock path is preserved for backwards compatibility.
    """
    normalized = _normalize_job_name(job)
    if normalized == "pipeline":
        return pipeline_lock_path()
    configured = os.getenv(f"NEXTSTEP_{normalized.upper()}_LOCK_PATH")
    if configured:
        return Path(configured)
    return lock_dir() / f"nextstep-{normalized.replace('_', '-')}.lock"


def write_lock_path() -> Path:
    """Shared exclusive lock serializing all DB-writing scheduled jobs.

    Individual jobs still take their own lock for self-overlap protection, but
    they also take this common write lock so pipeline, ingestion, embeddings,
    analytics, drift, and ranking training never write concurrently. Keep this
    distinct from the pipeline per-job lock so the systemd wrapper can hold the
    shared lock while the pipeline process acquires its own lock.
    """
    configured = os.getenv("NEXTSTEP_WRITE_LOCK_PATH")
    if configured:
        return Path(configured)
    return lock_dir() / "nextstep-write.lock"


@contextmanager
def job_locks(
    job: str,
    *,
    lock_path: str | Path | None = None,
    write_lock: str | Path | None = None,
    require_write_lock: bool = True,
) -> Iterator[bool]:
    """Acquire the shared write lock and per-job lock without blocking.

    Yields ``True`` only when both locks are held for the duration of the
    context and ``False`` when either lock is already held elsewhere. The
    systemd wrapper ``scripts/run_scheduled_job.sh`` acquires the shared write
    lock in the parent shell and exports ``NEXTSTEP_WRITE_LOCK_HELD=1`` so the
    Python process only needs to take its per-job lock.
    """
    per_job_path = Path(lock_path) if lock_path else job_lock_path(job)
    shared_held_externally = os.getenv("NEXTSTEP_WRITE_LOCK_HELD") == "1"
    if not require_write_lock or shared_held_externally:
        with file_lock(per_job_path, blocking=False) as job_acquired:
            yield job_acquired
        return

    shared_path = Path(write_lock) if write_lock else write_lock_path()
    if shared_path.resolve() == per_job_path.resolve():
        with file_lock(shared_path, blocking=False) as acquired:
            yield acquired
        return
    with file_lock(shared_path, blocking=False) as write_acquired:
        if not write_acquired:
            yield False
            return
        with file_lock(per_job_path, blocking=False) as job_acquired:
            yield job_acquired


# Convenience alias used by callers/tests that prefer the singular name.
job_lock = job_locks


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
