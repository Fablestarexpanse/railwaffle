# Test results

Append one dated row per milestone run: command, pass/fail counts, notes.


## 2026-11-28, Task 2 (engineering-data registry)

Command: `cd core; uv run pytest tests/data -v`
Result: 9 passed.

Command: `uv run python -c "from railwaffle.data.registry import Registry; print(Registry.load().audit())"`
Output (verbatim):

```
[{'datum_id': 'nmra.s32.n.flangeway', 'kind': 'published_mm_mismatch', 'field': 'max', 'computed_mm': 0.76962, 'published_mm': 0.7684}]
```

Only the known RT-001 discrepancy is reported; no data was edited to silence it.

## 2026-11-28, Task 3 (wheel/track compatibility rules R1-R5)

Command: `cd core; uv run pytest tests/unit -v`
Result: 4 passed (compatibility tests). With the 9 registry tests, 13 in total (`cd core; uv run pytest -q`).

## 2026-11-28, Task 4 (EXP-001 geometry stack)

Result: measurements, method and limitations are in `docs/Experiments/EXP-001-geometry-stack.md`; raw numbers in `docs/Experiments/EXP-001-results.json`. Script: `core/bench/geometry_stack.py`. Feeds D-11.

## 2026-11-28, Task 5 (M0 close)

Command: `cd core; uv run pytest -q`
Result: 13 passed in 0.18s (9 registry tests from Task 2, 4 compatibility tests from Task 3).

Command: `cd core; uv run python scripts/probe_solidcraft_mcp.py`
Result: initialize answered with protocolVersion 2025-06-18 (offered 2026-07-28), serverInfo solidcraft 0.47.0, 23 tools listed.

