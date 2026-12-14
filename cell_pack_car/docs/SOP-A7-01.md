# SOP-A7-01 — Robot entry into the body envelope, Line A7

Sahyadri Motors, Chakan · Body/Trim line A7 · rev D · effective 2026-02-01

## 1. Scope

Station A7-3 (front-door hinge set). Applies to any robot motion whose tool
centre point enters the body envelope — the volume occupied by the
body-in-white while it is at the station.

## 2. Interlock

**The robot shall not enter the body envelope unless `line_stopped` is true.**

The conveyor's stop signal is the only permitted evidence that the body is
stationary. Presence of a body (`body_in_station`) is *not* sufficient: a body
can be present and still indexing.

A program that relies on a fault-stop guard rather than an explicit wait does
not satisfy this clause. The wait must precede the motion.

## 3. Release

`line_release` may be set only when the robot is clear of the body envelope.
"Clear" means the whole arm, not only the tool centre point; where the cell
model checks the TCP alone, the programmer is responsible for the margin.

## 4. On violation

Any motion that enters the envelope while the line is moving is a reportable
near miss (§QMS-4.3) whether or not contact occurred.
