"""Check the local ShoreShift R API health endpoint with Python's stdlib."""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request


def main() -> int:
    base = os.environ.get("R_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    url = f"{base}/health"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with opener.open(request, timeout=10) as response:
            payload = json.load(response)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"R API health check failed at {url}: {exc}", file=sys.stderr)
        return 1

    if payload.get("ok") is not True or payload.get("status") != "healthy":
        print(json.dumps(payload, indent=2), file=sys.stderr)
        return 1

    provenance = payload.get("provenance") or {}
    print(f"Healthy: {payload.get('service')} at {url}")
    print(f"R: {provenance.get('r_version', 'unknown')}")
    for name, version in (provenance.get("packages") or {}).items():
        print(f"{name}: {version or 'missing'}")
    pipelines = payload.get("external_pipelines") or {}
    for name, state in pipelines.items():
        print(f"{name}: {state}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
