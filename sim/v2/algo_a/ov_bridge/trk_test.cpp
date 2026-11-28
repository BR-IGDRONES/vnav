// SESSION 2 (algo-a): isolated test of OpenVINS TrackKLT on two rendered frames (simulation only, GPLv3 internal).
#include <cstdio>
#include <memory>
#include <unordered_map>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/core.hpp>
#include <Eigen/Core>
#include "cam/CamRadtan.h"
#include "track/TrackKLT.h"
#include "utils/sensor_data.h"
#include "feat/FeatureDatabase.h"

using namespace ov_core;

int main(int argc, char **argv) {
  if (argc < 3) { std::fprintf(stderr, "usage: trk_test frame_a.png frame_b.png\n"); return 2; }
  cv::Mat a = cv::imread(argv[1], cv::IMREAD_GRAYSCALE), b = cv::imread(argv[2], cv::IMREAD_GRAYSCALE);
  std::printf("frames %dx%d and %dx%d\n", a.cols, a.rows, b.cols, b.rows);
  auto cam = std::make_shared<CamRadtan>(a.cols, a.rows);
  Eigen::VectorXd calib(8);
  calib << 933.3, 933.3, 320.0, 200.0, 0.0, 0.0, 0.0, 0.0;   // fx fy cx cy k1 k2 p1 p2 (simulator intrinsics, no distortion)
  cam->set_value(calib);
  std::unordered_map<size_t, std::shared_ptr<CamBase>> cams;
  cams[0] = cam;
  TrackKLT tracker(cams, 250, 0, false, TrackBase::HistogramMethod::HISTOGRAM, 15, 20, 20, 15);
  for (int k = 0; k < 2; k++) {
    CameraData msg;
    msg.timestamp = 0.05 * (k + 1);
    msg.sensor_ids.push_back(0);
    msg.images.push_back((k == 0 ? a : b).clone());
    msg.masks.push_back(cv::Mat::zeros(a.rows, a.cols, CV_8UC1));
    tracker.feed_new_camera(msg);
    auto db = tracker.get_feature_database();
    std::printf("after frame %d: database features %zu\n", k, db->get_internal_data().size());
  }
  return 0;
}
