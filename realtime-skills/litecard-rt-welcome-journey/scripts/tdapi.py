"""Shared helpers for the Litecard welcome-flow scripts: fixed per-site hosts, input validation, HTTP calls, errors.

Security model (why the URLs can't be steered elsewhere):
- Every TD host comes from the fixed SITES map below, selected by a validated site name. No host is taken from user input.
- Path parts (ids, database/table names) are validated against strict patterns before they are put into a path.
- The only external URL is the Litecard Inbound Listener. It must be https and its host must be in LITECARD_HOSTS.
- Redirects are never followed (a 3xx is an error), so a bearer token can't be forwarded to another host.
- Right before sending, the final URL is re-parsed: it must be https and its host must equal the fixed SITES host.
- Failures raise SetupError (no `assert`: asserts disappear under `python -O`).
"""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

SITES = {
    "us01": {"td": "https://api.treasuredata.com", "cdp": "https://api-cdp.treasuredata.com",
             "engage": "https://engage-api.us01.treasuredata.com", "delivery": "https://delivery-api.us01.treasuredata.com",
             "postback": "https://us01.records.in.treasuredata.com", "p13n": "https://us01.p13n.in.treasuredata.com"},
    "ap01": {"td": "https://api.treasuredata.co.jp", "cdp": "https://api-cdp.treasuredata.co.jp",
             "engage": "https://engage-api.treasuredata.co.jp", "delivery": "https://delivery-api.treasuredata.co.jp",
             "postback": "https://ap01.records.in.treasuredata.com", "p13n": "https://ap01.p13n.in.treasuredata.com"},
}
# Litecard API hosts allowed for the push URL. Extend via env LITECARD_HOSTS (comma list) only with a confirmed Litecard host.
LITECARD_HOSTS = {"bff-api.litecard.io", "bff-api.demo.litecard.io"} | {
    h.strip() for h in os.environ.get("LITECARD_HOSTS", "").split(",") if h.strip()}

PATTERNS = {
    "numeric id": r"[1-9][0-9]{0,18}",
    "uuid": r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
    "name": r"[a-z0-9_]{1,128}",             # TD database / table / column names
    "attribute": r"[A-Za-z_][A-Za-z0-9_]{0,127}",
    "account": r"[1-9][0-9]{0,9}",
}


ALLOWED_HOSTS = {urllib.parse.urlparse(u).hostname for s in SITES.values() for u in s.values()}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401 - urllib hook
        return None  # refuse every redirect; urllib then raises HTTPError with the 3xx status


_OPENER = urllib.request.build_opener(_NoRedirect)


class SetupError(SystemExit):
    """Raised for every validation or API failure; exits non-zero with a readable message."""


def check(value, kind, label):
    v = str(value if value is not None else "").strip()
    if not re.fullmatch(PATTERNS[kind], v):
        raise SetupError(f"{label}: {v!r} is not a valid {kind}")
    return v


def site(name):
    if name not in SITES:
        raise SetupError(f"SITE must be one of {sorted(SITES)} (got {name!r}); other regions are not supported yet")
    return SITES[name]


def listener_url(url):
    p = urllib.parse.urlparse(str(url or ""))
    if p.scheme != "https" or p.hostname not in LITECARD_HOSTS or not p.path.startswith(
            "/api/v1/external/callback/LC_INBOUND_LISTENER/"):
        raise SetupError(f"listener_url must be an https Litecard Inbound Listener URL on {sorted(LITECARD_HOSTS)}")
    return url


def token():
    path = os.environ.get("TDX_ACCESS_TOKEN_FILE")
    if not path or not os.path.isfile(path):
        raise SetupError("TDX_ACCESS_TOKEN_FILE is not set: run inside Treasure Work (tdx OAuth session) or set it to a "
                         "file holding a TD OAuth access token")
    return open(path).read().strip()


def request(base, path, method="GET", body=None, form=None, headers=None, auth=True, timeout=60, ok_codes=None):
    """base: a value from SITES[...] (never user input). Returns (status, parsed JSON or text). Raises on failure
    unless ok_codes says the status is acceptable."""
    if base not in {u for s in SITES.values() for u in s.values()}:
        raise SetupError("internal: base URL not in SITES")
    if not path.startswith("/"):
        raise SetupError("internal: path must start with /")
    data, hdrs = None, dict(headers or {})
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode()
        hdrs.setdefault("Content-Type", "application/vnd.treasuredata.v1+json")
    elif form is not None:
        data = urllib.parse.urlencode(form).encode()
    if auth:
        hdrs["Authorization"] = "Bearer " + token()
    url = base + path
    parsed_url = urllib.parse.urlparse(url)
    if (parsed_url.scheme != "https" or parsed_url.hostname not in ALLOWED_HOSTS
            or parsed_url.hostname != urllib.parse.urlparse(base).hostname or parsed_url.username or parsed_url.port):
        raise SetupError(f"internal: refusing request to {parsed_url.scheme}://{parsed_url.hostname} (not a fixed TD host)")
    req = urllib.request.Request(url, method=method, data=data, headers=hdrs)
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            raw = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read(), e.code
    except urllib.error.URLError as e:
        raise SetupError(f"{method} {path}: network error {e.reason}")
    text = raw.decode(errors="replace")
    try:
        parsed = json.loads(text) if text else {}
    except ValueError:
        parsed = text
    if status >= 300 and not (ok_codes and status in ok_codes):
        raise SetupError(f"{method} {path} -> {status} {text[:1200]}")
    return status, parsed
