"""What macOS does with a copied app, and with the call for the standard app. Only on the rented Mac."""
import os, plistlib, subprocess, sys, time
from pathlib import Path
import pytest
from core import hidden, media, objc
pytestmark = pytest.mark.skipif(sys.platform != 'darwin' or not os.environ.get('GITHUB_ACTIONS'), reason='the rented Mac only')

def sh(*a):
    d = hidden.run([str(x) for x in a], capture_output=True, text=True, timeout=60); return f'{d.returncode} {(d.stdout + d.stderr).strip()}'

def little_app(folder, log, name='Trial', ident='local.trial.little'):
    app = folder / f'{name}.app'; macos = app / 'Contents' / 'MacOS'; macos.mkdir(parents=True)
    (folder / 'm.c').write_text('#include <stdio.h>\n#include <mach-o/dyld.h>\n#include <unistd.h>\nint main(int c,char**v){char p[4096];unsigned n=4096;_NSGetExecutablePath(p,&n);FILE*f=fopen("%s","a");fprintf(f,"%%s\\n",p);fclose(f);sleep(3);return 0;}' % log)
    print('cc', sh('cc', '-o', macos / 'main', folder / 'm.c'))
    (app / 'Contents' / 'Info.plist').write_bytes(plistlib.dumps({'CFBundleIdentifier': ident, 'CFBundleExecutable': 'main', 'CFBundleName': name, 'CFBundlePackageType': 'APPL', 'LSUIElement': True}))
    print('sign', sh('codesign', '-s', '-', '--force', '--deep', app)); return app

def seen(log, wait=8):
    end = time.time() + wait
    while time.time() < end:
        if log.exists() and log.read_text().strip(): break
        time.sleep(.2)
    got = log.read_text().strip() if log.exists() else 'NOTHING'; log.unlink(missing_ok=True); return got

def original(path):
    import ctypes
    sec, cf = objc.framework('Security'), objc.framework('CoreFoundation')
    with objc.pool():
        f = sec.SecTranslocateCreateOriginalPathForURL; f.restype = ctypes.c_void_p; f.argtypes = [ctypes.c_void_p] * 2
        return objc.path_of(f(objc.file_url(path), None))

def test_translocation(tmp_path):
    print(sh('sw_vers')); print(sh('id')); print(sh('ls', '-ldO', '/Applications')); print(sh('spctl', '--status'))
    log = tmp_path / 'log.txt'; home = Path.home() / 'Downloads' / 'trial'; home.mkdir(parents=True, exist_ok=True)
    for n, flags in enumerate(('0083', '00c3', '01c3', '0183', None)):
        d = home / f'f{n}'; d.mkdir(); app = little_app(d, log)
        if flags: print('xattr', sh('xattr', '-w', 'com.apple.quarantine', f'{flags};66000000;Safari;', app), sh('xattr', '-w', 'com.apple.quarantine', f'{flags};66000000;Safari;', app / 'Contents/MacOS/main'))
        try: print('open', flags, sh('open', '-g', app))
        except subprocess.TimeoutExpired: print('open hangs')
        ran = seen(log); print('RAN', flags, ran); print('after', sh('xattr', '-p', 'com.apple.quarantine', app))
        if '/AppTranslocation/' in ran:
            inner = Path(ran).parents[2]
            try: print('ORIGINAL', original(inner))
            except Exception as e: print('no original', e)
            print('inner attr', sh('xattr', '-p', 'com.apple.quarantine', inner))
        for where in ('/Applications', ):
            to = Path(where) / f'Trial{n}.app'
            src = Path(ran).parents[2] if '.app/' in ran else app
            print('ditto', sh('ditto', src, to), 'attr', sh('xattr', '-p', 'com.apple.quarantine', to)); print('verify', sh('codesign', '--verify', '--deep', '--strict', to))
            print('open copy', sh('open', '-g', to)); print('COPY RAN', flags, seen(log)); 
            print('exec copy'); subprocess.Popen([str(to / 'Contents/MacOS/main')]); print('EXEC RAN', flags, seen(log)); time.sleep(3)

def test_standard(tmp_path):
    from app import shortcut, fileassoc
    from app.openwith import mac
    from PySide6.QtGui import QGuiApplication
    app = shortcut.create_mac(tmp_path); print(sh(*fileassoc.lsregister_command(app)))
    types = sorted(media.VIDEO)
    for e in types:
        with objc.pool(): print(e, objc.text(objc.send(mac._type(e), 'identifier')), mac.opens_with(e))
    t = time.time(); before = mac.set_all(types, app); print('took', time.time() - t, len(before), before)
    for e in types: print(e, mac.opens_with(e))
    changed = {}
    for e, was in before.items():
        if was: mac.make_standard(e, was)
    time.sleep(3)
    for e in types: print('back', e, mac.opens_with(e))
    film = tmp_path / 'a.mp4'; film.write_bytes(b'x')
    assert 0
