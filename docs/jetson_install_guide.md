# VNAV v2: Jetson install guide

Status: **not yet run on a Jetson.** The installer is verified on the VPS in test mode (`--no-pip`) and by its tests
(`tests/test_v2_installer.py`). The Jetson run follows `docs/jetson_handoff.md`. Read this whole guide first.

## 1. What the installer does and does not do
- Installs a versioned release under a prefix (default `/opt/vnav`): `releases/<version>/` with its own virtual environment,
  and `current` pointing at it. `previous` records the release before it, so a rollback is one command.
- Verifies the platform before it changes anything (`dry-run`).
- **Never** runs apt upgrade, dist-upgrade or full-upgrade; never unholds or changes NVIDIA, CUDA, TensorRT or cuDNN packages;
  never touches the kernel, `/boot` or Jetson-IO. This is enforced by a static test on the installer (`tests/test_v2_installer.py`).
- **Does not install the systemd units.** The unit files are in `deploy/systemd/` (`vnav.target` and one unit per service). Copy
  them to `/etc/systemd/system/` by hand, after reading them, and enable them as in section 4. The installer does not do this.

## 2. Platform checks (read-only; run them first)
```
deploy/install.sh dry-run --prefix /opt/vnav
```
The checks print PASS, WARN or FAIL:
- Architecture: `aarch64` (Jetson) selects `deploy/lock/requirements-aarch64.txt`; `x86_64` selects the other lock file.
  Any other architecture stops.
- On `aarch64`, `/etc/nv_tegra_release` must exist (JetPack). Without it the install stops.
- Python must be 3.12 (WARN otherwise).
- OpenCV with GStreamer should be present (the camera path needs it). The VPS has no GStreamer, so this is INFO there.
- Free disk space at least 8 GB at the prefix's parent (FAIL below).
- The lock file for this architecture must exist (FAIL otherwise).
- `apt holds` is read and reported, not changed.

Nothing is changed by `dry-run`. Keep its output with the installation record.

## 3. Install, roll back, remove
```
deploy/install.sh install --prefix /opt/vnav            # creates releases/<version>, runs the self-test, switches current
deploy/install.sh status  --prefix /opt/vnav            # current, previous, releases
deploy/install.sh rollback --prefix /opt/vnav           # current back to the previous release, then self-test
deploy/install.sh uninstall --prefix /opt/vnav --yes    # removes the whole prefix (only /opt/vnav, /srv/victim/* or /tmp/*)
```
- The install is idempotent: running it again for the same version refreshes only the self-test.
- The self-test imports `vnav_core` in the release's virtual environment. If it fails, `install` restores the previous release
  and stops with an error.
- `--no-pip` creates a release without the virtual environment. It is a test mode, not a release. Do not use it on a flight unit.
- `uninstall` does not remove system packages.

## 4. After the install: the services (manual, not yet verified on the Jetson)
1. Read `deploy/systemd/*.service`. Each service runs `/opt/vnav/current/venv/bin/python -I -m services.<name>` with
   `VNAV_CONFIG_DIR=/etc/vnav`, a watchdog and `Restart=on-failure`.
2. Put the configuration in `/etc/vnav` from `deploy/config/` (airframe, altitude band, camera profile, platform). Set the
   platform file to `jetson.yaml`. The camera profile must be the calibrated one before flight (`docs/calibration_ov9281.md`).
3. Put the signing key file (`VNAV_KEY_FILE`) and the map key (`VNAV_MAP_KEY_FILE`) outside the repository and outside the
   install tree, readable only by the service user. Never commit a key. Never copy a key to a ground laptop.
4. Install the map package from the signed source; the map service verifies it (`CHECKSUM` otherwise).
5. Copy the unit files, then `systemctl daemon-reload`, `systemctl enable vnav.target`, `systemctl start vnav.target`.
6. Run the BIT on the bench (`docs/jetson_handoff.md` section 3.5) before any flight.

## 5. Things the installer must not be asked to do
- Do not install the flight-controller firmware or change its parameters from this installer. Parameters are read back by the
  BIT and set by the operator under the configuration plan.
- Do not run the Jetson with the flight link on channel 0 (USB). The BIT reports `CHANNEL_ZERO`.

## 6. Rollback after a bad install
1. `deploy/install.sh status` to see `current` and `previous`.
2. `deploy/install.sh rollback`. Check the self-test line.
3. `systemctl restart vnav.target` only on the bench. Not in flight.
4. Keep the failed release directory for the maintainers. Remove it only after they have it.
