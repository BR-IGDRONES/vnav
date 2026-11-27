# Benchmark bench2

SITL, SYNTHETIC world, HONEST SIMULATION, VIO ERROR MODEL (not image VIO).

| case | stop | filter med/p95/max m | EKF med/p95 m | coverage % | NEES med | VPS acc/att | wrong | failsafe | f2s p99 ms | CPU % | RAM MB |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bench2_drop50_s0 | route_complete | 5.825/18.076/20.618 | 5.412/20.014 | 96.5 | 4.109 | 12/300 | 11 | 0 | 143.495 | 47.2 | 2475.0 |
| bench2_drop50_s1 | route_complete | 6.293/17.037/19.122 | 5.691/19.545 | 97.3 | 3.11 | 8/297 | 8 | 0 | 144.957 | 46.4 | 2497.0 |
| bench2_drop50_s2 | route_complete | 5.38/18.223/19.652 | 5.149/19.877 | 100.0 | 3.304 | 8/297 | 7 | 0 | 148.661 | 46.1 | 2509.0 |
| bench2_failsafe_s0 | disarmed_in_route | 5.823/18.805/21.494 | 72.884/82.971 | 66.3 | 5.81 | 14/293 | 0 | 1 | 145.314 | 45.2 | 2479.0 |
| bench2_lookalike_s0 | route_complete | 4.876/18.511/21.255 | 4.688/20.614 | 77.7 | 4.627 | 17/296 | 0 | 0 | 146.316 | 48.3 | 2499.0 |
| bench2_nominal_s0 | route_complete | 5.753/18.047/20.788 | 4.911/19.859 | 74.8 | 5.451 | 16/293 | 14 | 0 | 159.241 | 50.2 | 2439.0 |
| bench2_nominal_s1 | route_complete | 6.75/16.526/19.513 | 5.901/19.216 | 70.8 | 3.367 | 15/292 | 15 | 0 | 150.593 | 47.7 | 2476.0 |
| bench2_nominal_s2 | route_complete | 4.631/18.539/21.48 | 4.357/20.256 | 75.5 | 3.569 | 14/292 | 6 | 0 | 147.911 | 47.7 | 2487.0 |
| bench2_shortloss_s0 | disarmed_in_route | 6.399/15.717/19.312 | 6.778/16.041 | 99.7 | 4.769 | 9/254 | 0 | 3 | 3998.271 | 45.3 | 2541.0 |
