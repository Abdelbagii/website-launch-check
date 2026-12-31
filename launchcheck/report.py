"""Portable client report template."""

from html import escape


def render_report(result: dict) -> str:
    rows = []
    for item in result["findings"]:
        status = item["status"]
        rows.append(f"""<article class="finding {status}">
          <div class="finding-head"><span class="badge">{escape(status.upper())}</span><h2>{escape(item['title'])}</h2></div>
          <p>{escape(item['detail'])}</p>
          {f'<p class="action"><b>Next step:</b> {escape(item["action"])}</p>' if status == 'issue' else ''}
        </article>""")
    failed = [link for link in result["links"] if link["error"] or link["status"] >= 400]
    failures = "".join(f"<li><code>{escape(link['url'])}</code> — {escape(link['error'] or str(link['status']))}</li>" for link in failed)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Website Launch Check — {escape(result['final_url'])}</title>
<style>
*{{box-sizing:border-box}}body{{font:16px/1.55 system-ui,sans-serif;background:#f5f7f4;color:#182b28;margin:0}}.wrap{{max-width:900px;margin:auto;padding:48px 25px}}header{{background:#153a34;color:#fff;border-radius:20px;padding:38px;margin-bottom:24px}}.eyebrow{{font-size:11px;letter-spacing:.18em;font-weight:800;color:#8ce0bc}}h1{{font-size:36px;letter-spacing:-.04em;margin:12px 0}}header p{{color:#c5dbd1;word-break:break-all}}.stats{{display:flex;gap:12px;flex-wrap:wrap;margin:24px 0}}.stat{{background:#fff;border:1px solid #dce6df;border-radius:12px;padding:14px 20px;min-width:150px}}.stat strong{{display:block;font-size:26px}}.stat span{{font-size:12px;color:#62766e}}.finding{{background:#fff;border:1px solid #dce6df;border-radius:12px;padding:20px 23px;margin:12px 0}}.finding.issue{{border-left:5px solid #e58b5c}}.finding.pass{{border-left:5px solid #56b88b}}.finding-head{{display:flex;align-items:center;gap:11px}}h2{{font-size:18px;margin:0}}.badge{{font-size:10px;letter-spacing:.12em;font-weight:900;padding:5px 8px;border-radius:5px;background:#e9f5ed;color:#22845b}}.issue .badge{{background:#fff1e8;color:#b85f2f}}.finding p{{margin:12px 0 0;color:#53665e}}.action{{color:#1b4d3b!important}}li{{margin:7px 0;overflow-wrap:anywhere}}code{{font-size:13px}}footer{{margin-top:40px;border-top:1px solid #dce6df;padding-top:20px;color:#687a72;font-size:12px}}@media print{{body{{background:#fff}}.wrap{{padding:0}}header{{print-color-adjust:exact}}.finding{{break-inside:avoid}}}}
.finding.not_tested{{border-left:5px solid #9aa8a0}}.not_tested .badge{{background:#edf0ed;color:#66776b}}
</style></head><body><div class="wrap"><header><div class="eyebrow">WEBSITE LAUNCH CHECK / TECHNICAL REVIEW</div><h1>Launch readiness report</h1><p>{escape(result['final_url'])}</p><small>Checked {escape(result['checked_at'])}</small></header>
<div class="stats"><div class="stat"><strong>{result['passed']}</strong><span>Checks passed</span></div><div class="stat"><strong>{result['issues']}</strong><span>Items to review</span></div><div class="stat"><strong>{result['not_tested']}</strong><span>Checks not tested</span></div></div>
<h2>Findings</h2>{''.join(rows)}
<h2>Internal links requiring attention</h2>{f'<ul>{failures}</ul>' if failures else '<p>No failures in the links tested.</p>'}
<p>Scope: one page scanned; {len(result['links'])} internal links tested; {result['links_not_checked']} additional internal links and all external links were not tested.</p>
<footer>This automated report is a first pass. Manually review layout, forms, navigation, content, and accessibility before launch. Passing checks do not certify the entire website.</footer>
</div></body></html>"""
