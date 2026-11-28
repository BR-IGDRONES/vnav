# IMU noise from a Cube Orange bench log (Allan variance): how to record it and what it feeds

Session 2 (algo-a). Tools: `services/vio/imu_noise_model.py` (Allan variance, IEEE 952 parameters, noise simulation),
`sim/v2/algo_a/imu_bin_to_csv.py` (dataflash to CSV), `sim/v2/algo_a/imu_allan_from_log.py` (CSV to noise parameters).
The parameters feed the IMU noise of the simulator (replacing the placeholder `ND_G`, `ND_A` values in
`sim/v2/algo_a/imu_sim.py` once the bench numbers exist). They are not used by the flight code.

## 1. What the parameters mean (IEEE 952)
- N, angle/velocity random walk (gyro: rad/s/sqrt(Hz); accel: m/s/sqrt(s)): the white-noise density.
- K, rate/acceleration random walk (gyro: (rad/s)/sqrt(s); accel: m/s^2/sqrt(s)): the slow bias drift.
- B, bias instability: the flat floor of the Allan curve divided by 0.664. Not simulated by the noise model (stated).

## 2. How to record the log (Cube Orange, ArduPilot 4.x)
1. Mount the board rigidly on a stable surface, away from fans, heaters and direct sun. Props off, no battery
   swapping. Power from a bench supply, not a battery that is charged or discharged during the run.
2. Parameters (set with the GCS; confirm the names on your firmware):
   - `LOG_BITMASK`: enable the IMU group (the IMU and IMU2 messages). Leave the rest as needed.
   - `LOG_DISARMED = 1`: log while disarmed (a static bench log is disarmed).
   - `LOG_FILE_BUFSIZE` at the default is fine for a bench log; check the SD card has space (about 1 GB for 4 hours).
3. Record a static log at least 3 hours long (the longest averaging time used is one third of the duration: 1000 s
   needs a 3000 s log; the accelerometer random walk shows only over the longest averaging times, so the longer the better).
   Keep the board still. Note the temperature (TempX in the IMU message if logged) and the start and end times.
4. Stop the log, copy the `.BIN` file off the SD card, and keep the original unchanged.
5. Record in the log name the date, the board serial, the firmware version and the mounting.

## 3. Extract and analyse
```
/srv/victim/venvs/vnav2/bin/python sim/v2/algo_a/imu_bin_to_csv.py <log.BIN> <imu.csv> --instance 0
/srv/victim/venvs/vnav2/bin/python sim/v2/algo_a/imu_allan_from_log.py <imu.csv> <rate_hz> <out_dir>
```
The extraction prints the sample count, the median rate and the gaps. Check the rate: the IMU message is logged at the
main loop rate (about 400 Hz on a Cube Orange with the default settings; use the measured median). The analysis
writes `allan_gyro.csv`, `allan_accel.csv` and `noise_params.json`.

## 4. Reading the result
- Each axis gives N, K and B. The report gives the mean over the axes.
- `K: null` means the long averaging times did not reach the random-walk region in this log (the log is too short).
  Record longer; do not invent K.
- The Allan curve should fall with slope -1/2 at short times (white noise) and rise with slope +1/2 at long times
  (random walk). A curve that is flat or noisy at short times is a sign of vibration or a loose mount.

## 5. Synthetic check (done)
A synthetic static log with a known white noise N = 3e-4 rad/s/sqrt(Hz) and random walk K = 1e-5 (rad/s)/sqrt(s) at
200 Hz, 6000 s, gives N = 3.00e-4 and K = 1.12e-5 from the analysis. The accelerometer random walk (K = 1e-4) was not
reached by the 6000 s record in the averaging range used, and is reported as null. This is a check of the method, not
a bench measurement.
