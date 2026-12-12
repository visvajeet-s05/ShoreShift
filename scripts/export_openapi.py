"""Download the live OpenAPI schema to docs/api/openapi.json.

Run against a running API:
    py scripts/export_openapi.py --base http://127.0.0.1:8001
"""
from __future__ import annotations

import argparse
import json
import pathlib

import requests


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8001")
    args = ap.parse_args()

    res = requests.get(args.base.rstrip("/") + "/openapi.json", timeout=60)
    res.raise_for_status()
    doc = res.json()

    dest = pathlib.Path("docs/api/openapi.json")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {dest} ({len(doc.get('paths', {}))} paths, {len(doc.get('components', {}).get('schemas', {}))} schemas)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
