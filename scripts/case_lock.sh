# Sourced by the case scripts. One SITL case at a time (26 Nov 2026).
# Lock file holds the owning PID. Refuse if the lock owner is alive, or if TCP 5760 already accepts connections.
CASE_LOCK=/home/jetson/vnav/sitl/case.lock
case_lock_acquire() {
  if [ -f "$CASE_LOCK" ]; then
    OWNER=$(cat "$CASE_LOCK" 2>/dev/null)
    if [ -n "$OWNER" ] && kill -0 "$OWNER" 2>/dev/null; then
      echo "REFUSED: case lock held by live PID $OWNER ($CASE_LOCK)"; return 1
    fi
    echo "stale lock (PID ${OWNER:-none} not running): removed"; rm -f "$CASE_LOCK"
  fi
  if python3 -c "import socket,sys; s=socket.socket(); s.settimeout(0.5); sys.exit(0 if s.connect_ex(('127.0.0.1',5760))==0 else 1)"; then
    echo "REFUSED: TCP 127.0.0.1:5760 already accepts connections (another SITL is running)"; return 1
  fi
  echo $$ > "$CASE_LOCK"; return 0
}
case_lock_release() { [ "$(cat "$CASE_LOCK" 2>/dev/null)" = "$$" ] && rm -f "$CASE_LOCK"; }
