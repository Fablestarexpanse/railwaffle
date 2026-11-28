# Decisions

Plain-language summaries of two recorded decisions. The full register, with IDs and bases, is [docs/DECISION_REGISTER.md](https://github.com/Fablestarexpanse/railwaffle/blob/main/docs/DECISION_REGISTER.md).

## D-11: export backends

STEP files are always written by build123d. STL files are written by Manifold.

This was measured on a 31-sleeper test base. Manifold built it in 0.4 ms, build123d in 555 ms and CadQuery in 611 ms. Both the STL and the STEP reopened correctly in readers that did not write them, and SolidCraft measured the STEP at 9930 mm³. CadQuery was not adopted: it passed nothing build123d failed, and installing it breaks build123d.

Full record: [D-11 in the decision register](https://github.com/Fablestarexpanse/railwaffle/blob/main/docs/DECISION_REGISTER.md).

## D-18: no slicer, export only

RailWaffle contains no slicer and never drives a printer. It exports STL and STEP files (3MF later) for the slicer you choose.

Full record: [D-18 in the decision register](https://github.com/Fablestarexpanse/railwaffle/blob/main/docs/DECISION_REGISTER.md).
