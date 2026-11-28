# Licences for VNAV v2 (Phase 1)

Checked 27 Nov 2026 from primary sources (repository pages and LICENSE files as fetched). This is a licence summary, not legal advice. A component marked PARTIAL or NOT VERIFIED may not be used in a product until its status is VERIFIED.

Status key: **VERIFIED** = LICENSE text read and the commercial terms quoted. **PARTIAL** = licence name read from the repo page or README, text not read, or weights licence not stated. **NOT VERIFIED** = source not reached.

Rule for v2: no design decision that depends on a component may rest on a licence that is not VERIFIED.

## 1. Matchers (VPS, A3)

| Component | Role in v2 | Licence (as read) | Commercial use | Conditions | Weights | Status | Decision |
|---|---|---|---|---|---|---|---|
| ALIKED | keypoints, main matcher front end | BSD-3-Clause. Raw LICENSE read (`raw.githubusercontent.com/Shiaoming/ALIKED/main/LICENSE`): "BSD 3-Clause License", Copyright (c) 2022 Zhao Xiaoming | Permitted (BSD-3 grant; no non-commercial clause) | Keep copyright notice and licence text in source and binary redistributions; no endorsement with the names of the authors | README: "The pretrained ALIKED models are provided in `models/`." No separate weight licence stated. LICENSE says nothing about models | VERIFIED (code). Weights: PARTIAL (no weight licence stated) | **Use** (main). Weights follow the code licence by the README's silence, to be confirmed before product release. Training code not published by the authors (README) |
| LightGlue | matcher (main) | Apache-2.0. Raw LICENSE read (`raw.githubusercontent.com/cvg/LightGlue/main/LICENSE`): "Apache License Version 2.0, January 2004", Copyright 2023 ETH Zurich | Permitted (Section 2: royalty-free, worldwide, no-charge copyright licence) | Include the licence, mark modified files, keep notices (Section 4); patent-suit termination (Section 3) | README "License" section, quoted: "The pre-trained weights of LightGlue and the code provided in this repository are released under the Apache-2.0 license." The same README says SuperPoint, including its weights and `lightglue/superpoint.py`, is under a different restrictive licence | VERIFIED (code and weights, per README). **Caveat:** SuperPoint is excluded, so the LightGlue setup must not use its SuperPoint front end | **Use** (main), with ALIKED as the keypoint front end |
| SuperPoint (Magic Leap) | keypoints | Custom: "ACADEMIC OR NON-PROFIT ORGANIZATION NONCOMMERCIAL RESEARCH USE ONLY" (LICENSE read) | **Not permitted** | Weights covered by the same agreement (inference from the file) | Same agreement | VERIFIED | **Excluded** |
| XFeat | fast keypoints (fast path) | Apache-2.0. Raw LICENSE read (`raw.githubusercontent.com/verlab/accelerated_features/main/LICENSE`): "Apache License Version 2.0, January 2004" | Permitted (Section 2 grant; Section 9 allows charging for support) | Licence copy, marked modifications, notices (Section 4) | README licence section is a badge only ("Apache_2.0"). The README never mentions the top-level `weights/` folder. The weights are NOT covered by an explicit statement | VERIFIED (code). **Weights: PARTIAL** (repo Apache-2.0 by the README badge only; the weights folder is not named) | **Use** (fast backend). Weight licence to be confirmed before product release |
| LighterGlue | fast matcher, with XFeat | Same repo as XFeat (verlab/accelerated_features), Apache-2.0. Authors' own repo, and the README says it is trained with GlueFactory | Permitted | As XFeat | weights/xfeat-lighterglue.pt in the same repo, no separate licence | PARTIAL | **Use** (fast backend), same status as XFeat |
| LoFTR (zju3dv) | low-rate backup matcher (outdoor) | Apache-2.0. Raw LICENSE read (`raw.githubusercontent.com/zju3dv/LoFTR/master/LICENSE`): "Apache License Version 2.0, January 2004". README: "Licensed under the Apache License, Version 2.0" and "Copyright SenseTime" | Permitted (not restricted by the README, and the LICENSE grants commercial use in the usual Apache sense) | Licence copy, notices, patent-suit termination. The OT part is not in the repo (SuperGlue terms) | README: 4 pretrained models (indoor-ds, indoor-ot, outdoor-ds, outdoor-ot) "each ~45MB", linked from a download folder. **The README and repo say nothing about the weights having a different licence.** Per the operator rule (27 Nov 2026), the weights are covered by the repo's Apache-2.0 licence unless they state otherwise. The source does not state this explicitly | Code: VERIFIED. Outdoor weights: VERIFIED BY OPERATOR RULE (covered by Apache-2.0, not stated in source). **Use** as the low-rate backup (outdoor-ds) |
| Efficient LoFTR (zju3dv) | outdoor backup candidate | Project Registration License (PRL) v1.0 (LICENSE read) | Conditionally permitted: any company or organisation using it in a product must **register each project** via a form (free, automatic on completion) | Copyright notice in all copies; recipients register independently | Not stated | VERIFIED (licence), PARTIAL (weights) | **Optional** until IG Defence registers the project (operator decision, 27 Nov 2026). Not in the default backup chain |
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
| cuVSLAM (NVIDIA) | stereo inertial VIO (not used) | NVIDIA Community License (LICENSE read): "Works are commercially usable", but permission is **solely on systems with NVIDIA GPUs or CPUs, or for networking a system with NVIDIA HCAs**. Delaware law. Export compliance | Commercially usable on NVIDIA hardware | Attribution in NOTICE; patent-suit termination | VERIFIED | **Excluded on technical grounds** (stereo; no JetPack 7 Orin wheels, per the v2 brief). Operator correction accepted 27 Nov 2026: the licence is commercially usable on NVIDIA hardware, so the exclusion is **not** on licence grounds |
| isaac_ros_visual_slam (ROS wrapper) | wrapper (not used) | Apache-2.0 (LICENSE read) | Permitted | Standard | VERIFIED | Not used |

## 4. Flight, MAVLink and transport

| Component | Role | Licence (as read) | Commercial use | Status | Decision |
|---|---|---|---|---|---|
| ArduPilot (ArduCopter 4.7.3, SITL) | flight controller and SITL | GPL-3.0 (COPYING.txt read) | Permitted, but conveying the work requires GPL-3 source | VERIFIED | Used on the VPS as a separate program for SITL, not linked. The product does not embed ArduPilot. Keep it that way; record any change to ArduPilot |
| pymavlink 2.4.50 | MAVLink | VERIFIED from the installed package (`pymavlink-2.4.50.dist-info/licenses/COPYING`): generator is LGPL-3.0; generated code is under an MIT-style licence (ArduPilot project) when the generator output is embedded in a binary | Permitted | VERIFIED (installed package) | **Use**. Keep the LGPL-3 generator unmodified, or comply with LGPL-3 if modified |
| libzmq (ZeroMQ) | message bus | MPL-2.0 (LICENSE read) | Permitted, royalty-free | VERIFIED | **Use**. Source of changed MPL files must stay available |
| pyzmq 24.0.1 | Python binding | VERIFIED from the installed package: Debian copyright file (`/usr/share/doc/python3-zmq/copyright`) states BSD-3-clause for the main files; `zmq/backend/cython/*` and some examples are LGPL-3+. The installed dist-info names COPYING.BSD and COPYING.LESSER but does not ship them | Permitted under BSD-3; the compiled Cython backend is LGPL-3+ | VERIFIED (installed package) | **Use**. A binary distribution must comply with LGPL-3 for the Cython backend. Record this in the release checklist |

## 5. Runtimes

| Component | Role | Licence | Status | Decision |
|---|---|---|---|---|
| ONNX Runtime 1.20.1 | VPS CPU inference (the Jetson uses TensorRT) | VERIFIED from the installed package metadata: `License: MIT License`. The wheel ships no LICENSE text file | Permitted | VERIFIED (installed metadata) | **Use** on the VPS. Pin 1.20.1 for now; choose the release used on the Jetson in Phase 5 |
| TensorRT 10.16.2 (installed on the Jetson) | Jetson GPU runtime | Not verifiable on the VPS. The NVIDIA licence page was not reached (login wall; SLA link 404). Operator decision 7: read the licence from the installed package docs on the **Jetson** | — | **JETSON ACTION (pending).** Recorded as PENDING until the Jetson reports the licence text | **Blocks product use until the Jetson report arrives**. Version pin matches JetPack 7.2.1 |
| PyTorch (if used for DINOv2 export) | model export | Not checked | NOT VERIFIED | Not needed if ONNX exports come from the main DINOv2 weights; check before use |

## 6. Data

| Component | Role | Status | Decision |
|---|---|---|---|
| Copernicus DEM GLO-30 | DEM for ray casting | VERIFIED from the ESA user licence PDF (`copernicus_contributing_mission_data_access_v2_cop_dem_licenses.pdf`, Copernicus Data Space): Article 4 grants reproduction, distribution, communication and adaptation; Article 5: free of charge; no non-commercial clause in the GLO-30 part. Article 6: notice required: '© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved', plus a no-liability sentence and no-endorsement wording | Permitted, with notices | VERIFIED (Copernicus-owned PDF) | **Use**, with the Article 6 notices in every product, documentation and map package. Confirm the 'Public' user category applies to us (not checked here) |
| Sentinel-2 imagery | satellite map imagery | VERIFIED from the European Commission legal notice on the use of Copernicus Sentinel Data (`Sentinel_Data_Legal_Notice`, sentinels.copernicus.eu, text extracted): free, full and open access; grants reproduction, distribution, communication to the public, adaptation and combination; notice 'Copernicus Sentinel data [Year]', and 'Contains modified Copernicus Sentinel data [Year]' when modified. No non-commercial clause. The Copernicus Data Space portal terms say portal content is non-commercial; that does not govern the Sentinel data itself | Permitted, with notices | VERIFIED (Commission legal notice) | **Use**, with the notices in every product and map package |
| Our own orthomosaic | local map (flown by us) | Our data. Mapping software is ODM (AGPLv3, per `docs/imagery_sources_india.md`), which is a tool, not part of the product | Use our imagery. Keep ODM out of the shipped product |
| UAV-VisLoc (used in Track B) | prototype data | Not checked here | Prototype only, not in the product |

## 7. Summary: what is still open

| Still open | Component | Owner |
|---|---|---|
| JETSON ACTION (pending) | TensorRT licence text, read from the installed Jetson package docs | Jetson session (`docs/jetson_handoff.md`) |
| PARTIAL (LICENSE text not read) | ALIKED (BSD-3), LightGlue (Apache-2.0), XFeat and LighterGlue (Apache-2.0), Basalt (BSD-3) | Phase 1, next step |
| PARTIAL (weights not stated) | LoFTR outdoor weights (backup, per operator), Efficient LoFTR weights, DKM weights (by training data), GIM weights, RoMa weights | Phase 1 before A3 |
| Registration | Efficient LoFTR: IG Defence registers the project (optional) | Operator |
| Sentinel-2 and DEM notices | Attribution text must appear in every product and map package | Phase 2 (`deploy` and map builder) |

## 8. Corrections and decisions recorded

1. **cuVSLAM**: the v2 brief called it non-commercial. The verified licence (NVIDIA Community License) says "Works are commercially usable" on NVIDIA hardware. Excluded on technical grounds only (operator accepted, 27 Nov 2026).
2. **OpenVINS** is GPL-3.0: internal development only. A closed product must not link it.
3. **SuperPoint** is a non-commercial research agreement. Verified from the LICENSE file. Weights are covered by inference.
4. **Matcher backup**: LoFTR outdoor weights (operator decision). Their licence is not stated on the repo; PARTIAL until confirmed.
5. **Efficient LoFTR**: optional until IG Defence registers the project.
6. **Copernicus DEM GLO-30 and Sentinel-2**: VERIFIED from Copernicus-owned documents (the ESA user licence PDF and the Commission legal notice). Both allow commercial use with attribution notices.
7. **Installed packages** (pymavlink, pyzmq, ONNX Runtime): verified from the installed metadata on the VPS, as the operator asked. The web pages had returned 404.

## 9. Open product decisions: matcher weights with no stated weight licence (Session 3, algo-b, 28 Nov 2026)

| Component | What is known | Open decision (owner: operator) |
|---|---|---|
| ALIKED weights (`aliked-n16.pth`, `aliked_lightglue` main model path) | Code is BSD-3 (VERIFIED). The README says the models are "provided in models/" with no weight licence. Weights status: PARTIAL, no licence stated. ONNX graphs derived from these weights (`tools/matchers/aliked_onnx/`) inherit the same status. | Before any product release: obtain a written weight licence from the authors, or replace ALIKED in the main path. Until then the ALIKED matcher is for development and SITL only. |
| XFeat weights (`weights/xfeat.pt`, repo verlab/accelerated_features) | Code Apache-2.0 (VERIFIED). The README licence section is a badge only; the weights folder is not named. Weights status: PARTIAL. | Same: written weight licence or replacement before product use. |
| LighterGlue weights (`xfeat-lighterglue.pt`) | Same repository, Apache-2.0 code; no separate weight licence. PARTIAL. | As XFeat. |

Nothing in this section is a licence conclusion. It records that the weight licence is not stated in the sources read. The export tools (`fabio-sim/LightGlue-ONNX`, Apache-2.0) are not shipped in the product; the graphs are.

## 10. Sentinel-2 L2A via the public Earth Search STAC (real-imagery test, 28 Nov 2026)

- Source: Earth Search (Element 84) STAC at `earth-search.aws.element84.com/v1`, collection `sentinel-2-l2a`, Cloud-Optimised GeoTIFFs on AWS Open Data, anonymous HTTPS. No account is used.
- Data: Copernicus Sentinel-2 L2A. The same licence as section 6 applies: free, full and open access, reproduction, distribution, adaptation, no non-commercial clause (Commission legal notice, VERIFIED). Earth Search is a mirror of the same products, not a different licence.
- Attribution required in every product, map package and publication that uses these data: **"Copernicus Sentinel data [Year]"**, and **"Contains modified Copernicus Sentinel data [Year]"** because the AOI was cropped and converted to 8-bit grayscale. Years: 2025 (scene S2C_43RGM_20251224_0_L2A), 2026 (scene S2A_43RGM_20260515_1_L2A).
- Scenes used: S2C_43RGM_20251224_0_L2A (cloud cover 0.06 %, 24 Dec 2025) and S2A_43RGM_20260515_1_L2A (cloud 0.03 %, 15 May 2026), tile 43RGM, UTM 43N.
- Data stays outside git: `/srv/victim/data/sentinel2/`. The download script (`tools/matchers/real/fetch_sentinel2.py`) writes `manifest.json` with the sha256 of every file and the source href of each band.
- Status: VERIFIED for the Sentinel-2 product (section 6). The Earth Search endpoint itself is a third-party mirror: the terms above rest on the Copernicus data licence, not on the mirror's terms. Recorded as such.
