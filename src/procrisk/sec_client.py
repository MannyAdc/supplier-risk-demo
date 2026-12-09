"""A small, polite HTTP client for SEC EDGAR.

SEC rules (sec.gov "Accessing EDGAR Data", read 24 Nov 2026): at most 10
requests per second, a declared User-Agent with a contact, and
Accept-Encoding gzip, deflate. This client waits at least 0.2 s between
requests (5 per second, half the limit).
"""
import time

import requests

MIN_INTERVAL_SECONDS = 0.2


class SecClient:
    def __init__(self, user_agent, session=None, clock=time.monotonic, sleep=time.sleep,
                 min_interval=MIN_INTERVAL_SECONDS):
        self._session = session or requests.Session()
        self._session.headers.update({
            "User-Agent": user_agent,
            "Accept-Encoding": "gzip, deflate",
        })
        self._clock = clock
        self._sleep = sleep
        self._min_interval = min_interval
        self._last_request = None
        self.request_count = 0

    def _wait_turn(self):
        if self._last_request is not None:
            wait = self._min_interval - (self._clock() - self._last_request)
            if wait > 0:
                self._sleep(wait)
        self._last_request = self._clock()

    def get(self, url, timeout=60):
        """GET a URL. Raises on HTTP errors. The error text never includes request headers."""
        self._wait_turn()
        self.request_count += 1
        response = self._session.get(url, timeout=timeout)
        if response.status_code >= 400:
            raise RuntimeError(f"SEC request failed with HTTP {response.status_code} for {url}")
        return response

    def get_json(self, url):
        return self.get(url).json()
