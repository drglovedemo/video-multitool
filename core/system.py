"""Which computer the app runs on, and the few things that differ between Windows and macOS.

A second copy that only hands its files over loads this module and little else (app/handover.py), so nothing slow is imported at the top:
logging, secrets, shutil and pathlib come where they are used. ``tests/test_open_files.py`` keeps it so."""
from __future__ import annotations

import os
import sys
import time

TYPE_CHECKING = False
if TYPE_CHECKING:
    from pathlib import Path

_FIRST_IMPORTED = time.time()           # close to when this program started (core.system is imported first)

IS_WINDOWS = os.name == 'nt'
IS_MAC = sys.platform == 'darwin'

FILE_MANAGER = 'Finder' if IS_MAC else 'Explorer'     # the name shown on buttons and menus

# macOS's Launch Services tool: registers an app's document types so Finder offers it in "Open with".
LSREGISTER = ('/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/'
              'lsregister')

# Trusted web certificates that come with macOS. Python from python.org has none of its own until its
# "Install Certificates" step is run, so every https download would fail with CERTIFICATE_VERIFY_FAILED.
MAC_CERTIFICATES = '/etc/ssl/cert.pem'


def ssl_context():
    """A normal, fully checking https context. If this Python has no trusted certificates (python.org
    Python on a Mac), the ones macOS ships are used instead; certificates are always checked."""
    import ssl
    context = ssl.create_default_context()
    if IS_MAC and not context.cert_store_stats()['x509_ca'] and os.path.isfile(MAC_CERTIFICATES):
        context.load_verify_locations(cafile=MAC_CERTIFICATES)
    return context


# Programs installed with Homebrew or pip are not on the PATH of an app started from Finder.
MAC_PROGRAM_DIRS = ('/opt/homebrew/bin', '/opt/homebrew/sbin', '/usr/local/bin', '~/.local/bin')


def process_started() -> float:
    """When this program started (seconds since 1970). Windows: the process's creation time, so the copies Explorer
    starts for one selection of files all report nearly the same moment, however slowly each then runs.
    Elsewhere (a Mac opens a selection with one message, not copies): the time this module was first imported."""
    if IS_WINDOWS:
        try:
            import ctypes
            from ctypes import wintypes
            times = [wintypes.FILETIME() for _ in range(4)]
            kernel = ctypes.windll.kernel32
            kernel.GetCurrentProcess.restype = wintypes.HANDLE
            kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
            if kernel.GetProcessTimes(kernel.GetCurrentProcess(), *(ctypes.byref(t) for t in times)):
                created = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime     # 100 ns steps since 1601
                return created / 1e7 - 11644473600.0
        except (AttributeError, OSError):
            pass
    return _FIRST_IMPORTED


def app_data_dir(app_name: str) -> Path:
    """Where settings and logs live."""
    from pathlib import Path
    if IS_MAC:
        return Path.home() / 'Library' / 'Application Support' / app_name
    return Path(os.environ.get('APPDATA') or str(Path.home())) / app_name


def videos_dir() -> Path:
    """The system's folder for videos (not created here)."""
    from pathlib import Path
    return Path.home() / ('Movies' if IS_MAC else 'Videos')


def add_program_dirs() -> None:
    """On a Mac, add the usual program folders to PATH (for this app and the programs it starts).

    Without this, an app opened by double-click cannot find ffmpeg, because Finder starts apps with a minimal PATH.
    """
    if not IS_MAC:
        return
    current = os.environ.get('PATH', '').split(os.pathsep)
    wanted = [os.path.dirname(sys.executable)] + [os.path.expanduser(d) for d in MAC_PROGRAM_DIRS]
    missing = [d for d in wanted if d not in current and os.path.isdir(d)]
    if missing:
        os.environ['PATH'] = os.pathsep.join(current + missing)


def set_mac_app_name(name: str) -> None:
    """Show ``name`` in the Mac menu bar and Dock instead of "Python" (Python's own bundle name).

    Changes the app's name in memory only; nothing is written to disk. Failing only costs the name (it is logged).
    """
    if not IS_MAC:
        return
    try:
        import ctypes
        import ctypes.util
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library('objc'))
        ctypes.cdll.LoadLibrary('/System/Library/Frameworks/Foundation.framework/Foundation')
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        send = objc.objc_msgSend

        def call(target, selector, *args):
            send.restype = ctypes.c_void_p
            send.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_void_p] * len(args)
            return send(target, objc.sel_registerName(selector.encode()), *args)

        def string(text):
            return call(objc.objc_getClass(b'NSString'), 'stringWithUTF8String:', text.encode())

        bundle = call(objc.objc_getClass(b'NSBundle'), 'mainBundle')
        info = call(bundle, 'infoDictionary')
        if info:
            for key in ('CFBundleName', 'CFBundleDisplayName'):
                call(info, 'setObject:forKey:', string(name), string(key))
    except Exception as error:      # cosmetic only: the app runs fine under the name "Python", but say why
        import logging
        logging.getLogger(__name__).warning('Could not set the Mac menu-bar name to %r: %s', name, error)


def in_the_apps_folder(path) -> bool:
    """Is ``path`` the packaged app's own folder (or ``.app``), or inside it? An update replaces all of that."""
    if not getattr(sys, 'frozen', False):
        return False
    from pathlib import Path
    program = Path(sys.executable).resolve()
    own = next((folder for folder in program.parents if folder.suffix == '.app'), program.parent)
    path, own = (os.path.normcase(str(folder)) for folder in (path, own))
    return path == own or path.startswith(own + os.sep)


def end_program(code: int):
    """End this program at once, whatever its threads do. On Windows not ``os._exit``: that still lets every library say goodbye, and
    one that waits for a hanging thread (sound, graphics card) would keep the program in Task Manager for ever."""
    if IS_WINDOWS:
        import ctypes
        kernel = ctypes.WinDLL('kernel32')
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        kernel.TerminateProcess(kernel.GetCurrentProcess(), code & 0xFFFFFFFF)
    os._exit(code)


def temp_folder(prefix: str, parent) -> Path:
    """A new folder in ``parent`` with the same rights as every folder there. ``tempfile`` locks its folders to one user, and on
    Windows what is moved or linked out of them keeps that lock: other accounts could not open the result."""
    import secrets
    from pathlib import Path
    while True:
        path = Path(parent) / f'{prefix}{secrets.token_hex(4)}'
        try:
            os.mkdir(path)
        except FileExistsError:
            continue
        return path


def take_rights_of_folder(path):
    """Give a file that was moved here the rights every new file in its folder gets. Windows only: there a moved or linked file
    keeps those of the folder it was made in, so in a shared folder the others could not open it. Best effort."""
    if not IS_WINDOWS:
        return
    import ctypes
    file_object, rights, inherit_again = 1, 0x00000004, 0x20000000      # SE_FILE_OBJECT, DACL_, UNPROTECTED_DACL_SECURITY_INFORMATION
    nothing_of_its_own = ctypes.create_string_buffer(8)
    api = ctypes.WinDLL('advapi32')
    if api.InitializeAcl(nothing_of_its_own, 8, 2):                     # ACL_REVISION; what the folder hands down is added to it
        api.SetNamedSecurityInfoW(ctypes.c_wchar_p(str(path)), file_object, ctypes.c_uint32(rights | inherit_again), None, None,
                                  nothing_of_its_own, None)


def remove_folder(path):
    """Take a temporary folder of the app's own away, read-only files in it too. What another program holds open stays."""
    import shutil
    import stat

    def once_more(action, name, _error):
        try:
            os.chmod(name, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
            action(name)
        except OSError:
            pass
    shutil.rmtree(path, onexc=once_more)
