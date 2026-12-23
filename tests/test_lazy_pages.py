"""The app builds only the page shown first before the window appears; the others follow one per turn of the event loop, or
at once when they are needed. The pages are the ones in ``tools/``."""
import pytest

from app import registry
from app.window import MainWindow, ToolError
from core import settings

pytestmark = pytest.mark.gui
SPECS = [loaded.spec for loaded in registry.discover()]
ALL = [spec.id for spec in SPECS]
LAST = ALL[-1]


def _window(qtbot, page=None):
    if page:
        settings.current().set('window', {'page': page})        # as saved when the app was closed on it
    window = MainWindow(lazy=True)
    qtbot.addWidget(window)
    return window


def test_only_the_first_page_is_built_and_the_rest_follow(qtbot):
    window = _window(qtbot)
    assert list(window.tool_widgets) == ALL[:1]
    assert window.stack.currentWidget() is window.tool_widgets[ALL[0]]
    assert [page.title for page in window.tabs.pages] == [spec.title for spec in SPECS] + ['Settings']   # all there already
    window.build_rest()
    qtbot.waitUntil(lambda: sorted(window.tool_widgets) == sorted(ALL), timeout=5000)
    assert window.stack.count() == len(ALL) + 1                 # the empty pages are gone
    assert [window.stack.widget(place).property('tool_id') for place in range(len(ALL))] == ALL      # each in its place


def test_the_page_of_last_time_is_built_first(qtbot):
    window = _window(qtbot, page=LAST)
    assert list(window.tool_widgets) == [LAST]
    assert window.stack.currentWidget() is window.tool_widgets[LAST] and window.current_id() == LAST


@pytest.mark.parametrize('spec', SPECS[1:], ids=ALL[1:])
def test_a_waiting_page_is_built_when_it_is_clicked(qtbot, spec):
    window = _window(qtbot)
    index = ALL.index(spec.id)
    page = window.tabs.pages[index]
    if page.button is not None:
        page.button.click()
    else:                                                       # it stands in the Extras menu
        window.tabs.open_menu(window.tabs.extras).actions()[window.tabs.menu_pages(window.tabs.extras).index(index)].trigger()
    assert list(window.tool_widgets) == [ALL[0], spec.id]
    assert window.stack.currentWidget() is window.tool_widgets[spec.id] and window.tabs.current() == index
    window.build_all()
    assert sorted(window.tool_widgets) == sorted(ALL)


def test_a_waiting_page_is_built_when_it_is_sent_files(qtbot, monkeypatch):
    window = _window(qtbot)
    taker = next(spec.id for spec in SPECS[1:] if spec.accepts)
    assert taker not in window.tool_widgets and window.takes_files(taker)       # offered without being built
    assert taker not in window.tool_widgets
    taken = []
    monkeypatch.setattr(registry.widget_class(SPECS[ALL.index(taker)]), 'accept_files', lambda _page, paths: taken.append(paths))
    assert window.bus.send(taker, ['a.mp4']) is None
    assert taken == [['a.mp4']] and window.current_id() == taker


def test_a_page_failing_later_still_shows_its_error_page(qtbot, monkeypatch):
    real = registry.widget_class

    def failing(spec):
        if spec.id == LAST:
            raise RuntimeError('boom')
        return real(spec)

    monkeypatch.setattr(registry, 'widget_class', failing)
    window = _window(qtbot)
    window.build_all()
    assert isinstance(window.tool_widgets[LAST], ToolError) and 'boom' in window.tool_widgets[LAST].details
    assert sorted(window.tool_widgets) == sorted(ALL)
