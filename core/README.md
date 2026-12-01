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

## Commercial track measurements

`rw commercial record --request measurement.json` saves an observation. Use `rw commercial list` to reopen all observations from the same `RW_PROJECT_ROOT`. The RPC counterparts are `commercial.record` and `commercial.list`.

```json
{
  "manufacturer": "Example fixture maker",
  "family": "Bench sample",
  "component": "Straight 100",
  "scale_id": "nmra-ho",
  "source": "Example caliper readings",
  "uncertainty_mm": 0.03,
  "dimensions": { "gauge_mm": 16.53, "rail_height_mm": 2.1 }
}
```

Gauge is required. Additional dimension fields can be omitted if they were unavailable. Include `uncertainty_deg` with `turnout_angle_deg`. The project catalog stores each distinct observation and returns the same ID on retry. The example uses synthetic measurements.

`rw commercial adapter-export --request adapter.json` or `commercial.adapter_export` accepts `start_profile_id`, `end_profile_id`, `formats`, and a project-local `out_dir`. Optional fields include `printer`, `length_mm`, `max_grade_percent`, `seat_clearance_mm`, `joiner_relief_mm` and `joiner_depth_mm`. Both profiles need `gauge_mm`, `rail_height_mm`, `rail_head_width_mm`, `rail_foot_width_mm` and `connection_height_mm` measured vertically from the common bench plane to the rail top. The receipt records both profiles, the shared rail dimensions, and the end datums. Assemblies use continuous metal rails and separate rail joiners.

## Experimental turnout base

Run `uv run rw turnout generate --request turnout.json` to get the geometry, or call `turnout.generate` over RPC. Pass a named `scale_id`, `hand` of `left` or `right`, and a `frog_number` from 4 to 12. The preview uses a circular closure and a straight branch through the theoretical frog. It follows the NMRA frog-angle convention and uses an experimental lead. [NMRA TN-12, equations I-1 and I-2](https://www.nmra.org/sites/default/files/standards/sandrp/General/TN/tn-12_2015.03.05.pdf)

For `uv run rw turnout export --request turnout.json` or `turnout.export` over RPC, also pass `formats` and an absolute project-local `out_dir`. An optional `printer` checks fit of the whole part. Each package contains the selected CAD files, assembly notes, and a full-size gauge-line SVG.

Use `uv run rw turnout frog-export --request turnout.json` or `turnout.frog_export` to export the test coupon for `nmra-ho` or `nmra-n`. You can add `flangeway_mm` and `depth_mm`. The June 2026 reference targets for F1 are 1.2192 mm in HO and 0.7112 mm in N. The default depths are 0.8 and 0.6 mm respectively. [NMRA S-3.2, sections 2.8.1 and 2.10.1](https://www.nmra.org/sites/default/files/standards/sandrp/Mech/S/s-3.2_track_standard_scale.pdf)

Pass `"guarded": true` to add flared guard rails and straight stock rails. The solver accepts only combinations where check gauge C, span S = C − F1, and stock flangeway F2 = G − C all fit the reference ranges. The guarded N default is 0.75 mm for F1. The optional `geometry.guards` manifest entry records the nominal dimensions and the extents of the parallel and flared faces.

`rw turnout integrated-generate --request turnout.json` previews the integrated prototype and `rw turnout integrated-export --request turnout.json` exports it. Both accept the ordinary turnout inputs and an optional `flangeway_mm`. Export also accepts `formats`, project-local `out_dir` and optional `printer`. The RPC counterparts are `turnout.integrated_generate` and `turnout.integrated_export`. The deck stays at tie-top height and the printed railheads reach the selected scale's default metal rail height. Use the integrated package's own guide when laying the remaining rails.

## Printable grade supports

Use `rw manufacture grade-supports --request grade-supports.json` or the `manufacturing.grade_supports` RPC. The request selects a straight, sets the rail heights along the direction from `start_end`, and gives the benchwork elevation in the same reference system.

```json
{
  "params": {"kind": "straight", "scale_id": "nmra-ho", "length_mm": 120},
  "printer": {"id": "db:bambu-lab-a1-mini"},
  "start_end": "A",
  "start_mm": 10,
  "end_mm": 12.4,
  "bench_mm": 0,
  "count": 3,
  "run_mm": 12,
  "formats": ["stl", "step"],
  "out_dir": "C:\\path\\to\\project\\grade-supports"
}
```

`run_mm` measures the horizontal footprint of each support on a straight. For circular curves, specify `kind: "curve"`, `radius_mm`, and `angle_deg` in `params`. The support length then follows the flat arc centerline. The curve package uses benchwork coordinates with +X along the horizontal chord from the chosen start end and +Y to the left. `curve_mount` records the installed end grades, grade range, and maximum rail cross-level. See `ASSEMBLY.md` for placement. Omit `printer` for files without a bed-fit check.

## Printable vertical transitions

Use `rw manufacture vertical-transition --request transition.json` or `manufacturing.vertical_transition`. Supply a straight hybrid design as `params`, the horizontal `length_mm`, the `rail_start_mm` and `benchwork_mm` heights in the same datum, and `start_grade_percent` and `end_grade_percent` in the route's travel direction. Set `station_mm` to the start of the replacement span in the layout, or omit it for station zero. Supply `formats` and a project-local `out_dir`. The optional `printer` checks bed fit.

The export preserves cross-track gauge and uses the named rail height as a vertical offset above the seats. It relieves the plastic end faces where adjoining tilted straights would intrude, with the original rail-reference stations kept in the manifest. Printed rails, skewed ties, mounting holes and end joiners are refused in this prototype.

## Calibration results

Export a calibration kit from the Workshop or with `uv run rw calibration --scale nmra-ho --out <project-folder>`. Follow its `PRINT_AND_TEST.md`. Copy `MEASUREMENTS_TEMPLATE.json` to `MEASUREMENTS.json` and keep it with the original `kit.json` inside the project.

Record the printer, nozzle diameter in mm, material and date in `YYYY-MM-DD` format. Keep the worksheet's flat orientation and kit ID. Enter the seat, gauge, or curve observations you made. Use `null` for unmeasured entries and `false` for an observed failure. Curve readings are in mm from end A to end B. Slicer, preset and filament lot are optional context.

If you printed a connector coupon using the same setup, add the optional fields below. Copy its plan ID from the connector coupon's `ASSEMBLY.md`. Use consistent fit and engagement criteria across the repeated attempts. Older worksheets can add the same two fields.

```json
{
  "connector_fit": {
    "coupon_plan_id": "<64-character coupon plan ID>",
    "assembles_by_hand": false,
    "retains_engagement": null
  },
  "repeatability": {
    "assemblies_attempted": 4,
    "assemblies_successful": 0
  }
}
```

In the Workshop, open **Test prints → Calibration results…**. Import the worksheet with its `kit.json`, or search for the printed kit ID to reopen saved observations. Expand a result to see the print settings and readings.

From `core`, with the same `RW_PROJECT_ROOT` as the Workshop, use the absolute paths to your files.

```powershell
uv run rw calibration-record --manifest "C:\path\to\kit.json" --measurements "C:\path\to\MEASUREMENTS.json"
uv run rw calibration-results --kit-id 86a303f5c9d7
```

The matching RPC calls are `calibration.record` with `manifest_path` and `measurements_path`, and `calibration.list_results` with `kit_id`. Results are saved under `.railwaffle/calibration` in the project folder. Include that directory when backing up the project. Resubmitting the same result returns the same ID. Changed observations are saved as a separate record.

To apply a successful seat measurement over RPC, call `calibration.apply_seat` with the track `params`, selected `printer` reference, `material`, `kit_id`, `result_id`, chosen `delta_mm`, and the original `manifest_path`. Pass the returned `params` to generation and manufacturing. A total gap change of +0.05 mm becomes 0.025 mm clearance on each side. The selected rung must accept the rail by hand without rotation. Negative gap changes would place the shoulders inside the modelled rail foot and are refused.

Seat calibration requires a named scale, rail profile and printer profile. The worksheet printer name or ID, nozzle and material must match the selected setup. Keep the original kit manifest for application and the project calibration results for regeneration. Enter the matching material in the manufacturing plan. The reading supplies user-reported fit evidence for the coupon. Physical verification of the complete track remains pending.

## Planar transition RPC

Start `uv run rw rpc` from `core`. This request describes a 120 mm HO easement from a straight to a 457.2 mm radius curve.

```json
{"id":"transition","method":"geometry.transition","params":{"length_mm":120,"start_curvature_per_mm":0,"end_curvature_per_mm":0.0021872265966754157,"gauge_mm":16.5,"base_width_mm":30,"rail_top_z":5.3082,"rail_profile_id":"nmra-rp15.1-code83"}}
```

The path begins at the origin pointing along +X. Positive curvature turns left. The response includes the sampled centerline and base footprint, the lengths of both gauge lines, and endpoint frames with outward tangents at rail-top height. The optional `sample_count` defaults to 65 and accepts 2 through 1001. Total absolute turning must be at most 90°, and both base and gauge offsets must clear the 1 mm inner-radius margin. [NIST reference for linear-curvature spirals](https://dlmf.nist.gov/7.20)

Pass an endpoint in world coordinates as `fixed` and an endpoint in its piece's local coordinates as `moving` to `geometry.solve_endpoint`. Endpoint IDs are `A`, `B`, or end in `:A` or `:B`. Rotate the moving piece around its local origin by `rotation_rad`, then add `translation_mm` to its XY coordinates. The solver matches gauge, rail profile, rail-top elevation, and signed curvature along the joint. It uses numerical equality tolerances of 0.000001 mm for gauge and elevation and 0.000000001 per mm for curvature. These are calculation tolerances. Connector fit and running clearance require their own checks.

To make printable hybrid track from a transition, use the normal generation and export commands with `kind: "transition"`. Set `length_mm`, `start_curvature_per_mm` and `end_curvature_per_mm`. Gauge and rail data come from the scale and rail profile. Use opposite signs for an S-curve. For example, use `0.0021872265966754157` at the start and `-0.0021872265966754157` at the end to match opposite 457.2 mm radius bends.

```powershell
uv run rw export --scale nmra-ho --kind transition --length 120 --start-curvature 0 --end-curvature 0.0021872265966754157 --out "C:\path\to\project\exports"
```

The exporters reopen each part and verify one connected body with its underside on the bed. Use `manufacture plan` to split an oversized planar transition and optionally add the support-free `top_slot` connector at each cut. Cut stations preserve the source sleeper positions and end curvature. The plan refuses protected cuts, cuts through sleepers, and connector footprints that leave the base. Use metal rail with the printed seats.

## Spatial endpoint RPC

On a circular curve, `cant_mm` sets the outer rail's height difference from the inner rail. Use positive values with either sign of angle, or set `cant_mm` to zero to disable it. The generated endpoint frames include `up` for banked curves, and the solvers compare the rail angles after yaw alignment.

```powershell
uv run rw export --kind curve --scale nmra-ho --radius 457.2 --angle 15 --cant 0.75 --out "C:\path\to\project\exports"
```

For `kind: "transition"`, use `start_crosslevel_mm` and `end_crosslevel_mm` instead. Both are signed as left rail minus right rail and default to zero. The cross-level changes as a cubic with zero slope at both ends. Use whole-track export for any banked piece.

```powershell
uv run rw export --kind transition --scale nmra-ho --length 120 --start-curvature 0 --end-curvature 0.0021872265966754157 --end-cross-level -0.75 --out "C:\path\to\project\exports"
```

`geometry.solve_spatial_endpoint` accepts the `fixed` and `moving` rail-top frames. Each frame supplies its endpoint ID, XYZ position and `rail_top_z`, outward tangent, gauge, named rail profile, and signed plan curvature in its forward track direction. An optional `up` vector represents the rail plane's upward normal. Leave it out for uncanted track.

The result supplies `rotation_rad` for a rotation about +Z, followed by `translation_mm` with three components. Apply the rotation and then the translation to the moving geometry. The solve aligns the rail tops and oppositely directed outward tangents while preserving each piece's designed grade and cant. Mismatched grades, cant, plan curvature, gauges, or rail profiles are refused. `geometry.solve_endpoint` remains the planar operation with a two-component translation.

## Fully printed straight track

Use `--mode fully_printed` with a straight track, or put `"manufacturing_mode": "fully_printed"` in RPC track parameters.

```powershell
uv run rw export --scale nmra-ho --kind straight --length 120 --mode fully_printed --out "C:\path\to\project\exports"
```

The two rectangular rails, sleepers, and base form one solid. The re-opened outputs undergo flat-support checks. Plan and print it as one part with cut connectors disabled. Catalog repeat orders count the printed rails as part of the filament estimate and need zero metal stock. The experimental section is nonconductive and still requires physical wheel-fit and wear testing.

## Optional sleeper details

In track parameters, `tie_plates: true` enables the simplified outer plate pads. Set `fastener_style` to `"none"`, `"spike"`, or `"clip"`. Both layers default to off. Omit `detail_width_mm` to use 35% of the resolved sleeper width as the base dimension, or pass a positive model-space size to choose it yourself. Details that would extend past the sleeper or above the railhead are refused. The generator reports nozzle-width findings for the selected FDM printer.

The visual options represent tie plates with spikes and simplified clips seen on full-size track. Their dimensions are experimental model geometry. [Union Pacific industrial track specifications](https://www.up.com/content/dam/upcom/migration/uprr/customers/industrialdevelopment/operationsspecs/specifications/documents/up-pdf-nativedocs/pdf-up-ind-ind-trk-const.pdf) · [Amtrak track maintenance specifications](https://www.amtrak.com/content/dam/projects/dotcom/english/public/documents/corporate/engineering-practices/engineering-manuals/amtrak-mw-1000-limits-specifications-for-track-safety-maintenance-construction.pdf)

## Track fastening and ties

On a whole straight, set `end_joiner` to `"both"`, `"socket"`, or `"tongue"` to add the open slot at A, the tab at B, or both. The straight tab is 5 mm wide and extends 3 mm beyond the nominal joint. `joiner_clearance_mm` defaults to 0.40 mm, with clearance on each side and at the back. Cut connectors also default to 0.40 mm. New joints and cut connectors require at least 0.30 mm. The rail endpoints stay at their nominal stations.

Set `joiner_style: "dovetail"` to use a 4 mm projecting tab that flares from 3 to 6 mm wide. The matching socket is open vertically and narrows at the joint. At the nominal joint the tab fits without solid overlap. A straight pull meets the sloped socket walls, and lifting the tab above the socket releases it.

Set `mounting_holes: true` for two vertical bores side by side in each chosen sleeper gap. The diameter `mounting_hole_mm` defaults to 1.2 mm. Set `mounting_pair_interval_ties` to a positive integer to change the six-tie default. Omit `mounting_pair_count` for automatic fit, or supply a positive integer for an exact count. Each requested row must fit as a pair. Manufacturing requires the piece to fit without segmentation.

`tie_style` accepts `"default"`, `"timber"`, or `"concrete"`. Explicit sleeper dimensions override the preset. Turn on `irregular_ties` for uneven spacing, optionally set `skew_ties: true`, and use the integer `tie_seed` to reproduce a pattern. The rail geometry and gauge stay independent of the tie pattern. [Workshop walkthrough](../apps/desktop/README.md#visual-sizing-and-tie-styles)

## Wooden tie jig export

For a wooden tie jig, pass `--tie-jig-clearance 0.30` and optionally `--tie-stock 28.4 2.2 1.7` for measured length, width and thickness in millimeters. `--tie-jig-options FILE` reads the same JSON object accepted as `tie_jig_options` by `track.export`. Set `port_diameter_mm` to add push-out ports and `mark_width_mm` to engrave a full-length centerline. `mark_depth_mm` defaults to 0.30, `floor_mm` defaults to 1.20, and `pocket_depth_mm` defaults to half the tie thickness. Omit `minimum_wall_mm` to use the selected nozzle or 0.40 mm, or set it to zero to turn that check off. [Workshop jig guide](../apps/desktop/README.md#wooden-tie-jig)

## Catalog RPC

Start `uv run rw rpc` from `core` and send one JSON object per line. This request saves the first revision of a 120 mm HO straight.

```json
{"id":"save","method":"catalog.save_track","params":{"name":"Yard lead","params":{"kind":"straight","scale_id":"nmra-ho","length_mm":120}}}
```

Pass the returned `asset_id` and new track `params` to `catalog.save_track` to add a revision. Use `catalog.get` with `asset_id` and an optional `revision` to reopen a saved snapshot. `catalog.list` shows each asset's latest revision by default. The catalog lives in `.railwaffle/catalog.sqlite3` under the project folder.

Set `details: true` on `catalog.list` for track type, scale, and production revision metadata. Use `catalog.history` with `asset_id` for available revisions.

To attach managed geometry, call `catalog.attach_geometry` with `asset_id`, `revision`, and the `printer`, `options`, `plan_id`, `formats`, and optional accepted manual `placements` from a matching manufacturing plan. `catalog.geometry` rechecks and lists packages for an asset revision. Pass its `package_id` to `catalog.set_production` along with `asset_id` and `revision`. Production requires verified STL files for every part.

Use `catalog.plan_order` with `items`, a `printer`, and a `material`. Each item has an `asset_id` and a positive integer `quantity`. Omit the revision to use the production selection. For another revision, include its `revision` and its `package_id` if it has more than one STL package. The allowance defaults to 0.5 mm per side and filament diameter to 1.75 mm. Pass the plan's `order_id`, the same inputs, and a project-local `out_dir` to `catalog.export_order`.

Use `catalog.get_stock` or `catalog.set_stock` with `asset_id`, `revision`, and `package_id` to read or replace the count of complete sets for that verified STL package. `catalog.set_stock` also takes the nonnegative whole number `on_hand`. Pass `use_inventory: true` to both planning and export to use that stock. The plan and manifest record `required`, `on_hand`, `from_stock`, and `to_print` for each selection. The plate files and print estimates cover the shortages. If stock changes, recalculate before exporting. An order filled from stock has no plates to export. Update counts separately as inventory changes.

The order uses stored meshes and preserves their flat build orientation. A batch contains up to 256 parts and one verified STL per plate. The manifest records XY placements and estimates. A printer or material change can invalidate connector calibration and requires a new plan.

## Saved layout RPC

`layout.list` returns the project layouts' IDs, names, and current revisions. Pass a `layout_id` to `layout.get` to read its `railwaffle.layout/1` snapshot. It contains the placed pieces with source parameters, centerlines, endpoint frames and joints, plus the editable elevation inputs. To create a layout, send `name` and `snapshot` to `layout.save`. When updating, also send its `layout_id` and latest `revision` so an older editor cannot overwrite another save.

`layout.reference_import` accepts a `filename` and base64 `content`, stores the original by SHA-256, and returns its hash and a display preview. Over HTTP, send the request to `/rpc/layout-reference` for the 12 MiB source limit. `layout.reference_view` returns the preview for a `filename`, `sha256` and one-based `page`. A layout snapshot can carry a `reference` with those fields plus `width_mm`, `x_mm`, `top_mm`, `opacity` (0–100), and `mode` (`original`, `overlay`, or `converted`). A snapshot with a managed reference can be saved with an empty `pieces` array.

A calibrated `reference` also has `calibration` with `points` (two `[u, v]` pairs from the image's top-left, each coordinate from 0 to 1), `distance_mm`, and `ratio` (image height divided by width). The core checks that the saved width and points reproduce the stated distance.

## SolidCraft STEP exchange

Use the `cad.solidcraft_status`, `cad.export_catalog_step`, and `cad.solidcraft_measure` RPC methods to find the optional reader, copy a verified catalog STEP, and measure it independently. [STEP handoff guide](../docs/CAD_Integration/STEP_HANDOFF.md)
