import unittest

from launchcheck.audit import AuditError, FetchResult, audit, validate_url
from launchcheck.report import render_report


PAGE = b'''<!doctype html><html lang="en"><head><title>Example Site</title>
<meta name="description" content="A helpful homepage">
<meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body><h1>Welcome</h1><img src="logo.png" alt="Example logo">
<a href="/about">About</a><a href="/missing">Missing</a>
<a href="https://other.example/path">Outside</a></body></html>'''


def fake_fetch(url, *, read_body=True):
    if url.endswith("/missing"):
        return FetchResult(url, 404, "text/html", b"")
    return FetchResult(url, 200, "text/html", PAGE if read_body else b"")


class AuditTests(unittest.TestCase):
    def test_finds_broken_internal_link(self):
        result = audit("https://example.com", fetcher=fake_fetch)
        self.assertEqual(result["issues"], 1)
        self.assertEqual(result["passed"], 7)
        self.assertEqual(result["external_links_found"], 1)
        self.assertEqual([link["status"] for link in result["links"]], [200, 404])
        self.assertIn("https://example.com/missing", render_report(result))

    def test_missing_page_basics(self):
        def sparse(url, *, read_body=True):
            return FetchResult(url, 200, "text/html", b'<html><body><img src="x"></body></html>')
        result = audit("http://example.com", fetcher=sparse)
        self.assertEqual(result["issues"], 7)
        self.assertEqual(result["not_tested"], 1)
        self.assertEqual(result["passed"], 0)

    def test_rejects_local_addresses_and_bad_scheme(self):
        for url in ("file:///etc/passwd", "http://localhost", "http://127.0.0.1", "http://192.168.1.2"):
            with self.subTest(url=url), self.assertRaises(AuditError):
                validate_url(url)

    def test_report_escapes_site_content(self):
        def hostile(url, *, read_body=True):
            return FetchResult(url, 200, "text/html", b'<html><head><title>&lt;script&gt;alert(1)&lt;/script&gt;</title></head><body></body></html>')
        result = audit("https://example.com", fetcher=hostile)
        html = render_report(result)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_in_page_anchor_is_not_counted_as_page_link(self):
        def anchor_page(url, *, read_body=True):
            body = b'<html><head><title>Home</title></head><body><a href="#about">About</a></body></html>'
            return FetchResult(url, 200, "text/html", body)
        result = audit("https://example.com/", fetcher=anchor_page)
        self.assertEqual(result["links"], [])
        self.assertEqual(next(item for item in result["findings"] if item["code"] == "links")["status"], "not_tested")


if __name__ == "__main__":
    unittest.main()
