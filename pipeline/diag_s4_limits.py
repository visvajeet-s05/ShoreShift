import sys
import time

sys.path.insert(0, ".")

from pipeline.shoreline import core

bbox = (78.603253, 9.142208, 78.666721, 9.184484)
for lim in (50, 100, 200, 300, 400, 500):
    body = {
        "collections": ["sentinel-2-l2a"],
        "bbox": list(bbox),
        "datetime": "2020-01-01T00:00:00Z/2025-12-31T23:59:59Z",
        "limit": lim,
        "query": {"eo:cloud_cover": {"lt": 30.0}},
    }
    try:
        r = core.http_json(f"{core.EARTH_SEARCH}/search", body, attempts=1)
        print(lim, "ok", len(r.get("features", [])))
    except Exception as exc:
        print(lim, "ERR", type(exc).__name__, exc)
    time.sleep(2)
