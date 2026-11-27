# Licences for VNAV v2 (Phase 1)

Checked 27 Nov 2026 from primary sources (repository pages and LICENSE files as fetched). This is a licence summary, not legal advice. A component marked PARTIAL or NOT VERIFIED may not be used in a product until its status is VERIFIED.

Status key: **VERIFIED** = LICENSE text read and the commercial terms quoted. **PARTIAL** = licence name read from the repo page or README, text not read, or weights licence not stated. **NOT VERIFIED** = source not reached.

Rule for v2: no design decision that depends on a component may rest on a licence that is not VERIFIED.

## 1. Matchers (VPS, A3)

| Component | Role in v2 | Licence (as read) | Commercial use | Conditions | Weights | Status | Decision |
|---|---|---|---|---|---|---|---|
| ALIKED | keypoints, main matcher front end | BSD-3-Clause (repo sidebar) | Permitted under BSD-3 | Keep notice, no endorsement | No separate licence stated | PARTIAL (LICENSE text not read) | **Use** after LICENSE text is read |
| LightGlue | matcher (main) | Apache-2.0 (README and sidebar) | Permitted | Notice, patent clause | Apache-2.0 per README | PARTIAL (LICENSE text not read) | **Use** (main) |
| SuperPoint (Magic Leap) | keypoints | Custom: "ACADEMIC OR NON-PROFIT ORGANIZATION NONCOMMERCIAL RESEARCH USE ONLY" (LICENSE read) | **Not permitted** | Weights covered by the same agreement (inference from the file) | Same agreement | VERIFIED | **Excluded** |
| XFeat | fast keypoints (fast path) | Apache-2.0 (repo sidebar and README) | Permitted | Notice, patent clause; COCO dataset terms apply to training data | No separate weight licence stated | PARTIAL | **Use** (fast backend), after the LICENSE text is read |
| LighterGlue | fast matcher, with XFeat | Same repo as XFeat (verlab/accelerated_features), Apache-2.0. Authors' own repo, and the README says it is trained with GlueFactory | Permitted | As XFeat | weights/xfeat-lighterglue.pt in the same repo, no separate licence | PARTIAL | **Use** (fast backend), same status as XFeat |
| LoFTR (zju3dv) | low-rate backup matcher | Apache-2.0 (LICENSE read) | Permitted | Notice, mark modified files, patent clause | **Not stated** in the README. Models are linked from Google Drive with no terms | PARTIAL (weights) | Code: **use**. Weights: **do not use** until their terms are stated. The OT part is excluded (SuperGlue code has its own terms) |
| Efficient LoFTR (zju3dv) | outdoor backup candidate | Project Registration License (PRL) v1.0 (LICENSE read) | Conditionally permitted: any company or organisation using it in a product must **register each project** via a form (free, automatic on completion) | Copyright notice in all copies; recipients register independently | Not stated | VERIFIED (licence), PARTIAL (weights) | **Hold**: needs project registration. Decide in A3 |
| GIM | research matcher | MIT (README line). The README then says "provided here for research purposes only" and puts rights clearance on the user | **Unclear** (MIT grant conflicts with the research-only sentence) | MIT notice | Research-only sentence applies | PARTIAL | **Excluded** for v2 |
| RoMa | dense matcher | MIT for code (README); DINOv2 component Apache-2.0 | Permitted for code | MIT notice; Apache-2.0 for the DINOv2 part | Not stated | PARTIAL | **Excluded** for v2 (too slow on Orin Nano, per the v2 brief). Licence is not the reason |
| DKM | dense matcher | Split by training data (LICENSE read): models trained on MegaDepth are MIT; models trained on the synthetic dataset are **non-commercial** | Only for MegaDepth-trained models | MIT notice | Depends on the weight file | VERIFIED (licence), PARTIAL (which weights) | **Excluded** for v2 (too slow, and the weight split is a risk) |
| OpenCV SIFT and USAC / MAGSAC++ | interim matcher; RANSAC in pose | Apache-2.0 (4.x LICENSE read). USAC file header points to the same LICENSE | Permitted | Notice, NOTICE file, patent clause | n/a | VERIFIED | **Use** |

## 2. Feature and depth backbones

| Component | Role | Licence (as read) | Commercial use | Weights | Status | Decision |
|---|---|---|---|---|---|---|
| DINOv2 (Meta) | global descriptors for retrieval (A4) | README: "DINOv2 code and model weights are released under the Apache License 2.0" (LICENSE read) | Permitted for the main code and main weights | Same Apache-2.0 for main weights. **XRay-DINO and Cell-DINO** are non-commercial (FAIR Noncommercial Research License, CC BY NC). The sidebar also lists CC-BY-4.0, not tied to a file | VERIFIED for the main model. Non-commercial variants excluded | **Use** the main Apache-2.0 model only. Confirm the CC-BY-4.0 item before use |

## 3. Estimation and VIO (A5, A6)

| Component | Role | Licence (as read) | Commercial use | Conditions | Status | Decision |
|---|---|---|---|---|---|---|
| GTSAM (borglab) | factor graph fusion (A6) | Simplified BSD (LICENSE read, develop branch) | Permitted | Keep copyright notice; no endorsement. Bundled: Eigen (MPL-2, with some BSD and LGPL parts), Spectra (MPL-2), METIS (Apache-2.0), CCOLAMD (BSD-3), Cephes (MIT) | VERIFIED | **Use**. Check the bundled MPL-2 parts when we redistribute |
| OpenVINS (rpng) | internal VIO for development (A5) | GPL-3.0 (LICENSE read) | Commercial use not prohibited, but **a distributed program that combines it must be GPL-3** and provide corresponding source | Copyleft | VERIFIED | **Internal development only**, as the v2 brief says. Product VIO: our own range-aided filter (replacement planned). Do **not** ship it in a closed product |
| Basalt | stereo VIO (not used) | BSD-3-Clause (project page and LICENSE page, the page line only) | Not confirmed from the full text | — | PARTIAL | **Excluded** (stereo only, per the v2 brief) |
| cuVSLAM (NVIDIA) | stereo inertial VIO (not used) | NVIDIA Community License (LICENSE read): "Works are commercially usable", but permission is **solely on systems with NVIDIA GPUs or CPUs, or for networking a system with NVIDIA HCAs**. Delaware law. Export compliance | Commercially usable on NVIDIA hardware | Attribution in NOTICE; patent-suit termination | VERIFIED | **Excluded for v2 on technical grounds** (stereo, no JetPack 7 Orin wheels per the v2 brief). **Correction:** the v2 brief calls it non-commercial. The licence reads as commercially usable, so the exclusion must be stated on technical grounds only |
| isaac_ros_visual_slam (ROS wrapper) | wrapper (not used) | Apache-2.0 (LICENSE read) | Permitted | Standard | VERIFIED | Not used |

## 4. Flight, MAVLink and transport

| Component | Role | Licence (as read) | Commercial use | Status | Decision |
|---|---|---|---|---|---|
| ArduPilot (ArduCopter 4.7.3, SITL) | flight controller and SITL | GPL-3.0 (COPYING.txt read) | Permitted, but conveying the work requires GPL-3 source | VERIFIED | Used on the VPS as a separate program for SITL, not linked. The product does not embed ArduPilot. Keep it that way; record any change to ArduPilot |
| pymavlink 2.4.50 | MAVLink | Not read (the LICENSE URL on master returned HTTP 404) | — | NOT VERIFIED | **Blocks use in a product until verified.** Retry with the correct default branch |
| libzmq (ZeroMQ) | message bus | MPL-2.0 (LICENSE read) | Permitted, royalty-free | VERIFIED | **Use**. Source of changed MPL files must stay available |
| pyzmq | Python binding | Not read (LICENSE on main returned HTTP 404) | — | NOT VERIFIED | **Blocks use until verified**. Retry with the default branch |

## 5. Runtimes

| Component | Role | Licence | Status | Decision |
|---|---|---|---|---|
| ONNX Runtime | VPS CPU inference (the Jetson uses TensorRT) | Not read (LICENSE URL returned HTTP 404) | NOT VERIFIED | **Blocks VPS use until verified**. The MIT licence is the usual one, but it is not confirmed here |
| TensorRT 10.16.2 (installed on the Jetson) | Jetson GPU runtime | NVIDIA licence agreement not reached (the developer page is behind a login; the SLA link returned HTTP 404). The docs page says Jetson deployments must stay on a TensorRT version that matches their JetPack | NOT VERIFIED | **Blocks product use until the NVIDIA licence is read.** The version pin matches the installed JetPack 7.2.1 |
| PyTorch (if used for DINOv2 export) | model export | Not checked | NOT VERIFIED | Not needed if ONNX exports come from the main DINOv2 weights; check before use |

## 6. Data

| Component | Role | Status | Decision |
|---|---|---|---|
| Copernicus DEM GLO-30 | DEM for ray casting | NOT VERIFIED (the collection page refused the connection) | **Do not use in a product** until the licence is read. Retry or find the official terms URL |
| Sentinel-2 imagery | satellite map imagery | NOT VERIFIED (the legal notice URL returned HTTP 404) | **Do not use in a product** until the terms are read |
| Our own orthomosaic | local map (flown by us) | Our data. Mapping software is ODM (AGPLv3, per `docs/imagery_sources_india.md`), which is a tool, not part of the product | Use our imagery. Keep ODM out of the shipped product |
| UAV-VisLoc (used in Track B) | prototype data | Not checked here | Prototype only, not in the product |

## 7. Summary: what is blocked

| Blocked until verified | Component |
|---|---|
| Pure product use | pymavlink, pyzmq, ONNX Runtime, TensorRT (NVIDIA licence), Copernicus DEM GLO-30, Sentinel-2 |
| Weights | LoFTR weights, Efficient LoFTR weights, DKM weights (per training set), GIM weights, RoMa weights |
| Partial reads (LICENSE text not read) | ALIKED (BSD-3), LightGlue (Apache-2.0), XFeat and LighterGlue (Apache-2.0), Basalt (BSD-3) |

## 8. Corrections to the v2 brief

1. **cuVSLAM** is described in the brief as non-commercial. The verified licence (NVIDIA Community License) says "Works are commercially usable" on NVIDIA hardware. The exclusion still stands on technical grounds (stereo, no JetPack 7 Orin wheels), but not on licence grounds.
2. **OpenVINS** is GPL-3.0. It is fine for internal development. A closed product that links it is not allowed, which the brief already states.
3. The brief says SuperPoint is non-commercial. **Verified:** the LICENSE is a non-commercial research agreement, and it covers the weights by inference.

## 9. Next steps to close the table

1. Read the LICENSE text (not just the sidebar) for ALIKED, LightGlue, XFeat, Basalt.
2. Find the default-branch URLs for pymavlink and pyzmq, and the ONNX Runtime licence on the correct branch.
3. Read the NVIDIA TensorRT licence (the SLA URL is no longer valid; find the current one from the TensorRT documentation).
4. Find working Copernicus DEM GLO-30 and Sentinel-2 licence pages (the URLs above failed).
5. Decide the Efficient LoFTR registration question with the operator (per project, free).
