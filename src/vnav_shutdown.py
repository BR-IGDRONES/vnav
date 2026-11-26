"""Clean process exit (health board H-3).

Symptom: a run finished all its work and wrote its files, then the interpreter exited with
"terminate called without an active exception" and "Aborted (core dumped)" (exit 134). A native thread
was still alive at interpreter teardown. Nothing is lost: every output is written before exit_clean()
is called. exit_clean() flushes the standard streams and ends the process at once, so native
threads are not torn down by the interpreter.
Use only after all files are closed and all worker threads have been asked to stop.
"""
import os
import sys


def exit_clean(code=0):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except Exception:
            pass
    os._exit(int(code))
