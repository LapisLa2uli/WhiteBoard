"""Shared session contracts and strict authenticated-request URL policy.

The running implementation is session.WebSession. Historical Playwright login
code is retained only in archive/original, outside current packages.
"""
from typing import Protocol, Any
from urllib.parse import urljoin, urlsplit


class SessionError(RuntimeError):
    pass


class AuthExpiredError(SessionError):
    """The school session is no longer authenticated."""


SESSION_EXPIRED_MESSAGE = "Your Blackboard session expired. Sign in again to refresh."


class ApiRequestError(Exception):
    def __init__(self, status: int, path: str, detail: str = ""):
        self.status, self.path = status, path
        super().__init__(f"HTTP {status} for {path}" + (f" ({detail})" if detail else ""))


def is_auth_error(message):
    if getattr(message, 'status', None) in (401, 403):
        return True
    text = str(message or '').lower()
    return any(value in text for value in ('http 401','http 403','unauthorized','session expired'))


def same_site(base_url: str, target: str) -> bool:
    """Authenticated API calls require the exact HTTPS origin, never subdomains."""
    try:
        base, url = urlsplit(base_url), urlsplit(target)
        if any(ord(c) < 32 or ord(c) == 127 for c in target) or chr(92) in target:
            return False
        return (base.scheme == url.scheme == 'https' and bool(url.hostname)
                and not url.username and not url.password
                and base.hostname == url.hostname and (base.port or 443) == (url.port or 443))
    except ValueError:
        return False


def resolve_url(base_url: str, target: str) -> str:
    return urljoin(base_url.rstrip('/') + '/', target)


class BlackboardSession(Protocol):
    """Structural interface used by crawler annotations; no alternate login engine."""
    base_url: str
    def get_json(self, path: str) -> Any: ...
    def get_json_many(self, paths: list[str]) -> list[dict]: ...
    def get_html_documents(self, urls: list[str]) -> list[dict]: ...
