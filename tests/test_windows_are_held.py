"""A window that nothing in Python holds may be taken apart in the middle of being drawn, which ends the program without a word. The app
holds its windows; ``conftest.py`` does it for the tests, from the end of a test until its windows are closed."""
import gc
import weakref

import pytest
from PySide6.QtWidgets import QWidget


@pytest.fixture
def left_behind(qapp):
    windows = []
    yield windows
    gc.collect()
    assert [window() for window in windows if window() is not None], 'the window was gone before it was closed'
    windows[0]().close()


def test_a_window_lives_until_the_test_is_cleaned_up(left_behind):
    window = QWidget()
    window.itself = window                      # a circle, as every page has: only the collector can free it
    window.show()
    left_behind.append(weakref.ref(window))
