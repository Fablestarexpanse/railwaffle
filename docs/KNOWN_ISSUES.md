# Known issues

- Research §04 matrix row 'NEM 310 H0 / NMRA S-3.2 HO = Pass' ignores R3; RailWaffle reports risk (D-10, `core/tests/unit/test_compat.py`).
- Research §05 reports the HO R457.2 90° inner gauge line as "705.22" and the outer as "731.14"; recomputed values are 705.2090 and 731.1272 (rounds to 705.21 and 731.13). Tests use the recomputed values at 1e-3 and check the report figures only to ±0.02 mm (`core/tests/geometry/test_path.py`).
