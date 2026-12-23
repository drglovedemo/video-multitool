"""Pictures of the size calculator for ``design/shots_qt.py`` (and the shared layout tests)."""


def _page(window, mode: str = 'fits'):
    window.show_tool('size_calc')
    page = window.tool_widgets['size_calc']
    page.choose_target('free')
    page.picture.set_value('1080')
    page.rate.set_value('30')
    page.codec.set_value('h264')
    page.sound.setChecked(True)
    page.hours.setValue(0)
    page.minutes.setValue(5)
    page.secs.setValue(0)
    page.modes.set_value(mode)
    page._refresh()
    return page


def fits(window, _temp):
    _page(window)


def custom(window, _temp):
    page = _page(window)
    page.choose_target('custom')
    page.custom.setValue(100_000)               # the longest figures


def too_small(window, _temp):
    page = _page(window)
    page.choose_target('custom')
    page.custom.setValue(1)
    page.picture.set_value('1080')
    page.rate.set_value('60')
    page._refresh()


def size(window, _temp):
    _page(window, 'size')


def no_length(window, _temp):
    page = _page(window, 'size')
    page.minutes.setValue(0)


SCENES = {'size_calc-fits': fits, 'size_calc-custom': custom, 'size_calc-too-small': too_small, 'size_calc-size': size,
          'size_calc-no-length': no_length}
