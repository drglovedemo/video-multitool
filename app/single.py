"""One running copy of the app, and the files the computer asks it to open.

When Explorer opens several selected files with Video Multitool it starts the app once per file, all at the same time;
Finder may also start it, or send files to the copy already running. So:

- ``claim(paths)`` runs as the app starts. Under a lock file (copies starting together take turns), it tries to hand the
  files to a copy that is already running, through a local socket (a Unix socket on a Mac, a named pipe on Windows; Qt's
  ``QLocalSocket``). If that works, this copy quits. Otherwise this copy listens on that socket and becomes the running
  one. With no files, a second start only brings the running window forward.
- ``Incoming`` gathers what arrives (the command line, other copies, the Mac's open-file events). The first file of a
  selection is handed on at once so it shows without delay; the rest of the selection follows in a sensible order (by
  folder, then by name, with numbers in number order) and joins it. Files that are only to join the queue (``--queue``, one copy per file
  too) or are for one page (``--to trim``) are gathered in the same way and handed on once.

A copy first tries ``handover.send``, the same message through Python's own socket or pipe, before Qt is even
loaded (about 0.13 s faster on the Mac). ``claim`` is the fallback and the way the first copy starts listening.
"""
from __future__ import annotations

import json
import os
import time
import weakref

from PySide6.QtCore import QDir, QEvent, QLockFile, QObject, QTimer, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from core import system
from core.folders import natural_key

from . import focus, handover
from .handover import NAME_ENV, server_name  # noqa: F401  (the socket's name; also used before Qt loads)

BATCH_MS = 500                  # the rest of a selection: gathered until nothing new has come for this long
GAP_S = 0.8                     # a copy that started within this of the copies already in a selection belongs to it
CONNECT_MS = 1000               # waiting for the running copy to answer the socket
LOCK_MS = 10000                 # waiting for the other copies starting at the same moment


def in_order(paths) -> list[str]:
    """The paths without repeats, in a sensible order (see ``natural_key``)."""
    return sorted(dict.fromkeys(str(p) for p in paths), key=natural_key)


def weakly(method):
    """A handler that calls ``method`` while its object exists, without keeping that object alive.

    A finished connection's handlers used to hold the last reference to ``Incoming``. Deleting the connection
    (``deleteLater``) then freed ``Incoming``, which deleted its server, which deleted the same connection a second
    time, in the middle of its first deletion: a crash."""
    owner, function = weakref.ref(method.__self__), method.__func__

    def call(*args):
        target = owner()
        if target is not None:
            function(target, *args)
    return call


def send(name: str, paths, queue: bool = False, page: str = '') -> bool:
    """Give the running copy our files and process start time. Return True on handover."""
    if not queue:
        focus.allow_foreground()                 # see app.focus: lets the running copy take the front
    socket = QLocalSocket()
    socket.connectToServer(name)
    if not socket.waitForConnected(CONNECT_MS):
        return False
    socket.write(handover.message(paths, queue, page=page))
    socket.flush()
    written = socket.waitForBytesWritten(CONNECT_MS) or socket.bytesToWrite() == 0
    if written:
        socket.waitForReadyRead(3000)            # its "ok": it has the files (they would be read anyway)
    socket.disconnectFromServer()
    return written


def watch_file_open(app, incoming: 'Incoming') -> bool:
    """Let ``incoming`` receive the Mac's "open these files" events (Finder, Open with, a file dropped on the Dock).
    Only a Mac sends them, and only an application-wide filter can catch them, which sees every event of every
    widget; so it is installed on a Mac only (on Windows it put ~17,500 events through Python while the
    window was built, ~150 ms, and every paint and mouse move after). Windows hands files over on the command line
    and through ``claim``/``handover``. Returns whether it was installed."""
    if not system.IS_MAC:
        return False
    app.installEventFilter(incoming)
    return True


def claim(paths, name: str | None = None, queue: bool = False, page: str = '') -> tuple[bool, QLocalServer | None]:
    """``(True, None)``: a running copy took ``paths``; this copy should quit. ``(False, server)``: this copy is the
    running one now and ``server`` listens for the next ones (None if it could not listen: the app still works, only a
    second start opens a second window)."""
    name = name or server_name()
    lock = QLockFile(os.path.join(QDir.tempPath(), f'{name}.lock'))
    lock.setStaleLockTime(LOCK_MS)
    locked = lock.tryLock(LOCK_MS)
    try:
        if send(name, paths, queue, page):
            return True, None
        QLocalServer.removeServer(name)          # what a copy that crashed left behind (nobody answered)
        server = QLocalServer()
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        return False, (server if server.listen(name) else None)
    finally:
        if locked:
            lock.unlock()
        handover.listening()


class Incoming(QObject):
    """Gather files from argv, Finder and other copies, and hand them on as fast as possible.

    The first file(s) of a new selection are handed on at once as ``ready(paths, False)``, so the first one shows
    without waiting. Everything that belongs to the same selection and arrives later is gathered until nothing new has
    come for ``BATCH_MS`` and handed on in order as ``ready(paths, True)``: it joins the files already there.
    A file from another copy of the app belongs to the selection when that copy started within ``GAP_S`` of the
    copies already in it (Explorer starts one copy per file within a few milliseconds of each other, however slowly each
    then runs). A copy started a second or two after, by another double-click, is a new selection. A file from Finder or
    the command line belongs to it when it arrives while the selection is still coming in. ``wake()`` brings the window
    forward when another copy starts without files. ``queued(paths)``: files that only join the end of the queue; they are gathered for
    ``BATCH_MS`` and never touch a selection that is being opened. ``coming(page)``, ``sent(page, paths)``: files for one page; the first is
    said at once, and they are handed on together when no more have come for ``BATCH_MS``: a page that opens one file must get the first of all.
    ``leave()``: see
    ``app.moving.meet``. With ``held=True`` nothing is handed on until ``release()`` (the window exists)."""
    ready = Signal(list, bool)
    queued = Signal(list)
    coming = Signal(str)
    sent = Signal(str, list)
    wake = Signal()
    leave = Signal()                        # another copy, a newer one, asks this one to close
    came = Signal(str)                      # another copy was started without files: its program

    def __init__(self, server: QLocalServer | None = None, parent=None, held: bool = False):
        super().__init__(parent)
        self._held = held
        self.may_leave = lambda: True       # the window says no while something is being made
        self._waiting: list[tuple[list[str], float | None]] = []    # what came while held
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(BATCH_MS)
        self._timer.timeout.connect(self._flush)
        self._queued: list[str] = []
        self._queue_timer = QTimer(self, singleShot=True, interval=BATCH_MS, timeout=self._flush_queued)
        self._for_pages: dict[str, list[str]] = {}
        self._pages_timer = QTimer(self, singleShot=True, interval=BATCH_MS, timeout=self._flush_pages)
        self._buffers: dict[int, bytes] = {}
        self._last_handed: float | None = None          # when the current selection was handed on
        self._selection_first: float | None = None      # when its first copy started (or when it arrived)
        self._selection_last: float | None = None       # when its latest copy started
        self._late: list[str] = []
        self.server = server
        if server is not None:
            server.setParent(self)
            server.newConnection.connect(self._accept)

    def stop_listening(self):
        """Take no more files or starts from other copies (Restart now, the new copy must become the running
        one instead of handing its start back to this one, which is closing)."""
        if self.server is not None:
            self.server.close()

    def release(self):
        """Hand on what arrived while held (as one selection, in order) and stop holding."""
        self._held = False
        waiting, self._waiting = self._waiting, []
        if waiting:
            started = [s for _, s in waiting if s is not None]
            self._begin([p for paths, _ in waiting for p in paths], min(started) if started else None)
        if self._queued:
            self._queue_timer.start()
        for page in list(self._for_pages):
            self.coming.emit(page)
            self._pages_timer.start()

    def add(self, paths, started: float | None = None, queue: bool = False):
        """``started``: when the copy of the app that sent them started (None: the command line or Finder). ``queue``: see ``queued``."""
        paths = [str(p) for p in paths]
        if not paths:
            return
        if queue:
            self._queued.extend(paths)
            if not self._held:
                self._queue_timer.start()        # restarted by each arrival
        elif self._held:
            self._waiting.append((paths, started))
        elif self._belongs(started):
            self._late.extend(paths)
            self._timer.start()                  # restarted by each arrival: the rest ends when they stop coming
        else:
            self._begin(paths, started)

    def add_for(self, page: str, paths):
        """Files for one page (``--to``)."""
        first = page not in self._for_pages
        self._for_pages.setdefault(page, []).extend(str(path) for path in paths)
        if not self._held:
            self._pages_timer.start()            # restarted by each arrival
            if first:
                self.coming.emit(page)

    def _belongs(self, started) -> bool:
        """Is a file arriving now part of the selection handed on last?"""
        if self._last_handed is None:
            return False
        if started is None:                      # Finder's events and the command line: only by when they arrive
            return self._timer.isActive()        # the selection is still coming in
        if self._selection_first - GAP_S <= started <= self._selection_last + GAP_S:
            self._selection_first = min(self._selection_first, started)
            self._selection_last = max(self._selection_last, started)
            return True
        return False

    def _begin(self, paths, started):
        """A new selection: hand it on now, then gather the rest of it for ``BATCH_MS``."""
        self._flush()                            # the rest of the previous selection first, if any is waiting
        self._last_handed = time.time()
        self._selection_first = self._selection_last = started if started is not None else self._last_handed
        self.ready.emit(in_order(paths), False)
        self._timer.start()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.FileOpen:
            file = event.file()
            if file:
                self.add([file])
                return True
        return False

    def _accept(self):
        read, closed = weakly(self._read), weakly(self._closed)      # never ``self`` itself: see ``weakly``
        while self.server.hasPendingConnections():
            connection = self.server.nextPendingConnection()
            self._buffers[id(connection)] = b''
            connection.readyRead.connect(lambda c=connection: read(c))
            connection.disconnected.connect(lambda c=connection: closed(c))
            if connection.bytesAvailable():
                self._read(connection)

    def _read(self, connection):
        data = self._buffers.get(id(connection), b'') + bytes(connection.readAll())
        if b'\n' not in data:
            self._buffers[id(connection)] = data
            return
        line = data.split(b'\n', 1)[0]
        self._buffers[id(connection)] = b''
        page = None
        try:
            message = json.loads(line.decode('utf-8'))
            files = message.get('files', [])
            files = [str(file) for file in files] if isinstance(files, list) else []
            started, queue = message.get('started'), message.get('queue') is True
            leave, program = message.get('leave') is True, message.get('from')
            if type(started) not in (int, float):
                started = None
            page = message.get('to')
        except (ValueError, AttributeError, UnicodeDecodeError):
            files, started, queue, leave, program = [], None, False, False, None
        busy = leave and not self.may_leave()
        connection.write(b'busy\n' if busy else b'ok\n')
        connection.flush()
        if page and isinstance(page, str):
            self.add_for(page, files)
        elif files:
            self.add(files, started, queue)
        elif leave:
            (self.wake if busy else self.leave).emit()
        elif not queue:
            self.wake.emit()
            if isinstance(program, str):
                self.came.emit(program)

    def _closed(self, connection):
        self._buffers.pop(id(connection), None)
        connection.deleteLater()

    def _flush(self):
        self._timer.stop()
        late, self._late = self._late, []
        if late:
            self.ready.emit(in_order(late), True)

    def _flush_queued(self):
        queued, self._queued = self._queued, []
        if queued:
            self.queued.emit(in_order(queued))

    def _flush_pages(self):
        pages, self._for_pages = self._for_pages, {}
        for page, paths in pages.items():
            self.sent.emit(page, in_order(paths))
