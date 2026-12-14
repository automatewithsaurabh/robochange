# PLN-A7 — Line A7 station plan

Manufacturing engineering · rev F · 2026-01-12

## Takt (`#takt`)

Line A7 runs **48 jobs/hour**, a takt of **75 s**. Station A7-3 is planned at
66 s of work, leaving ~9 s of float. The float absorbs body-index variation; it
is not available for added work without a line balance review.

## Indexing (`#index`)

A body arrives at A7-3 within 6 s of the upstream release under normal running.
`body_in_station` goes true when the body is on station; `line_stopped` follows
when the conveyor has come to rest. Programs must wait for the latter before
entering the body envelope (SOP-A7-01).

## Station A7-3 layout

| element | position |
| --- | --- |
| robot | IRB 2600-12/1.65, floor mounted at the station origin |
| hinge feeder | operator side, ~0.85 m from base |
| body hinge face | A-pillar, ~1.26 m from base at 0.95 m height |
| reject rack | behind the robot; cleared each shift |
