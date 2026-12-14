# TRQ-A7 — Torque specification, front-door hinge bolts

Engineering standard · rev C · effective 2025-06-01

## Joint

Front-door hinge to A-pillar, 2 × M10 flange bolt, property class 10.9.

| parameter | value |
| --- | --- |
| target torque | 46 N·m |
| tolerance | ±10 % (41.4 – 50.6 N·m) |
| strategy | torque control with angle monitoring |
| nutrunner cycle | ~4.5 s for both bolts (`#cycle`) |

## Verification

The nutrunner reports `torque_ok` per joint. This signal is the *only* accepted
evidence that the joint is within tolerance. A cycle that does not read it has
not verified the joint, regardless of whether the nutrunner reported done.

## On a failed joint

Do not re-run the nutrunner on a failed joint. The station is to stop, the andon
is to be raised, and the joint inspected by the line leader. Re-running masks a
cross-threaded or short bolt.
