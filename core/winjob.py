"""Windows job objects: a started program and everything it starts, as one thing that can be ended at once.

Windows itself ends the programs of a job when its last handle closes, which happens however the app ends (also when it
crashes or is ended in Task Manager). Only ``core.proc`` uses this, for ffmpeg and ffprobe. Programs that
must outlive the app (the update helper, a restarted copy) are started elsewhere and are never in a job. Windows only.
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
from ctypes import wintypes

from . import hidden

_KILL_ON_CLOSE = 0x00002000             # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
_BREAKAWAY_OK = 0x00000800              # JOB_OBJECT_LIMIT_BREAKAWAY_OK: for hidden.on_its_own
_EXTENDED_LIMITS = 9                    # JobObjectExtendedLimitInformation


class _BasicLimits(ctypes.Structure):
    _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64),
                ('LimitFlags', wintypes.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wintypes.DWORD),
                ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD), ('SchedulingClass', wintypes.DWORD)]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [('Basic', _BasicLimits), ('IoInfo', ctypes.c_uint64 * 6), ('ProcessMemoryLimit', ctypes.c_size_t),
                ('JobMemoryLimit', ctypes.c_size_t), ('PeakProcessMemoryUsed', ctypes.c_size_t),
                ('PeakJobMemoryUsed', ctypes.c_size_t)]


if os.name == 'nt':                     # the start check imports every module, also on a Mac
    _kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    _kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _kernel.CreateJobObjectW.restype = wintypes.HANDLE
    _kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _kernel.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL,
                                       wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p]
    _kernel.InitializeProcThreadAttributeList.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                                          ctypes.POINTER(ctypes.c_size_t)]
    _kernel.UpdateProcThreadAttribute.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_size_t, ctypes.c_void_p,
                                                  ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p]
    _kernel.DeleteProcThreadAttributeList.argtypes = [ctypes.c_void_p]


class Job:
    """One program and everything it starts. The lock keeps ``kill`` (Cancel) off a handle ``release`` just closed."""

    def __init__(self, handle):
        self._handle = handle
        self._lock = threading.Lock()
        self._killed = False

    @classmethod
    def new(cls) -> Job | None:
        """None if Windows refuses (the caller then manages without)."""
        handle = _kernel.CreateJobObjectW(None, None)
        if not handle:
            return None
        job = cls(handle)
        if not job._limit(_KILL_ON_CLOSE):
            job.release()
            return None
        return job

    def _limit(self, flags: int) -> bool:
        limits = _ExtendedLimits()
        limits.Basic.LimitFlags = flags
        return bool(_kernel.SetInformationJobObject(self._handle, _EXTENDED_LIMITS, ctypes.byref(limits),
                                                    ctypes.sizeof(limits)))

    def add_this_program(self) -> bool:
        """This program and all it starts from now on (the tests: see conftest.py)."""
        self._limit(_KILL_ON_CLOSE | _BREAKAWAY_OK)
        return bool(_kernel.AssignProcessToJobObject(self._handle, wintypes.HANDLE(-1)))

    def kill(self) -> bool:
        """End every program in the job at once. False if that is not possible (released already, refused)."""
        with self._lock:
            if self._handle is None or not _kernel.TerminateJobObject(self._handle, 1):
                return False
            self._killed = True
            return True

    def release(self):
        """The program has ended: let go of the job. What it left running on purpose keeps running, unless the job was
        killed (then closing it also ends anything that was being started at that very moment)."""
        with self._lock:
            if self._handle is None:
                return
            if not self._killed:
                self._limit(0)
            _kernel.CloseHandle(self._handle)
            self._handle = None


# ---------- starting a program inside its job ----------
# The program must be in the job from its first moment. Putting it there after the start leaves a gap: an app that is ended
# by force in it leaves the program behind (for ever, if it was started paused). Windows can do both in one step, but
# Python's ``Popen`` has no option for that, so its one call to Windows is made here.

_JOB_LIST, _HANDLE_LIST = 0x0002000D, 0x00020002        # PROC_THREAD_ATTRIBUTE_...
_EXTENDED_STARTUP, _UNICODE_ENVIRONMENT, _USE_HANDLES = 0x00080000, 0x00000400, 0x00000100


class _StartupInfo(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('lpReserved', wintypes.LPWSTR), ('lpDesktop', wintypes.LPWSTR),
                ('lpTitle', wintypes.LPWSTR), ('position', wintypes.DWORD * 7), ('dwFlags', wintypes.DWORD),
                ('wShowWindow', wintypes.WORD), ('cbReserved2', wintypes.WORD), ('lpReserved2', ctypes.c_void_p),
                ('handles', wintypes.HANDLE * 3), ('lpAttributeList', ctypes.c_void_p)]


class _ProcessInfo(ctypes.Structure):
    _fields_ = [('hProcess', wintypes.HANDLE), ('hThread', wintypes.HANDLE), ('dwProcessId', wintypes.DWORD),
                ('dwThreadId', wintypes.DWORD)]


def _failed() -> OSError:
    return ctypes.WinError(ctypes.get_last_error())


def _create(command: str, cwd, env, flags: int, pipes: list[int], job: int) -> _ProcessInfo:
    size = ctypes.c_size_t()
    _kernel.InitializeProcThreadAttributeList(None, 2, 0, ctypes.byref(size))
    attributes = ctypes.create_string_buffer(size.value)
    if not _kernel.InitializeProcThreadAttributeList(attributes, 2, 0, ctypes.byref(size)):
        raise _failed()
    try:
        jobs = (wintypes.HANDLE * 1)(job)
        inherited = (wintypes.HANDLE * len(set(pipes)))(*dict.fromkeys(pipes))      # these and no other open file
        for name, value in ((_JOB_LIST, jobs), (_HANDLE_LIST, inherited)):
            if not _kernel.UpdateProcThreadAttribute(attributes, 0, name, value, ctypes.sizeof(value), None, None):
                raise _failed()
        start = _StartupInfo(cb=ctypes.sizeof(_StartupInfo), dwFlags=_USE_HANDLES, handles=(wintypes.HANDLE * 3)(*pipes),
                             lpAttributeList=ctypes.addressof(attributes))
        block = None if env is None else ctypes.create_unicode_buffer(''.join(f'{k}={v}\0' for k, v in env.items()) + '\0')
        info = _ProcessInfo()
        if not _kernel.CreateProcessW(None, ctypes.create_unicode_buffer(command), None, None, True,
                                      flags | hidden.NO_WINDOW | _EXTENDED_STARTUP | _UNICODE_ENVIRONMENT, block, cwd,
                                      ctypes.byref(start), ctypes.byref(info)):
            raise _failed()
        return info
    finally:
        _kernel.DeleteProcThreadAttributeList(attributes)


class _InJob(subprocess.Popen):
    """``Popen`` with its input and output on pipes, in ``job`` from its first moment."""

    def __init__(self, args, job: Job, **options):
        self.job = job
        super().__init__(args, **options)

    def _execute_child(self, args, executable, preexec_fn, close_fds, pass_fds, cwd, env, startupinfo, creationflags, shell,
                       p2cread, p2cwrite, c2pread, c2pwrite, errread, errwrite, *unused):
        command = subprocess.list2cmdline(args)
        sys.audit('subprocess.Popen', executable, command, cwd, env)
        try:
            info = _create(command, None if cwd is None else os.fspath(cwd), env, creationflags,
                           [int(p2cread), int(c2pwrite), int(errwrite)], self.job._handle)
            self._child_created = True
            self._handle = subprocess.Handle(info.hProcess)
            self.pid = info.dwProcessId
            _kernel.CloseHandle(info.hThread)
        finally:
            self._close_pipe_fds(p2cread, p2cwrite, c2pread, c2pwrite, errread, errwrite)


def popen(args: list[str], *, flags: int = 0, **options) -> subprocess.Popen | None:
    """Start a program without a window, in a job of its own (``process.job``): it and everything it starts can be ended at
    once, and end with the app. ``stdin``, ``stdout`` and ``stderr`` must be given. None: Windows gives no job, start it
    the plain way (that also gives the error when it is the program that cannot be started)."""
    job = Job.new()
    if job is None:
        return None
    try:
        return _InJob(args, job, creationflags=flags, **options)
    except OSError:
        job.release()
        return None
    except BaseException:
        job.release()
        raise
