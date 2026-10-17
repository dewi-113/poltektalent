"""Shared test helpers for capturing structured security logs.

Not named ``test*.py`` so the test runner does not try to collect it.
"""
import json
import logging

from axes.utils import reset as axes_reset
from django.core.cache import cache

SECURITY_LOGGER = "poltektalent.security"


class SecurityLogCapture(logging.Handler):
    """Collects ``poltektalent.security`` JSON lines for assertions."""

    def __init__(self):
        super().__init__()
        self.events = []

    def emit(self, record):
        try:
            self.events.append(json.loads(record.getMessage()))
        except (ValueError, TypeError):
            pass


class LogCaptureMixin:
    """Attach/detach a :class:`SecurityLogCapture` and reset axes counters."""

    def setUp(self):
        super().setUp()
        axes_reset()
        # Rate-limit counters live in the cache: clear them so tests that reuse
        # the same client IP / user pk cannot bleed into one another.
        cache.clear()
        self._log_handler = SecurityLogCapture()
        logging.getLogger(SECURITY_LOGGER).addHandler(self._log_handler)

    def tearDown(self):
        logging.getLogger(SECURITY_LOGGER).removeHandler(self._log_handler)
        super().tearDown()

    def events(self, name=None):
        if name is None:
            return self._log_handler.events
        return [e for e in self._log_handler.events if e.get("event") == name]
