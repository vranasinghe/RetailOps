"""Worker liveness. Windows TerminateProcess is not used as a probe."""

from __future__ import annotations

import ctypes
import os
import sys


def pid_alive(pid: int) -> bool:
    """Return whether `pid` is still running.

    Opening a process handle is not enough on Windows. The parent can still
    hold a handle after the process has exited, so the exit code is checked.
    """
    if pid <= 0:
        return False
    if sys.platform == "win32":
        access = 0x1000  # PROCESS_QUERY_LIMITED_INFORMATION
        handle = ctypes.windll.kernel32.OpenProcess(access, False, pid)
        if not handle:
            return False
        exit_code = ctypes.c_ulong()
        readable = ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
        ctypes.windll.kernel32.CloseHandle(handle)
        if not readable:
            return False
        still_active = 259
        return int(exit_code.value) == still_active
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True
