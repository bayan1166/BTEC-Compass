"""Request-local instrumentation and extraction reuse; no global source cache."""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from hashlib import sha256
from threading import Lock
from time import monotonic, perf_counter

from backend.config import configuration_identity
from backend.errors import failure

_observer = ContextVar("analysis_observer", default=None)
_extractions = ContextVar("analysis_extractions", default=None)


@contextmanager
def observe_analysis(callback):
    """Callback receives fixed stage names and numeric metadata, never source."""
    token = _observer.set(callback)
    try:
        yield
    finally:
        _observer.reset(token)


def stage(name, **metrics):
    callback = _observer.get()
    if callback is not None:
        callback(name, **metrics)


@contextmanager
def extraction_scope(*, enabled=None):
    """Reuse successful local validation only within this single script run."""
    cache = {} if enabled is None or enabled() else None
    token = _extractions.set(cache)
    try:
        yield
    finally:
        if cache is not None:
            cache.clear()
        _extractions.reset(token)


def reuse_extraction(function):
    @wraps(function)
    def run(pdf_bytes):
        cache = _extractions.get()
        key = None
        if cache is not None and isinstance(pdf_bytes, bytes) and pdf_bytes:
            key = (sha256(pdf_bytes).digest(), configuration_identity())
            if key in cache:
                pages, elapsed = cache[key]
                stage("extracted", seconds=0.0, cached=True,
                      original_seconds=elapsed, pages=len(pages))
                return [dict(page) for page in pages]
        started = perf_counter()
        pages = function(pdf_bytes)
        elapsed = perf_counter() - started
        if key is not None:
            cache[key] = ([dict(page) for page in pages], elapsed)
        stage("extracted", seconds=elapsed, cached=False, pages=len(pages))
        return pages
    return run


class AnalysisGate:
    """One session's in-flight mutex. Retains no inputs, results or identity."""
    def __init__(self):
        self._lock = Lock()
        self.completed = False
        self._not_before = 0.0

    def wait_seconds(self):
        return max(0.0, self._not_before - monotonic())

    def defer(self, seconds):
        self._not_before = max(self._not_before, monotonic() + seconds)

    def locked(self):
        return self._lock.locked()

    def acquire(self):
        wait = self.wait_seconds()
        if wait:
            error = failure("rate")
            error.retry_after_seconds = wait
            raise error
        if not self._lock.acquire(blocking=False):
            raise failure("busy")

    def release(self):
        self.completed = True
        self._lock.release()
