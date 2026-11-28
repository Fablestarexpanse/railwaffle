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
