# railwaffle core

Python core package. See the repository root README.

## Manufacturing CLI

After [Windows setup](../docs/INSTALL_WINDOWS.md), run `uv run rw manufacture plan --request plan.json` from `core`. Each command accepts a JSON file or an inline JSON object.

For a 300 mm HO straight with a manual cut at 150 mm, use this `plan.json`.

```json
{
  "params": {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 300},
  "printer": {"id": "db:bambu-lab-a1-mini"},
  "options": {"mode": "manual", "cut_stations_mm": [150]}
}
```

- For `manufacture place`, keep the original fields and add the returned `plan_id` and a flat `placements` array with every part's pose. To edit a previously accepted manual layout, also supply that layout's poses in `previous_placements`.
- For `manufacture export`, keep the original fields, add the accepted `plan_id`, set `formats` to `["stl", "step"]` or either format alone, and supply an absolute `out_dir` inside the RailWaffle project folder. Include the accepted `placements` for a manual layout. The package includes verified part files, `manufacturing.json`, and `ASSEMBLY.md`.
- For `manufacture coupon`, provide `connector`, `printer`, and `out_dir`. A `top_slot` connector requires `tongue_width_mm`, `tongue_length_mm`, `height_mm`, `clearance_mm`, and `provenance`. Set `provenance.kind` to `user_experimental` for trial dimensions.
