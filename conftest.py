"""
Global pytest configuration and fixtures
"""

import json
from urllib.parse import urlparse

import pytest
import requests

from django.core.cache import cache


@pytest.fixture(autouse=True)
def clear_cache():
    """Clear cache before each test to avoid stale data"""
    cache.clear()
    yield
    cache.clear()


def _json_response(payload):
    """Build a real requests.Response with a JSON body."""
    response = requests.Response()
    response.status_code = 200
    response.headers["Content-Type"] = "application/json"
    response._content = json.dumps(payload).encode("utf-8")
    response.url = "mocked://external-api"
    return response


@pytest.fixture(autouse=True)
def mock_external_holiday_apis(request, monkeypatch):
    """
    Replace real HTTP calls to sunrise-sunset.org and Hebcal with fixed answers.

    Tests become deterministic and fast, and do not depend on internet access
    or on the public APIs' rate limits (429). Requests to any other URL go
    through unchanged. Tests that patch ``requests.get`` themselves override
    this fixture. Opt out with ``@pytest.mark.real_external_api``.
    """
    if request.node.get_closest_marker("real_external_api"):
        yield
        return

    original_get = requests.get

    def fake_get(url, *args, **kwargs):
        url_str = str(url)
        host = (urlparse(url_str).hostname or "").lower()
        if host == "api.sunrise-sunset.org":
            day = (kwargs.get("params") or {}).get("date", "2025-01-01")
            # Realistic sunset in UTC: ~19:30 local (IDT) in summer,
            # ~16:45 local (IST) in winter
            month = int(day[5:7])
            sunset_utc = "16:30:00" if 4 <= month <= 10 else "14:45:00"
            return _json_response(
                {
                    "status": "OK",
                    "results": {
                        "sunset": f"{day}T{sunset_utc}+00:00",
                        "sunrise": f"{day}T04:00:00+00:00",
                    },
                }
            )
        if host in ("www.hebcal.com", "hebcal.com"):
            return _json_response({"items": []})
        return original_get(url_str, *args, **kwargs)

    monkeypatch.setattr(requests, "get", fake_get)
    yield


@pytest.fixture
def enable_project_payroll(settings):
    """Enable PROJECT_PAYROLL feature flag for tests that need it"""
    settings.FEATURE_FLAGS = getattr(settings, "FEATURE_FLAGS", {})
    settings.FEATURE_FLAGS["ENABLE_PROJECT_PAYROLL"] = True
    return settings
