# SOP-F3-02 — Robot entry into the die space, press F3

Deccan Precision Forgings, Chakan · Forge line F3 · rev E · effective 2025-12-04

## 1. Scope

The die space of the 1,600 t mechanical press: the volume between the upper and
lower die and in front of the bolster, up to the press window.

## 2. Interlock

**The robot shall not enter the die space unless `ram_up` (ram at top dead
centre) is true.** The ram position switch is the only permitted evidence that
the die is open and still. A program that relies on a fault-stop guard rather
than an explicit wait does not satisfy this clause. The wait must precede the
motion.

## 3. Press permit

`press_permit` tells the press the robot is clear and it may strike. It shall
be **on only while the robot is clear of the die space**, and it shall be
dropped once the press has answered with `forge_done` (PRS-F3 §4). A permit that
is still on while the arm is in the die means one press start (automatic,
inch, or a stale request) brings 1,600 t down on the tong and the arm.

## 4. One billet in the die

There shall never be more than one billet in the die. A second billet on an
unforged one ("double billet") overloads the press and cracks the die block.
Any event that could produce it is a reportable near miss (QMS-4.3) whether or
not the press struck.
