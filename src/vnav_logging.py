"""Disk guard for all logging. Refuses to write if the system disk would drop below a floor,
or if our own logs/stills folders exceed their size cap. Temporary until NVMe is installed."""
import os, shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MIN_FREE_GB = 8.0          # never let the system disk fall below this free space
OWN_CAP_GB = 6.0           # total size cap for ~/vnav/logs + ~/vnav/stills (raised 20 Nov for the 3-minute logging pass)


def folder_size(path):
    total = 0
    for dp, _, fns in os.walk(path):
        for fn in fns:
            try: total += os.path.getsize(os.path.join(dp, fn))
            except OSError: pass
    return total


def check_write(need_bytes):
    """Raise RuntimeError if writing need_bytes would breach either limit."""
    # Keep the filesystem walk interruptible as a normal cancellation. SIGINT can
    # arrive while os.walk/getsize is running; don't leak KeyboardInterrupt from
    # this read-only guard into camera shutdown paths.
    try:
        free = shutil.disk_usage(ROOT).free
        if free - need_bytes < MIN_FREE_GB * 1e9:
            raise RuntimeError(f"refusing write: free {free/1e9:.1f} GB, need {need_bytes/1e9:.2f} GB, floor {MIN_FREE_GB} GB")
        used = folder_size(os.path.join(ROOT, "logs")) + folder_size(os.path.join(ROOT, "stills"))
    except KeyboardInterrupt:
        raise RuntimeError("disk-space check interrupted") from None
    if used + need_bytes > OWN_CAP_GB * 1e9:
        raise RuntimeError(f"refusing write: own logs+stills {used/1e9:.2f} GB, cap {OWN_CAP_GB} GB")
    return free, used
