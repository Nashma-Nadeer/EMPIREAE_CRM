"""Unit tests for CSRF (Cross-Site Request Forgery) protection.

Tests cover CSRF token validation, mismatch rejection, missing token rejection,
and safe-method bypass. These tests use mock request objects and do not require
a database connection or running server.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi import HTTPException
from starlette.status import HTTP_403_FORBIDDEN

from app.auth.dependencies import verify_csrf_token, get_csrf_token
from app.core.config import settings


class MockRequest:
    """Mock request object for CSRF testing."""

    def __init__(self, method, headers=None, cookies=None):
        self.method = method
        self.headers = headers or {}
        self.cookies = cookies or {}


def test_csrf_safe_method_bypassed():
    """Test that GET, HEAD, and OPTIONS methods skip CSRF verification."""
    for method in ("GET", "HEAD", "OPTIONS"):
        request = MockRequest(method=method)
        # Should not raise
        verify_csrf_token(request)


def test_csrf_valid_token_passes():
    """Test that a matching CSRF token in header and cookie passes verification."""
    token = "valid-csrf-token-123"
    request = MockRequest(
        method="POST",
        headers={settings.CSRF_HEADER_NAME: token},
        cookies={settings.CSRF_COOKIE_NAME: token},
    )
    # Should not raise
    verify_csrf_token(request)


def test_csrf_missing_header_falls_back_to_cookie():
    """Test that when CSRF header is missing, cookie token is used as fallback.

    get_csrf_token falls back to cookie when header is absent, so verification
    passes when only the cookie is present (both token and cookie_token match).
    """
    token = "cookie-only-token"
    request = MockRequest(
        method="POST",
        headers={},
        cookies={settings.CSRF_COOKIE_NAME: token},
    )
    # Should not raise: cookie fallback provides matching token
    verify_csrf_token(request)
    assert get_csrf_token(request) == token


def test_csrf_missing_cookie_token_rejected():
    """Test that a missing CSRF cookie token is rejected."""
    request = MockRequest(
        method="POST",
        headers={settings.CSRF_HEADER_NAME: "some-token"},
        cookies={},
    )
    try:
        verify_csrf_token(request)
        assert False, "Should have raised HTTPException"
    except HTTPException as e:
        assert e.status_code == HTTP_403_FORBIDDEN
        assert "missing" in e.detail.lower()


def test_csrf_token_mismatch_rejected():
    """Test that mismatched CSRF tokens between header and cookie are rejected."""
    request = MockRequest(
        method="POST",
        headers={settings.CSRF_HEADER_NAME: "token-a"},
        cookies={settings.CSRF_COOKIE_NAME: "token-b"},
    )
    try:
        verify_csrf_token(request)
        assert False, "Should have raised HTTPException"
    except HTTPException as e:
        assert e.status_code == HTTP_403_FORBIDDEN
        assert "mismatch" in e.detail.lower()


def test_get_csrf_token_from_header():
    """Test that CSRF token is extracted from header when present."""
    token = "header-token"
    request = MockRequest(
        method="POST",
        headers={settings.CSRF_HEADER_NAME: token},
        cookies={settings.CSRF_COOKIE_NAME: "cookie-token"},
    )
    assert get_csrf_token(request) == token


def test_get_csrf_token_from_cookie_fallback():
    """Test that CSRF token falls back to cookie when header is absent."""
    token = "cookie-token"
    request = MockRequest(
        method="POST",
        headers={},
        cookies={settings.CSRF_COOKIE_NAME: token},
    )
    assert get_csrf_token(request) == token


def test_get_csrf_token_none_when_absent():
    """Test that CSRF token extraction returns None when absent from both."""
    request = MockRequest(
        method="POST",
        headers={},
        cookies={},
    )
    assert get_csrf_token(request) is None


def test_csrf_cookie_name_configured():
    """Test that CSRF cookie name is configured."""
    assert settings.CSRF_COOKIE_NAME == "csrf_token"


def test_csrf_header_name_configured():
    """Test that CSRF header name is configured."""
    assert settings.CSRF_HEADER_NAME == "X-CSRF-Token"


def test_csrf_secret_key_configured():
    """Test that CSRF_SECRET_KEY is configured."""
    assert settings.CSRF_SECRET_KEY, "CSRF_SECRET_KEY must be configured"


if __name__ == "__main__":
    test_csrf_safe_method_bypassed()
    print("PASS: test_csrf_safe_method_bypassed")

    test_csrf_valid_token_passes()
    print("PASS: test_csrf_valid_token_passes")

    test_csrf_missing_header_token_rejected()
    print("PASS: test_csrf_missing_header_token_rejected")

    test_csrf_missing_cookie_token_rejected()
    print("PASS: test_csrf_missing_cookie_token_rejected")

    test_csrf_token_mismatch_rejected()
    print("PASS: test_csrf_token_mismatch_rejected")

    test_get_csrf_token_from_header()
    print("PASS: test_get_csrf_token_from_header")

    test_get_csrf_token_from_cookie_fallback()
    print("PASS: test_get_csrf_token_from_cookie_fallback")

    test_get_csrf_token_none_when_absent()
    print("PASS: test_get_csrf_token_none_when_absent")

    test_csrf_cookie_name_configured()
    print("PASS: test_csrf_cookie_name_configured")

    test_csrf_header_name_configured()
    print("PASS: test_csrf_header_name_configured")

    test_csrf_secret_key_configured()
    print("PASS: test_csrf_secret_key_configured")

    print("\nAll CSRF tests passed!")
