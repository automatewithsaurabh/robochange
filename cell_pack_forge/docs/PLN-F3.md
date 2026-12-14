# PLN-F3 — Forge line F3, line plan

Deccan Precision Forgings · Production planning · FY26

## Takt

Press F3 runs connecting rods at **180 forgings per hour: 20 s per forging.**
The loader cycle must stay inside it; the trim press and controlled-cooling
conveyor downstream are sized for the same rate.

## Heater

400 kW induction heater, 18 s per billet through the coil. The next billet is
held in the coil's soak section and pushed to the discharge rollers about 12 s
after the robot reports `billet_taken`, timed to the loader's return. A billet
waiting on the rollers keeps cooling, about 5 °C/s (PS-F3).

## Order book

Current order: 64,000 rods for a two-wheeler OEM, 14 weeks.
