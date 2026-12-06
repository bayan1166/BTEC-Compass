"""Serialize access to MuPDF's process-global native resources."""
from functools import wraps
from threading import RLock

_NATIVE_PDF_LOCK = RLock()


def serialized_pdf(function):
    @wraps(function)
    def run(*args, **kwargs):
        with _NATIVE_PDF_LOCK:
            return function(*args, **kwargs)
    return run
