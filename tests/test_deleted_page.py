"""The rule: deleting a page's folder breaks nothing else. So neither the shared tests nor the packager import a page at their
top: they ask ``tests.pages.need``."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_nothing_shared_needs_a_page_to_be_there():
    wrong = []
    for file in [*(ROOT / 'tests').glob('*.py'), *(ROOT / 'packager').glob('*.py'), ROOT / 'conftest.py',
                 *(ROOT / 'app').rglob('*.py'), *(ROOT / 'core').rglob('*.py')]:
        for node in ast.walk(ast.parse(file.read_text('utf-8'))):
            names = [node.module or ''] if isinstance(node, ast.ImportFrom) and not node.level else \
                [name.name for name in node.names] if isinstance(node, ast.Import) else []
            wrong += [f'{file.relative_to(ROOT).as_posix()}:{node.lineno} {name}' for name in names if name.startswith('tools.')]
    assert wrong == []


def test_a_page_that_is_not_there_only_skips(monkeypatch, tmp_path):
    import pytest

    from tests import pages
    monkeypatch.setattr(pages, 'TOOLS', tmp_path)
    with pytest.raises(pytest.skip.Exception):
        pages.need('trim.logic')
