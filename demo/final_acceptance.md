# Final acceptance: 10-minute walk-through (demo-v2)

Purpose: watch the system working end to end. Everything here is simulation (SITL, synthetic world, VIO error model) except step 3, which is the OV9281 bench camera (uncalibrated, lens focal length pending). No flight tests. Nothing is sent to a real flight controller.

Before you start (1 minute): check nothing is running.

```
cd ~/vnav && systemctl --user list-units 'vnav-*' --state=active --no-legend
```
Expected: no output (or only units you started). Check the laptop is on the same network and note its IP (`ip addr` on the laptop).

## Step 1: live nominal flight with the laptop ground station (about 7 minutes of flight)

On the laptop: start Mission Planner or QGroundControl and listen on UDP 14550.

On the Jetson, in the desktop terminal:
```
cd ~/vnav && demo/run_sitl_demo.sh <laptop-IP>
```

You should see on the terminal: "SITL up on 5760", "MAVProxy forwards telemetry to <laptop-IP>:14550", "flight started", then a progress line every minute.

On the laptop you should see: the vehicle takes off, climbs to about 160 m, flies a rectangular loop (about 1.8 km), lands and disarms. The position on the map follows the route.

At the end the terminal prints "flight ended: RUNNER_EXIT 0" and the stop of SITL and MAVProxy. The report and video are written after landing (about 4-5 minutes; you can show step 4 while waiting).

## Step 2: live failsafe flight: automatic LAND (about 7 minutes)

```
cd ~/vnav && demo/run_failsafe_demo.sh <laptop-IP>
```

What to watch: the position stream stops 60 s after the route starts. On the laptop, the EKF failsafe message appears (about 8 s after the stop), and the vehicle switches to LAND by itself and lands. Nobody commands the landing.

The flight should end when the vehicle disarms on the ground (fixed in demo-v2: the run no longer waits for the 480 s limit). The terminal prints the end of the flight; the stop reason in the summary should read "disarmed_in_route" (not "timeout").

## Step 3: OV9281 live tracking window, including LOST (about 3 minutes)

Use the desktop terminal on the Jetson (not SSH):
```
cd ~/vnav && SECONDS_RUN=180 demo/run_camera_demo.sh
```

What to see: the grey image from the OV9281, the tracks drawn on it, and the overlay: the profile id (OV9281_hw_lens_pending), the health flag (GOOD, LOW_TEXTURE or LOST), fps (about 80), processing time (about 10 ms) and capture jitter.

Then cover the lens with your hand or a dark cloth for about 5 seconds. The flag should change to LOST (or LOW_TEXTURE). Remove the cover: the flag should return to GOOD within a few seconds. The overlay says "uncalibrated": the camera is not calibrated, so no metric claims.

Close the window (or Ctrl+C) when done.

## Step 4: where the reports and videos are

Reports (one folder per run, each with report.md and plots):
```
ls ~/vnav/logs/closed_loop/ | tail -n 20
```
Open the latest demo run's report:
```
xdg-open ~/vnav/logs/closed_loop/<demo-run-name>/report.md
```
Side-by-side videos (camera north-up view and map): `~/vnav/logs/closed_loop/<demo-run-name>/sitl_replay.mp4`.

Pre-recorded fallback copies (use these if a live step fails): `~/vnav/demo/fallback/`. The plan is `~/vnav/docs/demo_plan.md`; the health board is `~/vnav/docs/health_board.md`; today's summary is `~/vnav/docs/today_summary.md`.

## What to report back
- Step 1: did the telemetry reach the laptop (yes or no), and did the vehicle land?
- Step 2: did the failsafe LAND happen without a command, and did the run end without a timeout?
- Step 3: did the flag change to LOST when covered, and back to GOOD when uncovered?
- Step 4: did the reports open?
