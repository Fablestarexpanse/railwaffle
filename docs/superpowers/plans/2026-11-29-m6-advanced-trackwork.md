# M6 advanced trackwork

- [x] Add arc-length-stationed planar transitions with linear signed curvature. Produce gauge-line lengths, sampled footprints and endpoint frames through `geometry.transition`. Solve the rigid XY placement of compatible frames through `geometry.solve_endpoint`. Verify against independent coordinates and join the transition to existing straight and circular endpoints in a live run.
- [ ] Build and independently inspect a flat transition solid. Carry variable curvature through sleeper placement, preview, exports, and manufacturing. Verify bed contact, offsets, and the absence of unsupported surfaces before making these paths printable.
- [ ] Extend the endpoint solver and Workshop to use spatial targets and multi-part layouts, then tackle S-curves, elevation, cant, and turnout work in tested slices.

The initial RPC operations return geometry for design calculations. Flat manufacturing acceptance applies to the solid and remains a separate step. [Product specification](../../PRODUCT_SPEC.md)
