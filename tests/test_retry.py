"""Retry rule: on 429 (Too Many Requests) or 503 the free API asks us to slow down.

We wait (Retry-After if given, else 10, 20, 40 ... s) and try again instead of aborting
a long download halfway. Other errors (e.g. 404) are raised at once.
No real network and no real waiting in these tests.
"""

import email.message
import io
import urllib.error

import pytest

from ladedaten import mobidata


def _http_error(code: int, retry_after: str | None = None) -> urllib.error.HTTPError:
    headers = email.message.Message()
    if retry_after is not None:
        headers["Retry-After"] = retry_after
    return urllib.error.HTTPError("https://example.test", code, "error", headers, None)


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


@pytest.fixture
def fake(monkeypatch):
    """Replace urlopen with a scripted list of results and record the waits."""
    state = {"results": [], "calls": 0, "waits": []}

    def urlopen(req, timeout):
        result = state["results"][state["calls"]]
        state["calls"] += 1
        if isinstance(result, Exception):
            raise result
        return _Response(result)

    monkeypatch.setattr(mobidata.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(mobidata.time, "sleep", state["waits"].append)
    return state


def test_retries_after_429_and_then_succeeds(fake):
    fake["results"] = [_http_error(429), _http_error(429), b'{"items": []}']
    assert mobidata._get_json("https://example.test") == {"items": []}
    assert fake["calls"] == 3
    assert fake["waits"] == [10.0, 20.0]  # exponential backoff


def test_uses_retry_after_header(fake):
    fake["results"] = [_http_error(429, retry_after="7"), b"{}"]
    mobidata._get_json("https://example.test")
    assert fake["waits"] == [7.0]


def test_retry_after_is_capped(fake):
    fake["results"] = [_http_error(503, retry_after="3600"), b"{}"]
    mobidata._get_json("https://example.test")
    assert fake["waits"] == [mobidata.MAX_WAIT_SECONDS]


def test_gives_up_after_max_retries(fake):
    fake["results"] = [_http_error(429)] * (mobidata.MAX_RETRIES + 1)
    with pytest.raises(urllib.error.HTTPError):
        mobidata._get_json("https://example.test")
    assert fake["calls"] == mobidata.MAX_RETRIES + 1


def test_other_errors_are_not_retried(fake):
    fake["results"] = [_http_error(404)]
    with pytest.raises(urllib.error.HTTPError):
        mobidata._get_json("https://example.test")
    assert fake["calls"] == 1
    assert fake["waits"] == []
