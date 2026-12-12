"""Audit the live OpenAPI schema for unauthenticated data routes.

Uses the same OpenAPI document FastAPI generates at runtime, so router-level
dependencies are reflected exactly as clients see them.

Usage:
    py scripts/export_openapi.py          # refresh docs/api/openapi.json
    py scripts/audit_api_auth.py          # audit that file
"""
from __future__ import annotations

import json
import pathlib
import sys

SPEC = pathlib.Path("docs/api/openapi.json")
PUBLIC = {("POST", "/api/v1/auth/login"), ("GET", "/health")}


def main() -> int:
    doc = json.loads(SPEC.read_text(encoding="utf-8"))
    paths = doc.get("paths", {})
    operations = 0
    missing: list[str] = []
    for path, methods in paths.items():
        for method, op in methods.items():
            if method not in ("get", "post", "put", "patch", "delete"):
                continue
            operations += 1
            key = (method.upper(), path)
            if key in PUBLIC:
                continue
            if not op.get("security"):
                missing.append(f"{method.upper()} {path}")

    print(f"document: {SPEC}")
    print(f"paths: {len(paths)}  operations: {operations}")
    print(f"security schemes: {', '.join(doc.get('components', {}).get('securitySchemes', {})) or 'none'}")
    print(f"non-public operations without security: {len(missing)}")
    for item in missing:
        print("  " + item)
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
