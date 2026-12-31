"""Hand files to the copy of the app that is already running, before Qt is loaded.

Explorer starts one copy of the app per opened file. Each copy only has to pass its file to the running copy and quit,
so this module does that with Python's own socket (macOS) or named pipe (Windows), the same channel ``QLocalServer``
listens on in ``app.single``. Loading Qt for it took most of each copy's ~0.18 s on the Mac.

In the packaged Windows program ``first`` runs before anything else (``packager/hooks/first_hand_over.py``): even PyInstaller's
own preparations load Qt. So nothing slow is imported at the top here, in ``app.focus`` or in ``core.system`` (json, re, getpass,
pathlib, socket and logging together took longer than the hand-over itself).

``send`` answers True only when the running copy has said that it has the files. Anything else (nobody running, a crashed copy's
leftover socket, an unusual temp folder) answers False and ``app.main`` falls back to ``single.claim``,
the Qt way that also takes the lock and starts listening. A copy that is open and says nothing is waited for, with the message on its way, so nothing is
sent twice; when it does not react at all, ``silent`` is that copy and ``app.main`` asks the person (``app/frozen``).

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
REPLY_S = 3.0                             # waiting for its "ok" (it has the files); then it is looked at more closely (``app/frozen/silent.py``)
START_S = 10.0                            # waiting for a copy that is just starting

NOT_CLOSED = '--not-closed'               # on the command line, from an update's helper: this program (its number) did not close for it

_starting = None                          # Windows: the mark that this copy is starting
_asking = None                            # ... and that it asks the person about a copy that does not answer
silent = None                             # that copy (``app.frozen.silent.Silent``)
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
    if NOT_CLOSED in args:
        after = args.index(NOT_CLOSED)
        args = [*args[:after], *args[after + 2:]]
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


def not_closed(args) -> int:
    """The number of the program that did not close for an update; 0: none."""
    after = args[args.index(NOT_CLOSED) + 1:] if NOT_CLOSED in args else []
    return int(after[0]) if after and after[0].isdecimal() and len(after[0]) < 11 else 0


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
    global silent
    if silent is not None:
        return False                                    # found by the first step already: ``app.main`` asks
    files, queue, page = files_in(args), QUEUE in args, page_in(args)
    if not files and not queue and not page and _older_one_runs(args):
        return False                                    # ``app.main`` asks what to do about it
    said = offer(files, queue=queue, page=page)
    if said is True:
        return True
    if said:                                            # open, and has said nothing for a while
        outcome = _wait_for(said)
        if outcome == 'answered':
            return True
        if outcome == 'ask':
            silent = said
            return False
    if not system.IS_WINDOWS or _starts_first():
        return False
    end = time.monotonic() + START_S
    while time.monotonic() < end:                       # another copy is just starting, for the same selection perhaps
        time.sleep(0.02)
        if send(files, queue=queue, page=page):
            return True
        if silent is not None or _starts_first():       # it gave up, or cannot listen
            return False
    return False


def _wait_for(other) -> str:
    """'answered', 'ended' (this copy starts), or 'ask': it does not react, and this is the start that asks. Explorer starts a copy for each chosen file: one
    of them asks, and the others wait here, without Qt, for what comes of it."""
    outcome = other.wait()
    if outcome != 'frozen':
        return outcome
    while not _asks_first():
        time.sleep(0.1)
        if _given_up():                                 # the one that asked could not end it, and has said so: once is enough
            return 'answered'
        if other.answered():
            return 'answered'
        if other.ended():
            return 'ended'
    _starts_first()                                     # the others then wait for this one
    return 'ask'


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


def _mark(what: str):
    """Windows: put up a mark that others can see, until it is closed or this program ends. None: somebody else's stands there."""
    import _winapi
    name = rf'Local\{server_name()}-{what}'
    if there := _winapi.OpenMutexW(0x00100000, False, name):        # SYNCHRONIZE; None: there is none
        _winapi.CloseHandle(there)
        return None
    made = _winapi.CreateMutexW(0, False, name) or None
    if made and _winapi.GetLastError() == 183:          # ERROR_ALREADY_EXISTS: another one was quicker by a hair
        _winapi.CloseHandle(made)
        return None
    return made


def _starts_first() -> bool:
    """Windows: mark that this copy is starting. False: another one is, and has not said yet that it listens (``listening``)."""
    global _starting
    if _starting is None:
        try:
            _starting = _mark('starting')
        except (ImportError, AttributeError, OSError):
            return True                                 # no mark then: it only saves work
    return _starting is not None


def _asks_first() -> bool:
    """Windows: mark that this copy asks the person. False: another one does."""
    global _asking
    if _asking is None:
        try:
            _asking = _mark('asking')
        except (ImportError, AttributeError, OSError):
            return True
    return _asking is not None


def give_up():
    """Windows: the copy that does not react could not be ended. The other starts that wait for it end too, without asking again."""
    try:
        mark = _mark('given-up')
    except (ImportError, AttributeError, OSError):
        return
    time.sleep(1)
    if mark is not None:
        import _winapi
        _winapi.CloseHandle(mark)


def _given_up() -> bool:
    try:
        import _winapi
        there = _winapi.OpenMutexW(0x00100000, False, rf'Local\{server_name()}-given-up')
    except (ImportError, AttributeError, OSError):
        return False
    if there:
        _winapi.CloseHandle(there)
    return bool(there)


def listening():
    """This copy listens now (or never will): the others need not wait any more. Ending the program does the same."""
    global _starting, _asking
    for mark in (_starting, _asking):
        if mark is not None:
            import _winapi
            _winapi.CloseHandle(mark)
    _starting = _asking = None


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
            if handle is None or handle is BUSY:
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
    """Give the running copy ``paths`` (an empty list brings its window forward). True: it has them, quit now. False: nobody has them; when that is
    because the open copy does not react, ``silent`` is that one."""
    global silent
    said = offer(paths, name, queue, page)
    if isinstance(said, bool):
        return said
    outcome = said.wait()
    if outcome == 'frozen':
        silent = said
    return outcome == 'answered'


def offer(paths, name: str | None = None, queue: bool = False, page: str = ''):
    """True: the running copy has them. False: there is none. Else the copy that is open and has not answered within ``REPLY_S`` (``Silent``): the message
    is still on its way to it."""
    name = name or server_name()
    data = message(paths, queue, page=page)
    if not queue:
        focus.allow_foreground()             # this copy was just started by a click: the running one may take the front
    if system.IS_WINDOWS:
        return _offer_pipe(rf'\\.\pipe\{name}', data)
    path = socket_path(name)
    return path is not None and _offer_unix(path, data)


def _offer_unix(path: str, data: bytes):
    import socket
    if not hasattr(socket, 'AF_UNIX'):
        return False
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.settimeout(CONNECT_S)
    begun = time.monotonic()
    try:
        connection.connect(path)
        connection.sendall(data)
    except OSError:                          # nobody listens (not running, or a crashed copy's socket), too slow
        connection.close()
        return False
    try:
        connection.settimeout(REPLY_S)
        said = connection.recv(16)           # its "ok"; nothing: it closed the line without having read
    except TimeoutError:
        from .frozen.silent import Silent
        from .moving.meet import peer
        connection.setblocking(False)

        class Line:
            gone = False

            def server(self) -> int:
                return peer(connection)

        line = Line()

        def answered() -> bool:
            try:
                found = connection.recv(16)
            except BlockingIOError:
                return False
            except OSError:
                found = b''
            line.gone = not found
            return bool(found)
        return Silent(peer(connection), answered, begun, line)
    except OSError:
        said = b''
    connection.close()
    return bool(said)


BUSY = object()                              # there is a copy, and all its lines are taken


def _open_pipe(pipe: str, flags: int = 0, patience: float | None = None):
    """None: no running copy. While many copies come at once, each waits for its turn; ``BUSY`` when none came."""
    import _winapi                           # what Python's own multiprocessing uses for named pipes
    end = time.monotonic() + (BUSY_S if patience is None else patience)
    while True:
        try:
            return _winapi.CreateFile(pipe, _winapi.GENERIC_READ | _winapi.GENERIC_WRITE, 0, _winapi.NULL, _winapi.OPEN_EXISTING, flags,
                                      _winapi.NULL)
        except OSError as error:
            if getattr(error, 'winerror', None) != _winapi.ERROR_PIPE_BUSY:
                return None
            if time.monotonic() >= end:
                return BUSY
        try:
            _winapi.WaitNamedPipe(pipe, int(CONNECT_S * 1000))
        except OSError:
            pass                             # nothing became free in that time: look again


class _Message:
    """One message through the running copy's pipe. The pipe has no room of its own: writing ends only when the copy reads. So it is written beside the
    program (``OVERLAPPED``), and nothing here ever waits for longer than it wants to."""
    OVERLAPPED = 0x40000000

    def __init__(self, pipe: str, data: bytes):
        self.pipe, self.data, self.handle, self.writing = pipe, data, None, None
        self.gone = False                    # nobody listens there any more

    def begin(self, patience: float | None = None):
        """True: it is on its way. None: there is no running copy. ``BUSY``: see ``_open_pipe``."""
        import _winapi
        handle = _open_pipe(self.pipe, self.OVERLAPPED, patience)
        if handle is None or handle is BUSY:
            return handle
        self.handle = handle
        try:
            self.writing, _ = _winapi.WriteFile(handle, self.data, True)
        except OSError:                      # it closed at this very moment
            self.close()
            return None
        return True

    def answered(self) -> bool:
        """It says "ok" once it has the files. True as well when it took them all and closed the line."""
        import _winapi
        if self.handle is None:
            begun = self.begin(0)
            self.gone = begun is None
            if begun is not True:
                return False
        try:
            return bool(_winapi.PeekNamedPipe(self.handle, 0)[0])
        except OSError:                      # the line is closed
            try:
                if self.writing.GetOverlappedResult(False) == (len(self.data), 0):
                    return True
            except OSError:
                pass
            self.close()                     # and nobody had read it: once more, or it listens no longer (``gone``)
            return False

    def server(self) -> int:
        """The number of the program at the other end; 0: not known."""
        if self.handle is None:
            return 0
        import ctypes
        pid = ctypes.c_ulong()
        ctypes.WinDLL('kernel32').GetNamedPipeServerProcessId(ctypes.c_void_p(self.handle), ctypes.byref(pid))
        return pid.value

    def close(self):
        import _winapi
        if self.handle is not None:
            _winapi.CloseHandle(self.handle)
        self.handle = None


def _offer_pipe(pipe: str, data: bytes):
    try:
        import _winapi  # noqa: F401
    except ImportError:
        return False
    given, begun = _Message(pipe, data), time.monotonic()
    if given.begin() is None:
        return False
    end = time.monotonic() + REPLY_S
    while time.monotonic() < end:
        if given.answered():                 # it usually answers within a few milliseconds
            given.close()
            return True
        time.sleep(0.001)
    from .frozen.silent import Silent
    return Silent(given.server(), given.answered, begun, given)
