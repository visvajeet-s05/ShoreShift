import json
import sys
import time
import urllib.error

sys.path.insert(0, ".")

from pipeline.shoreline import core

bbox = (78.603253, 9.142208, 78.666721, 9.184484)
body = {
    "collections": ["sentinel-2-l2a"],
    "bbox": list(bbox),
    "datetime": "2020-01-01T00:00:00Z/2025-12-31T23:59:59Z",
    "limit": 500,
    "query": {"eo:cloud_cover": {"lt": 30.0}},
}
for i in range(3):
    t = time.time()
    try:
        r = core.http_json(f"{core.EARTH_SEARCH}/search", body, attempts=1)
        print(i, "ok", len(r.get("features", [])), "next", bool(r.get("links")), round(time.time() - t, 1))
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:300]
        print(i, "HTTP", exc.code, detail, round(time.time() - t, 1))
    except Exception as exc:
        print(i, "ERR", type(exc).__name__, exc, round(time.time() - t, 1))
    time.sleep(3)
