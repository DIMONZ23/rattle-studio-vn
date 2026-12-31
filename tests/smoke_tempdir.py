"""Dispose isolated smoke-test directories without hiding persistent Windows locks."""
from contextlib import contextmanager
import tempfile
import time


@contextmanager
def smoke_tempdir(prefix):
    folder = tempfile.TemporaryDirectory(prefix=prefix)
    try:
        yield folder.name
    finally:
        # taskkill can finish before Windows releases the last mapped DLL.
        # Retry only transient PermissionError. Never ignore a persistent failure.
        deadline = time.monotonic() + 15
        while True:
            try:
                folder.cleanup()
                break
            except PermissionError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.25)
