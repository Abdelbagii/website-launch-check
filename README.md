# Website Launch Check

A local web app and CLI for checking a public website before launch. It tests practical basics—page titles, descriptions, headings, image descriptions, mobile viewport, HTTPS, and internal links—and turns findings into a client-ready HTML report.

This is a **first-pass technical check**, not a certification or a complete accessibility, security, SEO, or design review. A human should review the report before sharing it with a client.

## Run the app

Requires Python 3.10 or newer. No third-party packages.

```powershell
python -m launchcheck serve
```

Open <http://127.0.0.1:8766>, enter a public website URL, and run the check. The app binds only to your computer. It does not store submitted URLs or reports.

## Create a report from the CLI

```powershell
python -m launchcheck scan https://example.com --output reports/example.html
python -m launchcheck scan https://example.com --json reports/example.json
```

The check visits the submitted page and tests up to 15 same-site links. Each request has a timeout. External links are counted but not tested. Private/local addresses are rejected. The tool has no credentials or login flow, so it cannot inspect pages behind authentication.

The server is designed for local use. Do not expose it directly to the public internet without a separate security review, request limits, and a job queue.

## Service workflow

Use the automatic report as the opening pass of a website launch review:

1. Run the check and confirm the automated findings.
2. Manually review mobile layouts, forms, keyboard use, checkout or booking flows, and copy.
3. Share the HTML report with prioritized fixes and an agreed retest date.

The app includes a service page at `/service` with a plain-language scope you can adapt for clients. Do not represent the automated score as a guarantee of compliance or search ranking.

## Tests

```powershell
python -m unittest discover -s tests -v
```

## Project layout

- `launchcheck/audit.py` — URL fetcher, HTML parser, and audit rules
- `launchcheck/report.py` — portable HTML report generation
- `launchcheck/server.py` — loopback web app
- `launchcheck/static/` — web UI and service page
- `tests/` — deterministic checks with fake network responses
