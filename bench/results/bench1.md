# Benchmark bench1

SITL, SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (not image VIO).

| case | stop | filter med/p95/max m | EKF med/p95 m | coverage % | NEES med | VPS acc/att | wrong | failsafe | f2s p99 ms | CPU % | RAM MB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bench1_drop50_s0 | route_complete | 5.414/9.614/10.405 | 5.481/8.781 | 3.9 | 58.276 | 107/273 | 96 | 0 | 146.027 | 45.4 | 2708.0 |
| bench1_drop50_s1 | route_complete | 6.535/7.677/8.48 | 6.508/8.774 | 2.0 | 82.065 | 91/278 | 91 | 0 | 144.91 | 45.4 | 2694.0 |
| bench1_drop50_s2 | route_complete | 4.928/6.419/7.567 | 5.119/7.373 | 3.1 | 43.18 | 93/274 | 76 | 0 | 146.905 | 45.5 | 2735.0 |
| bench1_failsafe_s0 | disarmed_in_route | 5.72/5.984/6.285 | 10.391/28.74 | 0.0 | 20.102 | 86/285 | 25 | 1 | 144.059 | 44.8 | 2661.0 |
| bench1_lookalike_s0 | route_complete | 5.443/9.124/9.421 | 5.264/9.229 | 0.0 | 63.417 | 176/272 | 67 | 0 | 146.88 | 46.0 | 2744.0 |
| bench1_nominal_s0 | route_complete | 5.035/8.233/8.879 | 4.888/7.805 | 2.0 | 65.387 | 185/273 | 37 | 0 | 150.513 | 48.6 | 2743.0 |
| bench1_nominal_s1 | timeout | 19.819/20.77/21.033 | 19.831/20.778 | 0.0 | 71.713 | 391/479 | 391 | 0 | 153.036 | 51.0 | 2723.0 |
| bench1_nominal_s2 | route_complete | 5.414/8.478/8.683 | 5.368/10.07 | 0.0 | 57.422 | 192/280 | 75 | 0 | 145.66 | 47.6 | 2736.0 |
| bench1_shortloss_s0 | disarmed_in_route | 4.367/7.873/9.201 | 4.377/6.785 | 0.2 | 36.146 | 176/380 | 39 | 2 | 145.925 | 45.4 | 2702.0 |
