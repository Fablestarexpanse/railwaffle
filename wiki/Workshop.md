# Track Workshop

Choose **Commercial track…** to save measurements with their source and uncertainty. The [physical test list](../docs/PHYSICAL_TESTS.md) tracks the open hardware checks.

Open **Measured straight adapter** in the same dialog to export STL and STEP using two compatible saved profiles. [Adapter guide](../apps/desktop/README.md#measured-straight-adapter)

In **Asset catalog**, add a saved package to a repeat order. Enter **Sets on hand**, choose **Save stock**, then turn on **Use stock on hand** to plan plates for the missing sets. [Catalog guide](../apps/desktop/README.md#asset-catalog)

Choose **S-curve** for a flat-print transition between opposite bends. Enter the length and signed end curvatures. In **Layout**, snap it between pieces with matching curvatures at the joints. [Workshop guide](../apps/desktop/README.md)

On a **Circular curve**, enter **Outer rail lift (mm)** to bank the curve. Export the whole piece flat and fit separate metal rails. **Layout** checks the bank angle as well as the curve radius at each joint. [Banked circular track](../apps/desktop/README.md#banked-circular-track)

On a **Transition curve**, set signed rail cross-level at each end to join level and banked pieces. An end set to zero is level. Export the whole part flat. [Cant transition guide](../apps/desktop/README.md#transition-into-or-out-of-a-bank)

Choose **Turnout base** to make an experimental flat-print base with long ties for handlaid rail. Set the hand and frog number, then export STL, STEP and a full-size gauge-line guide. [Turnout guide](../apps/desktop/README.md#experimental-turnout-base)

For **NMRA HO** or **NMRA N**, export a **Frog test coupon** from the same panel. It shares the turnout's hand and frog number. Edit the flangeway width and depth to try print tolerances before fitting an assembled turnout. [Turnout guide](../apps/desktop/README.md#experimental-turnout-base)

Enable **Include flared guard rails** to add both stock rails and guards, then read the check gauge, span and guard gap from the export result. [Turnout guide](../apps/desktop/README.md#experimental-turnout-base)

Enable **Print frog and guards with base** to export the integrated prototype. Use its guide for the remaining metal rail and switch hardware. [Integrated turnout](../apps/desktop/README.md#integrated-turnout-prototype)

The Workshop opens on a 120 mm straight. Choose a straight, circular curve, or transition curve and use the geometry fields or **Edit shape** to drag the free endpoint. Whole straights can print their own rails. Use hybrid metal rails for other generators.

Use **Layout** to snap track pieces to open ends. Choose **Elevation** to enter a target height or grade, lock individual piece grades, and smooth the joints with adjustable vertical easements. **Check 3D joints** shows the planned approaches from both sides and flags grade mismatches. **Printable grade supports** exports separate risers to seat a straight or a circular curve at its planned end heights after printing. Curved exports include the installed end grades and maximum rail height difference. [Layout and elevation guide](../apps/desktop/README.md#layout-and-elevation)

Enter a **Layout name**, then choose **Save layout**. Choose it from **Saved layout** and select **Open layout** to pick up with the same joints and elevation inputs. [Layout and elevation guide](../apps/desktop/README.md#layout-and-elevation)

Drop an authorized image or PDF into **Layout** to set a scalable reference. Choose its page or frame, then use **Calibrate image** with two points a known distance apart. Select inches or millimetres and apply the measurement. Save the layout to keep the calibration and overlay settings. [Layout reference guide](../apps/desktop/README.md#layout-reference-images)

**Printable vertical transition** exports a flat-bottom replacement for the eased span between two compatible straights. The package gives cutback distances and placement instructions for fitting continuous metal rail. [Layout and elevation guide](../apps/desktop/README.md#layout-and-elevation)

Turn on **Wooden tie jig** in **Export…** for a tray with pockets at the generated tie positions. Size the pockets to your measured stock and configure optional push-out ports, a full-length centerline groove and a minimum-wall check. Use masking tape to lift the ties together and transfer them to the roadbed. [Wooden tie jig guide](../apps/desktop/README.md#wooden-tie-jig)

Choose timber or concrete tie presets, seeded spacing and skew, or optional decorative details. Mounting holes are paired between sleepers with adjustable tie spacing, pair count, and diameter.

For joined straight pieces, choose an end configuration under **Fastening**. A **Drop-in dovetail** lowers into the socket and resists pulling straight apart when flat. Lift to release. Connector clearance starts at 0.40 mm on each side and at the back, with a 0.30 mm minimum on new joints.

Export STL and STEP or plan a print plate in **Manufacturing plan**. The installation guide covers downloads, `startup.bat`, and `upgrade.bat`. [Workshop guide](../apps/desktop/README.md) · [Windows setup](../docs/INSTALL_WINDOWS.md) · [Roadmap](Roadmap.md)
