# Final software test report

Generated 2026-12-10T03:15:52Z.

## Unit tests

Command: `py -m pytest pipeline\tests -q`

```
........................................................................ [ 94%]
....                                                                     [100%]
76 passed in 4.18s
```

## Byte-compilation

Command: `py -m py_compile` over every `.py` under `pipeline/`.

Result: exit 0, no diagnostics (empty log).

## Output validation

`pipeline/80_validate_outputs.py` on the latest run: **67 PASS, 0 FAIL, 1 WARN, 0 SKIP**. Log: `D:\Projects\Shoreshift\data\logs\validation_20261210T031549Z.json`.

| status | check | detail |
|---|---|---|
| WARN | aoi_reference_scene_covers_box | partial tile coverage of the search box, AOI itself is covered: S4=0.546 |

A passing test suite proves implementation and output-shape correctness. It does **not** prove scientific validity; that distinction is carried in the final report.
