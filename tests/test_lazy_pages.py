"""The app builds only the page shown first before the window appears; the others follow one per turn of the event loop, or
at once when they are needed; those under Extras only then. Started with files, the others wait for the first picture. The pages are the
ones in ``tools/``."""
import pytest

from app import registry
from app.window import MainWindow, ToolError
from core import settings, startlog
from core.toolkit import EXTRAS
from tests.pages import using

pytestmark = pytest.mark.gui
SPECS = [loaded.spec for loaded in registry.discover()]
ALL = [spec.id for spec in SPECS]
LAST = ALL[-1]
LINE = [spec.id for spec in SPECS if spec.section != EXTRAS]


def _window(qtbot, page=None, **started_with):
    if page:
        settings.current().set('window', {'page': page})        # as saved when the app was closed on it
    window = MainWindow(lazy=True, **started_with)
    qtbot.addWidget(window)
    return window


def test_only_the_first_page_is_built_and_the_rest_follow(qtbot):
    window = _window(qtbot)
    assert list(window.tool_widgets) == ALL[:1]
    assert window.stack.currentWidget() is window.tool_widgets[ALL[0]]
    assert [page.title for page in window.tabs.pages] == [spec.title for spec in SPECS] + ['Settings']   # all there already
    window.build_rest()
    built = {ALL[0], *LINE}
    qtbot.waitUntil(lambda: set(window.tool_widgets) == built and window._settings_page is not None, timeout=5000)
    qtbot.wait(100)
    assert set(window.tool_widgets) == built                    # those under Extras wait on
    window.build_all()
    assert sorted(window.tool_widgets) == sorted(ALL) and not window._waiting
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


@using('player')
@pytest.mark.parametrize('queue', [False, True])
def test_started_with_a_file_only_the_player_is_built(qtbot, tmp_path, queue):
    """Also when another page was open last time; no other page is ever seen."""
    window = _window(qtbot, page=next(page for page in ALL if page != 'player'), files=[str(tmp_path / 'a.mp4')], queue=queue)
    assert list(window.tool_widgets) == ['player'] and window.current_id() == 'player'


def test_started_with_a_file_for_another_page_that_one_is_the_first(qtbot, tmp_path):
    spec = next((spec for spec in SPECS if spec.accepts == ('image',)), None)
    if spec is None:
        pytest.skip('no page is only for pictures')
    window = _window(qtbot, files=[str(tmp_path / 'a.png')])
    assert list(window.tool_widgets) == [window.taker(['a.png'], 'player')] == [window.current_id()]


@pytest.fixture
def noted(monkeypatch):
    """A start that is being timed, as ``app.main`` begins it when there are files."""
    monkeypatch.setattr(startlog, '_started', 1.0)
    monkeypatch.setattr(startlog, '_done', False)
    monkeypatch.setattr(startlog, '_steps', [])
    monkeypatch.setattr(startlog, '_waiting', [])


@using('player')
@pytest.mark.parametrize('picture', [True, False])
def test_the_rest_waits_for_the_first_picture_or_its_time(qtbot, noted, monkeypatch, tmp_path, picture):
    monkeypatch.setattr('app.window.BUILD_AFTER_MS', 60_000 if picture else 300)
    window = _window(qtbot, files=[str(tmp_path / 'a.mp4')])
    window.build_rest(after_picture=True)
    qtbot.wait(150)
    assert list(window.tool_widgets) == ['player'] and window._settings_page is None
    if picture:
        startlog.finish('first picture').join()
        assert list(window.tool_widgets) == ['player'], 'nothing is built while the window is painted'
    qtbot.waitUntil(lambda: window._settings_page is not None, timeout=8000)
    assert set(window.tool_widgets) == {'player', *LINE}


@using('player')
def test_without_a_timed_start_nothing_is_waited_for(qtbot, monkeypatch, tmp_path):
    monkeypatch.setattr(startlog, '_started', None)
    window = _window(qtbot, files=[str(tmp_path / 'a.mp4')])
    window.build_rest(after_picture=True)
    qtbot.waitUntil(lambda: window._settings_page is not None, timeout=8000)


def test_the_program_check_does_not_build_settings(qtbot):
    window = _window(qtbot)
    window._programs_known([])
    assert window._settings_page is None


def test_only_the_open_page_gets_ready_early_and_only_once(qtbot, monkeypatch):
    window = _window(qtbot)
    called = []
    for tool_id in ALL[:2]:
        monkeypatch.setattr(window.tool_widget(tool_id), 'warm_up', lambda tool_id=tool_id: called.append(tool_id), raising=False)
    window.warm_up()
    assert called == [], 'not in the tray'
    window.show()
    window.warm_up()
    window.warm_up()
    window.show_tool(ALL[1])
    assert called == ALL[:1]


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
