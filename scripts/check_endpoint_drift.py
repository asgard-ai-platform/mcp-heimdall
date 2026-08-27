#!/usr/bin/env python3
"""Check this server's endpoint map against an OpenAPI/Swagger document.

The tool definitions in `src/mcp_heimdall/config/settings.py` are hand-written.
Nothing stops the Heimdall API from moving or retiring a path that a tool still
points at, and because every tool is a plain `GET` the failure shows up as a
runtime 404 in someone else's MCP client rather than as a test failure here.

This script is the cheap detector for that. It is deliberately *opt-in*: the
Heimdall API specification is not public, so the document has to be supplied by
whoever runs the check. It is therefore not wired into public CI — run it when
bumping a release, or from an internal pipeline that already has the spec.

    python3 scripts/check_endpoint_drift.py --openapi /path/to/swagger.json

The check is one-directional. Every path in the endpoint map must exist in the
spec and must declare `get`; the reverse is not an error, because the tool
surface is an intentional read-only subset of the API.

Exits 0 when every endpoint resolves, 1 on drift, 2 on a usage problem.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from urllib.parse import urlsplit

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "src"))

PARAM = re.compile(r"\{[^}]*\}")


def normalize(path: str) -> str:
    """Collapse path parameter names so `/x/{a}` and `/x/{b}` compare equal."""
    return PARAM.sub("{}", path.rstrip("/") or "/")


def spec_prefix(spec: dict) -> str:
    """Return the path prefix the spec's paths are relative to."""
    base_path = spec.get("basePath")
    if base_path:
        return base_path.rstrip("/")
    servers = spec.get("servers") or []
    if servers and isinstance(servers[0], dict):
        return urlsplit(servers[0].get("url", "")).path.rstrip("/")
    return ""


def index_spec(spec: dict) -> dict[str, tuple[str, list[str]]]:
    """Map normalized path -> (original path, declared HTTP methods)."""
    methods = ("get", "put", "post", "delete", "patch", "head", "options")
    prefix = spec_prefix(spec)
    index: dict[str, tuple[str, list[str]]] = {}
    for path, operations in (spec.get("paths") or {}).items():
        if not isinstance(operations, dict):
            continue
        full = f"{prefix}{path}"
        verbs = sorted(m.upper() for m in operations if m.lower() in methods)
        index[normalize(full)] = (full, verbs)
    return index


def check(endpoints: dict[str, str], spec: dict) -> list[dict]:
    index = index_spec(spec)
    findings: list[dict] = []
    for key, path in sorted(endpoints.items()):
        entry = index.get(normalize(path))
        if entry is None:
            findings.append({"tool": key, "path": path, "status": "MISSING"})
            continue
        spec_path, verbs = entry
        if "GET" not in verbs:
            findings.append(
                {"tool": key, "path": path, "status": "NO_GET", "methods": verbs}
            )
            continue
        if spec_path != path:
            findings.append(
                {
                    "tool": key,
                    "path": path,
                    "status": "PARAM_NAME",
                    "spec_path": spec_path,
                }
            )
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check the endpoint map against an OpenAPI/Swagger document."
    )
    parser.add_argument(
        "--openapi",
        required=True,
        metavar="PATH",
        help="path to an OpenAPI 3 or Swagger 2 JSON document for the Heimdall API",
    )
    parser.add_argument(
        "--json", action="store_true", help="emit findings as JSON instead of text"
    )
    args = parser.parse_args()

    try:
        with open(args.openapi, encoding="utf-8") as handle:
            spec = json.load(handle)
    except OSError as exc:
        print(f"error: cannot read {args.openapi}: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"error: {args.openapi} is not valid JSON: {exc}", file=sys.stderr)
        return 2

    if not isinstance(spec, dict) or not spec.get("paths"):
        print(f"error: {args.openapi} has no 'paths' object", file=sys.stderr)
        return 2

    from mcp_heimdall.config.settings import ENDPOINTS

    findings = check(ENDPOINTS, spec)
    drifted = [f for f in findings if f["status"] in ("MISSING", "NO_GET")]
    renamed = [f for f in findings if f["status"] == "PARAM_NAME"]

    if args.json:
        print(
            json.dumps(
                {
                    "checked": len(ENDPOINTS),
                    "drifted": drifted,
                    "param_name_only": renamed,
                },
                indent=2,
            )
        )
        return 1 if drifted else 0

    print(f"checked {len(ENDPOINTS)} endpoints against {args.openapi}")
    for finding in drifted:
        if finding["status"] == "MISSING":
            print(f"  DRIFT   {finding['tool']}: {finding['path']} not in spec")
        else:
            methods = ", ".join(finding["methods"]) or "none"
            print(
                f"  DRIFT   {finding['tool']}: {finding['path']} declares no GET "
                f"(has: {methods})"
            )
    for finding in renamed:
        print(
            f"  note    {finding['tool']}: spec names the parameter differently "
            f"({finding['spec_path']}) — same URL, no action needed"
        )
    if drifted:
        print(f"\n{len(drifted)} endpoint(s) drifted")
        return 1
    print("\nno drift")
    return 0


if __name__ == "__main__":
    sys.exit(main())
