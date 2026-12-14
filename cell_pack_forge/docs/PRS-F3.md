# PRS-F3 — Press interface specification, F3 loader ↔ 1,600 t press

Press builder's interface sheet, as installed 2024-11 · PLC program FP3_v4.2

## 1. Signals

| Robot side | Direction | Meaning |
| --- | --- | --- |
| `doRobotClear` | robot → press | robot is clear of the die space; press may strike |
| `diRamTDC` | press → robot | ram at top dead centre; die open |
| `diForgeDone` | press → robot | blow struck and ejector lifted the forging |

## 4. Handshake

The press strikes **once per rising edge** of `doRobotClear`, in automatic mode,
with the ram at TDC. It does not re-strike on a held signal.

Four-phase: the press raises `diForgeDone` after the blow (about 2 s after the
edge: 0.4 s to leave TDC, back at TDC by 1.6 s, ejector up by 2.0 s). It drops
`diForgeDone` only when the robot drops `doRobotClear`. A robot that never drops
the permit therefore sees `diForgeDone` still high on the next cycle, left over
from the previous blow.

## 6. Open item

Whether the press PLC also treats a *held* permit as a standing permission in
inch mode is not stated in FP3_v4.2. Assume it does until the press builder
confirms otherwise.
