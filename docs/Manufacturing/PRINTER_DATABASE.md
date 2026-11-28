# Printer database

The bundled catalog is available to the Python core without a slicer installation. The record for each printer includes its identity, process, bed, nozzle default, source locator, verification date, and published volume. `verified_manufacturer` refers to the nominal build volume. The 0.4 mm nozzle value is a default. Local Bambu Studio profiles are an optional source of configured limits.

## Usable area

For an imported convex bed with a nonrectangular outline, RailWaffle fits within safe rectangles contained in the outline after margin. This can miss some valid placements. Concave or malformed outlines must be replaced with a measured rectangular profile before fit can run.

The fit check subtracts the margin and accounts for bed exclusions. For a circular bed, it uses a centered inscribed square with a usable side of diameter divided by √2, minus twice the margin. This conservative calculation can refuse a part that would fit nearer the perimeter. The X1 Carbon entry also records the excluded corner observed in the local Bambu Studio profile on 2026-11-28. In that installed preset, Z is 250 mm. The catalog lists the manufacturer’s nominal 256 mm.

## Add or edit a printer

- For a local profile, call `printer_db.save_user(path, entry)` with the workspace’s `printers.user.json` as the path. Start with a catalog entry or provide the manufacturer, model, process, bed, and nozzle default. To replace a saved entry, use the same manufacturer and model. Saved edits are marked user-defined and live in the local file.
- For a shipped profile, add a unique catalog record in [printers.v1.json](../../engineering-data/printer-profiles/printers.v1.json) and validate it against [printer_entry.v1.json](../../engineering-data/schemas/printer_entry.v1.json). Record the published dimensions, source URL, locator, and date. Leave a profile unverified when the dimensions lack evidence.

## Nominal build volume audit

| Catalog ID | As published | Source | Checked | Outcome |
|---|---|---|---|---|
| `bambu-lab-x1-carbon` | 256 x 256 x 256 mm³ | [Bambu Lab](https://public-cdn.bambulab.com/store/bambulab-X1-carbon-tech-specs.pdf) | 2026-11-28 | Verified nominal volume |
| `bambu-lab-x1e` | 256*256*256 mm³ | [Bambu Lab](https://cdn1.bambulab.com/x1e/spec/a65f3996c04cb/Bambu%20Lab%20X1E%20Technical%20Specification%20English.pdf) | 2026-11-28 | Verified nominal volume |
| `bambu-lab-p1s` | 256*256*256 mm³ | [Bambu Lab](https://cdn1.bambulab.com/documentation/quick-start-0fa3c8ddd3d3f/P1S/Chinese%20version-Quick%20Start%20Guide%20for%20P1S.pdf) | 2026-11-28 | Verified nominal volume |
| `bambu-lab-p1p` | 256 x 256 x 256 mm³ | [Bambu Lab](https://public-cdn.bambulab.com/store/bambulab-P1P-tech-specs.pdf) | 2026-11-28 | Verified nominal volume |
| `bambu-lab-a1` | 256*256*256 mm³ | [Bambu Lab](https://cdn1.bambulab.com/documentation/quick-start-b7f4999004153/Quick%20start%20guide-A1-German%20Version.pdf) | 2026-11-28 | Verified nominal volume |
| `bambu-lab-a1-mini` | 180*180*180 mm³ | [Bambu Lab](https://cdn1.bambulab.com/documentation/quick-start-b82993168480b/A1mini/Y.BC.SM.A00207-04_N1-%E5%A5%97%E8%A3%85-%E5%BF%AB%E9%80%9F%E5%85%A5%E9%97%A8%28%E8%8B%B1%E6%96%87%29.pdf) | 2026-11-28 | Verified nominal volume |
| `prusa-mk4s` | 250 x 210 x 220 mm | [Prusa Research](https://www.prusa3d.com/product/original-prusa-mk4s/) | 2026-11-28 | Verified nominal volume |
| `prusa-mini-plus` | 180 x 180 x 180 mm | [Prusa Research](https://www.prusa3d.com/product/original-prusa-mini/) | 2026-11-28 | Verified nominal volume |
| `prusa-xl` | 360×360×360 mm | [Prusa Research](https://help.prusa3d.com/article/faq-frequently-asked-questions_1932?product=xl) | 2026-11-28 | Verified nominal volume |
| `prusa-core-one` | 250×220×270 mm | [Prusa Research](https://help.prusa3d.com/article/faq-frequently-asked-questions_1932?product=xl) | 2026-11-28 | Verified nominal volume |
| `creality-ender-3-v2` | 220x220x250 | [Creality](https://store.creality.com/blogs/all/ender-3-bed-size) | 2026-11-28 | Verified nominal volume |
| `creality-ender-3-v3-se` | 220*220*250mm | [Creality](https://cdn.creality.com/ow/official/283c1cdf-77de-4b47-84ec-125f394bf543.pdf) | 2026-11-28 | Verified nominal volume |
| `creality-ender-3-s1` | 220*220*270mm | [Creality](https://store.creality.com/au/blogs/all/ender-3-s1-50-common-printer-problems-and-how-to-solve) | 2026-11-28 | Verified nominal volume |
| `creality-k1` | 220*220*250mm | [Creality](https://store.creality.com/blogs/all/creality-k1-vs-k1-max) | 2026-11-28 | Verified nominal volume |
| `creality-k1-max` | 300x300x300mm | [Creality](https://www.creality.com/eu/products/creality-k1-max-3d-printer) | 2026-11-28 | Verified nominal volume |
| `creality-ender-5-s1` | 220*220*280mm | [Creality](https://www.creality.com/blog/creality-launches-ender-5-s1-flagship-of-the-year-reinventing-desktop-3d-printer-experience) | 2026-11-28 | Verified nominal volume |
| `elegoo-neptune-4-pro` | 225 × 225 × 265 mm | [Elegoo](https://us.elegoo.com/products/elegoo-neptune-4-pro-fdm-3d-printer) | 2026-11-28 | Verified nominal volume |
| `elegoo-neptune-4-max` | 420 × 420 × 480 mm³ | [Elegoo](https://wiki.elegoo.com/en/faq/neptune-4-max-faq) | 2026-11-28 | Verified nominal volume |
| `anycubic-kobra-3` | 250 x 250 x 260mm | [Anycubic](https://store.anycubic.com/collections/fdm-printer/products/kobra-3-combo) | 2026-11-28 | Verified nominal volume |
| `anycubic-kobra-2-neo` | 250x220x220mm(HWD) | [Anycubic](https://eu.anycubic.com/products/kobra-2-neo) | 2026-11-28 | Verified nominal volume |
| `sovol-sv06` | X:220 Y:220 Z:250 | [Sovol](https://www.sovol3d.com/blogs/sovol-sv06/how-to-add-sovol-sv06-to-the-original-cura) | 2026-11-28 | Verified nominal volume |
| `voron-2-4-350` | 350x350x330mm | [Voron Design (open-source kit)](https://docs.vorondesign.com/hardware.html) | 2026-11-28 | Corrected Z from 340 to 330 mm |
| `flsun-v400` | 300*300*410 mm³ | [FLSUN](https://us.store.flsun3d.com/collections/newest-products/products/flsun-v400) | 2026-11-28 | Verified nominal volume |
