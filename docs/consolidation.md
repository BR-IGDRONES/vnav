# Consolidation (26-27 Nov 2026, branch `consolidate`; NOT merged into dev until the soak finishes)

## What changed
- **One runner:** `sitl/closed_loop_v7.py` (the file used by demo-v3; its defaults are the demo-v3 behaviour). The older runners `sitl/closed_loop.py`, `closed_loop_v3.py` to `closed_loop_v6.py` are archived under `archive/sitl/`. Their behaviour is NOT reproduced by options: the v7 file already contains the fixes from v5 (background frame writer, stationary no-noise error model, coast limits), v6 (zero ground spread) and v7 (render time split, atomic sends file). Options that v3/v4 used are still present where v7 kept them (for example `--legacy-filter`).
- **One filter module:** `src/vnav_pf.py` is the former `vnav_pf_v4.py` (a superset: `coast_diffuse` and `apply_floor` added; the shared methods are unchanged, verified by diff). The former `vnav_pf.py` is archived as `archive/src/vnav_pf_original.py`. `tests/test_pf_v4.py` now imports `vnav_pf`.
- **Archived scripts:** `scripts/run_case.sh`, `run_case_v3..v6.sh`, `run_matrix_v3..v6.sh`, `run_rerun_v5.sh`, `run_series.sh` (archive/scripts/). They called the archived runners. The v7 launchers (`run_case_v7.sh`, `run_matrix_v7*.sh`, `run_instance.sh`) are kept.
- **Test helper path:** `tests/helpers.py` hardcoded `~/vnav`, so tests run from any other checkout imported that checkout's code. It now uses its own folder.

## Verification
- Full unit suite in the worktree: 96 tests, OK.
- Short-case comparison against demo-v3 (one run from each, same flags, same seed): see the soak/consolidation note in docs/health_board.md. Results of single runs vary between runs (finding F-1), so the comparison is a check of the same ballpark, not bit-identical output.
