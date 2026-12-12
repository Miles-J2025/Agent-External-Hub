"""Small, read-only GitHub client shared by the hub tools (Python 3.10+)."""

import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
REPO = re.compile(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_][a-zA-Z0-9._-]*")
SHA = re.compile(r"[0-9a-f]{40}")
TASK = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
JSON_LIMIT = 32 * 1024 * 1024


class HubError(Exception):
    """Safe to display. Never include local paths, URLs with secrets or error bodies."""


def require(condition, message):
    if not condition:
        raise HubError(message)


def _unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def decode(raw):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    except (ValueError, RecursionError) as exc:
        raise HubError("invalid UTF-8 JSON") from exc


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(url, *, token=None, accept="application/vnd.github+json", asset=False):
    """GET only. The sole redirect exception is an anonymous release download."""
    headers = {"User-Agent": "hub-ops-read-only", "Accept": accept}
    if token:
        require(url.startswith(API + "/") and not asset, "unsafe token destination")
        headers["Authorization"] = "Bearer " + token
    try:
        return urllib.request.build_opener(NoRedirect).open(
            urllib.request.Request(url, headers=headers, method="GET"), timeout=30
        )
    except urllib.error.HTTPError as err:
        with err:
            if asset and err.code == 302:
                dest = err.headers.get("Location", "")
                parts = urllib.parse.urlsplit(dest)
                require(
                    parts.scheme == "https"
                    and parts.netloc
                    in {"release-assets.githubusercontent.com", "objects.githubusercontent.com"},
                    "untrusted release redirect",
                )
                return request(dest, accept=accept)
            if err.code in (403, 429):
                retry = err.headers.get("Retry-After", "")
                reset = err.headers.get("X-RateLimit-Reset", "")
                delay = int(retry) if retry.isdecimal() else 60
                if err.headers.get("X-RateLimit-Remaining") == "0" and reset.isdecimal():
                    delay = max(delay, int(reset) - int(time.time()) + 1)
                raise HubError(f"HTTP {err.code}: check access/rate limit; retry after >= {delay}s") from None
            raise HubError(f"HTTP {err.code}: GET failed") from None
    except (OSError, http.client.HTTPException):
        raise HubError("network failure during GET") from None


class GitHub:
    def __init__(self, repo, token=None):
        require(REPO.fullmatch(repo), "expected owner/repo")
        self.repo = repo
        self.base = f"{API}/repos/{repo}/"
        self.token = token

    def page(self, url):
        require(url.startswith(API + "/"), "unsafe pagination URL")
        with request(url, token=self.token) as response:
            raw = response.read(JSON_LIMIT + 1)
            require(response.status == 200 and len(raw) <= JSON_LIMIT, "bad or oversized page")
            size = response.headers.get("Content-Length")
            require(size is None or size == str(len(raw)), "incomplete page")
            link = response.headers.get("Link", "")
            match = re.search(r'<([^>]+)>\s*;\s*rel\s*=\s*(?:"next"|next\b)', link, re.I)
            require(match or not re.search(r'rel\s*=\s*"?next\b', link, re.I), "bad pagination link")
            return decode(raw), match[1] if match else None

    def get(self, path):
        data, _ = self.page(self.base + path)
        require(isinstance(data, dict), "expected a GitHub object")
        return data

    def items(self, path, **params):
        url = self.base + path + "?" + urllib.parse.urlencode(dict(params, per_page=100))
        seen = set()
        while url:
            require(url not in seen, "pagination loop")
            seen.add(url)
            rows, url = self.page(url)
            require(isinstance(rows, list), "expected a GitHub list")
            yield from rows
