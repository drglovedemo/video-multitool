"""The app's own scenes for ``design/shots_qt.py``: Settings, Activity, a problem, the setup window. Pages bring theirs in
``tools/<id>/tests/scenes.py``."""
from __future__ import annotations

PLANNED = [('convert', 'Convert', 'Convertir', 10, 'video'), ('trim', 'Trim', 'Recortar', 20, 'video'),
           ('song_video', 'Song to video', 'Canción a video', 30, 'video'), ('gifs', 'GIFs & frames', 'GIF y cuadros', 40, 'video'),
           ('player', 'Player', 'Reproductor', 50, 'video'), ('library', 'Library', 'Biblioteca', 60, 'video'),
           ('adjust', 'Adjust', 'Ajustar', 70, 'video'), ('join', 'Join', 'Unir', 80, 'video'),
           ('subtitles', 'Subtitles', 'Subtítulos', 90, 'video'), ('qr', 'QR codes', 'Códigos QR', 10, 'extras'),
           ('images', 'Image converter', 'Convertir imágenes', 20, 'extras'), ('private_info', 'Remove private info', 'Quitar datos privados', 30, 'extras'),
           ('palette', 'Colour palette', 'Paleta de colores', 40, 'extras'),
           ('size_calc', 'Size calculator', 'Calculadora de tamaño', 50, 'extras')]


def fake_pages():
    """Every planned page in the menu; the ones that do not exist yet as empty stand-ins."""
    from PySide6.QtWidgets import QWidget

    from app import registry
    from core import language
    from core.toolkit import ToolSpec

    class StandIn(QWidget):
        def __init__(self, _ctx):
            super().__init__()

    real = {loaded.name: loaded for loaded in registry.discover()}
    real_class = registry.widget_class
    spanish = language.current() == language.SPANISH
    listed = [real.get(name) or registry.LoadedTool(name, ToolSpec(
        id=name, title=es if spanish else en, order=order, widget='stand-in', section=section))
        for name, en, es, order, section in PLANNED]
    registry.discover = lambda: listed
    registry.widget_class = lambda spec: StandIn if spec.widget == 'stand-in' else real_class(spec)


def settings_page(window, _temp):
    window.show_tool('settings')


def activity(window, _temp):
    """Activity with a job that is done and one that failed."""
    from core.errors import MultitoolError
    window.tabs.open(0)

    def good(job):
        return 'Saved beach.mp4, 118 MB'

    def bad(job):
        raise MultitoolError('The disk is full. Free some space and try again.')
    for title, work in (('Convert beach.mov', good), ('Convert birthday.mov', bad)):
        window.jobs.submit(title, 'convert', work)
    window.open_drawer()


def problem(window, _temp):
    """A page that could not be loaded."""
    from app.window import ToolError
    page = ToolError('Convert', 'Traceback (most recent call last):\n  File "tools/convert/tool.py", line 3\nImportError: core.gone')
    page.resize(window.size())
    return page


def setup(window, _temp):
    """The first start: choosing the language."""
    return window.settings_page.open_setup()


def setup_programs(window, _temp):
    return window.settings_page.open_setup(language_step=False)


SCENES = {'settings': settings_page, 'activity': activity, 'problem': problem, 'setup': setup, 'setup-programs': setup_programs}
