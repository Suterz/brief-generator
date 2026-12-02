"""Exec the staged runtime with a Linux parent-death signal."""
import ctypes
import os
import signal
import sys


def main():
    parent = int(sys.argv[1])
    command = sys.argv[2:]
    libc = ctypes.CDLL(None, use_errno=True)
    pr_set_pdeathsig = 1
    if libc.prctl(pr_set_pdeathsig, signal.SIGKILL, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "could not set runtime parent-death signal")
    if os.getppid() != parent:
        raise SystemExit("runtime supervisor disappeared before launch")
    os.execv(command[0], command)


if __name__ == "__main__":
    main()
