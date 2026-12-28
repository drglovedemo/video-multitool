"""Play in the Library really plays in the Player."""
from app.window import MainWindow
from conftest import make_clip
from tests.pages import using


@using('library', 'player')
def test_play_goes_to_the_player_and_plays(qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    for name in 'ab':
        make_clip(tmp_path / f'{name}.mp4', seconds=2)
    window.show_tool('library')
    library = window.tool_widgets['library']
    library.accept_files([tmp_path])
    qtbot.waitUntil(lambda: len(library.list.model().shown) == 2 and all(video.ready for video in library.list.model().shown), timeout=20000)
    library.list.selectAll()
    library.play()
    qtbot.waitUntil(lambda: window.stack.currentWidget() is window.tool_widgets.get('player'), timeout=20000)
    player = window.tool_widgets['player']
    qtbot.waitUntil(lambda: player.player.playing, timeout=20000)
    assert sorted(entry.name for entry in player.session.queue.entries) == ['a.mp4', 'b.mp4']
    player.session.pause()
