Installation MoP (Method of Procedure)

GPS-Denied Visual Navigation System

Item

Details

Project

GPS-Denied Visual Navigation System Development

Document

Installation MoP – Version 2.0

Date

21 November 2026

Prepared by

Biswajit Rath

Contents

1. Purpose

2. System Overview

3. Phase Overview

4. General Safety

5. Configuration Control

6. Phase 1: Jetson Setup and Camera Bring-up

7. Phase 2: Camera Calibration and Camera Profile

8. Phase 3: Vision Pipeline

9. Phase 4: Visual Odometry

10. Phase 5: Visual-Inertial Odometry

11. Phase 6: Flight Controller Link and Data Rig

12. Phase 7: Recording Flights

13. Phase 8: Map Package and Map Matching

14. Phase 9: Particle Filter Fusion

15. Phase 10: Real-time Onboard Integration

16. Phase 11: Flight Controller Output

17. Phase 12: Navigation Validation

18. Phase 13: Controlled UAV Testing

19. Data Logging

20. Notes

Appendix A. Frame Sequence and Timestamp Check

Revision History

## 1. Purpose

This document describes how to install, configure and test the GPS-denied visual navigation system, from the Jetson and camera setup to flight controller integration and controlled UAV testing. Each step gives the commands to run, what they do and the expected result. The steps are grouped by development phase and are meant to be followed in order.

The design decisions and target values behind these steps are explained in the Master Guide. Verified hardware facts and measured results are kept in the Knowledge Base. If this MoP and the Knowledge Base disagree, the Knowledge Base is correct and this MoP should be updated.

## 2. System Overview

When GPS is not available, the system estimates the drone’s latitude and longitude from a downward-looking camera and passes it to the flight controller together with its expected accuracy. Two methods run together on the Jetson:

Visual-inertial odometry (VIO) uses the camera and an IMU to measure how the drone moves, 20–30 times per second. It is smooth and accurate over short distances, but it drifts slowly and does not know latitude and longitude.

Visual positioning (VPS) compares the camera image with a satellite map stored on the Jetson to find where the drone is. It gives an absolute position once or twice per second, but only over ground with enough detail, and every match is checked before it is used.

A particle filter combines the two. It rejects wrong map matches and continues on VIO alone over areas that cannot be matched, such as water or plain fields. A health monitor marks the result as GOOD, DEGRADED or LOST. The result is sent to ArduPilot as a MAVLink GPS_INPUT message with a realistic accuracy value, or as “no fix” when it cannot be trusted. The flight controller always stays responsible for stabilisation, flight modes, arming and all failsafes.

### Data flow

Stage

Module

Runs on

Rate

Output

Map package

A

Ground PC or Jetson, before flight

–

Satellite map tiles, terrain heights (DEM), route check

Camera profile

H

Jetson

At start-up

Camera settings, calibration and the approved height range

Capture

–

Jetson

Camera rate

Grayscale frames with their capture time

VIO

C

Jetson CPU

20–30 Hz

Relative motion and its uncertainty

Map matching (VPS)

D

Jetson GPU

1–2 Hz

Checked absolute position, or “rejected” with a reason

Particle filter

E

Jetson CPU

20–30 Hz

Position with its accuracy

Health monitor

G

Jetson

Continuous

GOOD / DEGRADED / LOST

Flight controller link

F

Jetson to FC

5–10 Hz

GPS_INPUT message; “no fix” when LOST

EKF3 and failsafes

–

Flight controller

400 Hz

Navigation and failsafe actions

Module B (calibration and time synchronisation) supplies the camera, IMU, mounting and clock corrections used by all the other modules.

### Components

Component

Details

Companion computer

NVIDIA Jetson Orin Nano Super Developer Kit, 8 GB, JetPack 7.2.1 (Ubuntu 24.04)

Navigation camera

Arducam OV9281, SKU B0223 (Jetson version): 1 MP (1280 × 800), global shutter, monochrome, M12 lens mount, MIPI CSI-2

Bench camera

Arducam IMX477 HQ (12.3 MP, rolling shutter). Used for indoor bench work only, not for navigation

IMU

Dedicated IMU on the Jetson, or the flight controller IMU over MAVLink; chosen in Phase 5

Flight controller

CubePilot Cube Orange+ with ArduPilot (CUAV X7+ as alternative)

Height above ground

Downward rangefinder and barometer, with a terrain model (DEM) above the rangefinder’s range

GPS module

On the flight controller; ground truth during testing and backup in flight

Storage

NVMe SSD for logs, recordings and map packages

Ground station

Mission Planner or QGroundControl

Main software

OpenCV, GStreamer / V4L2, Python and C++, pymavlink / MAVProxy, ArduPilot SITL and Gazebo; later a VIO framework (OpenVINS evaluated first), a feature matcher running on TensorRT (for example LightGlue) and GDAL / rasterio for maps

### Why a global-shutter camera

A rolling-shutter camera exposes the image line by line, so vibration and fast turns bend the picture. A global-shutter camera exposes all pixels at the same moment and gives clean images in flight, which both VIO and map matching need. The navigation camera is therefore the Arducam OV9281. It is monochrome, which suits the system because all processing is done in grayscale.

## 3. Phase Overview

Phase

Work

Move on when

1

Jetson setup and camera bring-up

Camera detected; stable frame rate with no dropped frames; correct timestamps; long-duration test passed

2

Camera calibration and camera profile

Lens covers the planned flight heights; reprojection error below 0.5 px on held-out images; profile saved

3

Vision pipeline

Stable tracking; textureless scenes never reported as GOOD; latency measured; logging without drops

4

Visual odometry

Repeatable drift on known paths; tracking failures always flagged

5

Visual-inertial odometry

At least 20 Hz, p99 below 50 ms, drift below 2% of distance on recorded data

6

Flight controller link and data rig

All sensor streams logged on one time base; nothing sent to the flight controller

7

Recording flights (logging only)

Sharp, time-synchronised flight data with GPS truth

8

Map package and map matching (VPS)

No wrong match accepted; at least 50% of frames matched on the route; median fix error 10 m or less

9

Particle filter fusion (replay)

Continuous output; median error 15 m or less; reported accuracy matches the true error

10

Real-time onboard integration

Capture to flight controller under 100 ms typical; 30-minute load test passed

11

Flight controller output (simulation, then bench)

EKF3 healthy; correct fallback when the stream degrades or stops

12

Navigation validation (shadow flights)

Consistent accuracy over many flights; final health limits set

13

Controlled UAV testing

Smooth switching between GPS and visual navigation; failsafes proven in flight

Rule: do not start a phase until the previous phase has passed its tests. The values above are targets from the Master Guide; replace them with measured values as they become available. The simulator (steps 11.1 to 11.3) can be set up at any time to test the software end to end, but simulation results never replace the hardware tests of a phase.

## 4. General Safety

Power the Jetson only from its supplied adapter during development. Never power it from a flight controller BEC.

Shut down the Jetson before connecting or removing any CSI camera cable (sudo shutdown -h now), then unplug the power.

Check voltage, current and polarity before connecting any power or signal wire. Make all wiring changes with power off.

Take pin numbers, ports and device paths only from official NVIDIA, Arducam, CubePilot and ArduPilot documentation. Never guess.

Remove propellers for all bench and integration tests.

Never disable flight controller safety checks to make a test pass.

Send nothing to a real flight controller before the bench test in Phase 11. Until then, use the simulator only.

Do not use visual navigation for flight until it has been fully validated. A safety pilot with manual control must always be available, and flights follow the company’s flight permissions.

## 5. Configuration Control

### Configuration lock

The camera driver is built for one exact kernel version. Once it is installed, all nvidia-l4t-* packages and the Arducam driver package are put on hold (step 1.12). Do not run apt upgrade, flash firmware, change Jetson-IO settings or remove the holds, except in a planned procedure that checks the camera again afterwards.

apt-mark showhold

Expected: All nvidia-l4t-* packages and the Arducam driver package are listed.

### Installing packages (dry-run check)

Simulate every apt installation before running it. Replace PACKAGES with the package names:

apt-get -s install --no-install-recommends PACKAGES | grep -E '^(Inst|Remv)'

apt-get -s install --no-install-recommends PACKAGES | \

grep -E '^Remv|^Inst [^ ]+ \[|^Inst (nvidia-l4t|arducam|linux-)'

The first command lists what would be installed. The second must print nothing: it catches removals, upgrades of installed packages, and any nvidia-l4t, Arducam or kernel package. Only then install for real with sudo apt-get install --no-install-recommends PACKAGES. Python packages go into the project environment (~/vnav/.venv), not the system. Keep at least 8 GB free on the system disk.

Expected: The second command prints nothing, the installation completes and apt-mark showhold is unchanged.

### Approvals

Get approval from the project lead before:

installing, updating or removing a camera driver;

installing CUDA, TensorRT or any package flagged by the dry-run check;

re-flashing the Jetson or changing the JetPack version;

sending any data to a real flight controller;

any flight that uses the visual navigation output;

editing the Knowledge Base.

## 6. Phase 1: Jetson Setup and Camera Bring-up

### 1.1 Install JetPack

Install JetPack 7.2.1 on the Jetson Orin Nano Super Developer Kit using the method in NVIDIA’s Getting Started Guide, then complete the Ubuntu first-time setup (language, user, password, network). Do not install the nvidia-jetpack package at this stage; CUDA and TensorRT are added later, in Phase 10.

Expected: The Jetson boots to the Ubuntu desktop.

### 1.2 Check Installed Versions

tr -d '\0' < /proc/device-tree/model; echo

cat /etc/nv_tegra_release

lsb_release -a

uname -r

Shows the board, the Jetson Linux (L4T) release, the Ubuntu version and the kernel. Write them down: the camera driver must match the L4T release and the kernel exactly.

Expected: Jetson Orin Nano Super Developer Kit, L4T R39.2.1, Ubuntu 24.04, kernel 6.8.12-1021-tegra.

### 1.3 Check Power Mode and System Status

sudo nvpmodel -q

sudo tegrastats

df -h /

nvpmodel shows the power mode. Use 25 W (mode 1) for all performance work; set it with sudo nvpmodel -m 1 if needed. tegrastats shows CPU, GPU, memory and temperatures (Ctrl + C to stop). df shows the free disk space.

Expected: 25W power mode, normal temperatures and enough free space.

### 1.4 Install Development Tools

TOOLS="v4l-utils gstreamer1.0-tools gstreamer1.0-plugins-good"

TOOLS="$TOOLS git python3-venv build-essential cmake"

apt-get -s install --no-install-recommends $TOOLS | \

grep -E '^Remv|^Inst [^ ]+ \[|^Inst (nvidia-l4t|arducam|linux-)'

sudo apt-get install --no-install-recommends $TOOLS

python3 -c "import cv2; print(cv2.__version__)"

python3 -c "import cv2; print(cv2.getBuildInformation())" | grep -i gstreamer

The third command is the dry-run check (Section 5) and must print nothing before the real installation is run. The last two commands check that OpenCV is installed and built with GStreamer support, which the camera capture needs.

Expected: Packages install without errors, an OpenCV version is printed and GStreamer shows YES.

### 1.5 Create Project Workspace and Python Environment

mkdir -p ~/vnav/{docs,src,scripts,calib,logs,stills,backup}

cd ~/vnav && git init

python3 -m venv --system-site-packages ~/vnav/.venv

source ~/vnav/.venv/bin/activate

Creates the project folders as a git repository, and a separate Python environment so that project libraries do not change system packages. --system-site-packages keeps the system OpenCV available. If the project repository already exists, copy or clone it to ~/vnav instead of running git init. Run the source command in every new terminal before using project scripts.

Expected: The terminal prompt starts with (.venv).

### 1.6 Fit and Format the NVMe SSD

Shut down (sudo shutdown -h now) and unplug the power. Fit the SSD in the PCIe Gen3 x4 M.2 Key M slot as shown in NVIDIA’s developer kit user guide and fix it with its screw. Reconnect the power, boot, then run:

lsblk -o NAME,SIZE,MODEL,MOUNTPOINT

sudo parted /dev/nvme0n1 --script mklabel gpt mkpart vnavdata ext4 0% 100%

sudo mkfs.ext4 -L vnavdata /dev/nvme0n1p1

lsblk lists the disks. The SSD appears as nvme0n1 with no mount point; the disk that holds / is the system disk and must not be touched. parted and mkfs erase the SSD, so check the device name first. The Jetson keeps booting from its current disk; the SSD is used for data only.

Expected: One ext4 partition labelled vnavdata on the SSD.

### 1.7 Mount the SSD and Test It

sudo cp /etc/fstab /etc/fstab.bak

sudo mkdir -p /mnt/vnavdata

echo 'LABEL=vnavdata /mnt/vnavdata ext4 defaults,noatime,nofail 0 2' | \

sudo tee -a /etc/fstab

sudo systemctl daemon-reload && sudo mount -a

sudo chown $USER:$USER /mnt/vnavdata

df -h /mnt/vnavdata

dd if=/dev/zero of=/mnt/vnavdata/speedtest.bin bs=1M count=2048 \

oflag=direct status=progress

rm /mnt/vnavdata/speedtest.bin

Mounts the SSD at /mnt/vnavdata at every boot. The nofail option lets the Jetson start normally even if the SSD is missing. dd measures the write speed. Keep logs, recordings and map packages on the SSD.

Expected: /mnt/vnavdata is mounted again after a reboot, and the write speed is far above that of the system disk.

### 1.8 Check Camera Driver Support

The OV9281 uses Arducam’s Jetvariety driver, a V4L2 driver without image processing (ISP). Use the Jetson version of the camera (SKU B0223); the Raspberry Pi version of the same camera (B0224) is not supported on the Jetson.

Before connecting the camera, open Arducam’s page “Introduction to Arducam Jetson Cameras” (docs.arducam.com) and find the Jetvariety entry for the L4T release noted in step 1.2. Arducam marks each entry as supported or as a test build. Install a test build only after written confirmation from Arducam and approval (Section 5). Do not re-flash the Jetson or change JetPack to suit a driver without approval.

Note: at the time of writing, Arducam’s notes describe the Jetvariety driver for L4T 39.2.1 (JetPack 7.2.1) on the Orin Nano as a test build.

Expected: Driver support for the installed L4T release is confirmed.

### 1.9 Back Up the Configuration

mkdir -p ~/vnav/backup && cd ~/vnav/backup

cp /boot/extlinux/extlinux.conf extlinux_before.conf

apt-mark showhold > holds_before.txt

dpkg -l | grep -E 'nvidia-l4t|arducam' > packages_before.txt

uname -r > kernel_before.txt

Saves the boot configuration, the held packages, the driver packages and the kernel version, so the driver installation can be checked and undone. If another Arducam driver is already installed (for example for the IMX477 bench camera), also keep its package file, because the Jetvariety driver may replace it.

Expected: Four backup files saved in ~/vnav/backup.

### 1.10 Connect the Camera

sudo shutdown -h now

Wait until the Jetson is off and unplug the power. Use ESD precautions. On the Orin Nano, Arducam’s Jetvariety cameras work only on the CSI connector closest to the power barrel jack. Connect the OV9281 there with the 22-pin to 22-pin cable supplied, following Arducam’s Orin Nano connection diagram: contacts the right way round, latch fully closed, cable not twisted. Write down the connector label (CAM0 or CAM1). Fit the M12 lens, remove the lens cap, reconnect the power and boot.

Expected: The Jetson boots normally.

### 1.11 Install the Camera Driver

cd ~

wget \

https://github.com/ArduCAM/MIPI_Camera/releases/download/v0.0.3/install_full.sh

chmod +x install_full.sh

less install_full.sh

sudo apt-mark unhold arducam-nvidia-l4t-kernel

./install_full.sh -m arducam 2>&1 | tee ~/vnav/logs/camera_driver_install.log

Use the script link given in Arducam’s current Jetson quick-start guide. Read the script before running it (less) and note which package, boot files and boot entries it changes; it must not install or upgrade any nvidia-l4t or kernel package. The unhold command is only needed when an Arducam driver is already installed and on hold. If the script offers to reboot, decline and do step 1.12 first.

Expected: The installer finishes without errors.

### 1.12 Check the Change and Lock the Configuration

cd ~/vnav/backup

dpkg -l | grep -E 'nvidia-l4t|arducam' > packages_after.txt

diff packages_before.txt packages_after.txt

diff extlinux_before.conf /boot/extlinux/extlinux.conf

sudo apt-mark hold $(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' \

'nvidia-l4t-*' 'arducam*' | awk '$1=="ii"{print $2}')

apt-mark showhold

sudo reboot

The two diff commands show what the installer changed. Only Arducam package lines and the camera entries in extlinux.conf may differ. The hold command puts every installed nvidia-l4t and Arducam package on hold, so that a later update cannot break the camera.

Expected: Only the Arducam lines and the camera boot entries changed, and all nvidia-l4t and Arducam packages are on hold. If any nvidia-l4t or kernel package changed, do not reboot; use the rollback in step 1.18.

### 1.13 Detect the Camera

uname -r

sudo dmesg | grep -i -E 'arducam|ov9281'

v4l2-ctl --list-devices

Checks that the kernel did not change, that the driver loaded, and which video device the camera uses. Use the reported path (shown as /dev/videoX below) in all later commands; it can change after reconnecting or rebooting.

Expected: Kernel unchanged, driver messages without errors, and the camera listed with a /dev/videoX path.

### 1.14 Check Formats and Controls

v4l2-ctl -d /dev/videoX --list-formats-ext

v4l2-ctl -d /dev/videoX --list-ctrls

Lists the pixel formats, resolutions and frame rates, and the camera controls with their ranges. Record them in the Knowledge Base.

Expected: Mono formats (GREY for 8-bit, Y16 for 10-bit) including 1280 × 800, with exposure, gain and frame-rate controls.

### 1.15 Check the Live Image and the Lens

gst-launch-1.0 v4l2src device=/dev/videoX ! \

"video/x-raw,format=GRAY8,width=1280,height=800" ! \

videoconvert ! autovideosink

Opens a live grayscale window (Ctrl + C to close). Point the camera at a distant, detailed scene and check the image. Also record the lens supplied with the camera: Arducam’s pages list different lenses for B0223 (about 83° or 110° horizontal field of view, with or without an IR-cut filter).

Expected: A clear, steady grayscale image; lens details recorded.

### 1.16 Check Frame Rate, Sequence and Timestamps

v4l2-ctl -d /dev/videoX --set-fmt-video=width=1280,height=800,pixelformat=GREY \

--stream-mmap --stream-count=3600 --verbose \

> ~/vnav/logs/v4l2_ts_ov9281.txt 2>&1

Streams 60 seconds of frames (set --stream-count to 60 × the frame rate) and saves the frame sequence numbers and timestamps. If streaming does not start, add --set-ctrl bypass_mode=0. Check the log with the commands in Appendix A.

Expected: No missing sequence numbers, a steady frame interval, the expected frame rate, and the timestamp type shown in the log (for example ts-monotonic, ts-src-eof).

### 1.17 Long-Duration Test

sudo tegrastats --interval 1000 --logfile ~/vnav/logs/tegrastats.log &

v4l2-ctl -d /dev/videoX --set-fmt-video=width=1280,height=800,pixelformat=GREY \

--stream-mmap --stream-count=108000 --verbose > ~/vnav/logs/v4l2_long.txt 2>&1

sudo tegrastats --stop

sudo dmesg | tail -n 30

Streams for 30 minutes at 60 fps (use 1800 × the frame rate) while logging temperatures, then checks for driver errors. Analyse the log with Appendix A.

Expected: No missing frames, no camera errors and stable temperatures without throttling.

### 1.18 Rollback

Use this if any check in steps 1.12 to 1.17 fails or the driver is unstable. The example below returns to the IMX477 driver; use the installer option of the camera that was installed before, or install its saved package file with sudo dpkg -i.

sudo apt-mark unhold arducam-nvidia-l4t-kernel

cd ~ && ./install_full.sh -m imx477

diff ~/vnav/backup/extlinux_before.conf /boot/extlinux/extlinux.conf

Decline the installer’s reboot. If diff shows a difference, restore the saved boot configuration:

sudo cp ~/vnav/backup/extlinux_before.conf /boot/extlinux/extlinux.conf

Put the packages back on hold as in step 1.12, shut down, reconnect the previous camera with the power off, boot and repeat its checks. Record the problem and report it to Arducam.

Expected: The previous camera works as before.

## 7. Phase 2: Camera Calibration and Camera Profile

Calibration is valid only for one camera, lens, focus setting, filter, resolution and mode. If any of these change, calibrate again. Each camera and lens combination has its own camera profile in calib/profiles/, holding its settings, its calibration and the range of flight heights it is approved for. The active profile is named in calib/ACTIVE_PROFILE.

### 2.1 Choose the Lens for the Flight Height

Map matching needs the image to cover enough ground, and the image detail must be at least as fine as the map. For the OV9281 (1280 pixels across, 3 µm pixels):

f_px          = focal length (mm) / 0.003

GSD (m/px)    = height above ground (m) / f_px

footprint (m) = 1280 x GSD

The lowest usable height is where the footprint reaches 200 m. The highest usable height is where the GSD reaches the map pixel size (0.5 or 1 m).

Lens (focal length)

Horizontal FOV

f_px

Lowest height

Highest height, 0.5 m map

Highest height, 1 m map

About 1.3 mm

110°

448

70 m

224 m

448 m

About 2.2 mm

83°

723

113 m

362 m

723 m

2.8 mm

69°

933

146 m

467 m

933 m

3.6 mm

56°

1,200

188 m

600 m

1,200 m

6 mm

36°

2,000

313 m

1,000 m

2,000 m

12 mm

18°

4,000

625 m

2,000 m

4,000 m

Pick the lens whose range covers the planned cruise height with some margin. Very wide lenses distort strongly, so their real values come from calibration. Outside the lens’s range, map matching is switched off and the system runs on VIO alone. Take-off, landing and low-altitude flight always use VIO, the rangefinder and a known start point. Each lens needs its own profile and its own calibration.

Keep the exposure short to avoid blur. Blur in pixels = speed × exposure time ÷ GSD, and it should stay below 1 pixel. For example, with a 2.8 mm lens at 150 m (GSD 0.16 m) the speed limit is 161, 80 and 40 m/s at 1, 2 and 4 ms exposure.

If the lens has no IR-cut filter, the camera also sees near-infrared light, in which trees and fields look much brighter than in normal satellite images. Test map matching with and without an M12 IR-cut filter (about 650 nm) in Phase 8 and keep the filter if it helps.

Expected: Lens chosen for the planned flight heights and recorded in the profile.

### 2.2 Set and Lock Focus

python3 -I scripts/focus_check.py

For flight, the lens is focused at infinity. Point the camera at a distant, detailed scene (tens of metres away or more), turn the M12 lens to the best focus score, then tighten the lock ring and mark the position.

Expected: Sharpest focus found; lens locked and marked.

### 2.3 Dark-Frame Check

python3 -I scripts/dark_frame_check.py

With the lens covered, the script looks for hot, cold or stuck pixels and measures the noise. Check first that it reads the camera’s pixel format correctly.

Expected: No defective pixels; noise recorded.

### 2.4 Prepare the Calibration Target

Print calib/board/charuco_7x5_50mm_A3.pdf on A3 at 100% scale (no “fit to page”; see calib/board/PRINTING.md). Check the 100 mm line and one 50 mm square with a ruler, and fix the print flat on a rigid board. For longer lenses use a larger board, so that it fills a good part of the image at a distance where it is sharp.

Expected: Measured sizes correct; board flat and rigid.

### 2.5 Capture and Calibrate

python3 -I scripts/calib_capture.py

python3 -I scripts/calib_run.py SESSION_DIR

Capture about 40 images covering the whole frame, including the corners and edges, at different distances and tilts. SESSION_DIR is the folder created by the capture script. The calibration computes the focal length, optical centre and lens distortion, and tests the result on images that were not used for the calibration.

Expected: Reprojection error below 0.5 px on the calibration images and on the held-out images; straight lines stay straight after undistortion.

### 2.6 Save the Camera Profile

Save the results in the camera profile (for example calib/profiles/ov9281_2.8mm/) with the mode, resolution, lens, focus, filter, date and reprojection error, point calib/ACTIVE_PROFILE to it, and commit it to git. When the camera is fitted to the airframe, record its position and orientation relative to the flight controller. Each profile has an approval level: calculated (from the lens table), bench-verified (after this calibration) or flight-verified (after Phase 12). Only flight-verified profiles are used for navigation.

Expected: Profile saved, active and backed up.

## 8. Phase 3: Vision Pipeline

The vision pipeline reads camera frames with their timestamps, converts them to grayscale and tracks features from frame to frame (Shi-Tomasi corners with pyramidal Lucas-Kanade tracking). Bad tracks are removed with a forward-backward check, RANSAC and a motion-consistency check, and every result gets a health flag: GOOD, LOW_TEXTURE or LOST. Parts of the airframe in view can be hidden with a static mask in the camera profile.

### 3.1 Run Live Tracking

python3 -I scripts/track_view.py --seconds 30 --scale 0.5 --show \

--label "live check"

Run this on the Jetson desktop, not over SSH, with no other program using the camera. --scale sets the processing size (0.5 is half resolution), --show opens the live window and --label names the run in the log.

Expected: Stable tracking on a textured scene, mostly GOOD, with no more than one missing frame.

### 3.2 Low-Texture Tests

The tracker must never report GOOD when it cannot see real texture. Run the command below once for each scene, changing the label. Keep printed pages and other textured objects out of view.

python3 -I scripts/track_view.py --seconds 30 --scale 0.5 --label "wall slow"

Label

Scene

Expected

wall slow

Plain wall, slow movement

LOW_TEXTURE or LOST, never GOOD with false motion

wall fast

Plain wall, quick pans

Same as above

poly slow

Plain polythene sheet filling the view, slow movement

Same as above

poly fast

Same sheet, quick movement

Same as above

paper defocus

White paper 2–5 cm in front of the lens

LOST

### 3.3 Measure Latency

Measure the time from frame capture to processing using the frame timestamps (scripts/latency_probe.py), and record the median and p99 values in the Knowledge Base. The full budget from capture to the flight controller is under 100 ms typical and under 150 ms at p99 (checked in Phase 10).

Expected: Latency measured and recorded.

### 3.4 Record Test Data and Check Replay

python3 -I scripts/record_clip.py --seconds 5

Records grayscale frames with their timestamps for offline testing. The Orin Nano has no hardware video encoder, so recordings are kept as raw grayscale at the tracking resolution (960 × 540 at 30 Hz is about 15.5 MB/s) and stored on the NVMe SSD. Replaying a recording through the tracker must give exactly the same result as the live run. Finish with a 3-minute logging test.

Expected: The replay matches the live run, and the 3-minute logging test has no logger drops and no missing frames.

## 9. Phase 4: Visual Odometry

Visual odometry turns the tracked features into camera motion. A single camera gives the shape of the motion but not its true size (scale); scale comes later from the IMU and the height sensors.

### 4.1 Slide Test

python3 -I scripts/record_clip.py --seconds 5

Lay a 1.00 m tape on the floor beside a textured scene. Start the recording, note the start time, and slide the camera 1.00 m along the tape in about 4 seconds. Run the VO module on the recording and compare the estimated path with the tape.

Expected: A straight path in the right direction; distance ratio and drift recorded.

### 4.2 Path Tests and Drift

Repeat on simple closed paths (a square, out and back), on recorded data first and then live. Measure the error at the return to the start point; the drift baseline tool (scripts/vo_baseline.py) gives comparable numbers between runs. Cover the lens or show a blank surface during a run to check that tracking failures are flagged.

Expected: Path shape matches the movement, drift numbers are repeatable and tracking failures are always flagged.

## 10. Phase 5: Visual-Inertial Odometry

VIO adds the IMU to visual odometry. This gives metric scale and smooth motion at 20–30 Hz. The navigation camera must be calibrated (Phase 2) before starting.

### 5.1 Choose the IMU and Check Timing

Use either a dedicated IMU rigidly mounted with the camera (for example TDK ICM-42688-P or Bosch BMI088) or the flight controller IMU over MAVLink. Decide by measured data rate, latency and timestamp quality. Camera and IMU must use the same clock, and camera timestamps are corrected from their reference point (for example the end of the frame) to the middle of the exposure. The OV9281’s external trigger input can be used for hardware synchronisation.

Expected: IMU data at a steady rate, with consistent timestamps on the same clock as the camera.

### 5.2 Calibrate the IMU and the Camera–IMU Set

Record the IMU while it is completely still to measure its noise (Allan variance). Then calibrate the camera-to-IMU rotation, position and time offset with Kalibr or an equivalent tool that works on Ubuntu 24.04. A global-shutter camera needs no rolling-shutter calibration. Save the results in the camera profile.

Expected: Low calibration error and the same results on repeated runs.

### 5.3 Install and Run VIO

Evaluate OpenVINS first, built without ROS and installed only through the dry-run check. If it cannot be built safely, use a simpler odometry behind the same interface. Use ROS 2 (Jazzy on Ubuntu 24.04) only if it brings a clear benefit. OpenVINS is licensed under GPLv3; check this before any product use. The VIO output must include position, velocity, uncertainty, a health flag and a short pose history (about 5 seconds) for the particle filter.

Expected: At least 20 Hz, p99 processing time below 50 ms on the Jetson, drift below 2% of distance on recorded data, and tracking failures always flagged.

## 11. Phase 6: Flight Controller Link and Data Rig

### 6.1 Flash ArduPilot

Remove the propellers. Power the flight controller from USB only and load the ArduPilot firmware with Mission Planner or QGroundControl. Record the firmware version, because parameter names are checked against it later.

Expected: The ground station connects and shows the ArduPilot version.

### 6.2 First MAVLink Test over USB

source ~/vnav/.venv/bin/activate

pip install pymavlink MAVProxy

ls /dev/ttyACM*

mavproxy.py --master=/dev/ttyACM0

Use the ttyACM device that appears. This is a receive-only test: watch the heartbeat, attitude, IMU and GPS messages and send nothing.

Expected: MAVProxy connects and shows live telemetry.

### 6.3 UART Connection

With everything powered off, connect the Jetson 40-pin header UART to a TELEM port on the Cube Orange+ carrier board: Jetson TX to FC RX, Jetson RX to FC TX, and GND to GND. Do not connect power wires. Take the pin numbers and voltage levels only from NVIDIA’s developer kit documentation and the CubePilot / ArduPilot page for the exact carrier board. Then, on the Jetson:

sudo usermod -aG dialout $USER

ls /dev/ttyTHS*

mavproxy.py --master=/dev/ttyTHSx --baudrate 921600

Log out and back in after the first command, and find the ttyTHS device for the header pins in NVIDIA’s documentation. In ArduPilot, set the TELEM port’s SERIALx_PROTOCOL = 2 (MAVLink2) and SERIALx_BAUD = 921 (921600), after confirming the names for the installed firmware.

Expected: MAVProxy shows live telemetry over the UART.

### 6.4 Time Synchronisation

Use MAVLink time synchronisation (TIMESYNC and SYSTEM_TIME messages) to measure the offset and jitter between the Jetson clock and the flight controller clock. Every measurement must carry the time it was taken, converted to the Jetson clock.

Expected: Clock offset measured, stable and recorded.

### 6.5 GPS, Rangefinder and Compass

Fit the GPS module (ground truth during testing and backup in flight) and the downward rangefinder to the flight controller, following the ArduPilot page for each device. Check the rangefinder’s range against the planned flight heights; above its range, the height above ground comes from the barometer and the terrain model (DEM). Calibrate the compass on the airframe.

Expected: GPS fix, rangefinder distance and compass heading shown correctly in the ground station.

### 6.6 Data Recording Rig

Record the camera, IMU, flight controller logs, GPS and rangefinder together on one time base. Nothing is sent to the flight controller in this phase.

Expected: All streams logged with consistent timestamps.

## 12. Phase 7: Recording Flights

### 7.1 Prepare the Aircraft

Fit the camera on a vibration-isolated mount, looking straight down. Set a short exposure for daylight (2–4 ms or less; see the blur rule in step 2.1). Check the free space on the SSD and confirm on the ground that all streams from step 6.6 are logging.

Expected: Aircraft ready and logging confirmed.

### 7.2 Fly and Record

With a safety pilot and normal GPS flight modes, fly over the test area at the planned cruise heights. The pipeline only records; it is not connected to control.

Expected: Complete, time-synchronised recordings with GPS truth.

### 7.3 Check the Recordings

Check image sharpness and vibration from the footage, and run VIO on the recordings to measure its drift against GPS.

Expected: Sharp, well-exposed images; VIO drift measured.

## 13. Phase 8: Map Package and Map Matching

### 8.1 Prepare the Map Package

Get satellite imagery and a terrain model (DEM) for the mission area plus a margin around the route (start with about 2 km on each side). The imagery licence must allow offline use on board. Reproject everything into one map projection with a known metres-per-pixel scale, cut it into overlapping tiles, compute the search descriptors for each tile, and save the metadata (projection, scale, imagery date, licence, checksum). Copy the package to the NVMe SSD.

Expected: The package loads on the Jetson, and a known landmark’s latitude and longitude convert to map pixels and back within one map pixel.

### 8.2 Calibrate the Boresight

A small error in the camera tilt moves the matched position on the ground; 2° at 466 m is about 16 m. Using recorded GPS flights, compare where the image centre lands on the map with the GPS position, and store the measured tilt in the camera profile.

Expected: Tilt correction measured and stored, and the constant position offset removed.

### 8.3 Wrong-Place Test and Matcher Choice

Build a test set of real flight images paired with the correct map area and with wrong areas nearby. Set the acceptance checks (number and ratio of matched points, shape of the match) so that no wrong area is ever accepted. A matcher that also matches wrong places is rejected, whatever its benchmark scores. If the lens has no IR-cut filter, repeat the test with the filter fitted (step 2.1). Check the licence of every model before use; some published weights, such as SuperPoint’s, carry non-commercial terms.

Expected: No wrong match accepted, a median error of 10 m or less for accepted fixes, and no more than 300 ms per fix on the Jetson.

### 8.4 Check the Route

Score each part of the planned route for how well it can be matched (texture, edges, and a trial match with recorded images). Mark water, uniform fields and repeating patterns. If a long part of the route scores poorly, change the route or set a maximum distance the system may fly there on VIO alone.

Expected: At least 50% of frames accepted along the route, and a score for every part of it.

## 14. Phase 9: Particle Filter Fusion

### 9.1 Run the Filter on Recorded Flights

Run the particle filter on replayed flights. VIO moves the particles, accepted map fixes re-weight them, and fixes that disagree strongly with the filter are rejected. Tune the noise, the rejection gate and the recovery settings on recorded data.

Expected: Continuous output, with a median error of 15 m or less and 95% of errors within 50 m on routes that match well.

### 9.2 Fix-Removal Test

Remove 25%, 50% and 75% of the map fixes and run again. The filter must keep going on VIO, and its reported uncertainty must grow.

Expected: The true error stays inside the reported 2-sigma range at least 90% of the time.

### 9.3 Heading and Scale Correction, Health States

Add the online correction of compass bias and scale error from the accepted matches, and connect the health monitor (GOOD, DEGRADED, LOST).

Expected: Lower drift between fixes, and health states that match the real error.

## 15. Phase 10: Real-time Onboard Integration

### 10.1 Install CUDA and TensorRT

With approval, and only after checking compatibility with the installed JetPack in NVIDIA’s documentation, install CUDA and TensorRT through the dry-run check. The configuration lock must stay intact.

Expected: CUDA and TensorRT installed, apt-mark showhold unchanged, and the Phase 1 camera checks still passing.

### 10.2 Build the TensorRT Engines

Export the matcher to ONNX and build the TensorRT engines on this Jetson. Engines are tied to the exact TensorRT version and GPU, so never copy engines from another machine.

Expected: The engines build and give the same matches as the offline version.

### 10.3 Run All Modules Live

Run capture, VIO, map matching, the filter and the health monitor together. Measure the time of every stage and the memory use; the 8 GB of memory is shared by the CPU and GPU. Map matching runs in the background and must never delay the fast path.

Expected: Capture to flight controller under 100 ms typical and 150 ms at p99, enough free memory, and live output matching the replay of the same data.

### 10.4 30-Minute Load Test

Run everything at full load for at least 30 minutes while logging temperatures and throttling.

Expected: No throttling, dropped frames or errors.

## 16. Phase 11: Flight Controller Output

### 11.1 Build ArduPilot SITL

SITL runs the real ArduPilot code on a computer, so the whole chain can be tested without hardware. On the Jetson, do not run ArduPilot’s install-prereqs-ubuntu.sh as-is: it installs and upgrades many system packages. Install the packages it needs in small groups through the dry-run check. On a separate Ubuntu PC the standard script can be used.

cd ~

git clone --recurse-submodules https://github.com/ArduPilot/ardupilot.git

cd ~/ardupilot

./waf configure --board sitl

./waf copter

Tools/autotest/sim_vehicle.py -v ArduCopter --console --map

Expected: The simulated copter starts and MAVProxy shows a heartbeat and a simulated GPS fix.

### 11.2 Run SITL with Gazebo

Gazebo adds a 3D vehicle model and sensors. Install Gazebo and the ardupilot_gazebo plugin following their official instructions (through the dry-run check), and set the plugin paths (GZ_SIM_SYSTEM_PLUGIN_PATH and GZ_SIM_RESOURCE_PATH) as described in the plugin’s README. Start Gazebo in one terminal and SITL in another:

gz sim -v4 -r iris_runway.sdf

Tools/autotest/sim_vehicle.py -v ArduCopter -f gazebo-iris --model JSON \

--console --map

Then type in the MAVProxy console: mode guided, arm throttle, takeoff 5.

Expected: The model takes off to about 5 m and holds its position.

If the model does not move, check that the SITL frame matches the model, that the motor channels in the model’s ArduPilot plugin settings match ArduPilot’s motor outputs, that SITL receives sensor data from Gazebo, and that the simulation is running, not paused.

### 11.3 End-to-End Simulation Test

Generate a simulated flight: downward camera images rendered from map imagery with the active camera profile (height, attitude, blur, lighting), plus simulated IMU, barometer and height above ground with known noise, and exact ground truth. Run the full chain on it and send its output to SITL. Public-domain imagery such as USGS NAIP (USA only) can be used for simulation; check its terms. Label all results as “simulation”.

Expected: SITL’s EKF3 follows the pipeline position without jumps.

### 11.4 Configure GPS_INPUT and EKF3

The pipeline sends MAVLink GPS_INPUT at a steady 5–10 Hz. The accuracy fields come from the filter’s real uncertainty, never from fixed “perfect” values. Fields that are not provided are marked as ignored, and when the health state is LOST the message reports no fix.

In ArduPilot, set the GPS used for the pipeline to MAVLink input (GPS type 14), set its delay to the measured latency (ArduPilot accepts at most 250 ms), and set up EKF3 source sets with an RC switch (RCx_OPTION = 90) so the pilot can switch between the real GPS and the pipeline. Parameter names change between firmware versions; confirm every name in the documentation for the installed version and record the values used.

Expected: EKF3 accepts the pipeline as a GPS and reports the expected position and accuracy.

### 11.5 Test Failsafes

In SITL, make the stream degrade (remove fixes), go LOST, and stop completely (companion computer off). Check that EKF3 stops trusting the data and that the flight controller’s own failsafe acts (loiter, return or land, as configured). Failsafes are never disabled to make a test pass.

Expected: Every failsafe path triggers correctly.

### 11.6 Bench Test with the Real Flight Controller

With approval and the propellers removed, repeat steps 11.4 and 11.5 on the real flight controller, connected to the Jetson over the UART.

Expected: The same behaviour as in SITL: EKF3 healthy, and correct fallback when the stream degrades or stops.

## 17. Phase 12: Navigation Validation

### 12.1 Shadow Flights

Fly on real GPS with the pipeline running live and logging, but not used for control. Compare its output with GPS in different light, terrain, heights and wind.

Expected: Consistent accuracy over many flights.

### 12.2 Fault Tests

Test vibration, loss of camera data (stop the capture in software; never unplug a CSI cable while powered), power interruption and overheating, on the ground first and then in flight. Check that the health state reacts correctly each time.

Expected: The health state matches reality in every test.

### 12.3 Set the Health Limits

From the shadow-flight data, set the final limits between GOOD, DEGRADED and LOST, and the maximum distance allowed on VIO alone. Record them in the Knowledge Base.

Expected: Limits agreed and recorded.

## 18. Phase 13: Controlled UAV Testing

### 13.1 Simulation First

Rehearse each test mission in SITL with recorded or simulated data.

Expected: The mission completes in simulation with correct failsafes.

### 13.2 Switching Tests

In a suitable test area with an independent safety pilot, fly on GPS, switch to the pipeline output with the RC switch, then switch back. GPS stays available as backup.

Expected: Smooth switching in both directions, with no position jumps.

### 13.3 GPS-Off Missions

Fly GPS-off missions of increasing distance. Consider autonomous GPS-denied flight only after the full navigation and recovery system has been validated.

Expected: The target is reached within the accuracy goal, and the failsafes are proven in the air.

## 19. Data Logging

Each run gets its own folder on the NVMe SSD with a run ID, a snapshot of the configuration and the versions of the camera profile and calibration. Each test should record: grayscale frames with raw and corrected timestamps, sequence numbers, exposure and gain; frame rate and dropped frames; tracking and VO / VIO output with uncertainty and health; IMU, rangefinder, barometer and heading data; every map-matching attempt with its result and reason; the particle filter state; health-state changes with their reasons; MAVLink messages sent and received; flight controller DataFlash logs; CPU, GPU, memory, temperature, power mode, throttling and disk space; and ground truth (GPS). Check the free space before each run and never fill the system disk.

## 20. Notes

Device paths (/dev/videoX, /dev/ttyACMx, /dev/ttyTHSx) can change after reconnecting or rebooting. Check them each time.

Only one program can use the camera at a time. Close any preview window before running capture scripts.

Open live windows on the Jetson desktop, not over SSH. The “canberra-gtk-module” warning that sometimes appears is harmless.

The Orin Nano has no hardware video encoder, so recordings are stored as raw grayscale.

The IMX477 bench camera needs Arducam’s IMX477 driver (./install_full.sh -m imx477) and is read through Argus (nvarguscamerasrc with sensor-mode=2 for 1920 × 1080 at 60 fps). Its driver and the Jetvariety driver may not work installed together; switch between them as in step 1.18. Indoors it needs good lighting.

Visual odometry gives relative movement only. Latitude and longitude come from map matching, and a known start point helps at take-off.

Results from simulation, replay or uncalibrated cameras are always labelled as such and are never quoted as real accuracy.

## Appendix A. Frame Sequence and Timestamp Check

Analyses a capture log made with v4l2-ctl --verbose (steps 1.16 and 1.17). Set LOG to the log file.

LOG=~/vnav/logs/v4l2_ts_ov9281.txt

awk '/seq:/ && /ts:/ {

for(i=1;i<=NF;i++){ if($i=="seq:") s=$(i+1); if($i=="ts:") t=$(i+1) }

n++

if(n>1){ d=(t-pt)*1000; ds=s-ps; if(ds!=1) miss+=ds-1; sum+=d

if(d>max) max=d; if(min==""||d<min) min=d; if(d>25) late++ }

pt=t; ps=s }

END{ m=sum/(n-1)

printf "frames=%d missing_seq=%d mean_dt=%.3f ms\n", n, miss, m

printf "min=%.3f max=%.3f over_25ms=%d fps=%.2f\n", min, max, late, 1000/m

}' "$LOG"

grep -m1 -o '(ts-[^)]*)' "$LOG"

The first line of output gives the number of frames, the missing sequence numbers and the mean frame interval; the second gives the shortest and longest interval, the number of gaps over 25 ms and the frame rate. Below 40 fps, change 25 to about 1.5 × the frame interval. The last command shows the timestamp clock and its reference point.

Expected: missing_seq = 0, a steady frame interval and the expected frame rate.

## Revision History

Version

Date

Description

1.0

19 November 2026

Initial version

2.0

21 November 2026

Rewritten for the Arducam OV9281 global-shutter camera and the map-matching navigation design; 13-phase plan; configuration control, NVMe and simulator procedures added
