#!/usr/bin/env bash
# VNAV v2 installer (production P5). Idempotent. Versioned releases side by side.
#
#   install.sh dry-run   [--prefix DIR] [--src DIR]   verify the platform, change nothing
#   install.sh install   [--prefix DIR] [--src DIR] [--no-pip]
#   install.sh rollback  [--prefix DIR]                 switch current back to the previous release
#   install.sh uninstall [--prefix DIR] --yes            remove the whole prefix
#   install.sh status    [--prefix DIR]
#
# Layout:  PREFIX/releases/<version>/ (code, venv, lock)   PREFIX/current -> releases/<version>
#          PREFIX/previous (name of the release before the current one)
#
# This script NEVER runs: apt upgrade/dist-upgrade/full-upgrade, apt-mark unhold, any change to
# nvidia-* / cuda / tensorrt / cudnn packages, the kernel, /boot, or Jetson-IO. The rule is enforced
# by tests/test_v2_installer.py (static check of this file).
#
# Labels: the VPS run is a SIMULATED install (platform checks report VPS). The Jetson run is in
# docs/jetson_handoff.md and is not done yet.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PREFIX="/opt/vnav"
SRC="$REPO_ROOT"
NO_PIP=0
CMD="${1:-}"
shift || true
YES=0

while [ $# -gt 0 ]; do
  case "$1" in
    --prefix) PREFIX="$2"; shift 2 ;;
    --src) SRC="$2"; shift 2 ;;
    --no-pip) NO_PIP=1; shift ;;
    --yes) YES=1; shift ;;
    -h|--help) CMD=help; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

log()  { echo "[vnav-install] $*"; }
warn() { echo "[vnav-install] WARN: $*" >&2; }
die()  { echo "[vnav-install] ERROR: $*" >&2; exit 1; }

version_of_src() {
  # version string from libs/vnav_core/__init__.py (single source of truth)
  python3 - "$SRC" <<'PY'
import re, sys, pathlib
txt = (pathlib.Path(sys.argv[1]) / "libs" / "vnav_core" / "__init__.py").read_text()
print(re.search(r'__version__\s*=\s*"([^"]+)"', txt).group(1))
PY
}

arch_lock() {
  case "$(uname -m)" in
    x86_64) echo "$SRC/deploy/lock/requirements-x86_64.txt" ;;
    aarch64) echo "$SRC/deploy/lock/requirements-aarch64.txt" ;;
    *) die "unsupported architecture $(uname -m)" ;;
  esac
}

platform_checks() {
  # Read-only. Each check prints PASS, WARN or FAIL. Any FAIL stops install.
  local fails=0
  log "platform: $(uname -s) $(uname -m), kernel $(uname -r)"
  if [ "$(uname -m)" = "aarch64" ]; then
    if [ -r /etc/nv_tegra_release ]; then
      log "PASS jetson release: $(head -1 /etc/nv_tegra_release)"
    else
      warn "no /etc/nv_tegra_release on aarch64: not a Jetson?"; fails=$((fails+1))
    fi
    if command -v apt-mark >/dev/null 2>&1; then
      log "INFO apt holds: $(apt-mark showhold 2>/dev/null | wc -l) packages on hold (read only)"
    fi
  else
    log "INFO not a Jetson (VPS): JetPack and camera checks skipped"
  fi
  local py
  py="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
  if [ "$py" = "3.12" ]; then log "PASS python $py"; else warn "python $py (expected 3.12)"; fi
  if python3 -c "import cv2, sys; sys.exit(0 if 'GStreamer:                   YES' in cv2.getBuildInformation() else 1)" 2>/dev/null; then
    log "PASS OpenCV with GStreamer"
  else
    log "INFO OpenCV GStreamer not present (expected on the VPS; the Jetson must have it)"
  fi
  local free_gb
  free_gb="$(df -BG --output=avail "${PREFIX%/*}" 2>/dev/null | tail -1 | tr -dc '0-9' || echo 0)"
  if [ "${free_gb:-0}" -ge 8 ]; then log "PASS disk free ${free_gb} GB (>= 8 GB)"; else warn "disk free ${free_gb:-0} GB (< 8 GB)"; fails=$((fails+1)); fi
  [ -f "$(arch_lock)" ] && log "PASS lockfile $(basename "$(arch_lock)")" || { warn "no lockfile for this architecture"; fails=$((fails+1)); }
  if [ "$fails" -gt 0 ]; then die "$fails platform check(s) failed"; fi
}

cmd_dry_run() {
  log "DRY RUN: nothing will be changed"
  local ver; ver="$(version_of_src)"
  log "release to install: $ver from $SRC into $PREFIX"
  platform_checks
  log "would create: $PREFIX/releases/$ver (copy of libs, src, sim, tests, lock; venv from $(basename "$(arch_lock)"))"
  log "would point: $PREFIX/current -> releases/$ver (previous pointer kept)"
  log "would NOT touch: NVIDIA packages, kernel, /boot, apt upgrades"
  log "DRY RUN complete"
}

cmd_install() {
  local ver; ver="$(version_of_src)"
  local rel="$PREFIX/releases/$ver"
  platform_checks
  mkdir -p "$PREFIX/releases"
  if [ -d "$rel" ]; then
    log "release $ver already installed at $rel (idempotent: refreshing self-test only)"
  else
    local tmp="$rel.tmp.$$"
    mkdir -p "$tmp"
    for d in libs src sim tests deploy; do
      [ -d "$SRC/$d" ] && cp -a "$SRC/$d" "$tmp/"
    done
    cp -a "$SRC/deploy/lock" "$tmp/lock"
    if [ "$NO_PIP" -eq 0 ]; then
      python3 -m venv --system-site-packages "$tmp/venv"
      "$tmp/venv/bin/pip" install --quiet -r "$(arch_lock)"
    else
      log "--no-pip: venv not created (test mode only; not a release)"
    fi
    mv "$tmp" "$rel"
    log "installed release $ver at $rel"
  fi
  # switch current atomically; remember the previous release
  local old=""
  if [ -L "$PREFIX/current" ]; then old="$(basename "$(readlink "$PREFIX/current")")"; fi
  if [ -n "$old" ] && [ "$old" != "$ver" ]; then echo "$old" > "$PREFIX/previous.tmp"; mv "$PREFIX/previous.tmp" "$PREFIX/previous"; fi
  ln -sfn "releases/$ver" "$PREFIX/current.tmp"
  mv -T "$PREFIX/current.tmp" "$PREFIX/current"
  log "current -> releases/$ver (previous: ${old:-none})"
  if ! self_test "$PREFIX/current"; then
    warn "self-test failed on $ver: restoring the previous release"
    if [ -n "$old" ] && [ -d "$PREFIX/releases/$old" ]; then
      ln -sfn "releases/$old" "$PREFIX/current.tmp"; mv -T "$PREFIX/current.tmp" "$PREFIX/current"
      log "restored current -> releases/$old"
    else
      rm -f "$PREFIX/current"
      warn "no previous release: current removed"
    fi
    die "install of $ver rejected by self-test"
  fi
}

self_test() {
  local root="$1"
  log "self-test in $root"
  local py="python3"
  [ -x "$root/venv/bin/python" ] && py="$root/venv/bin/python"
  # -I ignores PYTHONPATH, so the library path is passed as an argument and inserted explicitly
  (cd / && "$py" -I -c "import sys; sys.path.insert(0, sys.argv[1]); import vnav_core, vnav_core.frames, vnav_core.schemas; print('vnav_core', vnav_core.__version__)" "$root/libs") \
    || return 1
  log "self-test PASS"
}

cmd_rollback() {
  [ -L "$PREFIX/current" ] || die "no current release under $PREFIX"
  [ -f "$PREFIX/previous" ] || die "no previous release recorded"
  local prev; prev="$(cat "$PREFIX/previous")"
  [ -d "$PREFIX/releases/$prev" ] || die "previous release $prev is missing"
  local cur; cur="$(basename "$(readlink "$PREFIX/current")")"
  ln -sfn "releases/$prev" "$PREFIX/current.tmp"
  mv -T "$PREFIX/current.tmp" "$PREFIX/current"
  echo "$cur" > "$PREFIX/previous.tmp"; mv "$PREFIX/previous.tmp" "$PREFIX/previous"
  log "rolled back: current -> releases/$prev (was $cur)"
  self_test "$PREFIX/current" || die "rollback target $prev failed self-test"
}

cmd_uninstall() {
  [ -d "$PREFIX" ] || { log "nothing to remove at $PREFIX"; return 0; }
  [ "$YES" -eq 1 ] || die "uninstall removes $PREFIX; re-run with --yes"
  case "$PREFIX" in
    /opt/vnav|/srv/victim/*|/tmp/*) ;;
    *) die "refusing to remove unexpected prefix $PREFIX" ;;
  esac
  rm -rf -- "$PREFIX"
  log "removed $PREFIX (system packages untouched)"
}

cmd_status() {
  echo "prefix: $PREFIX"
  if [ -L "$PREFIX/current" ]; then echo "current: $(readlink "$PREFIX/current")"; else echo "current: none"; fi
  if [ -f "$PREFIX/previous" ]; then echo "previous: $(cat "$PREFIX/previous")"; else echo "previous: none"; fi
  [ -d "$PREFIX/releases" ] && echo "releases: $(ls "$PREFIX/releases" | tr '\n' ' ')" || echo "releases: none"
}

case "$CMD" in
  dry-run) cmd_dry_run ;;
  install) cmd_install ;;
  rollback) cmd_rollback ;;
  uninstall) cmd_uninstall ;;
  status) cmd_status ;;
  help|"") sed -n '2,14p' "$0" ;;
  *) die "unknown command: $CMD" ;;
esac
