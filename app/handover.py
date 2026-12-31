"""Hand files to the copy of the app that is already running, before Qt is loaded.

Explorer starts one copy of the app per opened file. Each copy only has to pass its file to the running copy and quit,
so this module does that with Python's own socket (macOS) or named pipe (Windows), the same channel ``QLocalServer``
listens on in ``app.single``. Loading Qt for it took most of each copy's ~0.18 s on the Mac.

In the packaged Windows program ``first`` runs before anything else (``packager/hooks/first_hand_over.py``): even PyInstaller's
own preparations load Qt. So nothing slow is imported at the top here, in ``app.focus`` or in ``core.system`` (json, re, getpass,
pathlib, socket and logging together took longer than the hand-over itself).

``send`` answers True only when the running copy has the files. Anything else (nobody running, a crashed copy's
leftover socket, a busy pipe, an unusual temp folder) answers False and ``app.main`` falls back to ``single.claim``,
the Qt way that also takes the lock and starts listening. Nothing is sent twice: once the message is written, the
answer is True, even if the running copy is slow to say "ok".

Windows, many files at once while no copy runs: the first copy marks that it is starting (``_starts_first``), and the others wait for it
here, without Qt, instead of all loading it.
"""
from __future__ import annotations

import os
import sys
import time

from core import identity, system
from . import focus

NAME_ENV = identity.ENV_INSTANCE          # another name for the socket (tests, a test copy of the app)
QUEUE = '--queue'                         # on the command line: the files after it only join the Player's queue
TO = '--to'                               # ... and '--to trim': they go to that page
CONNECT_S = 1.0                           # reaching the running copy
BUSY_S = 10.0                             # ... while it is there but many others hand their files over too (Windows)
REPLY_S = 3.0                             # waiting for its "ok" (it has the files)
START_S = 10.0                            # waiting for a copy that is just starting

_starting = None                          # Windows: the mark that this copy is starting
older = None                              # another copy of the app that runs, when it is older than this one (``app.moving.meet``)


def server_name() -> str:
    """The socket's name: one per user (and per test, through ``NAME_ENV``)."""
    name = os.environ.get(NAME_ENV) or f'{identity.APP_ID}-{_user()}'
    return ''.join(c if c.isascii() and (c.isalnum() or c in '_.-') else '_' for c in name)


def _user() -> str:
    """``getpass.getuser()``, which reads the same variables in this order, without its slow import."""
    for variable in ('LOGNAME', 'USER', 'LNAME', 'USERNAME'):
        if os.environ.get(variable):
            return os.environ[variable]
    import getpass
    return getpass.getuser()


def files_in(args) -> list[str]:
    """What the command line asks to open, in full: the running copy has another folder. Files for one page (``TO``) also when they are not
    there any more: the window says so."""
    if TO in args:
        after = args.index(TO) + 1
        return [os.path.abspath(arg) for arg in (*args[:after], *args[after + 1:]) if arg and not arg.startswith('--')]
    return [os.path.abspath(arg) for arg in args if os.path.exists(arg)]


def page_in(args) -> str:
    """The id of the page the files are for; '' when the command line names none, '?' when the name was left out."""
    if TO not in args:
        return ''
    after = args[args.index(TO) + 1:]
    return after[0] if after and after[0] else '?'


def message(paths, queue: bool = False, leave: bool = False, page: str = '') -> bytes:
    """One JSON line: the files and when this copy started (``Incoming`` uses it to keep a selection together).
    ``queue``: they only join the end of the queue. ``page``: they are for this page. ``leave``: the running copy is asked to close. A packaged
    copy that was started without files says which one it is."""
    try:
        from _json import encode_basestring_ascii as quoted         # what json itself writes text with, without the rest of json and re
    except ImportError:
        from json import dumps as quoted
    files = ', '.join(quoted(str(path)) for path in paths)
    more = ', "queue": true' if queue else ', "leave": true' if leave else ''
    if page:
        more += f', "to": {quoted(page)}'
    if not files and not more and getattr(sys, 'frozen', False):
        more = f', "from": {quoted(sys.executable)}'
    return f'{{"files": [{files}], "started": {system.process_started()!r}{more}}}\n'.encode()


def socket_path(name: str) -> str | None:
    """Where ``QLocalServer.listen(name)`` puts its socket on a Mac or Linux: Qt's temp folder + the name. Qt uses
    ``TMPDIR``; without it a Mac asks the system for the folder, which Python cannot, so None (the Qt way is used)."""
    folder = os.environ.get('TMPDIR') or (None if system.IS_MAC else '/tmp')
    return os.path.join(folder, name) if folder else None


def first(args) -> bool:
    """The whole hand-over for a command line. True: the running copy has the files, quit now. False: start normally. The packaged Windows
    program asks this as its very first step, and ``app.main`` once more: another copy may have started listening by then."""
    files, queue, page = files_in(args), QUEUE in args, page_in(args)
    if not files and not queue and not page and _older_one_runs(args):
        return False                                    # ``app.main`` asks what to do about it
    if send(files, queue=queue, page=page):
        return True
    if not system.IS_WINDOWS or _starts_first():
        return False
    end = time.monotonic() + START_S
    while time.monotonic() < end:                       # another copy is just starting, for the same selection perhaps
        time.sleep(0.02)
        if send(files, queue=queue, page=page):
            return True
        if _starts_first():                             # it gave up, or cannot listen
            return False
    return False


def _older_one_runs(args) -> bool:
    """Only for the packaged app, started by hand: a file that is opened goes to the copy that runs, whatever its version."""
    global older
    if not getattr(sys, 'frozen', False) or '--background' in args:
        return False
    try:
        from core import __version__

        from .moving import meet
        older = meet.older_one(__version__)
    except Exception:                                   # it only costs the question
        older = None
    return older is not None


def _starts_first() -> bool:
    """Windows: mark that this copy is starting. False: another one is, and has not said yet that it listens (``listening``)."""
    global _starting
    if _starting is not None:
        return True
    try:
        import _winapi
        name = rf'Local\{server_name()}-starting'
        if there := _winapi.OpenMutexW(0x00100000, False, name):        # SYNCHRONIZE; None: there is none
            _winapi.CloseHandle(there)
            return False
        _starting = _winapi.CreateMutexW(0, False, name) or None
        if _winapi.GetLastError() == 183:               # ERROR_ALREADY_EXISTS: another one was quicker by a hair
            listening()
            return False
    except (ImportError, AttributeError, OSError):
        return True                                     # no mark then: it only saves work
    return True


def listening():
    """This copy listens now (or never will): the others need not wait any more. Ending the program does the same."""
    global _starting
    if _starting is not None:
        import _winapi
        _winapi.CloseHandle(_starting)
        _starting = None


def ask_to_leave(name: str | None = None) -> str:
    """Ask the running copy to close. Its answer: 'ok', 'busy' (it is making something), or '' (none). A copy that hangs takes nothing from the pipe, and
    writing would wait for it for ever: so beside this thread."""
    import threading
    said = []
    asks = threading.Thread(target=lambda: said.append(_ask_to_leave(name or server_name())), name='ask-to-leave', daemon=True)
    asks.start()
    asks.join(CONNECT_S + REPLY_S)
    return said[0] if said else ''


def _ask_to_leave(name: str) -> str:
    data = message([], leave=True)
    try:
        if system.IS_WINDOWS:
            import _winapi
            handle = _open_pipe(rf'\\.\pipe\{name}')
            if handle is None:
                return ''
            try:
                _winapi.WriteFile(handle, data)
                return _winapi.ReadFile(handle, 16)[0].decode().strip()
            finally:
                _winapi.CloseHandle(handle)
        import socket
        path = socket_path(name)
        if path is None:
            return ''
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(REPLY_S)
            connection.connect(path)
            connection.sendall(data)
            return connection.recv(16).decode().strip()
    except (OSError, ValueError):
        return ''


def send(paths, name: str | None = None, queue: bool = False, page: str = '') -> bool:
    """Give the running copy ``paths`` (an empty list brings its window forward). True: it has them, quit now."""
    name = name or server_name()
    data = message(paths, queue, page=page)
    if not queue:
        focus.allow_foreground()             # this copy was just started by a click: the running one may take the front
    if system.IS_WINDOWS:
        return _send_pipe(rf'\\.\pipe\{name}', data)
    path = socket_path(name)
    return path is not None and _send_unix(path, data)


def _send_unix(path: str, data: bytes) -> bool:
    import socket
    if not hasattr(socket, 'AF_UNIX'):
        return False
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(CONNECT_S)
        try:
            connection.connect(path)
            connection.sendall(data)
        except OSError:                      # nobody listens (not running, or a crashed copy's socket), too slow
            return False
        try:
            connection.settimeout(REPLY_S)
            connection.recv(16)              # its "ok"; the files are read even without it
        except OSError:
            pass
        return True


def _open_pipe(pipe: str):
    """None: no running copy. While many copies come at once, each waits for its turn."""
    import _winapi                           # what Python's own multiprocessing uses for named pipes
    end = time.monotonic() + BUSY_S
    while True:
        try:
            return _winapi.CreateFile(pipe, _winapi.GENERIC_READ | _winapi.GENERIC_WRITE, 0, _winapi.NULL, _winapi.OPEN_EXISTING, 0,
                                      _winapi.NULL)
        except OSError as error:
            if getattr(error, 'winerror', None) != _winapi.ERROR_PIPE_BUSY or time.monotonic() > end:
                return None
        try:
            _winapi.WaitNamedPipe(pipe, int(CONNECT_S * 1000))
        except OSError:
            pass                             # nothing became free in that time: look again


def _send_pipe(pipe: str, data: bytes) -> bool:
    try:
        import _winapi
    except ImportError:
        return False
    handle = _open_pipe(pipe)
    if handle is None:
        return False
    try:
        try:
            written, _ = _winapi.WriteFile(handle, data)
        except OSError:
            return False
        if written != len(data):
            return False
        end = time.monotonic() + REPLY_S
        while time.monotonic() < end:        # wait for its "ok" without a read that could hang
            try:
                if _winapi.PeekNamedPipe(handle, 0)[0]:
                    break
            except OSError:
                break
            time.sleep(0.001)                # it usually answers within a few milliseconds
        return True
    finally:
        _winapi.CloseHandle(handle)
