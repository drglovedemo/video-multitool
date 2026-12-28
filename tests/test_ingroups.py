"""Many rows put in a few at a time (core/ingroups.py), and widgets that are styled again only when something about them changed."""
from __future__ import annotations

import time

import pytest
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QPushButton

from core import theme, widgets
from core.ingroups import AT_LEAST, InGroups

pytestmark = pytest.mark.gui


@pytest.fixture
def listed(qapp):
    owner = QObject()
    owner.got, owner.over = [], []
    owner.slow = 0.0

    def put(item):
        time.sleep(owner.slow)
        owner.got.append(item)
    owner.rows = InGroups(owner, put, lambda: owner.over.append(len(owner.got)))
    yield owner
    owner.rows.stop()


def test_a_few_are_there_at_once(listed):
    listed.rows.add([1, 2, 3])
    assert listed.got == [1, 2, 3] and listed.over == [3] and len(listed.rows) == 0


def test_many_come_in_groups_in_their_order_and_the_window_goes_on_between(listed, qtbot):
    listed.slow = 0.004
    listed.rows.add(range(12))
    first = len(listed.got)
    assert AT_LEAST <= first < 12 and not listed.over
    listed.rows.add(range(12, 15))                          # more of them while they wait: behind
    assert len(listed.got) == first
    qtbot.waitUntil(lambda: bool(listed.over), timeout=5000)
    assert listed.got == list(range(15)) and listed.over == [15]


def test_what_waits_can_be_dropped_or_asked_for_at_once(listed, qtbot):
    listed.slow = 0.004
    listed.rows.add(range(20))
    listed.rows.drop(lambda item: item % 2)
    assert all(item % 2 == 0 for item in listed.rows.left)
    listed.rows.finish()
    assert listed.got[-1] == 18 and listed.over == [len(listed.got)]
    listed.over.clear()
    listed.rows.add(range(20))
    listed.rows.drop()
    qtbot.waitUntil(lambda: bool(listed.over), timeout=5000)      # the page is brought up to date all the same
    listed.over.clear()
    listed.rows.add(range(20))
    listed.rows.stop()
    before = len(listed.got)
    qtbot.wait(50)
    assert len(listed.got) == before and not listed.over


def test_a_widget_is_styled_again_only_when_something_changed(qtbot, monkeypatch):
    button, styled = QPushButton('a'), []
    qtbot.addWidget(button)
    monkeypatch.setattr(QPushButton, 'style', lambda self: type('S', (), {'polish': lambda s, w: styled.append(w.property('role')),
                                                                          'unpolish': lambda s, w: None})())
    button.setProperty('role', 'dim')
    for _ in range(3):
        widgets.set_role(button, 'dim')
    assert styled == ['dim']                                # the first call always counts
    button.setProperty('error', True)
    widgets.set_role(button, 'dim')
    widgets.set_role(button, None)
    assert styled == ['dim', 'dim', None]
    widgets.set_action(button, False)
    widgets.set_action(button, False)
    widgets.set_action(button, True)
    assert styled[3:] == ['main', 'line']


def test_the_arrows_are_kept_for_each_colour(qapp):
    one = widgets.chevron_icon(90, '#112233')
    assert widgets.chevron_icon(90, '#112233').cacheKey() == one.cacheKey() != widgets.chevron_icon(90, '#332211').cacheKey()
    before = theme.PALETTE['muted']
    try:
        theme.PALETTE['muted'] = '#abcdef'
        assert widgets.chevron_icon(90, '#112233').cacheKey() != one.cacheKey()
    finally:
        theme.PALETTE['muted'] = before
