"""Focused, read-only website launch checks."""

from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
import ipaddress
import socket
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse, urldefrag
from urllib.request import Request, build_opener, HTTPRedirectHandler


USER_AGENT = "WebsiteLaunchCheck/0.1 (+local website audit)"
MAX_BODY = 2_000_000


class AuditError(Exception):
    """A target URL cannot be checked."""


def validate_url(url: str) -> str:
    value = url.strip()
    try:
        parsed = urlparse(value)
        port = parsed.port
    except ValueError as exc:
        raise AuditError("Enter a valid public website URL.") from exc
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise AuditError("Enter a full public http:// or https:// URL without credentials.")
    if port and port not in {80, 443}:
        raise AuditError("Only standard web ports (80 and 443) are supported.")
    host = parsed.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith(".localhost"):
        raise AuditError("Local and private addresses cannot be checked.")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)}
    except OSError as exc:
        raise AuditError(f"Could not resolve website: {exc}") from exc
    if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
        raise AuditError("Local and private addresses cannot be checked.")
    return value


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        validate_url(newurl)
        return super().redirect_request(request, fp, code, msg, headers, newurl)


@dataclass
class FetchResult:
    url: str
    status: int
    content_type: str
    body: bytes


def fetch(url: str, *, read_body: bool = True) -> FetchResult:
    validate_url(url)
    opener = build_opener(SafeRedirect())
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with opener.open(request, timeout=8) as response:
            body = response.read(MAX_BODY + 1) if read_body else b""
            if len(body) > MAX_BODY:
                raise AuditError("Page is larger than the 2 MB scan limit.")
            return FetchResult(response.url, response.status, response.headers.get_content_type(), body)
    except HTTPError as exc:
        return FetchResult(exc.url, exc.code, exc.headers.get_content_type(), b"")
    except (URLError, TimeoutError, OSError) as exc:
        raise AuditError(str(exc)) from exc


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self._in_title = False
        self.h1 = []
        self._in_h1 = False
        self.description = ""
        self.viewport = False
        self.lang = ""
        self.images = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "html":
            self.lang = attrs.get("lang", "")
        elif tag == "title":
            self._in_title = True
        elif tag == "h1":
            self._in_h1 = True
            self.h1.append("")
        elif tag == "meta":
            key = (attrs.get("name") or "").lower()
            if key == "description":
                self.description = (attrs.get("content") or "").strip()
            elif key == "viewport":
                self.viewport = "width=device-width" in (attrs.get("content") or "").lower()
        elif tag == "img":
            self.images.append({"src": attrs.get("src", ""), "alt": attrs.get("alt")})
        elif tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag == "h1":
            self._in_h1 = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_h1 and self.h1:
            self.h1[-1] += data


def _finding(code, status, title, detail, action, priority="medium") -> dict:
    return {"code": code, "status": status, "title": title, "detail": detail, "action": action, "priority": priority}


def audit(url: str, *, fetcher=fetch, max_links: int = 15) -> dict:
    if max_links < 0 or max_links > 50:
        raise ValueError("max_links must be between 0 and 50")
    response = fetcher(url)
    if response.status >= 400:
        raise AuditError(f"The page returned HTTP {response.status}.")
    if response.content_type != "text/html":
        raise AuditError("The URL did not return an HTML page.")
    page = PageParser()
    page.feed(response.body.decode("utf-8", "replace"))
    base = response.url
    findings = []

    def check(code, passed, title, detail, action, priority="medium"):
        findings.append(_finding(code, "pass" if passed else "issue", title, detail, action, priority))

    def not_tested(code, title, detail):
        findings.append(_finding(code, "not_tested", title, detail, "", "low"))

    title = page.title.strip()
    check("title", bool(title), "Page title", title or "No page title found.", "Add a concise, descriptive <title> for this page.", "high")
    check("description", bool(page.description), "Meta description", page.description or "No meta description found.", "Add a short summary that describes this page.")
    headings = [heading.strip() for heading in page.h1 if heading.strip()]
    check("h1", len(headings) == 1, "Primary heading", f"Found {len(headings)} H1 headings.", "Use one clear H1 that describes the page.")
    check("viewport", page.viewport, "Mobile viewport", "Responsive viewport found." if page.viewport else "Responsive viewport not found.", "Add a viewport meta tag with width=device-width.", "high")
    check("language", bool(page.lang.strip()), "Document language", f"Language: {page.lang}" if page.lang else "HTML language not set.", "Set the lang attribute on the <html> element.")
    missing_alt = [image["src"] or "[unnamed image]" for image in page.images if image["alt"] is None]
    if page.images:
        check("image_alt", not missing_alt, "Image descriptions", f"{len(missing_alt)} of {len(page.images)} images lack an alt attribute.", "Add meaningful alt text, or alt=\"\" for decorative images.", "high")
    else:
        not_tested("image_alt", "Image descriptions", "No images were found on this page.")
    check("https", urlparse(base).scheme == "https", "HTTPS", "Page uses HTTPS." if base.startswith("https:") else "Page uses HTTP.", "Serve the website over HTTPS.", "high")

    origin_host = urlparse(base).hostname
    internal = []
    external_count = 0
    seen = set()
    for href in page.links:
        absolute = urldefrag(urljoin(base, href))[0]
        if absolute == urldefrag(base)[0]:
            continue
        parsed = urlparse(absolute)
        if parsed.scheme not in {"http", "https"}:
            continue
        if parsed.hostname != origin_host:
            external_count += 1
            continue
        if absolute not in seen:
            seen.add(absolute)
            internal.append(absolute)
    checked = []
    for link in internal[:max_links]:
        try:
            result = fetcher(link, read_body=False)
            checked.append({"url": link, "status": result.status, "error": ""})
        except AuditError as exc:
            checked.append({"url": link, "status": None, "error": str(exc)})
    broken = [item for item in checked if item["error"] or item["status"] >= 400]
    if checked:
        check("links", not broken, "Internal links", f"Checked {len(checked)} of {len(internal)} unique internal links; {len(broken)} failed.", "Fix or remove broken internal links, then retest.", "high")
    else:
        not_tested("links", "Internal links", "No internal page links were tested.")

    issues = sum(item["status"] == "issue" for item in findings)
    passed = sum(item["status"] == "pass" for item in findings)
    untested = sum(item["status"] == "not_tested" for item in findings)
    return {
        "url": url,
        "final_url": base,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "passed": passed,
        "issues": issues,
        "not_tested": untested,
        "pages_scanned": 1,
        "findings": findings,
        "links": checked,
        "external_links_found": external_count,
        "links_not_checked": max(0, len(internal) - len(checked)),
    }
