"""What macOS does with a copied app, and with the call for the standard app. Only on the rented Mac."""
import os, plistlib, subprocess, sys, time
from pathlib import Path
import pytest
from core import hidden, media, objc
pytestmark = pytest.mark.skipif(sys.platform != 'darwin' or not os.environ.get('GITHUB_ACTIONS'), reason='the rented Mac only')

NOTES = Path('/tmp/mac-trial.txt')

def print(*words):
    with open(NOTES, 'a') as out: out.write(' '.join(map(str, words))[:700] + '\n')

def sh(*a):
  try:
    d = hidden.run([str(x) for x in a], capture_output=True, text=True, timeout=6); return f'{d.returncode} {(d.stdout + d.stderr).strip()}'
  except subprocess.TimeoutExpired: return 'HANGS'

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
    log = tmp_path / 'log.txt'; home = Path.home() / 'Downloads' / 'trial'; home.mkdir(parents=True, exist_ok=True)
    for n, flags in enumerate(('00c3', '01c3', None, '0083')):
        d = home / f'f{n}'; d.mkdir(exist_ok=True); app = little_app(d, log)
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
    import ctypes, shutil
    from app import shortcut, fileassoc
    from app.openwith import mac
    made = shortcut.create_mac(tmp_path); app = Path('/Applications/Video Multitool.app'); shutil.copytree(made, app, symlinks=True)
    print('version', sh('sw_vers', '-productVersion'), 'sign', sh('codesign', '-s', '-', '--force', '--deep', app)); print('register', sh(*fileassoc.lsregister_command(app)))
    said = []
    def tell(name):
        def got(error): said.append((name, objc.text(objc.send(error, 'description')) if error else 'fine'))
        return got
    for e in ('.mp4', '.mkv', '.avi'):
        with objc.pool():
            objc.send(mac._workspace(), 'setDefaultApplicationAtURL:toOpenContentType:completionHandler:', objc.file_url(app), mac._type(e), objc.block(tell(e)))
    end = time.time() + 10
    while time.time() < end and len(said) < 3: time.sleep(.1)
    print('NSWorkspace', said, [mac.opens_with(e) for e in ('.mp4', '.mkv', '.avi')])
    with objc.pool():
        print('asks for a type with nobody', said)
    def look(name):
        shot = tmp_path / f'{name}.png'; print('shot', sh('screencapture', '-x', shot))
        if shot.exists():
            small = tmp_path / f'{name}.jpg'; sh('sips', '-Z', '640', '-s', 'format', 'jpeg', '-s', 'formatOptions', '20', shot, '--out', small)
            import base64; data = base64.b64encode(small.read_bytes()).decode()
            Path('/tmp/mac-pic.txt').write_text(data)
    time.sleep(2)
    import ctypes as c
    cg = c.CDLL('/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics'); cg.CGWindowListCopyWindowInfo.restype = c.c_void_p
    with objc.pool():
        listing = cg.CGWindowListCopyWindowInfo(1, 0)
        for i in range(objc.send(listing, 'count', gives=c.c_long)):
            one = objc.send(listing, 'objectAtIndex:', i)
            print('WINDOW', *(objc.text(objc.send(objc.send(one, 'objectForKey:', objc.string(k)), 'description')).replace(chr(10), ' ') for k in ('kCGWindowOwnerName', 'kCGWindowName', 'kCGWindowLayer', 'kCGWindowBounds')))

def test_zz_say():
    import builtins
    time.sleep(1); raise AssertionError('\n' + NOTES.read_text()[:6800])

