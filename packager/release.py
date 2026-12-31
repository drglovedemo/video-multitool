"""Publish the GitHub release of the version on ``main`` in one step (docs/packaging.md, "Publishing a release"). On a Windows PC:

    python packager/release.py <mac-run-id> [--target <commit>] [--notes <file>]

The Mac app comes from a green **Mac** run (GetMac) that ran all tests and then built the app. The Windows app is built here
(packager/windows_build.py), unless it already was from the same files. Both must be made of exactly the target's files (default:
``origin/main``); a branch's run counts when its files are the same. It zips the Windows folder with ``Video Multitool/`` at the top (what the
self-update expects), uses the CHANGELOG entries since the last published version as the notes (or the text in ``--notes``), publishes
``v.<version>`` (a normal, stable release) on the target and checks that the self-update finds it. Prints a few short lines; stops with a plain
message if anything is off. Needs ``gh`` signed in. Not part of the app.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import hidden  # noqa: E402
from core.identity import APP_NAME, FILE_NAME, REPOSITORY  # noqa: E402
from packager import recipe, windows_build  # noqa: E402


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


def published_versions() -> set[str]:
    """Every version GitHub has a release of (drafts are not published)."""
    listed = json.loads(run('gh', 'release', 'list', '--limit', '1000', '--json', 'tagName,isDraft', '-R', REPOSITORY, retries=4))
    return {release['tagName'].removeprefix('v.') for release in listed if not release['isDraft']}


def refusal(version: str, tagged: str, target: str, published: set[str]) -> str:
    """Why this version cannot be published ('' if it can). ``tagged``: the files (git tree) its tag stands on ('' without a tag);
    ``target``: the target's files; ``published``: the versions GitHub has a release of."""
    if version in published:
        return f'v.{version} is already released: raise the version first.'
    if tagged and tagged != target:                 # the tag of a merge may be on another commit with the same files
        return f'The tag v.{version} stands on other files than the target: raise the version first.'
    return ''


def notes(version: str, published: set[str] = frozenset(), text: str | None = None) -> str:
    """The version's CHANGELOG entry, and with their headings those of the versions before it that were never published."""
    text = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8') if text is None else text
    start = text.find(f'## v.{version} ')
    if start < 0:
        sys.exit(f'CHANGELOG.md has no entry for v.{version}.')
    body = text[text.index('\n', start) + 1:].split('\n---', 1)[0]
    for heading in re.finditer(r'^## v\.(\S+) ', body, re.MULTILINE):
        if heading[1] in published:
            body = body[:heading.start()]
            break
    return body.strip() + '\n'


def run_problem(info: dict) -> str:
    """Why this run's Mac app cannot be released ('' if it can): only one in which all tests passed and then the build."""
    if info['workflowName'] != 'Mac' or info['conclusion'] != 'success':
        return f'That is not a green Mac run ({info["workflowName"]}: {info["conclusion"] or "not finished"}).'
    steps = {step['name']: step['conclusion'] for job in info['jobs'] for step in job['steps']}
    if any(steps.get(name) != 'success' for name in ('Run all tests', 'Build and check')):
        return 'That run did not both test everything and build. Start one with: gh workflow run Mac --ref main'
    return ''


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


def windows_app(version: str, tree_: str) -> Path:
    """The Windows app made of these files: the one that is here, or a new one."""
    app = recipe.DIST / APP_NAME

    def problem() -> str:
        paper = json.loads(windows_build.PAPER.read_text('utf-8')) if windows_build.PAPER.is_file() else {}
        return windows_build.problem(paper, version, tree_, app)
    if problem():
        print('Building the Windows app…', flush=True)
        windows_build.main([])
        if left := problem():
            sys.exit(left)
    return app


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('run_id')
    parser.add_argument('--target', default='origin/main')
    parser.add_argument('--notes', type=Path, help='a file with the text of the release, in place of the CHANGELOG entries')
    args = parser.parse_args()
    from core import __version__ as version
    from app.update import releases
    own_notes = args.notes.read_text('utf-8').strip() + '\n' if args.notes else ''         # first: a wrong name is not found out at the end

    run('git', 'fetch', '-q', '--tags', 'origin', retries=4)
    target = run('git', 'rev-parse', args.target)
    tag, published = f'v.{version}', published_versions()
    if problem := refusal(version, tree(tag) if run('git', 'tag', '-l', tag) else '', tree(target), published):
        sys.exit(problem)
    info = json.loads(run('gh', 'run', 'view', args.run_id, '--json', 'workflowName,conclusion,headSha,jobs', retries=4))
    if problem := run_problem(info):
        sys.exit(problem)
    if tree(info['headSha']) != tree(target):
        sys.exit('That Mac app was made from different files than the target. Start one with: gh workflow run Mac --ref main')
    if tree('HEAD') != tree(target) or run('git', 'status', '--porcelain'):
        sys.exit("The files here are not the target's: the Windows app is built from them. Commit, and switch to main.")
    app = windows_app(version, tree(target))

    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        run('gh', 'run', 'download', args.run_id, '-n', f'{FILE_NAME}-Mac', '-D', str(work / 'mac'), retries=4)
        windows = work / f'{FILE_NAME}-{version}-windows.zip'
        mac = work / 'mac' / f'{FILE_NAME}-{version}-mac.zip'
        if not mac.is_file():
            sys.exit(f'The Mac download has no {mac.name}.')
        zip_windows(app, windows)
        (work / 'notes.md').write_bytes((own_notes or notes(version, published)).encode('utf-8'))
        run('gh', 'release', 'create', tag, '--target', target, '--title', f'{APP_NAME} {tag}',
            '--notes-file', str(work / 'notes.md'), str(windows), str(mac), retries=2)

    found = {system: releases.newest(listing(), '0.0.0', system) for system in ('windows', 'mac')}
    if any(r is None or r.version != version for r in found.values()):
        sys.exit(f'Published {tag}, but the self-update does not see it for both systems: check the release.')
    print(f'Released {tag} on {target[:7]} (Windows from this PC, Mac from run {args.run_id}); the self-update finds it on Windows and Mac.')


if __name__ == '__main__':
    main()
