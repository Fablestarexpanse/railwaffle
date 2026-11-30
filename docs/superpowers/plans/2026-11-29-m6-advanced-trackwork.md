# M6 advanced trackwork

- [x] Add arc-length-stationed planar transitions with linear signed curvature. Produce gauge-line lengths, sampled footprints and endpoint frames through `geometry.transition`. Solve the rigid XY placement of compatible frames through `geometry.solve_endpoint`. Verify against independent coordinates and join the transition to existing straight and circular endpoints in a live run.
- [x] Build and independently inspect a flat transition solid. Carry variable curvature through sleeper placement, preview, exports, and whole-part manufacturing. Verify bed contact, offsets, and the absence of unsupported surfaces before making these paths printable.
- [x] Verify cut clearance and connector fit digitally, then enable transition segmentation. Physical fit remains pending.
- [x] Snap multiple tracks into a planar Workshop layout and plan elevations from a target height or grade, with overrides for individual pieces.
- [x] Export separate printable risers for flat-printed straight track. Verify the top heights and placement digitally and leave physical fit pending.
- [x] Plan adjustable vertical easements in the Workshop. Preserve the specified route endpoint heights and match both adjacent grades.
- [x] Check compatible graded endpoint frames in XYZ and report sharp grade joints in the Workshop.
- [x] Export a flat-bottom vertical transition for a straight-in-plan easement. Verify seat elevations and clearance with adjoining tilted track.
- [x] Export curved grade supports with verified seat geometry and installed grade and cross-level.
- [x] Add an S-curve preset to the Workshop. Reuse the signed-curvature transition so existing geometry, layout, saved designs, and manufacturing accept the preset. Verify both circular joins and slice a representative flat export.
- [x] Export constant cant on whole circular hybrid track. Ground the base and tie undersides, measure reopened rail seats, and check rail-up directions on joins.
- [x] Prototype a flat turnout base and a 1:1 gauge-line guide. Verify frog geometry and mirrored previews, then export and slice a representative part.
- [x] Add transitions between level and banked track with matching end frames.
- [x] Prototype flat frog coupons and measure flangeway width and depth for NMRA HO and N.
- [x] Prototype flared guard rails and stock rails on the frog coupon. Verify check gauge and span on both routes.
- [x] Add wing flares and integrate turnout components with a flat base and matching handlaying guide.
- [ ] Print and assemble the prototype, then pass the physical wheel and switch checks in the [M6 acceptance record](../../Milestones/M6.md).

The planar RPC operations return geometry for design calculations. Whole-part solid manufacturing is verified separately. [Product specification](../../PRODUCT_SPEC.md)
