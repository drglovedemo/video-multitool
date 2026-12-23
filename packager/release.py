"""Publish the GitHub release of the version on ``main`` in one step (docs/packaging.md, "Releases").

    python packager/release.py <build-run-id> [--target <commit>]

<build-run-id> is a green **Build apps** run whose files are exactly the target's (default: ``origin/main``): the
merge commit's own run, or the branch's run when ``main`` did not move (same files, so the same apps). It downloads
both apps (with retries), zips the Windows folder with ``Video Multitool/`` at the top (what the self-update expects),
uses the version's CHANGELOG entry as the notes, publishes ``v.<version>`` (a normal, stable release) on the target and
checks that the self-update finds it. Prints a few short lines; stops with a plain message if anything is off.
Needs ``gh`` signed in. Not part of the app.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import hidden  # noqa: E402
from core.identity import APP_NAME, FILE_NAME, REPOSITORY  # noqa: E402


def run(*args, retries: int = 1) -> str:
    for attempt in range(retries):
        done = hidden.run(args, cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        if done.returncode == 0:
            return done.stdout.strip()
        if attempt + 1 < retries:
            time.sleep(10)
    sys.exit(f'Failed: {" ".join(args[:4])}…\n{done.stderr.strip()[-600:]}')


def tree(commit: str) -> str:
    return run('git', 'rev-parse', f'{commit}^{{tree}}')


def listing() -> str:
    return run('gh', 'api', f'repos/{REPOSITORY}/releases?per_page=30', retries=4)


def released_tags() -> set[str]:
    return {release['tag_name'] for release in json.loads(listing())}


def notes(version: str) -> str:
    text = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')
    start = text.find(f'## v.{version} ')
    if start < 0:
        sys.exit(f'CHANGELOG.md has no entry for v.{version}.')
    body = text[text.index('\n', start) + 1:]
    return body.split('\n## ', 1)[0].split('\n---', 1)[0].strip() + '\n'


def zip_windows(folder: Path, out: Path) -> None:
    if not (folder / f'{APP_NAME}.exe').is_file():
        sys.exit(f'The Windows download has no {APP_NAME}.exe.')
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(folder.rglob('*')):
            if path.is_file():
                archive.write(path, f'{APP_NAME}/{path.relative_to(folder).as_posix()}')
    with zipfile.ZipFile(out) as archive:
        if archive.testzip() is not None or not all(n.startswith(f'{APP_NAME}/') for n in archive.namelist()):
            sys.exit('The Windows zip did not check out.')


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('run_id')
    parser.add_argument('--target', default='origin/main')
    args = parser.parse_args()
    from core import __version__ as version
    from app.update import releases

    run('git', 'fetch', '-q', '--tags', 'origin', retries=4)
    target = run('git', 'rev-parse', args.target)
    tag = f'v.{version}'
    if tag in released_tags():
        sys.exit(f'{tag} is already released: raise the version first.')
    if run('git', 'tag', '-l', tag) and tree(tag) != tree(target):      # tagged at the merge: the same files
        sys.exit(f'The tag {tag} stands on other files than the target: raise the version first.')
    info = json.loads(run('gh', 'run', 'view', args.run_id, '--json', 'workflowName,conclusion,headSha', retries=4))
    if info['workflowName'] != 'Build apps' or info['conclusion'] != 'success':
        sys.exit(f'Run {args.run_id} is not a green Build apps run ({info["workflowName"]}: {info["conclusion"]}).')
    if tree(info['headSha']) != tree(target):
        sys.exit('That build was made from different files than the target: wait for Build apps on the target.')

    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        run('gh', 'run', 'download', args.run_id, '-n', f'{FILE_NAME}-Windows', '-D', str(work / 'win'), retries=4)
        run('gh', 'run', 'download', args.run_id, '-n', f'{FILE_NAME}-Mac', '-D', str(work / 'mac'), retries=4)
        windows = work / f'{FILE_NAME}-{version}-windows.zip'
        mac = work / 'mac' / f'{FILE_NAME}-{version}-mac.zip'
        if not mac.is_file():
            sys.exit(f'The Mac download has no {mac.name}.')
        zip_windows(work / 'win', windows)
        (work / 'notes.md').write_bytes(notes(version).encode('utf-8'))
        run('gh', 'release', 'create', tag, '--target', target, '--title', f'{APP_NAME} {tag}',
            '--notes-file', str(work / 'notes.md'), str(windows), str(mac), retries=2)

    found = {system: releases.newest(listing(), '0.0.0', system) for system in ('windows', 'mac')}
    if any(r is None or r.version != version for r in found.values()):
        sys.exit(f'Published {tag}, but the self-update does not see it for both systems: check the release.')
    print(f'Released {tag} on {target[:7]} (build run {args.run_id}); the self-update finds it on Windows and Mac.')


if __name__ == '__main__':
    main()
