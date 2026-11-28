# RailWaffle Engineering Foundation: Standards, Geometry, Manufacturing and SolidCraft/MCP Integration (Research Report, November 2026)

SolidCraft is a real, publicly documented open-source CAD product: a parametric CAD application written in Rust, licensed MIT OR Apache-2.0, with a built-in MCP server that runs headless or bridged to a live desktop session.\[1\] RailWaffle can therefore integrate with it as specified. Because SolidCraft describes itself as "early but usable for simple parts," it should be treated as an optional editing target rather than the system of record.\[1\] A deterministic RailWaffle geometry core, built on an Apache/LGPL-licensed kernel (OCCT through build123d/CadQuery, plus Manifold for mesh booleans), should own all validated geometry.

## TL;DR
- **The standards base exists, but it has to be modelled as separate, versioned rule sets.** NMRA S-3.2/S-4.2/RP-15.1/RP-12.3, MOROP NEM 010/110/310/120, the 2mm Scale Association 2FS standard and the P4/EM society standards publish traceable values. Some combinations are incompatible even when the gauge is identical: NMRA N wheels (K max 8.20 mm) on NEM N track (C min 8.1 mm) is one.\[2\] The pairing, not the gauge, decides interoperability.
- **The geometry is well understood.** Arcs, offsets, clothoids (Bertolazzi–Frego G1 fitting), frog-angle/lead formulas and no-fit-polygon nesting are mature and published. The main risks are manufacturing data (printed rail retention, creep, per-printer accuracy) and per-manufacturer commercial track dimensions. Most of these are unpublished and must be measured.
- **Build RailWaffle as a deterministic core.** It should expose an MCP server and act as an MCP client to SolidCraft, FreeCAD MCP servers and others, using the 2026-07-28 MCP revision while staying compatible with older peers. SolidCraft's MCP server was observed reporting protocol version 2025-06-18, so the client must negotiate down.\[3\] RailWaffle should never treat an externally edited mesh as validated parametric geometry.

---

## 00 Master Index and Decision Register

| ID | Decision | Basis | Status |
|---|---|---|---|
| D-01 | Scale ratio, model gauge and prototype gauge are independent fields | NEM 010 (2011) separates nominal size, ratio and gauge groups; OO/EM/P4 share 1:76.2 with three gauges | Adopt |
| D-02 | Each standard is a versioned rule set; values never merge across bodies | NMRA vs NEM N-scale conflict (see 04) | Adopt |
| D-03 | Geometry core = OCCT-based B-rep (build123d/CadQuery) + Manifold for mesh booleans | Licences verified (Apache-2.0 / LGPL-2.1 with exception) | Adopt, prototype first\[4\]\[5\]\[6\] |
| D-04 | SolidCraft = optional round-trip editor via MCP; not authoritative | README self-assessment "early" | Adopt |
| D-05 | Do not bundle AGPL slicer profiles; import from user-installed slicers | PrusaSlicer/OrcaSlicer/BambuStudio are AGPL-3.0 | Adopt pending legal review |
| D-06 | Target MCP 2026-07-28 for RailWaffle's server; client supports 2025-06-18 → 2026-07-28 | Spec history; SolidCraft observed on 2025-06-18 | Adopt\[3\]\[7\] |

Machine-readable layout: each section below maps to `Research/NN_*.md`. Tables marked *dataset* map to `Engineering_Data/*` (CSV/JSON). The confidence scale is **H** (primary standard read directly in this research), **M** (primary document seen via extraction or a secondary quote, layout ambiguity possible) and **L** (secondary/community source).

---

## 01 Scales and Gauges

**NEM 010 (MOROP, "Scales, Nominal Sizes, Gauges", Binding Standard, Edition 2011, first English edition)** defines nominal sizes and ratios: Z 1:220, N 1:160, TT 1:120, H0 1:87, S 1:64, 0 1:45 ("in some countries the scale 1:43.5 is also used"), I 1:32, II 1:22.5, III 1:16, V 1:11, VII 1:8, X 1:5.5. Model gauges run 4.5, 6.5, 9, 12, 16.5, 22.5, 32, 45, 64, 89, 127, 184 and 260 mm. Prototype gauges fall into groups: 1250–1700 mm (no suffix), 850 to <1250 (m), 650 to <850 (e), 400 to <650 (i, or f in German-speaking countries) and 300 to <400 (p). NEM 010 also notes 72 mm and 144 mm gauges for 1:20 and 1:10. It says other gauges "not very common in Europe are contained in the American NMRA standards S1". It also states that exact-scale reductions (e.g. "Proto:87") "do not require their own standardization in the NEM."\[8\]

*Dataset: `scales/nem010_2011.csv`* (gauge in mm; status mandatory where NEM states binding; confidence H unless noted)

| Designation | Ratio | Std gauge | m | e | i/f | p | Source |
|---|---|---|---|---|---|---|---|
| Z | 1:220 | 6.5 | 4.5 | – | – | – | NEM 010:2011 Table 1 |
| N | 1:160 | 9 | 6.5 | 4.5 | – | – | NEM 010:2011 |
| TT | 1:120 | 12 | 9 | 6.5 | 4.5 | – | NEM 010:2011 |
| H0 | 1:87 | 16.5 | 12 (H0m) | 9 (H0e) | 6.5 (H0i/H0f) | 4.5 (H0p) | NEM 010:2011 |
| S | 1:64 | 22.5 | 16.5 | 12 | 9 | 6.5 | NEM 010:2011 |
| 0 | 1:45 (1:43.5 note) | 32 | 22.5 | 16.5 | 12 | 9 | NEM 010:2011 |
| I | 1:32 | 45 | 32 | 22.5 | 16.5 | 12 | NEM 010:2011 |
| II | 1:22.5 | 64 | 45 (IIm = "G") | 32 | 22.5 | 16.5 | NEM 010:2011 |
| III | 1:16 | 89 | 64 | 45 | 32 | 22.5 | NEM 010:2011 (M: table extraction) |

**NMRA ratios** (RP-15.1 Table 2 header): 1/2" 1:24, #1 1:32, O 1:48, S 1:64, OO 1:76.2, HO 1:87.1, TT 1:120, N 1:160, Z 1:220.\[9\] NMRA S-1.2 defines HO as 3.5 mm per foot (1:87.0857, usually 1:87.1). The same "H0/HO" therefore has two ratios: 1:87 (NEM) and 1:87.1 (NMRA).\[10\] Store both, and never round one into the other.

**British and fine-scale variants** (independent property sets):

| Name | Ratio | Gauge (mm) | Body | Confidence |
|---|---|---|---|---|
| OO | 1:76.2 (4 mm/ft) | 16.5 | Commercial / DOGA | M |
| EM | 1:76.2 | 18.2 | EM Gauge Society | M (secondary)\[11\] |
| P4 / Scalefour | 1:76.2 | 18.83 | Scalefour Society Digest 1.2 (Issue 2.4) | M\[11\] |
| S4 | 1:76.2 | 18.83 (finer flangeways 0.58) | Scalefour forum quoting standards | L |
| 2mm Finescale (2FS) | 1:152.4 | 9.42 min | 2mm Scale Association Standards (combined PDF, 2025) | H |
| FiNe | 1:160 | 8.97 (2FS minus 0.45) | 2mm Scale Association | M |
| British N | 1:148 | 9 | Commercial | L |
| Japanese N | 1:150 (Shinkansen 1:160) | 9 | Commercial | L |
| Japanese HO | 1:80 | 16.5 | Commercial | L\[10\] |
| Proto:87 | 1:87.1 | 16.48 nominal | NMRA S-3.1/S-4.1 via secondary | L\[12\] |
| American OO (NMRA) | 1:76.2 | 19.1–19.6 | NMRA S-3.2 | H\[13\] |

**Gauge-sharing hazards (same gauge, different stock):** 16.5 mm carries H0 (1:87), OO (1:76.2), On30 (NMRA says "On30 uses the same track geometry as HO") and 0e/Gn15. NEM 010 IIp covers 300 to <400 mm prototype on 16.5 mm. Wikipedia's "Gn15" article describes Gn15 as "G scale 1:22.5 scale trains running on H0/00 gauge (16.5 mm) track, representing minimum-gauge… railways" with a 15 in (381 mm) prototype gauge and a scale range of 1:22.5–1:29 (L). Sleeper length, spacing and clearance envelopes must come from the scale ratio and prototype. The gauge alone does not determine them. 45 mm carries Gauge 1 (1:32), IIm/G (1:22.5), Fn3 (1:20.3), 1:29 and 1:24 (G-scale variants per secondary sources).\[14\]

**Unverified or missing in this pass** (keep as `status: "unverified"` records, no values): T scale, ZZ, TT:120 vs British TT (3 mm), SM32, SM45, 7/8" (1:13.7), 16mm Association, G1MRA, Gauge 2 (64 mm → 2 in history, secondary only),\[15\] ride-on gauges (5", 7¼", 7½"), ScaleSeven, Proto:48, HOn30 vs HOe naming, OOn3, Sn3½. NMRA S-3.2 gives track values for HOn2, Nn3, Nn2, On2, On3, Sn3 and In3 (see 04).\[13\] Their ratios must be taken from S-1.2, which was not fully extracted here.

---

## 02 Rail Profiles

**NMRA RP-15.1 "Rail" Table 1** (nominal inches; "Nominal dimensions only are shown"; "No dimension is shown for web thickness"; hard-drawn rail preferred, "soft drawn or annealed rail is not recommended").\[9\] Code = A in thousandths of an inch. C is railhead width (confirmed by NMRA TN-12, 2015).\[16\] The meanings of B, D, F, H and R must be read from the RP-15.1 figure, which did not extract. **Confidence H for values, M for letter semantics.**

*Dataset: `rail_profiles/nmra_rp15_1.csv`*

| Code | A height in (mm) | B | C head width in (mm) | D | F | H | R |
|---|---|---|---|---|---|---|---|
| 297 | .297 (7.54) | .250 | .125 (3.18) | .050 | .083 | .062 | .016 |
| 250 | .250 (6.35) | .224 | .112 (2.84) | .044 | .073 | .055 | .014 |
| 208 | .208 (5.28) | .188 | .094 (2.39) | .038 | .063 | .047 | .012 |
| 172 | .172 (4.37) | .156 | .078 (1.98) | .031 | .052 | .039 | .010 |
| 148 | .148 (3.76) | .132 | .066 (1.68) | .026 | .044 | .033 | .009 |
| 125 | .125 (3.18) | .125 | .063 (1.60) | .021 | .035 | .028 | .007 |
| 100 | .100 (2.54) | .090 | .045 (1.14) | .018 | .030 | .023 | .006 |
| 83 | .083 (2.11) | .080 | .040 (1.02) | .016 | .027 | .020 | .005 |
| 70 | .070 (1.78) | .070 | .035 (0.89) | .014 | .023 | .017 | .004 |
| 55 | .055 (1.40) | .055 | .028 (0.71) | .011 | .018 | .014 | .004 |
| 40 | .040 (1.02) | .040 | .020 (0.51) | .008 | .013 | .010 | .003 |
| 32 | .032 (0.81) | .032 | .016 (0.41) | .006 | .011 | .008 | .003 |

Codes 60, 75, 80, 200 and 332, along with Code 138 (cited by NASG for S hi-rail) and other manufacturer profiles, are **not in RP-15.1 Table 1**.\[17\] They are manufacturer profiles and must be stored as `source_type: manufacturer` or `measured`.

**NEM 120 (Recommendation, Edition 2010):** the profile number is "the height of the dimension A in mm multiplied times ten". Head side inclination is 15°±3°. Connectors "should be about four times the height of the rail". Note 8: "enough space for the maximum flange height of the rolling stock must remain."\[18\]

**Parametric representation:** store each profile as a closed 2D polyline/arc loop in the rail's local frame (origin at the gauge-line point, 14/16 in or a defined depth below the head, per standard). Use named parameters (`height, head_width, head_depth, web_thickness, foot_width, foot_thickness, head_radius, fillet_r, inclination_deg`), and give each parameter its own provenance and `measured|nominal` flag. Use the profile both for sweeping and for joiner/chair socket clearance. Bullhead, grooved/girder (RP-15.1 permits "Girder Rail (self-flanging)" departing only where needed) and tubular tinplate rail are separate profile families.\[9\] **Gap:** no verified cross-sections for bullhead (C&L/Exactoscale), Peco/Atlas/ME/Kato actual profiles, or tubular rail.

---

## 03 Sleepers and Fasteners

No primary sleeper-dimension tables (AREA/AREMA, BR, DB) were verified in this pass. This is a priority gap, and no values are given here. What is verified:
- **Templot "plug track"** (Martin Wynne; Templot 228a first DXF/STL exports, 236a update, per Scalefour forum snippets): "Chairs can be resin-printed. Press fit them into timbers which can be filament-printed, resin-printed, laser-cut, CNC milled." Exports include one-piece bases "for end-threading of rails" and "even including 3D-printed rails if you wish for battery/radio control."\[19\]\[20\]
- Measured 4 mm-scale chair (Templot "Messin' With Resin" thread, **L**): chair width 2.64 mm (prototype 8" = 2.67 mm; Exactoscale 2.79 mm), plug 4.12 × 1.97 mm. Full-size bullhead seating lifts the rail 1.75", which is 0.58 mm in OO/EM/P4.\[21\]\[22\]

**Assembly model:** generate `sleeper`, `tie_plate/chair`, `fastener` and `rail` as separate instanced components bound to arc-length stations. Functional elements (rail seat, gauge-holding shoulders, socket/plug, flangeway clearance under check rails) are generated as geometry. Cosmetic detail (grain, chips, bolt heads, weathering) is a displacement/texture layer that is (a) off by default below a printer-capability threshold (see 13) and (b) excluded from validation.

---

## 04 Wheel Standards and Interoperability

**NMRA S-3.2 Standard Scale Trackwork** (web edition posted 2014-06-09; NMRA also hosts `s-3.2_2010.05.08.pdf` and a "corrected_hmin" PDF, so the revision must be pinned).\[13\]\[23\]\[24\] Inches with mm in parentheses, as published. G is track gauge min/max, C check gauge min, S span max, F flangeway max, H flange clearance (flangeway depth) min and P switch-point spread max (elec/mech). **Confidence H.** *Dataset: `engineering_rules/nmra_s3_2.csv`*

| Scale | G min–max | C min | S max | F max | H min | P elec / mech |
|---|---|---|---|---|---|---|
| Z | .257–.270 (6.53–6.86) | .236 (5.99) | .217 (5.51) | .025 (0.64) | .020 (0.51) | 5.74 / 5.87 |
| N | .353–.367 (8.97–9.32) | .323 (8.20) | .296 (7.52) | .0303 (0.7684) | .022 (0.56) | 7.92 / 8.05 |
| Nn3 | .250–.260 (6.35–6.61) | .228 (5.78) | .207 (5.26) | .025 (0.63) | .020 (0.51) | 5.53 / 5.66 |
| TT | .471–.483 (12–12.3) | .437 (11.1) | .406 (10.3) | .036 (0.91) | .026 (0.66) | 10.8 / 10.9 |
| HO | .649–.672 (16.5–17.1) | .605 (15.4) | .564 (14.3) | .050 (1.27) | .028 (0.71) | 15.0 / 15.1 |
| HOn2 | .276–.290 (7.01–7.37) | .246 (6.25) | .219 (5.56) | .033 (0.84) | .022 (0.56) | 5.97 / 6.10 |
| OO (NMRA) | .750–.772 (19.1–19.6) | .705 (17.9) | .664 (16.9) | .050 (1.27) | .028 (0.71) | 17.5 / 17.7 |
| S | .883–.905 (22.42–22.99) | .839 (21.32) | .798 (20.27) | .050 (1.27) | .030 (0.76) | 20.68 / 20.80 |
| Sn3 | .563–.585 (14.3–14.9) | .519 (13.2) | .478 (12.1) | .050 (1.27) | .030 (0.76) | 12.55 / 12.68 |
| O | 1.250–1.285 (31.8–32.6) | 1.179 (29.9) | 1.115 (28.3) | .079 (2.01) | .047 (1.19) | 29.4 / 29.6 |
| On3 | .750–.778 (19.1–19.8) | .705 (17.9) | .664 (16.9) | .053 (1.35) | .030 (0.76) | 17.5 / 17.7 |
| On2 | .500–.522 (12.7–13.3) | .455 (11.6) | .414 (10.5) | .050 (1.27) | .028 (0.71) | 11.2 / 11.3 |
| No. 1 | 1.766–1.793 (44.85–45.5) | 1.660 (42.16) | 1.563 (39.69) | .106 (2.68) | .064 (1.63) | 41.5 / 41.63 |
| In3 | 1.125–1.167 (28.6–29.6) | 1.058 (26.9) | .997 (25.3) | .079 (2.00) | .047 (1.19) | 26.4 / 26.5 |

S-3.2 notes encoded as rules: the F limit applies to wing rails and the C limit to guard rails; flares must be at least 1.5×Fmax at ≤10°; gauge widening follows RP-8; "HO (fine), TT (fine), and N (fine) were specifically designed to work well in dual gauge trackage with their n3 counterpart"; for 45 mm, "minimum flange clearance (H) should be increased to 3mm" for interchange. P electrical applies only if the points are bonded together, and isolated points are "the preferred approach".\[13\]

**NEM 310 Wheel Sets (Binding, Edition 2009, English 20111116), mm.** K = check gauge, B = back-to-back, N = wheel width (N1 = reduced width allowed under conditions), T = flange thickness, D = flange height, P = root/flange radius parameter. "K is the controlling dimension"; limits of T and B may not be combined arbitrarily.\[25\] **Confidence H.** *Dataset: `wheel_profiles/nem310_2009.csv`*

| Gauge | K min–max | B min–max | N min–max | N1 min | T min–max | D min–max | P |
|---|---|---|---|---|---|---|---|
| 6.5 | 5.7–5.9 | 5.25–5.5 | 1.55–1.6 | – | 0.4–0.45 | 0.5–0.6 | 0.10 |
| 9 | 7.9–8.1 | 7.4–7.6 | 2.0–2.2 | 1.8 | 0.5–0.6 | 0.5–0.9 | 0.15 |
| 12 | 10.8–11.0 | 10.2–10.4 | 2.3–2.5 | 2.0 | 0.6–0.7 | 0.5–1.0 | 0.20 |
| 16.5 | 15.1–15.3 | 14.4–14.6 | 2.7–2.9 | 2.4 | 0.7–0.9 | 0.6–1.2 | 0.25 |
| 22.5 | 20.7–20.9 | 19.9–20.1 | 3.5–3.7 | 3.1 | 0.8–1.0 | 0.7–1.4 | 0.30 |
| 32 | 29.7–30.0 | 28.8–29.1 | 4.3–4.5 | 3.7 | 0.9–1.2 | 0.8–1.6 | 0.40 |
| 45 | 42.9–43.1 | 41.8–42.0 | 4.4–4.6 | – | 1.1–1.3 | 1.0–1.6 | 0.50 |
| 64 | 61.3–61.6 | 59.9–60.2 | 6.0–6.8 | – | 1.4–1.6 | 1.3–2.0 | 0.60 |

**NEM 310G (garden, Edition 2010):** 89 mm: K 84.7–85.0, B 83.0–83.3, N 11.0–13.0, T 1.7–2.0, D 3.0–4.0. 127 mm: K 119.5–122.0, B 117.0–119.0, N 14.5–16.5, T 2.5–3.0, D 4.0–4.7. 184 mm: K 175.0–176.0, B 172.0–173.0, N 21.0–23.0, T 3.0–4.0, D 5.0–6.3.\[26\]

**NEM 110 Track (Binding, Edition 2009).** The table extraction is ambiguous (**M**).\[27\] For H0, the NEM 110/310 gauge drawing (Beiblatt 4, 2024 English documentation) shows G 16.5–16.8, C min 15.3, S max 14.2, F 1.1–1.3 and H min 1.2, and a secondary source gives the H0 check gauge as 15.3–15.5.\[28\]\[29\]\[30\] **Conflict to resolve:** for 12 mm, the NEM 110 table reads G max 12.2 and F max 1.0, but the Beiblatt 3 drawing shows G max 12.3 and F max 1.1.\[27\]\[31\] For 9 mm, a Danish secondary source gives G 9.0–9.3, C min 8.1, S max 7.3, F max 1.0, H min 0.9 and P max 7.8.\[2\] Do not use the NEM 110 row values until they have been checked against the PDF.

**2mm Scale Association 2FS (combined standards PDF, 2025), mm, H:** TG 9.42 min; wing-rail flangeway 0.48 ±0.03; check flangeway 0.50 ±0.03; check gauge CG min 8.94; between checks BC max 8.38; wheel gauge max 9.12; back-to-back min 8.51; tread 1.00; flange width 0.30; flange depth 0.51; flange root radius 0.13; coning 3°; gauge widening 0.10 below a stated radius.\[32\]

**P4 (Scalefour Digest 1.2, Issue 2.4, via forum quotations, M/L):** TG 18.83; CG 18.15–18.20; crossing flangeway min 0.65, nominal 0.68;\[11\]\[33\] back-to-back nominal 17.67 (the forum reports a practical maximum near 17.75). Digest 1.2: "Gauge widening should not be applied to any sections of pointwork where CG, CF or BC dimensions are specified." S4 uses a 0.58 flangeway with CG 18.25.\[34\]\[35\]\[36\]

**NASG S (S-3 turnouts, H):** standard-gauge check gauge 0.839–0.848 in (21.31–21.54); span 0.789–0.793 (20.04–20.14); F 0.035–0.050 (0.89–1.27); flange depth 0.025 (0.64); hi-rail flange depth 0.094 (2.39); hi-rail is defined as code 125 or taller.\[17\]\[37\] **Conflict:** the NMRA S-3.2 web edition gives S span max .798 and H .030.\[13\] Keep both, keyed by revision.

**NMRA S-4.2 wheels:** revisions exist for 2004, 2010.02, 2015.01 and 2019.01.04 (current PDF per NMRA link). Verified excerpts: O (2010.02) K 1.177 (1.171–1.179), B 1.138 (1.132–1.140), N .145 (.143–.147), D .036 (.034–.038), T .039 (.037–.041).\[38\] N (version unknown, secondary): K max 8.20, B min 7.54, N min 1.80, D max 0.56.\[2\]\[39\] **Gap:** HO S-4.2 values were not extracted, so pull them from `s-4.2_2019.01.04.pdf`.

**Compatibility rules (formalised):** a wheelset W runs through a turnout T without striking the frog point or binding if all of the following hold:
1. `K_max(W) ≤ C_min(T)` (check gauge: the wheel back guided by the guard must clear the frog point),
2. `B_min(W) ≥ S_max(T)` (back-to-back clears the span between guard and wing),
3. `D_max(W) ≤ H_min(T)` (flange clears the flangeway floor and chairs/spikes),
4. `N(W) ≥ 2·F(T)` (+ blunt-nose width if modelled), so the tread is supported across the frog gap;\[39\] NEM 310 note 3 also requires `K + N > G_max`.\[25\]

*Compatibility matrix (examples, derived from the tables above):*

| Wheel | Track | Result | Failing rule |
|---|---|---|---|
| NEM 310 H0 | NMRA S-3.2 HO | Pass (15.3 ≤ 15.4; 14.4 ≥ 14.3) | – |
| NMRA N (secondary values) | NEM N | **Incompatible** (8.20 > 8.1; 1.80 < 2×1.0) | 1, 4\[2\] |
| NEM 310 H0, D max 1.2 | Code 70 rail track built to H 0.71 | **Risk** (flange may ride on chairs/spikes) | 3 |
| N commercial | 2FS track | Incompatible at pointwork | 1, 4 |

---

## 05 Horizontal Geometry

**Core formulas** (R = radius to the centreline; θ in radians; all lengths in mm):
- Arc length `L = R·θ`; chord `c = 2R·sin(θ/2)`; sagitta `s = R − √(R² − (c/2)²)`; tangent length `T = R·tan(Δ/2)`; deflection angle to a chord point = (subtended angle)/2.
- Rail/gauge-line offsets `R_i = R − d`, `R_o = R + d`; for gauge-line rails `d = G/2`, so `L_o − L_i = G·θ`.
- Clothoid: `κ(s) = κ0 + κ′s`, `θ(s) = θ0 + κ0 s + κ′s²/2`, `x(s) = x0 + ∫cos θ`, `y(s) = y0 + ∫sin θ` (Fresnel integrals). Transition from tangent to R over length Ls: `κ′ = 1/(R·Ls)`, and the shift (offset) `p ≈ Ls²/(24R)`.
- Two-point G1 connection: use Bertolazzi & Frego, "G1 fitting with clothoids" (Math. Methods Appl. Sci. 38(5):881–897, 2015; arXiv:1305.6644 and 1209.0910). The problem reduces to one nonlinear equation solved by Newton–Raphson with a good initial guess ("less than four" iterations). It is "uniformly accurate even when close to a straight line or an arc of circle."\[40\]\[41\] Use biarcs (robust computation: arXiv:1711.00935) as the fallback and for printable approximation.

**Worked numerical cases** (`Verification/reference_cases/horizontal.json`):
1. Kato R315 45° curve: L = 315·π/4 = **247.40 mm**, which matches the 248 mm standard straight to within 0.6 mm (Kato N straight is 248 mm; the R315 base radius is Kato's).\[42\] Chord = 2·315·sin(22.5°) = **241.09 mm**. Tangent length = 315·tan 22.5° = **130.48 mm**.
2. Sagitta of a 248 mm chord at R = 315: 315 − √(315² − 124²) = **25.43 mm**.
3. HO R = 457.2 mm (18 in), 90°, G = 16.5: centreline 718.18 mm; inner gauge line 705.22; outer 731.14; difference = 16.5·π/2 = **25.92 mm**.

**Offset validity and robust solids:** an offset at distance d of a curve with local radius ρ is regular only if `d < ρ`. Enforce `max(|d|) ≤ ρ_min − margin` for every derived boundary (rail foot, sleeper end, ballast shoulder) before sweeping. Sweep rail profiles with a rotation-minimising (Bishop) frame, not a Frenet frame, to avoid twist at curvature sign changes in S-curves. Evaluate sleeper stations by arc length (`s_i = s0 + i·p`), never by parameter. Validate sweeps by checking manifoldness, self-intersection and a volume sanity check (`A_profile·L` within tolerance).

**Pseudocode, endpoint connection:**
```
connect(P0,θ0,κ0, P1,θ1,κ1, constraints):
  if κ unconstrained: clothoid = G1_fit(P0,θ0,P1,θ1)        # Bertolazzi–Frego
  else: try 3-segment clothoid spline (G2) / arc-clothoid-arc
  check: min_radius(path) ≥ rule.R_min OR emit warning(class=Recommended/Elevated)
  check: offsets valid for all derived boundaries
  return path, diagnostics
```

---

## 06 Curvature Limits

No universal minimum radius exists. RailWaffle must store limits with a `basis` of `manufacturer | standard | estimate | measured`. Verified anchors:
- NMRA RP-11 "Curvature and Rolling Stock" (March 2018, NMRA PDF) defines a traction class set (A–E) and a locomotive-hauled class set (E–Q). HO minimum radii run from 14″/356 mm (Class E) to 44″/1118 mm (Class Q), with minimum turnout frogs from #4 to #8; N minimum radii run from 191 mm to 610 mm. RP-11 Note 9 states that the "minimum turnout frog for diverging routes… to be negotiated at high speed should be No. 8 for classes N and greater."
- Kato (manufacturer guidance, via secondary): most conventional-line vehicles pass R282; R315 is the "basic radius"; R381 is for realistic scenes and Shinkansen. Kato's compact guidance says to use R249 where Kato gives no vehicle radius. Kato USA lists Unitrack radii R117–R718.\[43\]\[44\]

**Estimation from vehicle dimensions** (geometric, reliable; it does not predict derailment):
- Rigid wheelbase w on radius R needs lateral play ≥ `w²/(8R)` at the centre axle (the S-4.2 2004 note on driver axle lateral play of "1 percent of the rigid wheelbase length" is a historical guideline).\[45\]
- Truck-centre chord `L_t`: centre throw `e_c = R − √(R² − L_t²/4)`; end throw `e_e = √(R² − L_t²/4 + L_b²/4) − R`.
- *Worked example (hypothetical dimensions, labelled):* HO body L_b = 297.5 mm (85 ft / 87.1), L_t = 230 mm (assumed), R = 610 mm: e_c = **10.94 mm** inward, e_e = **7.25 mm** outward. The approximations L_t²/8R = 10.84 and (L_b² − L_t²)/8R = 7.30 agree within 0.1 mm.

**Override UX:** the user may set R below the recommendation. The system records `{rule_id, recommended, chosen, reason, scope, asset_version}` and shows the consequences (coupler swing, overhang into adjacent track, steam driver binding).

---

## 07 Vertical Geometry

- Grade `g = Δz / L_horizontal`. Helix grade `g = p / (2πR)`, where pitch p = required clearance + structure thickness + rail height. *Worked:* R = 600 mm, p = 80 mm, so g = 80 / 3769.9 = **2.12 %**.
- Vertical transitions: a parabolic curve `z(s) = z0 + g1 s + (g2 − g1)s²/(2Lv)` keeps curvature constant. The minimum Lv is governed by coupler vertical engagement and underbody/flange clearance, which the vehicle checker in section 17 computes. No published universal value was found.
- Superelevation: rotate the gauge-line frame about the inner rail (or centreline) by `φ = asin(e/G)`, with a twist ramp rate defined over a minimum run length. Keep gauge measured in the tilted plane.
- Gradient capability is computed, not looked up: `F_req = m g (sin α + c_rr + c_curve(R))` vs `F_avail = μ · m_adhesive · g`. c_rr, c_curve and μ must be **measured** per train using the test kit in section 16. For a default curve-compensation rule, store John Allen's empirical HO rule as an `estimate`: effective grade = measured grade + 32/R (R in inches). Don Mitchell quotes it from Table 11-3 of his "Walkaround Model RR Track Plans" ("Compensation Factor = 32 divided by Radius in inches"; MRH Forum, community-level L confidence).
- Clearance above the rail: use NEM 301 (Edition 2024) for H0 (G 16.5): B0 39, B1 40, B2 27, H0 13.5, H1 2, H2 4.5, H3 44, H4 55 mm. Vehicle group A/B values per scale run from Z to II.\[46\]

---

## 08 Turnout Engineering

**Frog geometry (verified against RP-12.3):** frog number N and angle F follow `F = 2·atan(1/(2N))`. Check: N = 4 gives 14.25° = 14°15′, and N = 6 gives 9.527° = 9°32′, matching RP-12.3 (frog angles 14°15′, 11°25′, 9°32′, 8°10′, 7°09′, 6°22′ and 5°43′ for #4–#10).\[47\] The alternative `F = atan(1/N)` gives 9.46° for #6 and does **not** match, so store the convention explicitly.

**NMRA RP-12.3 Turnout Dimensions, HO (dated 5/11/98), H:**

| Frog # | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|
| Lead | 5-1/16" | 5-11/16" | 6-1/4" | 8-7/16" | 9" | 9-9/16" | 10-1/16" |
| Closure rail radius | 15" | 26" | 43" | 49" | 67" | 89" | 117" |
| Curved closure length | 2-7/16" | 2-31/32" | 3-15/32" | 4-17/32" | 4-31/32" | 5-13/32" | 5-25/32" |

The jump in lead between #6 and #7 means a different switch length; do not interpolate across it. NMRA TN-12 (2015-03-05, "Engineering Analysis and Geometric Design of Model Railroad Turnouts") gives the RP-12.3 switch heel spread as 0.125 in ("considerably wider than the prototype") and proposes a revised RP format.\[16\] **Use TN-12 as the algorithmic reference.** Manufacturer turnouts deviate. Forum reports describe the Atlas #4 as closer to #4.5 and Peco Code 75/100 turnouts as curved-frog designs with a 12° angle, but these are **L** confidence claims for physical verification only.\[48\]\[49\]

**Simplified closure radius (theoretical, constant radius from tangent point to frog point, no straight frog):** `R = G / (1 − cos F)`, lead `≈ R·sin F`. *Worked HO #6:* R = 16.5 / 0.013793 = **1196 mm (47.1 in)**, lead ≈ **198 mm (7.8 in)**. RP-12.3 gives 43 in and 6-1/4 in because its switch angle, heel spread and straight-frog length differ. This is a deliberate verification case showing that the simplified model is *not* the standard.

**Parametric decomposition:** `stock_rail[2]`, `switch_rail[2]` (straight or curved, planed taper, heel spread), `closure_rail[2]`, `frog` (point, wings, flare ≤10° with ≥1.5×Fmax mouth per S-3.2), `guard_rail[2]` (positioned by `C_min`), `throwbar` (throw = P spread + rail head + clearance), and a `timbering plan`. Electrical options: isolated frog (gaps both rails after the frog) or live frog (frog polarity switched; points bonded to their stock rails per S-3.2 note 8).\[13\]

**Manufacturing allocation:** printed (FDM) timbers and bases; printed (resin) chairs, slide chairs and small check chairs (Templot slide chairs are "adjusted to match the current track gauge" when exported); metal for running rails, switch blades, the frog vee and wing rails in powered layouts. Fully printed rails are viable only for battery/radio or display use; Templot explicitly offers this.\[20\]\[50\] Jigs to generate: frog filing jig (angle F), switch-blade planing jig, rail bending template (closure radius), gauge/check-gauge blocks per rule set.

---

## 09 Crossings and Junctions

- Diamond: two straight crossings at angle α need two common (V) frogs and two obtuse (K) crossings. Below a critical angle, obtuse crossings leave wheels unguarded. The critical angle depends on the flangeway F, the wheel width N and the check rail length, so compute it per rule set: the unguarded gap length is `≈ F_gap / tan(α/2)`, which must be shorter than the guarded span. Scalefour/Exactoscale experience on P4 flat diamonds required tightening CF below 0.65 (forum, **L**).\[36\]
- Intersection algorithm: compute centreline intersections analytically (line–line, line–arc, arc–arc; Bertolazzi et al. also publish clothoid–clothoid intersection methods),\[51\] offset to the gauge lines, then derive the frog points and the flangeway voids as Boolean subtractions from the rail/base solids.

---

## 10 Connection Systems

- NEM 120 says metal joiners should be "about four times the height of the rail". Kato UniJoiners are removable and interchangeable with insulated and wired versions; Kato states they fit N, HO and "other companies' TT scale and HOn3 scale track."\[18\]\[43\]
- **The RailWaffle interface should be a specification, not a fixed shape.** Each joint is described by `{position, tangent, curvature, elevation, cant, gauge_rule_id, rail_profile_id, rail_top_z, alignment_feature, retention_feature, electrical: {continuity|isolated}, clearance_class}`. Connector geometry is generated from the scale, material and calibration results (e.g. a dovetail whose clearance comes from the measured slot offset in section 16). Scaling one shape between gauges is not allowed, because clearance does not scale linearly with size: printer XY error is roughly constant in mm.
- Rail alignment should never depend on printed parts in powered track: metal joiners (or rail-continuous jumpers) carry the alignment, and printed dovetails/pins carry the bases.

---

## 11 Commercial Track Compatibility

Verified manufacturer data (H/M):
- **Kato Unitrack N:** standard straight 248 mm (9¾"), with 1/4, 1/2 and 3/4 subdivisions; curve base R315, with "six curved tracks inside R315 available, two outside, and two more support curves for turnouts outside", each at 33 mm spacing; radii R117–R718; UniJoiner system. Kato HO Unitrack spacing is 60 mm (retailer, M).\[42\]\[43\]\[52\]
- **Tomix:** C-codes embed the nominal centreline radius in mm (e.g. C280) (secondary).\[44\]

Everything else (Atlas, Peco, Bachmann E-Z, Märklin C/K/M, Trix, Roco, Fleischmann, Hornby, Tillig, Walthers, ME, Lionel, GarGraves, LGB) is **unverified in this pass**. Source it from manufacturer catalogues/templates, or from XTrackCAD parameter files (GPLv2; treat these as community data needing verification and check the licence before redistributing).\[53\]

**Adapter policy:** model only interfaces (rail profile at the joint, rail-top height, joiner pocket, roadbed footprint/height) from published dimensions or user measurements. Do not reproduce proprietary roadbed surface geometry.

**Caliper procedure** (`Verification/dimensional_tests/commercial_track.md`): measure (1) rail height at 3 stations, (2) head width, (3) track gauge with a roller/NMRA gauge plus calipers at 5 stations, (4) roadbed height from table to rail top, (5) roadbed width top and bottom, (6) sleeper pitch over 10 spaces ÷ 10, (7) joiner pocket length and depth, (8) piece length end-to-end along each rail, (9) curve radius via the chord/sagitta method (`R = c²/(8s) + s/2`), and (10) frog angle via the frog-number method. Record each value 3 times, with instrument resolution, as `measured` with operator, date and sample ID.

---

## 12 Electrical Systems

RailWaffle should generate feeder holes, wire channels, insulated-gap locations, frog-polarity switch mounts, and bus-access cutouts. Users supply the rails, joiners (metal or insulated), feeders, switches, frog juicers and reverser modules. Printed parts are always non-conductive. Reverse loops are detected topologically (a path that returns with reversed rail polarity), and the system then requires isolated gaps on both rails at both ends.

---

## 13 Additive Manufacturing

Verified practice (Templot community, **L**): resin chairs at 0.05 mm Z layers ("matches the X-Y pixel resolution"); FDM timbers using variable layer height, dropping "down to 0.15mm for the chairs"; resin may twist during curing ("dimensional stability" concern); very thin first layers (≈2 thou) can be dislodged.\[19\]\[21\]\[22\] One 4 mm-scale P4 test using FDM timbers, resin S1 chairs and Exactoscale steel bullhead measured a gauge of **18.79–18.82 mm** against the 18.83 target, which shows that systematic correction is needed.\[54\]

No measured rail pull-out force, creep or UV data for printed chairs was found. RailWaffle must treat the following as **calibration outputs, not defaults**: minimum feature, minimum wall, hole/pin offsets, press-fit interference, snap-fit strain, and rail retention. Material selection (PLA, PETG, ASA, ABS, nylon, TPU, resins) uses qualitative ranking until measured data exists. Outdoor and garden use should require UV- and heat-tolerant materials flagged for user verification. Nozzle rule: a feature is printable only if its width ≥ k·extrusion width, where k comes from the user's thin-wall calibration (16) for that printer/nozzle/material/orientation. Do not use scale-based assumptions.

---

## 14 Printer Profiles

PrusaSlicer, OrcaSlicer and Bambu Studio are AGPL-3.0, and Cura is LGPL-3.0 (engine AGPL). According to 3Dprintsy's "PrusaSlicer vs OrcaSlicer Compared", PrusaSlicer ships "33 profile folders" and OrcaSlicer "More than 60 vendor folders". A third-party repository pinned to OrcaSlicer 2.5.1 (catduckgnaf/print-handy PR #1819) counts "1,194 printer presets, 7,637 filament presets, 55 vendors with filaments" (L). **Recommendation:** read the profiles from the user's local slicer installation at runtime (bed shape/printable area, printable height, excluded areas, nozzle) and store only references and user overrides. Do not vendor the profile files until counsel confirms their licence status.

```json
{"$id":"railwaffle/printer_profile.v1","type":"object",
 "required":["id","process","bed","nozzles"],
 "properties":{
  "id":{"type":"string"},"source":{"enum":["slicer_import","user","manufacturer_doc"]},
  "source_ref":{"type":"string"},"process":{"enum":["fdm","msla","sls","belt"]},
  "bed":{"type":"object","properties":{
     "shape":{"enum":["rect","circle","polygon","belt"]},
     "polygon_mm":{"type":"array"},"max_z_mm":{"type":"number"},
     "excluded_regions":{"type":"array"},"belt_angle_deg":{"type":"number"}}},
  "usable_area_override":{"type":"object"},
  "nozzles":{"type":"array","items":{"type":"number"}},
  "calibrations":{"type":"array","items":{"$ref":"calibration_result.v1"}}}}
```
Usable area = nominal printable polygon − excluded regions − (brim + skirt + purge/wipe tower + safety margin), with a per-printer override. All of these are data. Belt printers need a 2.5D "infinite Y" packer.

---

## 15 Segmentation and Nesting

- **Cut placement:** model the track as a 1D arc-length domain with **protected intervals** (turnout throat from points to frog heel + margin, rail joints, feeder pads, connector bodies, heavy cant ramps). Candidate cuts are allowed only in the gaps between sleepers, at even pitch. Choose cuts with dynamic programming: minimise `α·parts + β·connector_cost + γ·waste` subject to each segment fitting (exact 2D footprint plus Z height) in some orientation on the usable bed polygon.
- **Fit test:** first a fast oriented-bounding-box check (rotating calipers on the convex hull), then an exact polygon-in-polygon test using the inner-fit polygon.
- **Nesting:** use the no-fit polygon with bottom-left placement and a metaheuristic (Bennell & Oliveira, "The geometry of nesting problems: A tutorial", EJOR 184 (2008) 397–415, which compares raster, direct trigonometry, NFP and phi-functions; robust NFP via Minkowski sums, Bennell & Song 2008; robust NFP generation, arXiv:1903.11139; model review, Leao et al., EJOR 282, 2020).\[55\]\[56\]\[57\] Inflate parts by `separation/2 + brim` before computing the NFP.
- **IDs:** each segment receives a permanent `part_id = hash(asset_id, revision, segment_index, cut_params)` plus a printed engraving where the feature size allows.

```
segment(path, printer):
  protected = protect_zones(path)
  cuts = candidate_cuts(path) \ protected
  best = DP over cuts: fits(seg, printer.usable_poly, z_max) with rotations [0..π)
  for seg in best: add_connectors(seg.ends, calibration(printer,material))
  layout = nfp_nest(segs, printer.usable_poly, spacing)
  if not fits: offer {reorient, other printer, more cuts, other process}
```

---

## 16 Physical Testing and Calibration

Calibration prints, each recorded against `{printer, nozzle, material, lot, orientation, slicer+version, profile hash}`:

| Test | Output | Pass criterion (configurable) |
|---|---|---|
| Gauge coupon (straight + R_min arc) | measured gauge vs rule G_min–G_max | within rule range at all stations |
| Chair/rail fit ladder (interference −0.10…+0.10 in steps) | best seat | rail inserts by hand, does not rotate |
| Retention pull test (spring scale) | N per chair | ≥ user threshold; record creep after 7 days |
| Hole/pin ladder | XY offset | fit class achieved |
| Thin wall / min feature ladder | min printable width | defines k in section 13 |
| Snap-fit cycle | cycles to failure | ≥ N cycles |
| Shrinkage bar (200 mm) | scale factor | applied to the export |

Track tests: (1) straight running with a roller gauge, NMRA/NEM gauges, and a push-test coast distance; (2) curve test kit: concentric arcs stepping down in radius (e.g. R_n = R_0 − n·Δ), each run 10× per vehicle in both directions, with the smallest radius passing 10/10 recorded as `measured` for that vehicle; (3) reverse curves with and without a tangent; (4) grade ladder (1–4 %) with a drawbar spring scale to derive c_rr and μ (section 07); (5) turnouts: 20 passes per route per vehicle, with the check gauge and frog clearance measured; (6) electrical continuity in Ω across each joint; (7) repeated assembly of 50 cycles, re-measuring gauge/height step; (8) durability: thermal soak and re-measure. Results are stored in `Verification/physical_print_tests/*.json`, linked to the asset revision.

---

## 17 Rolling Stock Simulation

Reliable geometric checks: swept envelope = union over arc-length samples of the body polygon placed by its truck pivots on the path (sections 06 and 05). Adjacent-track clearance = min distance between two swept envelopes. Tunnel, platform and bridge checks compare against the NEM 301 or NMRA clearance profile. These are deterministic and validated. Physics (derailment, coupler forces, traction) depends heavily on parameters and requires measured friction/mass. It should be presented as `speculative` and kept out of pass/fail.

---

## 18 CAD Generation and SolidCraft Verification

**SolidCraft is verified to exist** (github.com/tangency-labs/solidcraft; solidcraft.io; docs.solidcraft.io). Verified facts:

| Item | Finding | Source |
|---|---|---|
| Licence | MIT OR Apache-2.0; clean-room contribution rules | README\[1\] |
| Maturity | "Early but usable for simple parts: 75 of 76 public reference parts match their analytic or FreeCAD-computed volume, area, centre of mass and bounding box" | README\[1\] |
| Modeling | Constrained sketches (lines, arcs, splines, text); extrude, revolve, **sweep**, loft, fillet, chamfer, shell, draft, holes, threads, patterns, mirror, split, combine on an editable parametric timeline | README\[1\] |
| Parameters | Parameters and configurations with unit-aware expressions | README\[1\] |
| Assemblies | Joints, motion studies, contact sets, interference, mass properties | README\[1\] |
| Formats | STEP, IGES, 3MF, STL, OBJ, glTF "in and out where supported"; URDF export; native .solidcraft (newer docs reference .sc) | README / third-party\[1\] |
| Headless | `solidcraft-cli` runs JSON command scripts (`run`), exports STEP, measures, starts MCP | README\[1\]\[58\] |
| MCP | `solidcraft-cli mcp`: headless session, or `--connect` to the running app (localhost control port with per-launch token); `--allow-path` file sandbox | README, docs\[1\]\[3\] |
| MCP tools | list_commands, describe_command (JSON Schema 2020-12 for typed commands only: initially solid.box, solid.extrude, engine.describe), execute, batch (rollback to edit.checkpoint), inspect_design, measure, body_topology, set_parameter, check_parameters, screenshot, compare_picture, export, save, open, new_design, undo, redo, crash_reports, pending, skill_reference; plugin tools `<plugin>.<entry>` | docs/mcp.md (v0.22 and main)\[3\]\[59\]\[60\]\[61\] |
| Protocol version | Observed `2025-06-18` in one hands-on report; 27 tools headless | Copes (third-party, L)\[3\] |
| Versioning advice | "record the server version, pin the SolidCraft release… test… before upgrading" | docs.solidcraft.io\[62\] |

**Unverified:** performance with hundreds of components; sweep robustness along 3D helices and banked paths; Boolean robustness on many coincident faces (sleeper arrays); whether the native format is stable across releases; how complete the typed contracts are. Downloads are unsigned.\[1\]

**Fallback and primary core (licences verified by the subagent):** CadQuery (Apache-2.0, "used as a Python library without any GUI"), build123d (Apache-2.0, B-rep on OCCT), OCCT (LGPL-2.1 with the OCCT exception), Manifold (Apache-2.0; guaranteed-manifold mesh booleans; Python `manifold3d`), OpenSCAD (GPL-2.0-or-later, CLI export; Manifold backend non-experimental from nightly 2024.09.28),\[63\] FreeCAD (LGPL-2.1+).\[4\]\[5\]\[6\]\[63\]\[64\]\[65\]\[66\] Instanced sleepers should be generated as meshes via Manifold for print output, and as B-rep only for editable assets.

---

## 19 CAD Round-Trip and Catalog

Asset record (`Engineering_Data/schemas/asset.v1.json`):
```json
{"asset_id":"uuid","revision":3,"origin":"procedural|edited|imported",
 "generator":{"name":"rw-turnout","version":"0.4.1","params":{},"rule_set_ids":[]},
 "scale":{"ratio":"1:87.1","gauge_mm":16.5,"proto_gauge_mm":1435},
 "rail_profile_id":"nmra-rp15.1-code83","endpoints":[{"pos":[0,0,0],"tangent":[1,0,0],"kappa":0,"rail_top_z":0}],
 "centerlines":"ref://centerline.json","native_files":[{"tool":"solidcraft","ver":"x","sha256":""}],
 "geometry_hash":{"brep":"","mesh":""},"validation":{"status":"validated|stale|failed","report":"ref"},
 "overrides":[{"rule_id":"","recommended":0,"chosen":0,"reason":"","scope":""}],
 "manufacturing":[{"printer_profile":"","material":"","orientation":"","approved":true}],
 "inventory":{"printed":0,"in_stock":0},"thumbnails":[]}
```
Modification detection: on import, re-measure the endpoints (position, tangent), rail-top Z, gauge at sampled stations and the bounding volume. A mismatch with the stored parameters beyond tolerance sets `origin:"edited"` and `validation:"stale"` and freezes the procedural parameters (they become *historical*). STL/3MF imports are `origin:"imported"`, mesh-only, and never regain parametric status. STEP imports gain B-rep measurement but no feature history. The catalog uses SQLite with content-addressed blobs: offline, versioned, searchable by scale, gauge, rule set and printer.

---

## 20 MCP Architecture

**Specification status:** revisions are 2024-11-05, 2025-03-26, 2025-06-18, 2025-11-25 and **2026-07-28 (current; final published July 28, 2026; RC locked May 21, 2026)**.\[7\]\[67\] Key 2026-07-28 changes: a stateless core (the `initialize` handshake and `Mcp-Session-Id` are removed; version and capabilities travel in `_meta` per request; a `server/discover` method); Multi Round-Trip Requests (`InputRequiredResult` with `requestState`) for elicitation; Tasks moved to an official extension (`tasks/get`, `tasks/update`, `tasks/cancel`; no `tasks/list`); full JSON Schema 2020-12 for `inputSchema`/`outputSchema`, with `structuredContent` allowed to be any JSON; the missing-resource error changes from −32002 to −32602; Roots, Sampling and Logging are deprecated (logging → stderr for stdio, OpenTelemetry), with W3C trace context in `_meta`; extensions use reverse-DNS IDs.\[67\] Carried over from 2025-11-25: input-validation errors are returned as **tool execution errors** (SEP-1303), not protocol errors.\[68\]

**RailWaffle as server (stdio first, localhost HTTP optional):** tools are deterministic and idempotent with a `dry_run` flag. Examples: `rw.track.generate`, `rw.turnout.generate`, `rw.validate`, `rw.segment`, `rw.nest`, `rw.catalog.query`, `rw.catalog.commit`, `rw.calibration.record`. Long jobs run as Tasks-extension tasks returning a job handle (explicit-handle pattern), which survive interruption via a persisted job journal.\[67\] Overrides use MRTR elicitation so the user approves each override, and the approval is stored in the asset record. File access is restricted to configured project roots (tool parameters, not deprecated Roots).

**RailWaffle as client:** a capability adapter per CAD backend (`solidcraft`, `freecad-mcp`, `build123d-local`). Version negotiation tries 2026-07-28 and falls back to 2025-11-25 or 2025-06-18. The transaction boundary is SolidCraft `batch` with `rollback: true`.\[3\]\[60\] After any CAD job, RailWaffle re-imports the export and re-validates; it never trusts the CAD's success flag alone. LLM orchestration is optional, and every operation is callable via CLI/API without a model.

---

## 21 Infrastructure (future, not first release)

Derive all structures from `centerline(s) + z(s) + cant(s) + clearance_profile(scale)`: bridges and trestles from bent spacing along s, tunnel portals from the NEM 301 / NEM 105 profile, platforms from offset curves, turntables from radial track endpoints. This is deferred until 05–08 are validated.

---

## 22 Competitive and Open-Source Landscape

| Tool | Licence | Relevance |
|---|---|---|
| Templot (Templot5 / OpenTemplot) | GPLv3; Windows installer 257a (2025-07-29); Lazarus source\[69\] | Best-in-class turnout geometry; STL/DXF chair and timber export; plug track\[20\]\[21\] |
| XTrackCAD | GPLv2 | Any scale; parameter libraries; automatic easements\[70\] |
| OpenSCAD track/turnout generators (techmonkeybusiness; Thingiverse AIM4) | Mixed (e.g. CC BY-NC-SA) | Proof of parametric printing; not finescale\[71\]\[72\]\[73\] |
| FreeCAD MCP servers (neka-nat MIT, not headless; several others claim headless; Cod3Talk3r GPL-3.0) | Various | Alternative CAD client targets\[74\]\[75\]\[76\] |
| AnyRail, SCARM, RailModeller, TRAX | Not researched | Gap |

The opportunity is that no verified tool combines standards-aware rule sets, printer-calibrated manufacturing, segmentation/nesting and MCP round-trip CAD.

---

## 23 Research Gaps (prioritised)

1. HO, N and S values from NMRA S-4.2 (2019.01.04), S-1.2 ratios, RP-11 classes, and the RP-12.x series for other scales.
2. NEM 110 row values (resolve the 9/12/16.5 mm conflicts), NEM 111 radii, NEM 112 and NEM 340.
3. The primary Scalefour Digest 1.2, EMGS data sheets, ScaleSeven, Proto:48, G1MRA, 16mm Association, and ride-on society standards.
4. Commercial track dimensions for all manufacturers except Kato N.
5. Measured rail retention, creep, UV and thermal data for printed chairs.
6. Sleeper/timber prototype dimensions by region and era.
7. SolidCraft performance at scale and the stability of its native format.
8. DCC/electrical standards (S-9.x) and three-rail geometry.

## 24 Risk Register

| Risk | L | I | Mitigation |
|---|---|---|---|
| Mixing NMRA/NEM values silently | M | H | Rule sets keyed by body + revision; compatibility checker |
| Printed gauge error (e.g. 18.79 vs 18.83) | H | H | Per-printer calibration; gauge-adjust parameter\[54\] |
| AGPL contamination from slicer profiles | M | H | Runtime import only; legal review |
| SolidCraft API churn (pre-1.0) | H | M | Pin version; adapter layer; re-validation after round-trip |
| MCP breaking changes (2026-07-28 stateless) | M | M | Version negotiation; conformance tests |
| Users treating `generated` as `operable` | M | H | Three separate status flags (generate / manufacture / operate) |
| Offset/sweep failures at tight radii | M | M | Offset validity check; Bishop frames; manifold validation |
| Copying proprietary track geometry | L | H | Interface-only adapters from measurements |

**Constraint classes:** `informational`, `recommended_limit`, `elevated_risk`, `confirmed_incompatibility`, `invalid_geometry` (blocks validation), `manufacturing_limitation`, `unverified_design`. Only `invalid_geometry` blocks; every other class can be overridden with a recorded reason.

## 25 Implementation Recommendations (ordered)

1. **Rule-set database first:** load NEM 010/310, NMRA S-3.2/RP-15.1/RP-12.3, 2FS and NASG as versioned JSON with provenance; implement the four compatibility rules and the verification cases above as unit tests.
2. **Geometry core:** arcs, clothoids (Bertolazzi–Frego), offsets with validity checks, arc-length stationing, Bishop-frame sweeps; build123d/OCCT for B-rep and Manifold for print meshes.
3. **Turnout generator** following TN-12, verified against the RP-12.3 HO table (frog angles exactly; leads/radii within tolerance), with jigs.
4. **Calibration and test kits** (section 16) before any printed-track claims; ship gauge coupons first.
5. **Segmentation (DP + protected zones) and NFP nesting** against imported slicer bed polygons.
6. **Catalog and round-trip:** an SQLite catalog, then an MCP server (2026-07-28), then a SolidCraft client adapter with batch rollback and re-validation.
7. **Commercial adapters** from the user measurement procedure; infrastructure generators last.

## Caveats

Values marked M/L come from extracted PDFs with ambiguous layouts, from secondary sources, or from forum snippets, and must be re-verified against the primary documents before they are marked `mandatory` in the database. NMRA web pages may lag the current PDFs, so revisions must be pinned. The third-party SolidCraft guides are unofficial.

## Sources

1. [GitHub - tangency-labs/solidcraft: SolidCraft: an open-source parametric 3D CAD application built in pure Rust. Desktop, web, and automation through MCP.](https://github.com/tangency-labs/solidcraft)
2. [Track and wheel standards in N scale](http://modelbaneteknik.dk/n-scale/stnd/stnd1-e.htm)
3. [Using SolidCraft with AI for hobbyist 3D CAD - Flavio Copes](https://flaviocopes.com/solidcraft/)
4. [GitHub - CadQuery/cadquery: A python parametric CAD scripting framework based on OCCT · GitHub](https://github.com/cadquery/cadquery)
5. [GitHub - elalish/manifold: Geometry library for topological robustness · GitHub](https://github-com.translate.goog/elalish/manifold?_x_tr_sl=en&_x_tr_tl=es&_x_tr_hl=es&_x_tr_pto=tc)
6. [Open CASCADE Exception 1.0](https://spdx.org/licenses/OCCT-exception-1.0.html)
7. [Model Context Protocol Specification Version Timeline - Version-by-Version Changes and Adoption Milestones](https://hidekazu-konishi.com/entry/mcp_specification_version_timeline.html)
8. <https://www.morop.org/images/NEM_register/NEM_E/nem010_en_2011.pdf>
9. [RP-15.1 Rail](https://www.nmra.org/rp-151-rail)
10. [HO scale](https://en.wikipedia.org/wiki/HO_scale)
11. [4 mm scale](https://en.wikipedia.org/wiki/4_mm_scale)
12. [Proto:87](https://en.wikipedia.org/wiki/Proto:87)
13. [S-3.2 Standard Scale Trackwork](https://www.nmra.org/s-32-standard-scale-trackwork)
14. [G scale](https://en.wikipedia.org/wiki/G_scale)
15. [2 gauge](https://en.wikipedia.org/wiki/2_gauge)
16. [Engineering Analysis and Geometric Design of Model Railroad Turnouts NMRA](https://www.nmra.org/sites/default/files/standards/sandrp/General/TN/tn-12_2015.03.05.pdf)
17. [Standard-gauge Track - NASG](https://www.nasg.org/HowTo/Scale/Track.php)
18. [© by MOROP](https://www.morop.org/images/NEM_register/NEM_E/nem120_en_2010.pdf)
19. [3D Plug Track - from Templot - Scalefour Forum](https://www.scalefour.org/forum/viewtopic.php?t=7597)
20. [Alternative to Templot source - Scalefour Forum](https://www.scalefour.org/forum/viewtopic.php?f=37&t=7571)
21. [3D Printed Track and Turnouts](https://85a.uk/templot/archive/topics/topic_2734.php)
22. [Messin' With Resin - 3D printed track](https://85a.uk/templot/club/index.php?threads%2Fmessin-with-resin-3d-printed-track.103%2Fpage-5=)
23. [Let’s talk about the NMRA standards - the MRH Forum](https://forum.mrhmag.com/post/let%E2%80%99s-talk-about-the-nmra-standards-12738107?trail=50)
24. [S scale](https://en.wikipedia.org/wiki/S_scale)
25. <https://www.morop.org/images/NEM_register/NEM_E/nem310_en_2009_20111116.pdf>
26. [Norm Europäischer Modellbahnen](https://www.morop.org/images/NEM_register/NEM_E/nem310G_en_2010.pdf)
27. [Morop](https://www.morop.org/downloads/nem/de/nem110_d.pdf)
28. [Morop](https://www.morop.eu/downloads/nem/de/nem310-311_d_bbl4.pdf)
29. [Guide for Wheelset and Track](https://www.morop.org/images/NEM_register/NEM_E/nem110-310bb4_en_2024.pdf)
30. [H0 Radsatzinnenmaß](https://www.fohrmann.com/pages/h0-radsatzinnenmass)
31. [Lehre für Radsatz und Gleis](https://www.morop.org/downloads/nem/de/nem310-311_d_bbl3.pdf)
32. [The 2mm Scale AssociaƟon 2FS Track and Wheel Standards Diagram](https://www.2mm.org.uk/2FS_Manual/Standards_Combined.pdf)
33. [EM wheels on P4 track - Scalefour Forum](https://www.scalefour.org/forum/viewtopic.php?t=705)
34. [Re: Track and Wheel Standards - Scalefour Forum](https://www.scalefour.org/forum/viewtopic.php?t=5386)
35. [First steps in P4 (not for the purist) - Scalefour Forum](https://www.scalefour.org/forum/viewtopic.php?t=8365)
36. [Which gauges for track construction? - Scalefour Forum](https://www.scalefour.org/forum/viewtopic.php?t=2021&amp;start=25)
37. [NASG S Standards - NASG](https://www.nasg.org/About/Standards.php)
38. [NMRA S-4.2 O Scale Wheels Standard](https://www.shamokindivision.com/proto48o-scale-model-information/nmra/)
39. [N scale back to back and track design](https://85a.uk/templot/archive/topics/topic_1334.php)
40. [Fast and accurate G1 fitting of clothoid curves ENRICO BERTOLAZZI and MARCO](https://arxiv.org/pdf/1305.6644)
41. [A Note on Robust Biarc Computation](https://arxiv.org/pdf/1711.00935)
42. [Kato UNITRACK Model Train System Guide](https://www.scribd.com/document/933580330/Unitrack-Catalog-Final)
43. [N 248mm (9 3/4″) Straight Track \[4 pcs\] \[S248\] - Kato USA Online Store](https://katousa.com/product/product-57/)
44. [N Scale Curve Radius: KATO, TOMIX & Board Size](https://rokhelm.com/en/blog/n-scale-curve-radius-guide)
45. [S-4.2 Wheels, Standard Scales –8/13/2004– Page 1 of 2 NMRA STANDARDS](http://www.martincountymodelrailroaders.org/wp-data/uploads/2013/12/NMRA-Stds-for-wheels.pdf)
46. [© by MOROP](https://www.morop.org/images/NEM_register/NEM_E/nem301_en_2024.pdf)
47. [RP-12.3 Turnout Dimensions (5/11/98) NMRA RECOMMENDED PRACTICES](https://www.nmra.org/sites/default/files/rp12_3.pdf)
48. [turnout radius - General Discussion (Model Railroader) - Trains.com Forums](https://cs.trains.com/mrr/f/88/t/106128.aspx)
49. [Peco Turnouts](https://modelrailroadforums.com/forum/index.php?threads/peco-turnouts.30050/)
50. [C&L Finescale Slide Chairs 2CH103A - Handbuilt Track & Templot - RMweb](https://www.rmweb.co.uk/forums/topic/173716-cl-finescale-slide-chairs-2ch103a/)
51. [\[PDF\] G1 fitting with clothoids](https://semanticscholar.org/paper/Fast-and-accurate-$G%5E1$-fitting-of-clothoid-curves-Bertolazzi-Frego/e0d936ae4fea386a1dab2466d2fb08f5d4a239d0)
52. [Track Radius - Train Trax](https://traintrax.co.uk/track-radius)
53. [XTrkCAD Model RR Track Planner download](https://sourceforge.net/projects/xtrkcad-fork/)
54. [3d printing chairs and sleepers for bullhead track - 3D Printing, Laser Cutting, CAD & CNC - RMweb](https://www.rmweb.co.uk/topic/155917-3d-printing-chairs-and-sleepers-for-bullhead-track/)
55. [Robust NFP generation for Nesting problems∗ Pedro Rocha † INESCTEC - Instituto](https://arxiv.org/pdf/1903.11139)
56. [Invited Tutorial The geometry of nesting problems: A tutorial](https://paginas.fe.up.pt/~balobo/PPExt/Papers/O09.pdf)
57. [Irregular packing problems: A review of mathematical models - ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0377221719303820)
58. [SolidCraft CAD: Download, Install and Guide](https://solidcraftcad.com/)
59. [solidcraft/docs/mcp.md at v0.22.0 · tangency-labs/solidcraft · GitHub](https://github.com/tangency-labs/solidcraft/blob/v0.22.0/docs/mcp.md)
60. [solidcraft/docs/mcp.md at main · tangency-labs/solidcraft · GitHub](https://github.com/tangency-labs/solidcraft/blob/main/docs/mcp.md)
61. [SolidCraft MCP Server: Claude, Cursor & CLI Setup Guide](https://solidcraft.pro/mcp/)
62. [Driving SolidCraft with an AI agent (MCP) - SolidCraft](https://docs.solidcraft.io/guide/mcp.html)
63. [OpenSCAD](https://en.wikipedia.org/wiki/OpenSCAD)
64. [FreeCAD](https://en.wikipedia.org/wiki/FreeCAD)
65. [build123d/README.md at dev · gumyr/build123d · GitHub](https://github.com/gumyr/build123d/blob/dev/README.md)
66. [OpenSCAD: "Starting with nightly build 20…" - Fosstodon](https://fosstodon.org/@OpenSCAD/113256867413539398)
67. [The 2026-07-28 MCP Specification Release Candidate](https://blog.modelcontextprotocol.io/posts/2026-07-28-release-candidate/)
68. [Key Changes](https://modelcontextprotocol.info/specification/2025-11-25/changelog/)
69. [Templot5 - Browse Files at SourceForge.net](https://sourceforge.net/projects/opentemplot/files/)
70. [XTrkCAD Model RR Track Planner - Browse /XTrackCad/Version 4.3.0 at SourceForge.net](https://sourceforge.net/projects/xtrkcad-fork/files/XTrackCad/Version%204.3.0/)
71. [Parametric Railway Turnouts](https://www.techmonkeybusiness.com/articles/Parametric_Railway_Turnout.html)
72. [Rail generator by AIM4 - Thingiverse](https://www.thingiverse.com/thing:5942989)
73. [🛤️ Parametric Railway Turnout・Free 3D File for ・Cults](https://cults3d.com/en/3d-model/architecture/parametric-railway-turnout)
74. [GitHub - Cod3Talk3r/FreeCAD\_MCP: MCP server that lets AI agents create, inspect, and validate parametric 3D models in FreeCAD. · GitHub](https://github.com/Cod3Talk3r/FreeCAD_MCP)
75. [GitHub - abhinavpathak9873/cad\_mcp: MCP server that lets AI agents drive FreeCAD as an engineering tool: modelling, mass, interference, FEM, drawings, renders · GitHub](https://github.com/abhinavpathak9873/cad_mcp)
76. [GitHub - neka-nat/freecad-mcp: FreeCAD MCP(Model Context Protocol) server · GitHub](https://github.com/neka-nat/freecad-mcp)
