"""For the shared tests that use one page: a page's folder may be deleted, and then only what is about that page is skipped."""
import importlib
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parent.parent / 'tools'


def need(module: str):
    """``need('trim.logic')``: that module of the page ``trim``; without the page, the test (or the file that asks at its top) is
    skipped. A page that is there but does not load is an error, as ever."""
    page = module.partition('.')[0]
    if not (TOOLS / page / 'tool.py').is_file():
        pytest.skip(f'the page "{page}" is not there', allow_module_level=True)
    return importlib.import_module(f'tools.{module}')
