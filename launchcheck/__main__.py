"""CLI entry point."""

import argparse
import json
from pathlib import Path

from .audit import AuditError, audit
from .report import render_report
from .server import serve


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a public website before launch.")
    commands = parser.add_subparsers(dest="command", required=True)
    web = commands.add_parser("serve", help="start the local web app")
    web.add_argument("--port", type=int, default=8766)
    scan = commands.add_parser("scan", help="audit a URL and write a report")
    scan.add_argument("url")
    scan.add_argument("--output", type=Path, help="HTML report path")
    scan.add_argument("--json", type=Path, help="JSON report path")
    scan.add_argument("--max-links", type=int, default=15)
    args = parser.parse_args(argv)
    if args.command == "serve":
        if not 1 <= args.port <= 65535:
            parser.error("port must be 1-65535")
        serve(args.port)
        return 0
    if not args.output and not args.json:
        parser.error("scan requires --output or --json")
    try:
        result = audit(args.url, max_links=args.max_links)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(render_report(result), encoding="utf-8")
            print(f"Wrote {args.output}")
        if args.json:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            print(f"Wrote {args.json}")
    except (AuditError, OSError, ValueError) as exc:
        parser.exit(1, f"launchcheck: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
