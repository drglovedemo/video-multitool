"""For the shared tests that use one page: a page's folder may be deleted, and then only what is about that page is skipped."""
import importlib
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parent.parent / 'tools'


def _there(page: str) -> bool:
    return (TOOLS / page / 'tool.py').is_file()


def using(*pages: str):
    """``@using('convert', 'trim')``: a test that opens these pages in the window. Without one of them it is skipped."""
    gone = [page for page in pages if not _there(page)]
    return pytest.mark.skipif(bool(gone), reason=f'the page "{", ".join(gone)}" is not there')


def each(*pages: str) -> list:
    """The same for ``pytest.mark.parametrize('key', each('convert', 'trim'))``: only the cases of a deleted page are skipped."""
    return [pytest.param(page, marks=using(page)) for page in pages]


def need(module: str):
    """``need('trim.logic')``: that module of the page ``trim``; without the page, the test (or the file that asks at its top) is
    skipped. A page that is there but does not load is an error, as ever."""
    page = module.partition('.')[0]
    if not _there(page):
        pytest.skip(f'the page "{page}" is not there', allow_module_level=True)
    return importlib.import_module(f'tools.{module}')
