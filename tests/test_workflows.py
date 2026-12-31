"""Nothing of this project runs on GitHub's own machines, and nothing runs by itself: only the rented Mac, when somebody asks."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / '.github' / 'workflows'
MACHINE = 'getmac'


def keys(text: str, name: str) -> list[str]:
    """The values of ``name:`` anywhere in a workflow, without comments."""
    return [value.split(' #')[0].strip() for value in re.findall(rf'^[ \-]*{name}:(.*)$', text, re.MULTILINE)]


def triggers(text: str) -> list[str]:
    """What starts a workflow: the words after ``on:`` on its line, or the keys one step below it."""
    found = re.search(r'^(?:on|"on"|\'on\'):(.*)\n((?:[ ]+.*\n|\s*\n|#.*\n)*)', text + '\n', re.MULTILINE)
    if found is None:
        return []
    below = [line.split('#')[0].rstrip() for line in found[2].splitlines()]
    below = [line for line in below if line.strip()]
    depth = min((len(line) - len(line.lstrip()) for line in below), default=0)
    names = [line.strip(' -').split(':')[0] for line in below if len(line) - len(line.lstrip()) == depth]
    return re.findall(r'\w+', found[1].split('#')[0]) + names


def problems(text: str) -> list[str]:
    found = [f'runs on {machine or "a list"}' for machine in keys(text, 'runs-on') if machine != MACHINE]
    if triggers(text) != ['workflow_dispatch']:
        found.append(f'is started by {triggers(text)}')
    if not keys(text, 'runs-on') or keys(text, 'uses') and any('.yml' in used for used in keys(text, 'uses')):
        found.append('starts another workflow, or no job that says where it runs')
    if not re.search(r'^permissions:\n  contents: read\n(?! )', text, re.MULTILINE) or len(keys(text, 'permissions')) != 1:
        found.append('may do more than read the code')
    return found


def test_every_workflow_waits_to_be_asked_and_runs_on_the_rented_mac():
    files = [path for path in FOLDER.iterdir() if path.is_file()]
    assert [path.name for path in files] == ['mac.yml']
    for path in files:
        assert problems(path.read_text('utf-8')) == [], path.name


GOOD = 'on:\n  workflow_dispatch:\npermissions:\n  contents: read\njobs:\n  a:\n    runs-on: getmac\n'


@pytest.mark.parametrize('old, new', [
    ('getmac', 'macos-latest'), ('getmac', 'windows-latest'), ('getmac', '[self-hosted, getmac]'), ('getmac', '${{ matrix.os }}'),
    ('getmac', '\n      - ubuntu-latest'), ('  workflow_dispatch:\n', '  workflow_dispatch:\n  push:\n'),
    ('  workflow_dispatch:\n', '  schedule:\n    - cron: "0 0 * * *"\n'), ('on:\n  workflow_dispatch:', 'on: [push, workflow_dispatch]'),
    ('on:\n  workflow_dispatch:', 'on: pull_request'), ('contents: read', 'contents: write'), ('contents: read', 'contents: read\n  packages: write'),
    ('runs-on: getmac', 'uses: ./.github/workflows/other.yml'), ('getmac\n', 'getmac\n  b:\n    runs-on: ubuntu-latest\n')])
def test_the_check_finds(old, new):
    assert problems(GOOD) == []
    assert problems(GOOD.replace(old, new))


def test_the_mac_workflow_keeps_what_others_rely_on():
    text = (FOLDER / 'mac.yml').read_text('utf-8')
    for step in ('Run all tests', 'Build and check'):                   # packager/release.py reads these names
        assert f'- name: {step}\n' in text
    assert 'name: Video-Multitool-Mac\n' in text and keys(text, 'cancel-in-progress') == ['false'] and keys(text, 'timeout-minutes')
    # a run of chosen tests must never pass for a run of all of them
    assert re.search(r"- name: Run all tests\n +if: .*&& inputs\.only == ''\n", text)
    assert text.index('python packager/whisper_mac.py') < text.index('python packager/build.py')


def test_what_somebody_types_never_becomes_part_of_a_command():
    lines = (FOLDER / 'mac.yml').read_text('utf-8').splitlines()
    assert [line.split('#')[0].strip() for line in lines if '${{ inputs.only }}' in line] == ['TESTS_ONLY: ${{ inputs.only }}']
    inside = 0
    for line in lines:
        depth = len(line) - len(line.lstrip())
        if re.match(r' +(- )?run:', line):
            inside = depth
            assert '${{' not in line
        elif inside and line.strip():
            if depth <= inside:
                inside = 0
            else:
                assert '${{' not in line, line
