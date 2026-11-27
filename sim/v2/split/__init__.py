"""Split simulator (D-026): simulator-side processes. Truth never goes on the flight bus; sim_* processes read the
simulator bus and publish the sensor messages (camera, vio, imu) on the flight bus under the names the real drivers and
services use. SITL only; never a flight controller."""
