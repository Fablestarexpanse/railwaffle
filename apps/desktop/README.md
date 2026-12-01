# RailWaffle desktop

From this directory, run `npm ci` and `npm run tauri dev` with Rust, Node.js, and `uv` on `PATH`. The native app starts the Python core on the first RPC call. Set `RW_CORE_DIR` to point to another checkout of `core`.

For browser development, run `uv run rw rpc --http 8765` from `core`. Run `npm run dev` here and open `http://localhost:1420` so the browser has the origin allowed by the core.

Run the frontend build with `npm run build` and the relay tests with `cargo test --manifest-path src-tauri/Cargo.toml`.

## Fully printed straight track

Choose **Straight track**, then select **Fully printed (straight track)** under **Manufacturing mode**. Export STL or STEP, or plan the complete part on a printer bed with connectors set to **None**. The rails use a solid rectangular section over the flat base. The rail dimensions reference supplies the rail's height and top width. Gauge is the gap between the inner faces at the rail tops.

This mode is experimental for display and unpowered rolling stock. Ordinary print material cannot conduct track power. Check wheel fit and wear on a short part before building a layout. The Workshop returns to hybrid metal rails when you switch to a curved generator.

## Visual sizing and tie styles

The Workshop opens on a 120 mm straight with a live preview. Circular and transition curves start with editable defaults. Choose **Edit shape** in the preview toolbar and drag end B while A stays fixed. Drag a plain straight sideways to bend it into a circular curve. Joined and fully printed straights resize along their axis. Drag a transition to change length while keeping its start and end curvatures. The dimension fields update when you release the handle. The focused handle also accepts the arrow keys, with Shift for larger steps.

Under **Ties**, choose the scale default, a rectangular timber preset, or a stepped concrete preset. The dimensions shown there are the resolved tie length, width, and thickness. You can override them in **Advanced**. Turn on **Irregular spacing** for deterministic variation, and optionally **Slightly skewed ties**. Change the seed to get a new pattern. Rail gauge and path remain the same.

The timber preset uses the 8 ft 6 in, 7 × 9 in example. The concrete preset uses nominal dimensions from one Metrolinx drawing and simplifies its section into printable steps. [Michigan DOT timber specifications](https://www.michigan.gov/mdot/-/media/Project/Websites/MDOT/Travel/Mobility/Rail/State-Owned-Rail/2015-Railroad-Specifications-Except-Dearborn-Kzoo.pdf) · [Metrolinx concrete tie drawing GTS-2004](https://assets.metrolinx.com/image/upload/v1738374412/Documents/Engineering/GTS_2004.pdf)

## Joining and mounting track

Under **Fastening**, select **Socket A and tongue B** on straight pieces to repeat the same part. The tongue drops into the open socket on the next part. Each single-ended option leaves a plain end for a terminal piece. The joiner aligns and supports the pieces for gluing or baseboard mounting. Fit-test a short print before committing to a layout.

Choose **Drop-in dovetail** under **Joiner style** for a flared tab that resists pulling the pieces straight apart. Use the same style and clearance on both pieces. Lower the tab vertically into the socket and lift it to release. The baseboard, track pins, or glue can hold the pieces down when a permanent installation is desired. **Joiner clearance** defaults to 0.40 mm on each side and at the back. New joints and cut connectors require at least 0.30 mm. Check a short print before choosing between 0.30 and 0.50 mm for your filament and printer.

Turn on **Mounting holes** to bore two side-by-side holes through the base at each selected gap. Set **Ties between pairs** to control spacing, and either enter a **Number of pairs** or leave it empty to fit as many as possible at that interval. The default interval is six ties. Patterns are centered as closely as the available gaps allow. If you use irregular ties, gaps are counted by tie rather than by millimeters.

The hole diameter is editable. Online suppliers list 0.55 mm shanks for PECO SL-14 and 0.95 mm shanks for ST-280. The matching suggested CAD holes are 0.80 and 1.20 mm, with 1.20 mm as the default. Check the specific nail, hole, and head clearance on a trial print. [Squires track pins](https://www.squirestools.com/wp-content/uploads/S26-Fittings.pdf)

Treat fastened parts as whole pieces in manufacturing. The envelope includes the tongue. The end joiner is plastic, so hybrid track still uses its usual metal rail joiners where electrical continuity matters.

## Printed details

Under **Printed details**, toggle **Tie plates** independently and set **Fasteners** to **None**, **Square spike heads**, or **Rectangular clip blocks**. These simplified details sit on the sleeper outside each rail or rail seat. They leave the gauge and metal-rail contact surfaces unchanged.

Leave **Detail size (mm)** empty to size the features from the sleeper width, or enter a size that fits your design and printer. The selected FDM nozzle triggers a warning for features narrower than its nominal diameter. A clear width check still leaves layer-height and slicer behavior to verify. Switch both detail controls off for the plain part.

## Transition track

Choose **Transition curve** and enter its length and signed start and end curvatures in 1/mm. Zero is straight, positive bends left, and negative bends right. For a 457.2 mm radius use approximately 0.0021872266. Export the whole part as STL and STEP, or open **Manufacturing plan** for automatic cuts or manual cut stations. Enter protected intervals to keep joints out of selected areas. At a safe cut, choose **Flat tongue and open-top slot** to add a connector. The 300 mm HO reference used a 5 mm wide, 1 mm long, 0.9 mm tall tongue with 0.40 mm clearance and a cut at 150 mm. Keep parts flat when slicing. The visible rails represent the separate metal rails that fit the printed seats. [Transition RPC and CLI](../../core/README.md#planar-transition-rpc)

Choose **S-curve** for a smooth connection between bends in opposite directions. The preset uses the circular radius and direction in the Workshop, or starts with a left bend at 457.2 mm radius. Edit the length and both end curvatures for your layout. Use each adjoining curve's signed inverse radius in travel order. Equal and opposite end curvatures give parallel end tangents. The part prints flat and uses separate metal rail.

## Commercial track measurements

Choose **Commercial track…** under **Production**. Enter the manufacturer, family, component, measured scale, source, linear uncertainty and measured track gauge. Optional fields cover the rail profile, roadbed, tie spacing, joiner, connection height, curve radius, component length and turnout angle. Record angular uncertainty when you enter an angle. A part number helps identify the exact specimen.

**Save measured profile** keeps the observation in the current project. To reopen it, choose it under **Saved measured profiles**. Repeat submissions of the same reading reuse the record. Changed measurements can be saved as a separate observation. [CLI commands](../../core/README.md#commercial-track-measurements)

### Measured straight adapter

Open **Measured straight adapter** under **Commercial track…** and choose two saved profiles with tangent ends. Each needs measured gauge, rail height, railhead width, rail-foot width and the vertical distance from the same bench surface to its rail top. A is at the start of the export. The tool uses a shared gauge and rail section within the recorded uncertainties and eases between the end heights.

Set length, maximum grade, rail-seat clearance, and the joiner recess length and depth. **Export straight adapter…** saves verified STL and STEP with assembly notes. Print flat, fit continuous metal rails through the adapter, and use separate joiners. [Physical test list](../../docs/PHYSICAL_TESTS.md)

## Experimental turnout base

Choose **Turnout base** in the Workshop, select HO or N in **Scale**, and set the hand and frog number. The preview shows both routes and circles the theoretical frog. The branch runs straight through the frog. **Export turnout base…** saves verified STL and STEP, a `RAIL_GUIDE.svg`, and assembly notes. A selected printer must fit the whole base.

Print the base flat. Print the guide at **100%** or **actual size** and measure its 50 mm scale bar before using it. The guide shows the inner edges of the railheads. Fit the metal rail, switch points, frog, guard rails and throw mechanism separately. A working turnout needs physical checks of gauge, flangeways and wheel travel.

For **NMRA HO** and **NMRA N**, use **Frog test coupon** below the turnout preview. It shares the turnout's hand and frog number. Leave the flangeway fields blank to use the displayed defaults, or enter a width and depth within the shown limits. Export STL and STEP, print flat, then measure across the parallel channel walls and down from the running surface. The clipped nose and wing rails let you measure F1, the gap at the frog. [NMRA S-3.2](https://www.nmra.org/sites/default/files/standards/sandrp/Mech/S/s-3.2_track_standard_scale.pdf)

Turn on **Include flared guard rails** to add both stock and guard rails to the coupon. The export reports check gauge, span and the guard gap on both routes. The guarded N default uses a 0.75 mm frog gap so those dimensions can all fit the reference limits at 9.00 mm track gauge. Use the coupon for gauge and print-fit checks. [Guard-rail placement](https://www.nmra.org/sites/default/files/standards/sandrp/General/RP/rp-13.5.pdf) · [Flangeway flares](https://www.nmra.org/sites/default/files/standards/sandrp/General/RP/rp-13.8.pdf)

### Integrated turnout prototype

For **NMRA HO** or **NMRA N**, turn on **Print frog and guards with base**. The preview shows the printed railheads. It recalculates the lead and exit length to fit the straight frog section, so use the guide from the same export for rail placement. Choose **Export integrated turnout…** for STL, STEP, assembly notes, and the 1:1 guide. The notes specify the matching metal rail profile.

Print flat, lay the remaining metal rails, and fit switch points and a throwbar. Check track gauge, check gauge, span and both flangeways on each route before rolling a wheelset through. [M6 physical acceptance](../../docs/Milestones/M6.md)

## Banked circular track

Choose **Circular curve** and enter **Outer rail lift (mm)**. The value sets the height difference between the rail centers, and the curve direction determines which rail goes up. Leave it blank or set it to zero for level track. The underside stays flat and the sloped seats accept separate metal rails. Use **Export…** to export the whole part as STL or STEP.

Layout joins require matching rail angles. Constant bank runs all the way to each end. Banked curves use unskewed ties and direct export. Set lift to zero to use mounting holes, a wooden tie jig, grade supports, or manufacturing cuts. The geometry refuses rolls over 10° or a base too thin for the lift. Rail fit and running performance still require a physical trial.

### Transition into or out of a bank

Choose **Transition curve**. Enter the adjoining pieces’ signed curvatures and set **Start cross-level (mm)** and **End cross-level (mm)**. Cross-level is left rail height minus right rail height in the A-to-B direction. Leave a level end blank or set it to zero. For a transition from a level straight to a left curve at 457.2 mm radius with 0.75 mm outer rail lift, enter start curvature and cross-level of zero, end curvature of `0.0021872266` and end cross-level of `-0.75`.

The cross-level eases in and out between the end heights. Choose **Layout** to snap the transition between the adjoining pieces. The joint checks compare both curvature and rail angle. Export the whole transition through **Export…**, print it flat, and fit continuous metal rails. Physical running clearance remains to be verified.

## Layout and elevation

Open **Layout** and choose **Place first piece**. Set up your next track in the Workshop, select an open end and the end of the current piece, then choose **Snap current piece**. The solver checks matching gauge, rail profile, rail-top height, and curvature. For example, use a transition between a straight and a circular curve. **Remove last piece** reopens the joint it occupied. The plan stays available as you switch views during the session. The plan shows centerlines and open ends.

Enter a **Layout name** and choose **Save layout** to keep the placed pieces, open ends, and elevation inputs. To resume later, choose it under **Saved layout** and select **Open layout**. Saving after an edit updates that layout. Choose **New layout** to start another. RailWaffle asks before clearing unsaved edits when you open or start a layout. Saved layouts are included in the [project catalog backup](#catalog-backup-and-restore).

Open **Elevation** in the layout to set a starting rail height and a target end height or route grade. To reach a target height, RailWaffle distributes the remaining rise across unlocked pieces by their horizontal lengths. Enter a percentage to lock a piece's grade in the direction shown in the table. The chart and table show the resulting rail heights and flag grades above your adjustable warning threshold. A 2% grade rises 2 mm per 100 mm of horizontal run. The 2% default reflects NMRA guidance on locomotive performance and train length. [NMRA layout planning guide](https://www.nmra.org/beginners-guide-part-2-layout-planning)

Turn on **Smooth grade changes** when the plotted route has a grade break. Set a **Default easement length** or override it for one joint. Enter `0` to leave that joint sharp. Each blue curve spans an equal distance on each side of its joint and matches the adjoining grades at its ends. The table reports the smoothed heights at piece ends and the original tangent grades. The route keeps its starting and ending elevations. Shorten any curves that overlap or extend past the adjoining pieces.

Choose **Check 3D joints** to compare both approaches at each planned rail joint. The results show joint rail height, the grade on each side in travel order, and any mismatch.

Under **Printable vertical transition**, pick a straight-in-plan easement and export STL and STEP. Use the same benchwork elevation as adjoining risers and follow `ASSEMBLY.md` for the replacement span and cutbacks. The underside prints flat and the rail seats follow the vertical curve. The prototype uses hybrid track with unskewed ties and omits mounting holes and end joiners. Fit continuous metal rail through the eased span. Test rail seating and wheel travel on a physical sample before installation.

**Printable grade supports** exports separate, flat-bottom risers for a selected straight or circular curve. Choose the support count, length, and benchwork elevation. Length is measured horizontally for a straight and along the flat track centerline for a curve. Leave benchwork blank to place it 2 mm below the lowest estimated base in the route. Use the same benchwork elevation for pieces sharing a bench. The STL and STEP package includes `ASSEMBLY.md` with positions, heights, and placement directions. Dry-fit the track before gluing it to the sloped tops.

A rigid curve tilted to meet the planned rail heights changes grade along the curve. It also creates cross-level, a height difference between the two rails. The export reports both end grades, the grade range, and the maximum rail height difference. Use those values when checking the fit to neighboring pieces. **Check 3D joints** evaluates the planned route.

The riser exporter skips pieces crossed by an easement. Crossing and clearance checks are planned.

### Layout reference images

Drop an authorized PNG, JPG, TIFF, SVG or PDF onto **Layout**, or open **Reference image** and choose a file. Select a page for a PDF or a frame for a multipage TIFF. Set **Image width (mm)** to scale it proportionally and use **Image left X** and **Image top Y** to place its top-left corner. X increases to the right and Y increases up the plan.

Choose **Calibrate image**, click two points a known distance apart, enter their distance in inches or millimetres, and choose **Apply calibration**. RailWaffle keeps the first point fixed, scales the full image proportionally, and saves the points and distance with the layout. Pick points far apart for a more reliable scale. A manual width edit or a change of page or frame clears the calibration. Moving the image keeps the measured scale. This procedure sets a uniform scale. Perspective correction and manual tracing are planned.

**Original** shows the image, **Overlay** shows the image with placed track, and **Converted** shows placed track by itself. Use **Source opacity** to adjust the overlay. You can name and save a reference-only layout before placing track. The original stays with the project, and reopening restores the selected page, placement, opacity and view. Reference files may be up to 12 MiB. Raster pages may be up to 48 megapixels, and SVGs should be self-contained. [Importer roadmap](../../docs/IMAGE_TO_LAYOUT.md)

## Wooden tie jig

Set the track shape and tie spacing in the Workshop. Seeded variation and skew carry through to the jig. In **Export…**, turn on **Wooden tie jig** and enter the length, width, and thickness of a finished tie measured with calipers. The app fills in the current track's tie dimensions as a starting point. **Pocket clearance per side** starts at 0.30 mm. Choose STL or STEP. Test-fit a few ties before printing a long jig. The export checks the tray footprint against the selected printer.

Under **Jig options**, switch **Push-out ports**, **Centerline groove**, and **Check minimum wall thickness** on or off independently. All three start enabled in the Workshop. Push a stuck tie from below with a blunt probe through its port. Adjust port diameter or the width and depth of the recessed centerline. The groove follows the full track path through the pocket floors and the walls between pockets. On arcs over 180°, it ends at the track endpoints to avoid crossing the ends inside the tray. Use the groove to line up the transfer tape with the roadbed centerline. The wall check uses the selected nozzle diameter, or 0.40 mm without a printer. Enter a custom minimum for the separators and the rim around each port. The exporter always refuses overlapping pockets.

Adjust **Floor thickness** for the stiffness you want. **Pocket depth** starts at half the tie thickness and must leave the tie standing proud of the tray for tape pickup.

Print the jig flat with a solid pocket floor. The A1 mini reference sliced without bridges with eight bottom shell layers at 0.20 mm and supports disabled. Drop the ties into the open pockets, press masking tape across their exposed tops, then lift and transfer the row to the glued roadbed. Remove the tape after the adhesive takes hold. Use track gauges when securing the rails to the wood. [Fast Tracks tie jig instructions](https://handlaidtrack.com/wp-content/uploads/ug13.pdf) · [NMRA guide to laying track](https://www.nmra.com/beginners-guide-part-4-laying-track)

## Calibration results

Under **Test prints**, export a calibration kit and follow its `PRINT_AND_TEST.md`. Open **Calibration results…** to import the filled worksheet and its original `kit.json`. Look up the kit ID to see previous submissions and expand a run for its print setup, measurements, and optional connector observations. [Worksheet fields](../../core/README.md#calibration-results)

To apply a seat result, select the named printer profile used for the measurement. Open the saved run, enter the material for this design, and choose **Use … mm gap change** on an eligible rung. Leave **Kit manifest path** pointing to the original manifest. RailWaffle fills the clearance per side and saves the measurement reference with the design. Enter the same material when planning manufacture. Use **Remove seat calibration** to restore the scale's starting clearance.

## Asset catalog

Open **Asset catalog** and choose **Save new asset** to save the current design. Search by name or scale, filter by track type, and use **Saved revision** to view any version. **Edit saved design** loads the stored parameters into the Workshop.

Select a catalog revision that matches the current design, then open **Manufacturing plan**, select a printer, and recalculate. **Attach geometry to catalog** saves the verified STL and STEP files for the selected revision. Back in the catalog, choose **Use for production** on the package you want to use.

Choose **STEP exchange** on an original whole-track package to send a copy to SolidCraft and review a returned edit. The Workshop saves the edit as its own catalog revision and keeps the source revision available. [STEP exchange guide](../../docs/CAD_Integration/STEP_HANDOFF.md)

For repeat printing, choose **Add to repeat order** on each saved package, enter the quantities, and select a printer and material. **Plan repeat order** checks the saved mesh and shows estimated plate count, volume, filament, rails, and connectors. **Export repeat order** saves the verified plates under the project's `repeat-print` folder. Import one numbered STL per slicer plate and keep its flat orientation with supports disabled. Review any placement changes the slicer makes.

To use pieces you already have, enter **Sets on hand** and choose **Save stock**. One set contains every printed piece from that package, including all segments of a split design. Stock belongs to the exact saved revision and package shown on the order line. Turn on **Use stock on hand** before planning to see how many sets you need, how many are available, and how many to print. If stock covers the order, there are no plates to export. Update the count when pieces are printed or used. Planning and exporting leave the saved count intact.

If an older revision is refused for an unsupported underside, open it with **Edit saved design** and save it as a new revision. Attach a fresh manufacturing plan to that revision and select its verified package for production.

## Catalog backup and restore

Close RailWaffle and any standalone core processes, then copy the project's entire `.railwaffle` folder. It contains the SQLite catalog, saved layouts, reference originals and managed track files. To restore, copy that folder into a new project directory and set `RW_PROJECT_ROOT` to that directory before opening RailWaffle. Open the catalog and check a saved revision's managed geometry before making a new print order.
