# Phase 1 self-review (27 Nov 2026)

Documents reviewed together: `docs/architecture_v2.md`, `docs/system_design_v2.md`, `docs/production_readiness.md`, `docs/requirements.md`, `docs/hazard_analysis.md`, `docs/traceability.md` (generated), `docs/licences.md`, and checked against `docs/knowledge_base.md`, `docs/master_guide.md`, `docs/benchmark_suite.md`, `docs/health_board.md`, `docs/v2_audit.md`.

## 1. What was checked

| Check | Method | Result |
|---|---|---|
| Every failure-matrix row (F1-F22) has a requirement | `scripts/traceability.py --check` | Passed after fix (19 rows were missing and were added as SR-15 to SR-36) |
| Every failure-matrix row has an FMEA entry | same check | Passed (`docs/hazard_analysis.md` §2 has F1-F22) |
| Every requirement has a design section and a test ID | same check | Passed (75 requirements). OPEN items must appear in §8 of `docs/requirements.md`; all do |
| Failure-row test IDs agree across the three documents | manual | **Fixed.** The system design and FMEA used `T-SR-09-Fn`; requirements used `T-SR-15..36`. All now use the requirement IDs |
| Latency and keyframe values are labelled | grep for numbers without a label | **Fixed.** Latency budget (architecture §15) is marked as targets; keyframe spacing (architecture §11) is marked as a target from the brief; band boundaries (architecture §2) are marked FINAL from the brief |
| ArduPilot names in design match the 4.7.3 source | grep in `Copter-4.7.3` source | Verified: `FS_DR_ENABLE`, `FS_DR_TIMEOUT`, `EK3_SRC1_*`, `EK3_SRC_OPTIONS`, `FS_EKF_ACTION`, `FS_EKF_THRESH`, `EK3_GPS_CHECK`, RC option 90 `EKF_SOURCE_SET`, GPS delay `GPS1_DELAY_MS` (source comment says `GPS_DELAY_MS` was retired). The MAVLink signing mechanism is verified in source (`system_design_v2` §4.1) |
| GPS delay name consistent across docs | grep `GPS_DELAY` | **Fixed** in the master guide (2 places) and `system_prompt_v4.md`. Remaining mentions are rename notes |
| Licence status agrees between the design and `docs/licences.md` | manual | Design uses only components whose licence is VERIFIED or explicitly marked PARTIAL, with the weights caveat. See §3 |
| Knowledge base agrees with the design | manual | KB §3 now lists CUDA 13.2.2, cuDNN 9.20.0, TensorRT 10.16.2 (operator-approved, verified by dpkg). The OV9281 description (lens pending, calculated profile, 1280×800, 3.0 µm nominal pixel) agrees with `docs/knowledge_base.md` §11 and `calib/profiles/OV9281_2p8mm_calculated` |
| Test count wording | manual | **Fixed.** Production readiness now says 100 tests with 3 Jetson-only skips |

## 2. Inconsistencies found and fixed

1. Failure-row test IDs (see §1). Fixed.
2. Unlabelled targets in the architecture (latency budget, keyframe spacing). Fixed.
3. GPS delay parameter name in the master guide and the system prompt. Fixed.
4. Test count wording in `production_readiness.md`. Fixed.

## 3. Inconsistencies found and NOT fixed (decision recorded)

1. **Pixel pitch.** The master guide uses 3.1 µm for the IMX477. The OV9281 profile uses 3.0 µm (calculated). These are different sensors, so the numbers are not mixed; both are labelled in their own documents. No change.
2. **VPS band at 2.8 mm.** The master guide's table gives 94 m as the lower VPS limit for 2.8 mm with 3.1 µm pixels. The OV9281 profile gives 145.8 m with 3.0 µm pixels and a 200 m footprint. These are two sensors with two pixel pitches. The architecture uses the profile value for the OV9281 only. No change.
3. **Licence: TensorRT.** The licence is not verified and needs the Jetson's installed package docs (operator decision, Jetson action). The design uses TensorRT only as the runtime for the matchers. The TensorRT licence blocks product release until the Jetson reports it. Recorded as a blocker in `docs/licences.md` §5 and in the status file.
4. **Licence: LoFTR outdoor weights.** The repo states no licence for its weights. Under the operator rule (27 Nov 2026) they are covered by the repo's Apache-2.0 licence. The source does not say so explicitly. Recorded as "VERIFIED BY OPERATOR RULE" in `docs/licences.md`, not as verified from the source.
5. **XFeat weights.** The README does not mention the `weights/` folder. PARTIAL. Recorded.
6. **Hazard residual values.** The FMEA §3 has "U" for the honest baseline, which is a fact about the old baseline and not about the v2 design. It is kept with that wording so nobody reads it as a design rating.
7. **Likelihood values** are design targets, not measured rates. They are labelled as such. Not changed.
8. **Requirement status "DESIGNED"** means the test ID is planned, not that a test exists. Only tests that exist would be TESTED. No requirement is TESTED yet. This is stated in `docs/requirements.md`.

## 4. Gaps still open after review

| Gap | Where | Next |
|---|---|---|
| No requirement is TESTED yet (no test file exists for the planned IDs) | `docs/requirements.md` | Phase 2 builds the tests |
| PR-01, PR-02, PR-03, PR-06 need Jetson measurements | `docs/requirements.md` §8 | Jetson handoff |
| Signing parameter names on the built SITL | `docs/system_design_v2.md` §4.1 | Phase 2 SITL test |
| Map package signing scheme not chosen | `docs/requirements.md` SE-04 | Phase 2 |
| Installer, CI and secret scan not built | OR-01..03, OR-10, SE-05 | Phase 2 |

## 5. Verdict

The Phase 1 documents agree with each other on the failure matrix, the requirements, the FMEA, the ArduPilot names and the licence status. Every requirement has a design section and a test ID, and every OPEN item is listed. Phase 1 is ready to build on, with the gaps in §4 carried into Phase 2 as explicit items.
