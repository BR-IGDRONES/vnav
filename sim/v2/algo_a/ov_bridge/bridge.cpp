// SESSION 2 (algo-a): OpenVINS image-VIO bridge. SIMULATION ONLY (SYNTHETIC world, SITL), not a flight component.
// Reads a line protocol on stdin, feeds ov_msckf::VioManager, writes the estimate on stdout.
//   I t gx gy gz ax ay az          one IMU sample (s; rad/s; m/s^2)
//   C t nbytes                     one camera frame: nbytes of raw 8-bit grayscale (h x w, see -W/-H) follow on stdin
//   Q                              quit
// Output after each C:  P t px py pz qw qx qy qz initialized   (position of the IMU in the OpenVINS global frame)
// Licence: this program links OpenVINS (GPLv3). Internal development only.
#include <cstdio>
#include <unistd.h>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

#include <opencv2/core.hpp>

#ifdef OV_FEATCOUNT
// diagnostic build only: expose the tracker's feature database to report its size (access specifiers fixed at class definition)
#define private public
#define protected public
#endif
#include "core/VioManager.h"
#ifdef OV_FEATCOUNT
#undef private
#undef protected
#include "feat/FeatureDatabase.h"
#endif
#include "state/State.h"
#include "types/IMU.h"
#include "utils/sensor_data.h"
#include "utils/print.h"
#include "utils/colors.h"
#include "utils/opencv_yaml_parse.h"
#include "types/Landmark.h"

using namespace ov_msckf;

int main(int argc, char **argv) {
  if (argc < 4) {
    std::fprintf(stderr, "usage: ov_bridge <estimator_config.yaml> <width> <height> [depth]\n");
    return 2;
  }
  // OpenVINS prints its own messages to stdout. Keep the protocol on a private descriptor and send everything else to
  // stderr, so a stray print can never be read as a reply.
  FILE *proto = fdopen(dup(1), "w");
  dup2(2, 1);
  const std::string config_path = argv[1];
  const int W = std::atoi(argv[2]);
  const int H = std::atoi(argv[3]);

  auto parser = std::make_shared<ov_core::YamlParser>(config_path);
  std::string verbosity = "WARNING";
  parser->parse_config("verbosity", verbosity);
  ov_core::Printer::setPrintLevel(verbosity);

  VioManagerOptions params;
  params.print_and_load(parser);
  params.num_opencv_threads = 0;         // repeatability
  params.use_multi_threading_pubs = false;
  params.use_multi_threading_subs = false;
  if (!parser->successful()) {
    std::fprintf(stderr, "bridge: unable to parse all parameters from %s\n", config_path.c_str());
    return 3;
  }
  // optional 4th argument "depth": after each P line, print "D <n>" and n lines "id x y z": the SLAM landmarks
  // (feature depths) in the IMU body frame, for the range-aided scale (sim/v2/algo_a/vio_replay.py --depth)
  const bool depth = argc >= 5 && std::string(argv[4]) == "depth";
  auto sys = std::make_shared<VioManager>(params);
  std::fprintf(stderr, "bridge: VioManager created, image %dx%d\n", W, H);

  std::vector<unsigned char> buf;
  char tag = 0;
  while (std::cin >> tag) {
    if (tag == 'Q') break;
    if (tag == 'I') {
      double t, gx, gy, gz, ax, ay, az;
      std::cin >> t >> gx >> gy >> gz >> ax >> ay >> az;
      ov_core::ImuData imu;
      imu.timestamp = t;
      imu.wm << gx, gy, gz;
      imu.am << ax, ay, az;
      sys->feed_measurement_imu(imu);
    } else if (tag == 'C') {
      double t;
      long nbytes;
      std::cin >> t >> nbytes;
      std::cin.get();                     // the single newline after the header
      buf.resize(static_cast<size_t>(nbytes));
      std::cin.read(reinterpret_cast<char *>(buf.data()), nbytes);
      const long got = static_cast<long>(std::cin.gcount());
      std::fprintf(stderr, "bridge: frame t=%.4f header_bytes=%ld read_bytes=%ld expected=%d\n", t, nbytes, got, W * H);
      cv::Mat img(H, W, CV_8UC1, buf.data());
      // debug: save the first frames exactly as received (after the read, before VioManager)
      static int dumped = 0;
      if (const char *dd = std::getenv("OV_DUMP_DIR")) {
        if (dumped < 5 && got == static_cast<long>(W) * H) {
          cv::imwrite(std::string(dd) + "/received_" + std::to_string(dumped) + ".png", img);
          dumped++;
        }
      }
      ov_core::CameraData cd;
      cd.timestamp = t;
      cd.sensor_ids.push_back(0);
      cd.images.push_back(img.clone());
      cd.masks.push_back(cv::Mat::zeros(H, W, CV_8UC1));
      sys->feed_measurement_camera(cd);
      auto st = sys->get_state();
      Eigen::Vector4d q = st->_imu->quat();
      Eigen::Vector3d p = st->_imu->pos();
#ifdef OV_FEATCOUNT
      const long nfeat = static_cast<long>(sys->trackFEATS->get_feature_database()->get_internal_data().size());
#else
      const long nfeat = -1;
#endif
      std::fprintf(proto, "P %.6f %.6f %.6f %.6f %.9f %.9f %.9f %.9f %d %ld\n", t, p(0), p(1), p(2), q(0), q(1), q(2), q(3),
                   sys->initialized() ? 1 : 0, nfeat);
      std::fflush(proto);
      if (depth) {
        const Eigen::Matrix3d R_GtoI = st->_imu->Rot();
        const Eigen::Vector3d p_IinG = st->_imu->pos();
        std::fprintf(proto, "D %zu\n", st->_features_SLAM.size());
        for (const auto &kv : st->_features_SLAM) {
          const Eigen::Vector3d pb = R_GtoI * (kv.second->get_xyz(false) - p_IinG);
          std::fprintf(proto, "%zu %.6f %.6f %.6f\n", kv.first, pb(0), pb(1), pb(2));
        }
        std::fflush(proto);
      }
    } else {
      std::string rest;
      std::getline(std::cin, rest);
    }
  }
  return 0;
}
