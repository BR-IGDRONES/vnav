// SCRATCH (not in the repo). Image-based timing test for OpenVINS (VIO core, ROS off).
// Input: SYNTHETIC grey 1280x800 frames (a fixed random texture, moved by a known sinusoidal camera path)
// and a SIMULATED IMU at 200 Hz (same path, plus the noise densities of the sim IMU file).
// Times only VioManager::feed_measurement_camera (image tracking + estimator update) per frame.
// Reports median / p99 / max per frame, CPU time, peak RSS. Label: OpenVINS, synthetic images, simulated IMU.
#include <sys/resource.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <numeric>
#include <random>
#include <string>
#include <vector>
#include <opencv2/imgproc.hpp>
#include "core/VioManager.h"
#include "utils/print.h"
#include "utils/sensor_data.h"
#include "utils/colors.h"
#include "state/State.h"
using namespace ov_msckf;

static double cpu_seconds() {
  struct rusage ru;
  getrusage(RUSAGE_SELF, &ru);
  return ru.ru_utime.tv_sec + ru.ru_utime.tv_usec * 1e-6 + ru.ru_stime.tv_sec + ru.ru_stime.tv_usec * 1e-6;
}

static double peak_rss_mb() {
  std::ifstream f("/proc/self/status");
  std::string line;
  while (std::getline(f, line)) {
    if (line.rfind("VmHWM:", 0) == 0) return std::stod(line.substr(6)) / 1024.0;
  }
  return -1;
}

static double pct(std::vector<double> v, double p) {
  std::sort(v.begin(), v.end());
  size_t i = (size_t)std::min<double>(v.size() - 1, std::ceil(p / 100.0 * v.size()) - 1);
  return v[i];
}

int main(int argc, char **argv) {
  if (argc < 4) {
    std::fprintf(stderr, "usage: time_images <estimator_config.yaml> <seconds> <cam_hz> [imu_hz=200]\n");
    return 2;
  }
  std::string config_path = argv[1];
  double seconds = std::stod(argv[2]);
  double cam_hz = std::stod(argv[3]);
  double imu_hz = (argc > 4) ? std::stod(argv[4]) : 200.0;

  auto parser = std::make_shared<ov_core::YamlParser>(config_path);
  ov_core::Printer::setPrintLevel(std::getenv("VNAV_VERB") ? std::getenv("VNAV_VERB") : "WARNING");
  VioManagerOptions params;
  params.print_and_load(parser);
  params.num_opencv_threads = 1;
  params.use_multi_threading_pubs = false;
  params.use_multi_threading_subs = false;
  auto sys = std::make_shared<VioManager>(params);

  const int W = 1280, H = 800;
  const double f_px = 933.3;  // 2.8 mm / 3.0 um (calculated profile value, matches the config below)
  // Fixed random texture, larger than the frame, with small bright squares (corners for FAST)
  std::mt19937 rng(12345);
  cv::Mat tex(H + 600, W + 600, CV_8UC1);
  cv::randu(tex, 0, 255);

  for (int k = 0; k < 4000; k++) {
    int x = rng() % (tex.cols - 8), y = rng() % (tex.rows - 8);
    cv::rectangle(tex, cv::Rect(x, y, 4 + rng() % 6, 4 + rng() % 6), cv::Scalar(rng() % 2 ? 255 : 0), -1);
  }

  // Camera path (metres) and its derivatives, used for both images and IMU
  auto pos = [](double t) {
    return Eigen::Vector3d(0.30 * std::sin(2 * M_PI * t / 8.0), 0.20 * std::cos(2 * M_PI * t / 11.0), 0.05 * std::sin(2 * M_PI * t / 5.0));
  };
  auto acc = [](double t) {
    double w1 = 2 * M_PI / 8.0, w2 = 2 * M_PI / 11.0, w3 = 2 * M_PI / 5.0;
    return Eigen::Vector3d(-0.30 * w1 * w1 * std::sin(w1 * t), -0.20 * w2 * w2 * std::cos(w2 * t), -0.05 * w3 * w3 * std::sin(w3 * t));
  };
  // In-plane rotation about the optical axis (approx. IMU z): theta(t) = A sin(2 pi t / 8), A = 0.4 rad (23 deg)
  const double A_YAW = 0.4;
  const double ROT_SIGN = std::getenv("VNAV_ROTSIGN") ? std::atof(std::getenv("VNAV_ROTSIGN")) : 1.0;
  auto yaw_rate = [&](double t) { return ROT_SIGN * A_YAW * (2 * M_PI / 8.0) * std::cos(2 * M_PI * t / 8.0); };
  auto yaw_angle_deg = [&](double t) { return ROT_SIGN * A_YAW * std::sin(2 * M_PI * t / 8.0) * 180.0 / M_PI; };
  const double Z = 4.0;  // assumed scene depth (m) for the image shift
  const double g = 9.81;
  std::normal_distribution<double> nA(0.0, 2.0e-3 * std::sqrt(imu_hz)), nG(0.0, 1.6968e-4 * std::sqrt(imu_hz));

  std::vector<double> frame_ms, imu_us, pre_ms, post_ms;
  frame_ms.reserve(4000);
  double cpu0 = cpu_seconds();
  auto wall0 = std::chrono::steady_clock::now();
  double t_last_imu = 0.0;
  long n_imu = 0;
  int n_frames = (int)std::round(seconds * cam_hz);
  int n_init_frames = -1;
  for (int k = 0; k < n_frames; k++) {
    double tc = 0.1 + k / cam_hz;  // start after 0.1 s so the IMU history exists
    // IMU messages up to this frame (simulated, untimed except the feed itself)
    while (t_last_imu + 1.0 / imu_hz <= tc) {
      t_last_imu += 1.0 / imu_hz;
      ov_core::ImuData m;
      m.timestamp = t_last_imu;
      m.am = acc(t_last_imu) + Eigen::Vector3d(0, 0, g) + Eigen::Vector3d(nA(rng), nA(rng), nA(rng));
      double wz = yaw_rate(t_last_imu);
      m.wm = Eigen::Vector3d(nG(rng), nG(rng), wz + nG(rng));
      auto a = std::chrono::steady_clock::now();
      sys->feed_measurement_imu(m);
      auto b = std::chrono::steady_clock::now();
      imu_us.push_back(std::chrono::duration<double, std::micro>(b - a).count());
      n_imu++;
    }
    // Synthetic image (generated outside the timed section)
    Eigen::Vector3d p = pos(tc);
    cv::Mat img(H, W, CV_8UC1);
    static double mscale = std::getenv("VNAV_MOTION") ? std::atof(std::getenv("VNAV_MOTION")) : 1.0;
    double sx = mscale * f_px * p.x() / Z, sy = mscale * f_px * p.y() / Z;
    // rotate about the texture point (940,700) (maps to frame centre (640,400) before the shift), then shift
    cv::Mat M = cv::getRotationMatrix2D(cv::Point2f(940, 700), yaw_angle_deg(tc), 1.0);
    M.at<double>(0, 2) += sx - 300;
    M.at<double>(1, 2) += sy - 300;
    cv::warpAffine(tex, img, M, cv::Size(W, H), cv::INTER_NEAREST);
    ov_core::CameraData cam;
    cam.timestamp = tc;
    cam.sensor_ids.push_back(0);
    cam.images.push_back(img);
    cam.masks.push_back(cv::Mat::zeros(cv::Size(W, H), CV_8UC1));

    auto a = std::chrono::steady_clock::now();
    sys->feed_measurement_camera(cam);
    auto b = std::chrono::steady_clock::now();
    double ms = std::chrono::duration<double, std::milli>(b - a).count();
    frame_ms.push_back(ms);
    if (sys->initialized()) {
      if (n_init_frames < 0) n_init_frames = k + 1;
      post_ms.push_back(ms);
    } else {
      pre_ms.push_back(ms);
    }
  }
  double wall = std::chrono::duration<double>(std::chrono::steady_clock::now() - wall0).count();
  double cpu = cpu_seconds() - cpu0;

  std::printf("LABEL: OpenVINS, synthetic images, simulated IMU (not real camera or IMU)\n");
  std::printf("config=%s cam_hz=%.1f imu_hz=%.1f seconds=%.1f frames=%zu imu_msgs=%ld\n", config_path.c_str(), cam_hz, imu_hz,
              seconds, frame_ms.size(), n_imu);
  std::printf("initialised_after_frame=%d (-1 = never)\n", n_init_frames);
  std::printf("frame_time_ms median=%.2f p99=%.2f max=%.2f mean=%.2f\n", pct(frame_ms, 50), pct(frame_ms, 99),
              *std::max_element(frame_ms.begin(), frame_ms.end()),
              std::accumulate(frame_ms.begin(), frame_ms.end(), 0.0) / frame_ms.size());
  if (!post_ms.empty())
    std::printf("POST-INIT frames=%zu median=%.2f p99=%.2f max=%.2f ms (steady state)\n", post_ms.size(), pct(post_ms, 50), pct(post_ms, 99),
                *std::max_element(post_ms.begin(), post_ms.end()));
  if (!pre_ms.empty())
    std::printf("PRE-INIT frames=%zu median=%.2f p99=%.2f max=%.2f ms (includes the one-time initialiser)\n", pre_ms.size(), pct(pre_ms, 50),
                pct(pre_ms, 99), *std::max_element(pre_ms.begin(), pre_ms.end()));
  std::printf("imu_feed_us median=%.1f p99=%.1f max=%.1f\n", pct(imu_us, 50), pct(imu_us, 99),
              *std::max_element(imu_us.begin(), imu_us.end()));
  std::printf("budget_50ms_frames_over=%d of %zu\n", (int)std::count_if(frame_ms.begin(), frame_ms.end(), [](double x) { return x > 50.0; }),
              frame_ms.size());
  std::printf("wall_s=%.2f cpu_s=%.2f cpu_share_one_core=%.0f%% peak_rss_MB=%.0f\n", wall, cpu, cpu / wall * 100.0, peak_rss_mb());
  std::fflush(stdout);
  return 0;
}
