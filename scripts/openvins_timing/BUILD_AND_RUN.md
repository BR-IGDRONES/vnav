# OpenVINS image timing test (synthetic images, simulated IMU)

Label on every result: **OpenVINS, synthetic images, simulated IMU** (not a real camera or IMU; not calibrated).

Build (OpenVINS upstream master 6948812, built with ENABLE_ROS=OFF, ENABLE_ARUCO_TAGS=OFF; library in ~/OpenVINS/ov_msckf/build2):

    cd ~/vnav-scratch/ovtime   # copy time_images.cpp and cfg/ here first
    g++ -O2 -std=c++17 -DBOOST_FILESYSTEM_DYN_LINK -DBOOST_SYSTEM_DYN_LINK -DENABLE_ARUCO_TAGS=0 -DROS_AVAILABLE=0 \
      -I$HOME/OpenVINS/ov_msckf/src -I$HOME/OpenVINS/ov_core/src -I$HOME/OpenVINS/ov_init/src \
      -isystem /usr/include/eigen3 -isystem /usr/include/opencv4 time_images.cpp -o time_images \
      -L$HOME/OpenVINS/ov_msckf/build2 -lov_msckf_lib -lboost_filesystem -lboost_system $(pkg-config --libs opencv4) \
      -lceres -lglog -lgflags -Wl,-rpath,$HOME/OpenVINS/ov_msckf/build2

Run (90 s of simulated time at 20 Hz, IMU 200 Hz, in-plane rotation sign -1 chosen by which sign initialises):

    VNAV_ROTSIGN=-1 ./time_images cfg/estimator.yaml 90 20 200

Environment switches: VNAV_ROTSIGN (rotation sign), VNAV_MOTION (translation scale), VNAV_VERB (OpenVINS print level).
The camera calibration in cfg/imucam.yaml is the calculated 2.8 mm profile (f = 933.3 px), NOT calibrated.
