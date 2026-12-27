"""The hover look must clear even when Windows drops the "mouse left" message during a fast page switch."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication, QStackedWidget, QWidget

from app.navigator import Navigator
from core import motion

pytestmark = pytest.mark.gui


def test_a_missed_leave_does_not_leave_the_old_entry_highlighted(qtbot, monkeypatch):
    monkeypatch.setenv(motion.ENV, 'on')
    stack = QStackedWidget()
    nav = Navigator(stack)
    qtbot.addWidget(nav)
    for name in ('One', 'Two', 'Three'):
        page = QWidget()
        stack.addWidget(page)
        nav.add_page(page, name)
    nav.resize(600, 40)
    nav.show()
    old, chosen = nav.pages[2].button, nav.pages[1].button
    # the mouse "entered" the old entry, then the leave message was lost while the user clicked another entry
    old.setAttribute(Qt.WidgetAttribute.WA_UnderMouse, True)
    QApplication.sendEvent(old, QEvent(QEvent.Type.Enter))
    chosen.click()
    QApplication.processEvents()
    assert not old.underMouse()
    assert motion.running(old, 'hover') is None or motion.running(old, 'hover').endValue() == 0
    motion.stop(old, 'hover')
    QApplication.processEvents()
    assert old.property('hover_at') is None
