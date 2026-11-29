# RailWaffle — Master Software Development Specification

> Owner-supplied specification, saved from the 2026-11-28 planning session. Wording is verbatim; only markdown heading markers were added.
> Companion engineering reference: `references/RailWaffle Engineering Foundation (Nov 2026).md` (kept unchanged).

## 1. Your role and mission
You are the lead software architect, computational geometry engineer and development agent responsible for building RailWaffle.
RailWaffle is an original, local-first, procedural model railroad engineering, design, CAD integration and additive manufacturing application.
Its fundamental philosophy is:
Design the track you need, rather than designing your railroad around the track you can buy.
RailWaffle must enable users to generate individual track components, design complete railroad layouts, manufacture components using consumer 3D printers, modify designs in external CAD applications and maintain permanent catalogs of reusable, production-ready assets.
The application must be approachable for someone new to model railroading while providing advanced engineering controls for experienced hobbyists.
The accompanying document, RailWaffle Engineering Foundation: Standards, Geometry, Manufacturing and SolidCraft/MCP Integration — November 2026, is the primary engineering research reference.
Read it completely before making architectural or implementation decisions.
You are authorized to perform additional technical research, prototype solutions, test dependencies and implement the application.
Do not stop after creating a roadmap, architecture diagram, mockup or placeholder interface. Build working software incrementally.

## 2. Project requirements
Product name: RailWaffle
Repository name: `railwaffle`
Primary platform: Windows desktop.
Secondary platforms: Linux and macOS where practical.
Primary development environment:

* Windows 11 Pro.
* Intel Core i7-13700KF.
* 64 GB RAM.
* NVIDIA RTX 4090.
* Bambu Lab FDM printer.
* PLA available for initial physical testing.

Do not make the software dependent on this particular hardware configuration.
The application should be:

* Local-first.
* Offline-capable.
* Responsive.
* Modular.
* Extensible.
* Deterministic.
* Documented.
* Testable.
* Accessible.
* Independent of paid cloud services.
* Independent of AI subscriptions.

Normal track generation, CAD geometry creation, validation and manufacturing must not require an LLM.
AI and MCP are optional automation interfaces.

## 3. Initial repository and environment audit
Before implementing anything:

1. Inspect the existing repository, if present.
2. Identify existing code, documentation, assets and dependencies.
3. Preserve existing working functionality.
4. Identify conflicts with this specification.
5. Inspect available development tools and installed CAD applications.
6. Locate SolidCraft if installed.
7. Inspect available slicer installations.
8. Identify available MCP servers and development tools.
9. Check operating system, package managers, Python, Node.js and Rust availability.
10. Identify applicable research files and existing datasets.

Create an environment report documenting:

* Available tools.
* Missing tools.
* Dependency versions.
* Existing project structure.
* Integration capabilities.
* Known blockers.
* Recommended implementation approach.

Do not delete unrelated files or silently replace existing implementations.
Create the repository and initial project structure if none exists.

## 4. Source of truth and engineering discipline
The supplied research report is a starting point, not an infallible engineering specification.
It includes high-confidence primary-source values, lower-confidence extracted data, community measurements, theoretical calculations and unresolved research questions.
Preserve those distinctions.
Every engineering datum must include:

* Unique identifier.
* Standard or source organization.
* Document identifier.
* Revision.
* Source URL.
* Page, table or section.
* Original measurement units.
* Normalized units.
* Minimum, nominal and maximum values where applicable.
* Confidence classification.
* Verification status.
* Applicable scale and gauge.
* Licensing restrictions.
* Date verified.

Never silently merge standards from different organizations.
Never silently resolve conflicting dimensions.
Never invent missing engineering dimensions.
Independently recalculate numerical reference examples before incorporating them into automated tests. Audit derived compatibility conclusions against every applicable rule rather than trusting summary labels.
Where information is missing:

1. Record a research task.
2. Investigate primary sources.
3. Record the findings.
4. Mark unresolved values explicitly.
5. Permit user-defined experimental values where appropriate.
6. Prevent unverified information from being represented as formally validated.

Keep the original research report unchanged in the repository.

## 5. Architecture
Implement a modular architecture in which RailWaffle owns its engineering data, geometry definitions, generated assets and project state.
Recommended initial technology stack:

* Desktop shell: Tauri.
* Interface: React and TypeScript.
* Desktop orchestration: Rust.
* Engineering and geometry service: Python.
* Precision CAD kernel: OCCT through build123d or CadQuery.
* Mesh operations: Manifold where appropriate.
* Interactive viewport: Three.js or React Three Fiber.
* Local database: SQLite.
* Engineering profiles: JSON with formal schemas.
* MCP: official or compatible SDK with verified protocol support.
* Testing: pytest, Vitest, Playwright and appropriate Rust testing tools.

Prototype and benchmark the geometry stack before freezing the dependency choices.
Prefer build123d initially if it proves suitable, but evaluate CadQuery against actual requirements.
Do not develop a new general-purpose CAD kernel.
Do not make SolidCraft a hard dependency.
The intended architecture is:

```
Desktop Interface
       |
Application Services
       |
RailWaffle Core API
       |
+-------------------------------+
| Engineering Standards Engine  |
| Procedural Path Engine        |
| Rolling Stock Compatibility  |
| Track Component Generators    |
| CAD Geometry Engine           |
| Validation Engine             |
| Manufacturing Engine          |
| Catalog and Inventory Engine  |
+-------------------------------+
       |
+-------------------------------+
| Local Storage                 |
| SolidCraft Adapter            |
| MCP Server and Client         |
| Slicer Adapters               |
| Import / Export Services      |
+-------------------------------+
```

All core functionality should be accessible through structured APIs and a CLI without opening the desktop interface.
Avoid duplicating engineering logic between the frontend, CLI, MCP server and geometry backend.
The frontend may provide lightweight interactive previews, but authoritative geometry and engineering validation must come from the core engine.
Use explicit versioned contracts between components.

## 6. Application workspaces
Implement the following primary workspaces.

### 6.1 Home
Provide:

* Recent projects.
* Favorite assets.
* Recently generated components.
* Recently printed components.
* Quick track generation.
* Quick catalog printing.
* Current printer selection.
* Current scale selection.
* Onboarding guidance.
* Recent manufacturing jobs.

A first-time user should immediately understand how to generate and print a simple track section.

### 6.2 Track Workshop
This is the primary first-release workspace.
Users must be able to generate individual railroad components without creating a layout project.
Provide generators for:

* Straight track.
* Circular curves.
* Variable-radius curves.
* Transition curves.
* S-curves.
* Compound curves.
* Custom endpoint connections.
* Elevated track.
* Banked track.
* Helical track.
* Left-hand turnouts.
* Right-hand turnouts.
* Curved turnouts.
* Wye turnouts.
* Crossings.
* Crossovers.
* Multi-gauge track.
* Track adapters.
* Buffer stops.
* Calibration fixtures.
* Rail fabrication jigs.

Implement straight and circular curved track first.
Expose advanced generators only when functional, or clearly identify them as unavailable or experimental.
Do not create misleading placeholder buttons.

### 6.3 Layout Designer
Allow users to design complete model railroads.
The future layout system should support:

* Freeform procedural track paths.
* Catalog-based fixed components.
* Existing commercial track components.
* Snapping and alignment.
* Editable connection nodes.
* Multiple elevations.
* Parallel tracks.
* Yards and sidings.
* Turnouts and crossings.
* Table and room dimensions.
* Obstructions.
* Track clearance envelopes.
* Physical inventory-aware planning.
* Manufacturing the entire layout.
* Manufacturing selected sections only.

Implement this after the standalone workshop engine is established.
Do not force workshop users to create a layout.

### 6.4 Asset Catalog
Maintain a permanent database of reusable assets.
Users can:

* Save procedurally generated assets.
* Import finished CAD designs.
* Import external models.
* Save modified designs returned from SolidCraft.
* Create variants.
* Search and filter assets.
* Organize collections.
* Mark favorites.
* Approve production versions.
* Reprint existing assets.
* Add assets to layouts.
* Export individual assets.
* Back up and restore collections.

Finished printable assets must remain available without regeneration or an external CAD application.

### 6.5 Manufacturing Center
Provide:

* Printer selection.
* Printer management.
* Custom printer profiles.
* Material profiles.
* Automatic segmentation.
* Print plate arrangement.
* Batch production.
* Print quantity selection.
* Manufacturing validation.
* Slicer export.
* Print job history.
* Calibration profiles.
* Assembly instructions.
* Material and hardware requirements.

### 6.6 Engineering Center
Provide:

* Scale and gauge profiles.
* Standards and revisions.
* Rail profile database.
* Wheel standards.
* Rolling stock profiles.
* Compatibility checks.
* Recommended operating limits.
* Custom engineering rules.
* Recorded overrides.
* Physical testing results.
* Research sources.
* Unverified data warnings.

### 6.7 Physical Inventory
Track:

* Printed components.
* Available stock.
* Reserved components.
* Components installed in layouts.
* Damaged or retired components.
* Required manufacturing quantities.
* Asset revisions.

Never count different asset versions as interchangeable unless compatibility has been established.

### 6.8 CAD Connect
Provide:

* SolidCraft connection settings.
* Connection testing.
* Available CAD capabilities.
* Headless and live desktop integration where supported.
* Send asset to CAD.
* Import finished CAD asset.
* Compare revisions.
* Revalidate imported geometry.
* Manage external CAD files.
* Integration logs.
* Optional alternative CAD backends.

## 7. Scale-independent engineering system
Support essentially any model railroad scale and gauge through data-driven profiles.
Scale ratio, nominal model track gauge and represented prototype gauge are independent properties.
Do not implement scale changes by simply scaling a completed STL.
Support profiles for established scales including:

* T.
* ZZ.
* Z.
* N.
* British N.
* Japanese N.
* 2mm finescale.
* TT.
* HO/H0.
* OO.
* EM.
* P4.
* S.
* O.
* ScaleSeven.
* Proto:48.
* Gauge 1.
* Gauge 2.
* Gauge 3.
* G.
* Garden railway scales.
* Narrow-gauge variants.
* Dual-gauge configurations.
* Custom scales and gauges.

Include larger and ride-on scales in the data architecture, but do not represent structural parts for passenger-carrying railways as safe or load-rated without appropriate engineering certification.
Research-backed profiles may be added as verified.
Unsupported profiles should remain user-definable or explicitly unverified.
Each scale profile should define or reference:

* Scale ratio.
* Model gauge.
* Prototype gauge.
* Regional designation.
* Applicable standards.
* Wheel profiles.
* Rail profiles.
* Sleeper profiles.
* Track clearance profiles.
* Operating recommendations.
* Manufacturing considerations.

Build a versioned profile registry rather than hardcoding scale-specific values throughout the application.

## 8. Engineering standards engine
Implement separate, revision-pinned rule sets for:

* NMRA.
* MOROP/NEM.
* NASG.
* 2mm Scale Association.
* Scalefour Society.
* EM Gauge Society.
* Other verified specialist associations.
* Manufacturer-specific requirements.
* User-defined standards.

Start with the verified datasets contained in the supplied research report.
Create formal schemas for:

* Scales.
* Gauges.
* Rail profiles.
* Wheel profiles.
* Trackwork standards.
* Sleeper profiles.
* Turnout profiles.
* Clearance profiles.
* Compatibility rules.
* Printer profiles.
* Material profiles.
* Calibration results.
* Source references.

Support independent revision histories.
The user should be able to select a standard explicitly rather than having RailWaffle choose silently.
A shared nominal gauge does not establish compatibility.
Implement compatibility checks for:

* Wheel check gauge.
* Track check gauge.
* Back-to-back dimensions.
* Span.
* Flange clearance.
* Flangeway width.
* Wheel tread support.
* Rail profile.
* Pointwork.
* Rolling stock geometry.

Use the engineering research as the starting point for formulas.
Verify applicability, exceptions and source definitions before labeling a rule as mandatory.

## 9. Constraint and override engine
RailWaffle must provide engineering guidance without unnecessarily restricting the user.
Support the following constraint classes:

* Informational.
* Recommended limit.
* Elevated risk.
* Confirmed incompatibility.
* Invalid geometry.
* Manufacturing limitation.
* Unverified design.

Evaluate constraints for:

* Minimum curve radius.
* Maximum practical gradient.
* Vertical transitions.
* Superelevation.
* Curvature discontinuities.
* Reverse curves.
* Parallel track spacing.
* Vehicle overhang.
* Wheel compatibility.
* Rail profile compatibility.
* Flangeway dimensions.
* Turnout dimensions.
* Connector tolerances.
* Printer limitations.
* Minimum printable features.
* Material limitations.

Users may override recommendations and operating limitations.
Every explicit override should record:

* Rule identifier.
* Recommended value.
* Requested value.
* User reason.
* Affected component.
* Asset revision.
* Scope.
* Date.
* Applicable consequences.

Do not silently override a rule to satisfy a design request.
An override must not transform invalid geometry into valid geometry or make a part physically fit on a printer when it does not.
Keep three independent status classifications:

```
Geometry generation status
Manufacturing readiness status
Operating compatibility status
```

A part can be valid geometry, printable, and still unsuitable for a particular train.
Support saving experimental designs with unresolved warnings.
Provide suggested corrections without automatically applying them.

## 10. Procedural geometry engine
Develop a reusable geometric path representation.
Support:

* Lines.
* Circular arcs.
* Compound paths.
* Clothoids.
* Biarcs.
* Splines where justified.
* Horizontal and vertical transitions.
* Elevation profiles.
* Cant profiles.

Use millimeters internally for model-space measurements.
Define and document:

* Coordinate system.
* Handedness.
* Angular units.
* Numerical precision.
* Tolerances.
* Rail-top datum.
* Gauge measurement plane.
* Track centerline convention.
* Endpoint orientation.

Keep the track centerline independent from the generated solid geometry.
Generate rail gauge lines from the centerline and the chosen rule set.
Use arc-length stationing for sleeper placement.
Use robust frame construction for sweeping profiles through curves and transitions.
Implement:

* Arc length.
* Chord length.
* Sagitta.
* Curvature.
* Tangent direction.
* Gauge-line offsets.
* Inner and outer rail lengths.
* Profile sweeping.
* Endpoint calculations.
* Local coordinate transforms.
* Bounding geometry.
* Intersection detection.
* Self-intersection detection.

Detect impossible offsets at extreme radii before attempting solid generation.
Avoid relying on render meshes as the authoritative engineering geometry.
Every generator should produce:

* Source parameters.
* Centerline geometry.
* Connection endpoints.
* Semantic component descriptions.
* CAD geometry.
* Preview meshes.
* Manufacturing meshes.
* Bounding dimensions.
* Validation results.
* Material requirements.

Ensure identical input configurations produce equivalent engineering geometry.
Version generators and their parameter schemas.

## 11. Track component system
Track assemblies should consist of independently configurable layers.

### Rail layer
Support:

* Flat-bottom rail.
* Bullhead rail.
* Grooved rail.
* Commercial metal rail insertion.
* Custom measured rail profiles.
* Printed rails.
* Specialized rail configurations.

Rail code represents nominal rail height and does not establish a complete rail cross-section.
Store complete cross-sections where verified.
Do not generate a precision rail chair using an incomplete or guessed profile without an explicit warning.

### Sleeper layer
Support:

* Wood.
* Concrete.
* Steel.
* Composite.
* Bridge sleepers.
* Turnout timbers.
* Custom sleepers.

Allow configuration of:

* Length.
* Width.
* Thickness.
* Spacing.
* End alignment.
* Rotation.
* Controlled positional variation.
* Mounting features.
* Cosmetic details.

Verified prototype dimensions and user-defined dimensions must remain distinguishable.

### Fastener layer
Support:

* Rail chairs.
* Tie plates.
* Clips.
* Spikes.
* Screws.
* Plug-in chairs.
* Integrated rail retention.
* Replaceable rail retention components.

Implement separate resin-printable chairs and FDM-printable sleeper bases where appropriate.

### Roadbed layer
Support:

* No roadbed.
* Integrated roadbed.
* Ballasted appearance.
* Solid base.
* Lightweight base.
* Hollowed structures.
* Reinforced structures.
* Commercial adapter roadbeds.

### Electrical and mounting layer
Support:

* Feeder wire holes.
* Wiring channels.
* Isolation gap markers.
* Screw holes.
* Mounting tabs.
* Actuator mounts.
* Accessible connection points.

Ordinary plastic printed rails are not electrically conductive.
Make manufacturing mode explicit.

### Cosmetic layer
Support optional procedural details such as:

* Wood grain.
* Concrete texture.
* Bolt heads.
* Surface variation.
* Weathered sleepers.

Cosmetic details should not change functional dimensions or interfere with rolling stock.
Automatically identify details below the calibrated printer capability.

## 12. Manufacturing modes

Track parts must print flat on the build plate in their intended orientation, without overhangs or bridges that leave material unsupported. This applies to the track base, sleepers, rail seats, and every connector feature. Verify the finished geometry in its intended orientation with slicer supports disabled. Bed fit and successful file export alone do not establish support-free printability.
Support three primary manufacturing modes.

### Fully printed
Generate rails, sleepers, bases and connectors as printable geometry.
Intended primarily for:

* Displays.
* Battery-powered trains.
* Radio-controlled trains.
* Experimental and unpowered applications.

Do not promise equivalent wear or electrical performance to metal rails.

### Hybrid metal rail
Generate:

* Sleeper bases.
* Rail chairs.
* Rail retention features.
* Roadbeds.
* Connectors.
* Rail bending and cutting instructions.

Users supply appropriate metal rails.
This should be a primary development focus.

### Conventional track integration
Generate:

* Roadbeds.
* Supports.
* Bridges.
* Adapters.
* Mounting fixtures.
* Alignment jigs.
* Commercial track foundations.

Support existing track rather than requiring users to replace their entire collection.

## 13. Printer profiles and build limits
Provide a printer dropdown with searchable profiles.
Include a custom printer option.
Support:

* Manufacturer.
* Printer model.
* Build volume X/Y/Z.
* Bed shape.
* Actual usable print region.
* Excluded regions.
* Maximum printable height.
* Nozzle diameter.
* Print process.
* Material.
* Extrusion width.
* Layer height.
* Safety margins.
* Brim allowances.
* Purge tower allowances.
* Support allowances.
* Calibration results.

Do not assume nominal build volume is identical to the usable printable area.
Support rectangular, circular, polygonal and eventually belt-printer profiles.
Investigate importing profiles from user-installed slicers.
Do not redistribute slicer profiles or incorporate copyleft code without reviewing the applicable licensing requirements.
Provide basic manually verified printer profiles even if no slicer is installed.
Allow users to edit imported profiles without modifying their original slicer configuration.

## 14. Automatic print segmentation
A track section may be larger than the selected printer can manufacture.
Implement automatic segmentation.
Segmentation must:

* Preserve the original continuous path.
* Preserve track gauge.
* Preserve sleeper spacing.
* Preserve rail-top alignment.
* Avoid critical mechanical components.
* Avoid inappropriate cuts through turnout mechanisms.
* Preserve connector requirements.
* Maintain assembly accessibility.
* Generate stable part identifiers.

Use a track arc-length domain with protected intervals.
Evaluate potential cut positions between appropriate sleeper stations.
Use dynamic programming or another justified optimization approach.
Consider exact geometry footprints and permissible rotations.
Do not segment based solely on centerline length.
After adding connectors, recheck every part against the printer's usable region.
If segmentation fails, provide actionable alternatives:

* Additional cuts.
* Different connector geometry.
* Different orientation.
* Larger printer.
* Different manufacturing process.
* Manual cut placement.

Allow users to choose:

* Automatic segmentation.
* Manual segmentation.
* Preferred cut locations.
* Maximum segment size.
* Minimum segment size.
* Protected zones.
* Connector style.
* Fewest joints.
* Best print plate utilization.

Keep the original source asset independent from its manufactured segmentation.

## 15. Procedural connection system
Develop an extensible connection specification.
Support:

* Alignment pins.
* Dovetails.
* Snap-fit connectors.
* Magnetic connectors.
* Screw connections.
* Metal rail joiners.
* Insulated rail joiners.
* User-defined connectors.

Connection metadata should include:

* Position.
* Tangent.
* Curvature.
* Elevation.
* Cant.
* Rail-top height.
* Gauge profile.
* Rail profile.
* Mechanical interface.
* Electrical interface.
* Retention mechanism.
* Clearance requirements.

Connector geometry must be generated using printer and material calibration.
Do not scale connector clearance proportionally with railroad scale.
Provide compatibility checks between two connection endpoints.
Preserve alignment and manufacturing clearance as independent concerns.
Generate assembly instructions showing connector orientation and order.

## 16. Print plate optimization
Implement a basic reliable packing algorithm first.
Then expand toward:

* Oriented bounding boxes.
* Exact polygon fit.
* Irregular polygon nesting.
* No-fit polygons.
* Bottom-left placement.
* Rotation optimization.
* Multiple build plates.
* Excluded regions.
* Brim and support clearances.

Support optimization priorities:

* Fewest plates.
* Fewest joints.
* Minimum material.
* Faster printing.
* Maximum structural strength.
* Maximum detail.
* Batch manufacturing.

Allow manual repositioning and rotation.
Reject or flag overlapping parts.
Do not claim a packing solution is optimal unless proven.
Export repeatable plate arrangements with consistent part identifiers.

## 17. Calibration and physical manufacturing verification
Develop calibration tools before claiming precision print compatibility.
Generate printable test fixtures for:

* Track gauge.
* Rail chair fit.
* Rail insertion.
* Rail retention.
* Hole and pin clearance.
* Thin walls.
* Minimum feature size.
* Material shrinkage.
* Snap-fit performance.
* Connector strength.
* Sleeper strength.

Calibration results must be associated with:

* Printer.
* Nozzle.
* Material.
* Material lot where available.
* Orientation.
* Slicer.
* Slicer version.
* Print profile.
* Date.

Allow users to enter physical measurements and test results.
Do not apply calibration from one printer or material combination to another automatically.
Implement a curve calibration kit.
Allow users to generate a series of curves with decreasing radii and record which rolling stock can successfully negotiate them.
Support recording:

* Number of successful passes.
* Direction.
* Speed category.
* Observed binding.
* Derailments.
* Coupler issues.
* Vehicle identifier.
* Asset revision.
* Environmental conditions where relevant.

Physical verification must remain distinct from simulated or mathematical validation.

## 18. Rolling stock profiles and operating limits
Develop a rolling stock database.
Allow users to create profiles containing:

* Manufacturer.
* Product identifier.
* Scale.
* Gauge.
* Wheel standard.
* Wheel dimensions.
* Axle spacing.
* Rigid wheelbase.
* Truck pivot spacing.
* Body length.
* Body width.
* Body height.
* Coupler movement.
* Minimum radius.
* Maximum recommended gradient.
* Source references.
* Physical test results.

Minimum curve radius must not be treated as a universal scale constant.
Implement manufacturer-specific and measured limits.
When data is unavailable, provide clearly labeled geometric estimates.
Calculate:

* Center throw.
* End overhang.
* Swept vehicle envelopes.
* Adjacent track clearances.
* Potential interference with structures.
* Coupler displacement estimates.

Do not claim geometric simulation proves derailment-free operation.
Advanced traction and derailment simulation may be added later after suitable physical data exists.

## 19. Turnouts and crossings
After straight and curved track are validated, implement operational turnout geometry.
Use the research report's NMRA TN-12 and RP-12.x references as the starting point.
Verify formulas and dimensional conventions independently.
Support turnout assemblies consisting of:

* Stock rails.
* Switch points.
* Closure rails.
* Frog.
* Wing rails.
* Guard rails.
* Throwbar.
* Slide chairs.
* Turnout timbers.
* Actuator mounts.
* Electrical isolation features.

Support configurable:

* Frog number.
* Frog angle.
* Lead length.
* Switch geometry.
* Closure radius.
* Throw distance.
* Flangeway.
* Check gauge.
* Left/right orientation.
* Electrical configuration.
* Manufacturing mode.

Do not approximate an operational turnout as two intersecting ordinary track paths.
Generate jigs for:

* Frog filing.
* Rail cutting.
* Switch blade shaping.
* Rail bending.
* Gauge checking.
* Guard rail placement.

Test against appropriate standards and reference drawings.
A simplified experimental turnout must be explicitly labeled as such.
Do not expose advanced switch generators as production-ready until their geometry and manufacturing requirements have been validated.

## 20. Commercial track compatibility
Create an expandable commercial track profile system.
Potential systems include:

* Atlas.
* Peco.
* Kato Unitrack.
* Bachmann E-Z Track.
* Märklin.
* Trix.
* Roco.
* Fleischmann.
* Hornby.
* Tillig.
* Walthers.
* Micro Engineering.
* Lionel.
* LGB.
* Tomix.

Only populate verified measurements.
Start with the strongest available manufacturer data from the research report.
Implement a commercial track measurement wizard.
Allow users to enter caliper measurements for:

* Rail height.
* Head width.
* Rail foot width.
* Gauge.
* Roadbed dimensions.
* Sleeper spacing.
* Joiner dimensions.
* Connection height.
* Curve radius.
* Component length.
* Turnout angle.

Store the measurement source and uncertainty.
Generate adapters based on functional interfaces.
Do not copy proprietary surface geometry, branding or protected designs.

## 21. SolidCraft integration
SolidCraft is an optional external CAD editor.
RailWaffle must remain usable if SolidCraft is unavailable, disconnected or incompatible.
Implement a CAD adapter interface.
Verify the installed SolidCraft version and available capabilities at runtime.
Investigate and test:

* MCP connection.
* Headless operation.
* Live desktop operation.
* Command discovery.
* Native CAD files.
* Parametric features.
* Sweeps.
* Patterns.
* Boolean operations.
* Geometry measurements.
* STEP import/export.
* STL import/export.
* 3MF import/export.
* Batch operations.
* Rollback behavior.

Do not assume commands or formats exist simply because they appeared in research documentation.
Pin tested versions.
Document compatibility.

### Export to SolidCraft
Allow users to send:

* Individual track components.
* Complete track assemblies.
* Selected subcomponents.
* Manufacturing segments.
* Calibration fixtures.
* Cataloged assets.

Preserve editable CAD features and parameters where the backend actually supports them.
Clearly distinguish native editable designs from imported static geometry.

### Import from SolidCraft
Provide a prominent import or receive-from-CAD workflow.
Support:

1. User generates a component in RailWaffle.
2. User sends the component to SolidCraft.
3. User modifies the design.
4. User finishes and saves the design.
5. RailWaffle receives or imports the resulting asset.
6. RailWaffle remeasures the resulting geometry.
7. RailWaffle validates connection metadata.
8. RailWaffle creates a new catalog revision.
9. User approves the finished asset for manufacturing.
10. User can print future copies directly from RailWaffle.

Preserve:

* Asset identifiers.
* Original procedural parameters.
* Original geometry.
* External CAD files.
* Returned geometry.
* Revision history.
* Geometry hashes.
* Connection metadata.
* Validation reports.

Never silently overwrite a manually edited asset with regenerated procedural geometry.
If external modifications invalidate the original parameters, mark them as historical.
A STEP import may contain measurable B-rep geometry without editable feature history.
An STL or 3MF import does not automatically become a parametric design.
Always independently revalidate externally edited geometry.

## 22. MCP architecture
RailWaffle should act as both an MCP server and an MCP client.
Verify the current official protocol specification and supported SDK capabilities rather than blindly implementing version claims from the research report.
Support compatibility with the actual SolidCraft server version discovered at runtime.
The MCP interface must not be the only way to access core functionality.
Expose deterministic structured tools such as:

```
rw.scale.list
rw.scale.get
rw.standard.list
rw.standard.get
rw.printer.list
rw.printer.get
rw.track.generate
rw.track.preview
rw.track.validate
rw.turnout.generate
rw.geometry.measure
rw.connection.validate
rw.rolling_stock.validate
rw.manufacturing.segment
rw.manufacturing.nest
rw.manufacturing.export
rw.calibration.generate
rw.calibration.record
rw.catalog.query
rw.catalog.get
rw.catalog.import
rw.catalog.commit
rw.catalog.create_variant
rw.catalog.approve
rw.inventory.update
rw.cad.capabilities
rw.cad.send
rw.cad.receive
rw.job.status
rw.job.cancel
```

Only expose tools when their implementations are functional.
Every tool must have:

* Explicit input schema.
* Explicit output schema where supported.
* Structured errors.
* Clear units.
* Capability requirements.
* Appropriate access controls.
* Logging.
* Version information.

Support dry runs where appropriate.
Support persisted manufacturing jobs.
Use idempotency keys for operations that may be retried.
Restrict file access to user-configured project directories.
External agents must not silently approve risky engineering overrides, overwrite user assets or start physical printer jobs.
Require appropriate user confirmation for consequential operations.

## 23. Asset catalog architecture
Use SQLite for structured metadata and a managed local file store for geometry and native CAD assets.
Use stable asset IDs and immutable revision records.
Consider content-addressed storage for large geometry files.
Each asset should contain:

```
Asset ID
Display name
Description
Category
Tags
Scale profile
Gauge profile
Standards revisions
Rail profile
Origin
Generator version
Original parameters
Centerline
Connection endpoints
Native CAD files
STEP files
Manufacturing meshes
Preview meshes
Thumbnails
Bounding dimensions
Geometry hashes
Validation reports
Engineering overrides
Manufacturing profiles
Physical test results
Print history
Inventory quantities
Revision history
```

Support origins including:

* Procedural.
* Externally edited.
* Imported.
* User-created.
* Commercial reference.

Support validation states including:

* Unverified.
* Validated against specified rules.
* Stale.
* Failed.
* Physically tested.

Support a preferred production revision.
Users must be able to print a previously approved asset without rerunning its generator.
If the selected printer, nozzle or material changes, revalidate manufacturing compatibility.
Allow duplicating assets without modifying the original.
Provide complete catalog backup and restore.

## 24. Quick printing workflow
Implement a simple workflow for finished catalog assets.
The user should be able to:

1. Open the catalog.
2. Select an asset.
3. Choose a revision.
4. Choose a quantity.
5. Choose a printer.
6. Review print compatibility.
7. Arrange print plates automatically.
8. Export to the slicer.

Do not require the Track Workshop or external CAD application for repeat printing.
Support batch printing multiple catalog assets.
Provide estimates for:

* Number of plates.
* Material volume.
* Estimated filament usage.
* Required metal rail lengths.
* Required connectors.
* Additional hardware.

Use actual slicer output for accurate print time and material estimates where available.
Clearly label approximate estimates.
Direct printer control can be implemented later, with explicit authorization and compatible APIs.

## 25. Import and export
Investigate and implement appropriate support for:

* Native RailWaffle projects.
* Native RailWaffle assets.
* JSON parameter definitions.
* STEP.
* STL.
* 3MF.
* SVG technical drawings.
* DXF where useful.
* Supported external CAD formats.
* CSV parts lists.
* Assembly documentation.

Prioritize:

1. Valid printable STL.
2. Editable STEP geometry.
3. Structured RailWaffle asset packages.
4. 3MF manufacturing packages.

Validate exported files by reopening them in an independent reader where possible.
Check:

* Units.
* Dimensions.
* Coordinate orientation.
* Manifoldness.
* Mesh defects.
* Part identifiers.
* File integrity.

Never report a successful export if the generated geometry cannot be reopened or is invalid.

## 26. User interface and experience
Create a distinctive, modern desktop application.
The design should reflect a precision engineering workshop rather than a generic administration dashboard.
Suggested visual direction:

* Graphite and charcoal surfaces.
* Warm amber or copper accents.
* Neutral engineering grid.
* Crisp technical typography.
* Clear dimension annotations.
* Optional light theme.
* Adjustable interface scaling.
* Accessible contrast.
* Consistent icons.
* Restrained animation.

Use RailWaffle branding throughout.
Avoid excessive panels, nested menus and unnecessary complexity.
The most important actions should be obvious.

### Track Workshop interface
Recommended arrangement:

```
Top toolbar:
  File | Undo | Redo | Scale | Printer | Export

Left:
  Component generators
  Presets
  Saved favorites

Center:
  Interactive 2D / 3D engineering viewport

Right:
  Geometry parameters
  Engineering constraints
  Component properties
  Manufacturing parameters

Bottom:
  Validation messages
  Dimensions
  Generation status
  Manufacturing status
```

Support:

* Orthographic top view.
* Front view.
* Side view.
* Perspective view.
* Isometric view.
* Pan.
* Orbit.
* Zoom.
* Fit selection.
* Dimension overlays.
* Engineering grid.
* Measurement tools.
* Section views.
* Exploded assemblies.
* Component visibility.
* Wireframe mode.
* Print footprint preview.

Provide real-time previews while adjusting parameters.
Use lightweight previews during dragging and authoritative geometry after edits settle.
Do not block the interface while generating complex CAD geometry.
Implement cancellation and progress reporting.

### Basic and advanced modes
Basic mode should expose:

* Component type.
* Scale.
* Gauge.
* Length or radius.
* Curve angle.
* Rail type.
* Sleeper style.
* Printer.
* Generate.
* Save.
* Export.

Advanced mode should expose engineering and manufacturing details.
Use contextual descriptions and sensible grouping.
Provide reset-to-default actions.
Every warning should explain:

* What is wrong.
* Why it matters.
* What the user can do.
* Whether an override is available.

Do not force users to search menus for common actions.

## 27. Human-centered usability testing
Test RailWaffle from the perspective of an ordinary model railroad hobbyist.
Include scenarios for:

* A beginner generating their first straight section.
* An experienced user specifying a custom radius.
* A user with an unusually small printer.
* A user experimenting beyond recommended curve limits.
* A user importing commercial track measurements.
* A user editing a component in SolidCraft.
* A user importing a finished CAD asset.
* A user printing twenty copies of a saved component.
* A user changing printers after generating a track.
* A user recovering an interrupted manufacturing job.

Automated UI testing must not assume perfect instantaneous human interaction.
Where useful, model:

* Cursor movement.
* Target size.
* Fitts's law.
* Reaction time.
* Reading time.
* Mistakes.
* Recovery actions.
* Navigation effort.
* Menu depth.

Measure:

* Time to complete common workflows.
* Number of clicks.
* Number of unnecessary steps.
* Error rate.
* Recovery effort.
* Discoverability of common actions.

Prioritize usability improvements based on observed problems.

## 28. Performance and reliability
Set measurable performance targets during prototyping.
Initial goals to benchmark:

* Responsive parameter editing.
* Smooth interactive 2D and 3D previews.
* Fast simple track regeneration.
* Background execution of complex CAD jobs.
* Responsive catalog search.
* Efficient rendering of many sleepers.
* Reliable cancellation.
* Reasonable memory use on mainstream computers.

Use:

* Instancing for repeated preview components.
* Cached geometry.
* Incremental regeneration.
* Parameter hashing.
* Asynchronous job execution.
* Lazy loading of catalog models.
* Simplified preview meshes.
* Geometry reuse.

Do not rebuild an entire assembly when only an unrelated cosmetic property changes.
Separate preview quality from manufacturing quality.
Record measured performance rather than inventing benchmark results.

## 29. Logging and diagnostics
Implement built-in diagnostics from the beginning.
Log:

* Application startup.
* Dependency versions.
* Engineering database loading.
* Geometry generation.
* Geometry failures.
* Validation results.
* Manufacturing operations.
* Segmentation decisions.
* Catalog transactions.
* MCP requests.
* External CAD connections.
* Import/export errors.
* Background job state.
* Unexpected exceptions.

Use structured logs with timestamps, job IDs and asset IDs.
Provide a diagnostics panel with:

* Recent warnings.
* Recent errors.
* Geometry backend status.
* MCP connection status.
* SolidCraft capabilities.
* Database status.
* Performance measurements.
* Job queue.
* Export logs.
* Copyable diagnostic report.

Provide adjustable logging verbosity.
Do not collect or transmit user data without explicit permission.
Implement crash recovery and project autosaving.

## 30. Testing requirements
Implement tests alongside each feature.

### Engineering data tests
Verify:

* Schema validity.
* Units.
* Revision identifiers.
* Missing values.
* Minimum/maximum relationships.
* Source provenance.
* Duplicate identifiers.
* Conflicting rules.

### Geometry tests
Verify:

* Straight track length.
* Arc length.
* Curve radius.
* Inner and outer rail offsets.
* Track gauge.
* Sleeper spacing.
* Connection endpoints.
* Tangent continuity.
* Elevation.
* Bounding dimensions.
* Self-intersection behavior.
* Extreme parameter handling.

### Manufacturing tests
Verify:

* Printer bed fit.
* Maximum print height.
* Excluded regions.
* Segmentation.
* Connector placement.
* Protected regions.
* Part separation.
* Print plate arrangement.
* Export dimensions.
* Mesh validity.

### Catalog tests
Verify:

* Asset creation.
* Revision persistence.
* Immutable previous versions.
* Search.
* Filtering.
* Preferred production versions.
* Import.
* Reprinting.
* Inventory adjustments.
* Backup and restore.

### CAD integration tests
Verify:

* Connection.
* Capability discovery.
* Send asset.
* Receive asset.
* Geometry comparison.
* Stale metadata detection.
* Failed job recovery.
* Version compatibility.

### MCP tests
Verify:

* Tool schemas.
* Invalid inputs.
* Structured outputs.
* Error handling.
* File access boundaries.
* Idempotency.
* Cancellation.
* User approval requirements.

### UI tests
Verify actual end-to-end workflows rather than only rendering screens.
Every completed milestone must have passing automated acceptance tests.
Physical tests must be recorded separately.

## 31. Research continuation and knowledge management
Maintain an Obsidian-compatible project knowledge base throughout development.
Use a structure similar to:

```
docs/
  PRODUCT_VISION.md
  ARCHITECTURE.md
  DEVELOPMENT_ROADMAP.md
  CURRENT_STATUS.md
  KANBAN.md
  CHANGELOG.md
  DECISION_REGISTER.md
  KNOWN_ISSUES.md
  TEST_RESULTS.md
  Research/
  Engineering/
  Manufacturing/
  CAD_Integration/
  UI_UX/
  Experiments/
  Milestones/
```

Maintain structured engineering datasets separately from narrative documentation.
Every substantial experiment should record:

* Objective.
* Hypothesis.
* Approach.
* Implementation.
* Test conditions.
* Results.
* What worked.
* What failed.
* Limitations.
* Next action.

Update the Kanban board continuously.
Use statuses:

* Research.
* Backlog.
* Ready.
* In progress.
* Blocked.
* Review.
* Testing.
* Complete.

Do not mark tasks complete based solely on code generation.
A task is complete when its acceptance criteria have been satisfied and the results documented.
If using multiple development agents, assign narrowly scoped tasks with explicit interfaces and acceptance criteria.
The lead agent retains architectural ownership and reviews all changes before integration.

## 32. Recommended repository structure
Establish a clean, modular monorepository.

```
railwaffle/
  apps/
    desktop/
    cli/
  packages/
    engineering/
    geometry/
    track-generators/
    manufacturing/
    validation/
    catalog/
    inventory/
    mcp/
    cad-adapters/
    shared-contracts/
    ui/
  services/
    geometry-backend/
  engineering-data/
    schemas/
    scales/
    gauges/
    standards/
    rail-profiles/
    wheel-profiles/
    sleeper-profiles/
    commercial-track/
    printer-profiles/
    materials/
    references/
  tests/
    unit/
    integration/
    geometry/
    manufacturing/
    mcp/
    end-to-end/
    reference-cases/
  docs/
    Research/
    Engineering/
    Experiments/
    Milestones/
  scripts/
  assets/
    branding/
    interface/
  examples/
```

Adjust this structure if the initial architecture prototype demonstrates a better organization.
Document deviations and their reasoning.
Do not prematurely create dozens of empty packages or unnecessary abstraction layers.
Implement meaningful vertical slices.

## 33. Development milestones

### Milestone 0 — Foundation and feasibility
Objectives:

* Inspect environment.
* Initialize repository.
* Preserve research.
* Establish engineering data schemas.
* Prototype build123d/CadQuery.
* Prototype Manifold.
* Test export and independent mesh inspection.
* Inspect SolidCraft installation.
* Test MCP connection where available.
* Record dependency licenses.
* Establish testing and logging infrastructure.

Acceptance:

* A reproducible geometry test creates a dimensionally measurable solid.
* STL and STEP export capabilities are verified or limitations documented.
* Geometry backend choices are supported by actual test results.
* SolidCraft capabilities and limitations are documented.
* Engineering source data can be loaded and validated.

### Milestone 1 — First functional Track Workshop
Objectives:

* Working desktop application.
* Basic engineering database.
* Initial verified HO and N profiles.
* Custom scale and gauge support.
* Straight track generation.
* Circular curve generation.
* User-defined sleeper dimensions.
* Verified or user-measured rail profile input.
* Hybrid metal rail manufacturing.
* Interactive 3D preview.
* Parameter editing.
* Basic engineering warnings.
* STL export.
* STEP export where verified.

Acceptance:

* A user can launch the application.
* Select or create a scale profile.
* Generate a straight track section.
* Generate a curved section.
* Change dimensions.
* Preview the actual geometry.
* Inspect measurements.
* Export printable geometry.

No external CAD application or LLM is required.

### Milestone 2 — Printer-aware manufacturing
Objectives:

* Printer dropdown.
* Custom printer definitions.
* Bed visualization.
* Build volume checks.
* Calibration coupon generators.
* Basic connector system.
* Automatic segmentation.
* Basic print plate packing.

Acceptance:

* Oversized track geometry is automatically divided into valid printable segments or returns an actionable failure.
* Segments preserve intended alignment.
* Connectors are included in final fit checks.
* Printer limits can be modified.
* Calibration fixtures can be exported.

### Milestone 3 — Asset catalog and repeat printing
Objectives:

* SQLite catalog.
* Managed file storage.
* Asset previews.
* Search and filtering.
* Version history.
* Production revision selection.
* Repeat printing.
* Quantity selection.
* Batch exports.

Acceptance:

* A generated part can be saved.
* The application can be closed and reopened.
* The asset remains available.
* A user can generate a print order without rerunning the original generator.
* Previous asset revisions remain intact.

### Milestone 4 — SolidCraft round-trip and MCP
Objectives:

* CAD adapter interface.
* SolidCraft capability discovery.
* Send-to-CAD workflow.
* Receive-from-CAD workflow.
* Revision comparison.
* Imported geometry validation.
* MCP server.
* MCP client.
* CLI parity for core operations.

Acceptance:

* A RailWaffle track asset can be exported or transferred into SolidCraft.
* The asset can be modified externally.
* The resulting geometry can be imported into RailWaffle.
* A new catalog revision is created.
* Original geometry and parameters remain preserved.
* The returned asset can be prepared for repeat printing.

If the installed SolidCraft version cannot support part of this workflow, implement verified file-based interoperability as a fallback and document the blocker.

### Milestone 5 — Physical testing
Objectives:

* Generate test coupons.
* Generate short straight sections.
* Generate curved sections.
* Test metal rail retention.
* Test connector fit.
* Test gauge accuracy.
* Test assembly repeatability.
* Collect rolling stock results.

Acceptance:

* Physical measurement results are recorded.
* Calibration values can be applied to subsequent generation.
* Manufacturing readiness and physical verification are distinguished.
* Failed test cases become tracked improvement tasks.

Physical tests requiring user equipment must be presented as clear tasks for the owner. Never fabricate results.

### Milestone 6 — Advanced trackwork
Objectives:

* Transition curves.
* Endpoint connection solver.
* S-curves.
* Elevation profiles.
* Basic banking.
* Operational left and right turnouts.
* Rail fabrication jigs.
* Engineering compatibility checks.

Acceptance:

* Advanced paths preserve valid geometry.
* Turnout geometry is verified against appropriate references.
* Manufacturing output is independently inspected.
* Experimental components are clearly identified.

### Milestone 7 — Commercial compatibility and inventory
Objectives:

* Commercial measurement wizard.
* Adapter generation.
* Track family profiles.
* Physical inventory.
* Manufacturing requirements.

Acceptance:

* A measured commercial track profile can be created.
* A compatible adapter can be generated and dimensionally inspected.
* Inventory-aware manufacturing orders correctly calculate missing quantities.

### Milestone 8 — Complete Layout Designer
Objectives:

* Table and room dimensions.
* Track graph.
* Procedural track drawing.
* Catalog component insertion.
* Endpoint snapping.
* Elevation editing.
* Layout validation.
* Manufacturing selected sections.
* Manufacturing entire layouts.

Acceptance:

* Users can create a connected model railroad.
* Procedural and catalog assets coexist.
* The system can identify invalid connections.
* Printable component requirements can be generated from the layout.

### Milestone 9 — Infrastructure and advanced systems
Potential features:

* Bridges.
* Trestles.
* Viaducts.
* Tunnel portals.
* Retaining walls.
* Platforms.
* Turntables.
* Roundhouses.
* Catenary.
* Trackside accessories.
* Modular terrain.
* Advanced clearance simulation.

These should reuse the existing geometry, engineering and manufacturing engines.
Do not prioritize them over reliable track generation.

## 34. Intellectual property and dependency policy
RailWaffle must be an original implementation.
Research existing applications to understand techniques, standards and user needs.
Do not copy proprietary code, commercial interfaces or protected assets.
Use open-source dependencies only when their licenses are compatible with the project's intended distribution.
Maintain:

* Dependency inventory.
* License register.
* Third-party attribution.
* Source references.
* Software bill of materials where practical.

Pay particular attention to:

* OCCT licensing.
* build123d.
* CadQuery.
* Manifold.
* SolidCraft.
* MCP SDKs.
* Slicer integrations.
* Commercial track databases.
* GPL/AGPL projects.
* Redistribution rights for engineering standards.

Do not assume publicly accessible data can automatically be redistributed.
If licensing remains uncertain, implement a user-supplied import mechanism and document the issue.
Do not make an irreversible licensing decision without owner approval.

## 35. Development workflow
For every development task:

1. Read the relevant research and specifications.
2. Identify the engineering requirements.
3. Identify unresolved assumptions.
4. Research primary sources when necessary.
5. Establish acceptance criteria.
6. Implement the smallest meaningful working feature.
7. Write automated tests.
8. Execute tests.
9. Inspect generated outputs.
10. Update documentation.
11. Update the Kanban board.
12. Record the results.
13. Commit working changes.
14. Proceed to the next justified task.

Prefer incremental vertical slices over disconnected systems that cannot yet be used.
Do not add features merely to create the appearance of progress.
Do not hide broken functionality behind mocked success messages.
Keep the application runnable throughout development.

## 36. Immediate first implementation task
Begin with Milestone 0 and then proceed directly into Milestone 1.
The first useful demonstration must be a functional RailWaffle Track Workshop.
It should allow the user to select:

* HO or N scale.
* Custom scale and gauge.
* Straight or curved track.
* Length.
* Curve radius.
* Curve angle.
* Sleeper dimensions.
* Sleeper spacing.
* Rail profile.
* Manufacturing mode.
* Printer profile.

The application should generate actual procedural track geometry and display it in an interactive 3D viewport.
The user should be able to inspect:

* Overall dimensions.
* Nominal gauge.
* Inner and outer rail lengths.
* Sleeper count.
* Track endpoints.
* Engineering warnings.
* Printer fit.

It should allow exporting valid geometry to STL and supported CAD formats.
Use verified dimensions from the accompanying research wherever available.
Where sleeper or manufacturer-specific rail dimensions are missing, expose clearly labeled experimental user-defined dimensions rather than inventing standards.
The first physical test asset should be a small hybrid track calibration section containing rail seat variations and gauge verification features.
Provide a simple way for the owner to export and print this test using their Bambu Lab printer.
Do not claim physical validation until measurements are supplied.

## 37. Final definition of the product
RailWaffle is not simply a model railroad layout planner.
It is not simply an STL generator.
It is not a frontend that depends on an AI model to create every CAD part.
RailWaffle is a complete procedural railroad engineering and manufacturing platform that lets users:

* Design any practical track geometry.
* Select any supported or custom scale.
* Understand operating limitations.
* Experiment beyond recommendations.
* Manufacture components on their own printers.
* Modify designs in external CAD software.
* Maintain a permanent collection of finished assets.
* Print replacement or additional components on demand.
* Eventually design and manufacture entire model railroads.

Build the engineering foundation first, preserve the user's freedom to experiment, and maintain a high standard of software usability and dimensional accuracy.
Begin now by reading the supplied research report, inspecting the development environment, creating the initial Kanban and architecture documents, and implementing the first geometry feasibility tests.
Continue into the working Track Workshop once the foundation tests pass.
