"""The right side of the Library page: the chosen video, what is in it, where it plays, and the form for its details."""
from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from core import system, theme, words
from core import texts as core_texts
from core.result import ResultRow
from core.tags.texts import NO_PLACE
from core.widgets import button, divider, label, shortcut_text

from . import plays, texts, work
from .form import Form, scrolled
from .parts import CoverView, Sign, Strip, short_label
from .table import day_words, year_of

COVER_SIDE = 84                 # px
MOST_TRACKS = 4                 # of one kind, before "and 3 more"
MOST_FAILED = 6                 # files that could not be saved, before the same
EDIT_KEY = 'F2'


def bin_name() -> str:
    return texts.BINS['mac' if system.IS_MAC else 'windows']


def date_words(text: str) -> str:
    """"22 Dec 2026" in the app's language, from an ISO date."""
    try:
        when = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return ''
    return day_words(when)


def told_details(video) -> list[str]:
    """Title, show with its numbers, and year, each on its own line; only what there is."""
    lines, show, season, episode = [], video.show, video.season, video.episode
    if video.title:
        lines.append(video.title)
    numbers = {'season': season, 'episode': episode}
    if show:
        pattern = {(True, True): texts.SHOW_SEASON_EPISODE, (True, False): texts.SHOW_SEASON,
                   (False, True): texts.SHOW_EPISODE}.get((season is not None, episode is not None))
        lines.append(pattern.format(show=show, **numbers) if pattern else show)
    elif season is not None or episode is not None:
        pattern = texts.SEASON_EPISODE if None not in (season, episode) else texts.ONLY_EPISODE if season is None else texts.ONLY_SEASON
        lines.append(pattern.format(**numbers))
    if video.year:
        lines.append(year_of(video))
    return lines


class Look(QWidget):
    """What the file says. Built anew for each video: what it shows depends on what is in the file."""
    play, edit, convert, show_file, put_back = Signal(), Signal(), Signal(), Signal(), Signal()
    original = Signal(bool)         # the original is meant from now on, or its edited copy again

    def __init__(self, bus):
        super().__init__()
        self.bus = bus
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.area = None

    def _anew(self) -> QVBoxLayout:
        if self.area is not None:
            self.column.removeWidget(self.area)
            self.area.hide()
            self.area.deleteLater()
        inside = QWidget()
        lines = QVBoxLayout(inside)
        lines.setContentsMargins(theme.SIDE, 10, theme.SIDE, theme.SIDE)
        lines.setSpacing(12)
        self.area = scrolled(inside)
        self.column.addWidget(self.area)
        return lines

    def clear(self):
        self._anew()

    def say(self, video, text: str, sign: str = ''):
        """A file that is still being read, cannot be read, or is away."""
        lines = self._anew()
        if sign:
            line = Sign()
            line.say(text, sign, 'warning')
            lines.addWidget(line)
        else:
            lines.addWidget(label(text, 'dim', wrap=True))
        if video is not None and video.away:
            for told in told_details(video):
                lines.addWidget(label(told, None, wrap=True))
        if video is not None and not video.away:
            lines.addWidget(button(texts.SHOW_FILE, self.show_file.emit, 'outlined'), 0, Qt.AlignmentFlag.AlignLeft)
        lines.addStretch(1)

    def _play(self, lines):
        self.play_key = button(texts.PLAY, self.play.emit, 'outlined', icon='play')
        lines.addWidget(self.play_key, 0, Qt.AlignmentFlag.AlignLeft)

    def _edit(self, lines, busy: bool):
        self.edit_key = button(texts.EDIT, self.edit.emit, 'outlined',
                               texts.BUSY if busy else core_texts.SHORTCUT.format(keys=shortcut_text(EDIT_KEY)))
        self.edit_key.setEnabled(not busy)
        lines.addWidget(self.edit_key, 0, Qt.AlignmentFlag.AlignLeft)

    def several(self, outcome, can_play: bool, can_edit: bool, busy: bool):
        """What can be done with all the chosen videos at once."""
        lines = self._anew()
        if can_play:
            self._play(lines)
        if outcome is not None:
            lines.addWidget(self._several_outcome(outcome))
        if can_edit:
            self._edit(lines, busy)
        lines.addStretch(1)

    def tell(self, opened, outcome, can_convert: bool, busy: bool, can_play: bool = False, meant: str = '', folder: str = ''):
        """``meant``: where a video has an edited copy, whether that ('copy', in ``folder``) or the 'original' is shown."""
        lines = self._anew()
        if meant:
            lines.addLayout(self._meant(meant, folder, busy))
        if can_play:
            self._play(lines)
        if outcome is not None:
            lines.addWidget(self._outcome(outcome) if outcome.several is None else self._several_outcome(outcome))
        lines.addLayout(self._details(opened, busy))
        if opened.change is not None:
            lines.addWidget(self._changed_here(opened.change, busy))
        if opened.clip.video is not None:
            lines.addWidget(divider())
            answers = plays.answers(opened.clip)
            for answer in answers:
                lines.addWidget(self._answer(answer))
            if can_convert and (not all(answer.fine for answer in answers)):
                self.convert_key = button(texts.CONVERT, self.convert.emit, 'outlined', texts.CONVERT_TIP)
                lines.addWidget(self.convert_key, 0, Qt.AlignmentFlag.AlignLeft)
        lines.addWidget(divider())
        lines.addLayout(self._inside(opened))
        lines.addWidget(button(texts.SHOW_FILE, self.show_file.emit, 'outlined'), 0, Qt.AlignmentFlag.AlignLeft)
        lines.addStretch(1)

    # ----- its parts -----
    def _meant(self, meant: str, folder: str, busy: bool) -> QVBoxLayout:
        column, head = QVBoxLayout(), Sign(None)
        column.setSpacing(6)
        copy = meant == 'copy'
        head.say(texts.IS_COPY.format(folder=folder) if copy else texts.IS_ORIGINAL, 'check' if copy else 'info')
        self.meant_words = head.words
        self.other_key = button(texts.USE_ORIGINAL if copy else texts.USE_COPY, lambda: self.original.emit(copy), 'outlined',
                                texts.BUSY if busy else texts.USE_ORIGINAL_TIP if copy else '')
        self.other_key.setEnabled(not busy)
        column.addWidget(head)
        column.addWidget(self.other_key, 0, Qt.AlignmentFlag.AlignLeft)
        return column

    def _outcome(self, outcome) -> QWidget:
        box = QWidget()
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        head, saved, kind = Sign(), outcome.saved, outcome.kind
        self.outcome_head = head
        column.addWidget(head)
        if outcome.problem is None:
            head.say(texts.DONE['updated' if kind == work.COPY and saved.updated else kind])
            replaced = saved.replaced if kind == work.ORIGINAL else saved
            if kind == work.COPY:
                note = texts.DONE_NOTE['rebuilt' if saved.rebuilt else 'copy'].format(name=saved.path.name)
            elif not replaced.in_recycle_bin:
                note = texts.DONE_NOTE['kept'].format(folder=replaced.old_version.parent.name)
            else:
                note = texts.DONE_NOTE['back' if kind == work.BACK else 'bin'].format(bin=bin_name())
        elif outcome.stopped:
            head.say(texts.STOPPED[kind], 'info')
            note = ''
        else:
            head.say(texts.FAILED[kind], 'warning', 'warning')
            note = str(outcome.problem)
        if note:
            line = QHBoxLayout()
            line.setContentsMargins(26, 0, 0, 0)
            line.addWidget(label(note, 'dim', wrap=True))
            column.addLayout(line)
        if outcome.problem is None and kind == work.COPY:
            column.addLayout(self._made([saved.path]))
        return box

    def _several_outcome(self, outcome) -> QWidget:
        """How many were saved, and which were not and why."""
        box, result, kind = QWidget(), outcome.several, outcome.kind
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        self.outcome_head = head = Sign()
        column.addWidget(head)
        numbers = {'done': len(result.done), 'count': result.count}
        if result.stopped:
            head.say(texts.SEVERAL_STOPPED[kind].format(**numbers), 'info')
        elif result.failed or outcome.problem is not None:
            head.say(texts.SEVERAL_SOME[kind].format(**numbers), 'warning', 'warning')
        else:
            head.say(texts.SEVERAL_DONE[kind].format(count=len(result.done)))
        notes = [str(outcome.problem)] if outcome.problem is not None and not outcome.stopped else []
        if result.same:
            notes.append(texts.SEVERAL_SAME.format(count=result.same))
        if result.failed:
            notes.append(texts.SEVERAL_NOT[kind])
            notes += [texts.SEVERAL_FAILED.format(name=name, reason=reason) for name, reason in result.failed[:MOST_FAILED]]
            if len(result.failed) > MOST_FAILED:
                notes.append(texts.MORE_TRACKS.format(count=len(result.failed) - MOST_FAILED))
        replaced = [saved.replaced for saved in result.done if saved.replaced is not None]
        if any(each.in_recycle_bin for each in replaced):
            notes.append(texts.SEVERAL_BIN.format(bin=bin_name()))
        kept = next((each for each in replaced if not each.in_recycle_bin), None)
        if kept is not None:
            notes.append(texts.SEVERAL_KEPT.format(folder=kept.old_version.parent.name))
        if result.names:
            notes.append(texts.SEVERAL_OTHER_NAMES.format(count=result.names))
        for note in notes:
            words = label(note, 'dim', wrap=True)
            words.setContentsMargins(26, 0, 0, 0)
            column.addWidget(words)
        if kind in (work.COPY, work.RENAME) and result.done:
            column.addLayout(self._made([saved.path for saved in result.done]))
        return box

    def _made(self, paths) -> QHBoxLayout:
        """What can be done with the new files, below the words about them."""
        self.made = ResultRow(self.bus, 'library')
        self.made.say(paths=paths, sign='', means='all')
        line = QHBoxLayout()
        line.setContentsMargins(26, 4, 0, 0)
        line.addWidget(self.made)
        return line

    def _details(self, opened, busy: bool) -> QVBoxLayout:
        around, line, column = QVBoxLayout(), QHBoxLayout(), QVBoxLayout()
        around.setSpacing(10)
        line.setSpacing(12)
        column.setSpacing(3)
        if opened.cover is not None:
            picture = CoverView(COVER_SIDE)
            picture.show_image(opened.cover, texts.HAS_COVER)
            picture.setFixedWidth(max(24, round(COVER_SIDE * min(1.0, opened.cover.width() / opened.cover.height()))))
            line.addWidget(picture, 0, Qt.AlignmentFlag.AlignTop)
        told = told_details(opened.video)
        for number, text in enumerate(told):
            column.addWidget(label(text, 'strong' if number == 0 and opened.video.title else None, wrap=True))
        if not told:
            column.addWidget(label(texts.NO_DETAILS if opened.holds else NO_PLACE, 'dim', wrap=True))
        elif not opened.holds:
            column.addWidget(label(NO_PLACE, 'dim', wrap=True))
        column.addStretch(1)
        line.addLayout(column, 1)
        around.addLayout(line)
        if opened.holds:
            self._edit(around, busy)
        return around

    def _changed_here(self, change: dict, busy: bool) -> QWidget:
        box = QWidget()
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(6)
        column.addWidget(label(texts.CHANGED_HERE.format(date=date_words(change.get('time', ''))), 'dim', wrap=True))
        self.back_key = button(texts.PUT_BACK, self.put_back.emit, 'outlined', texts.BUSY if busy else '')
        self.back_key.setEnabled(not busy)
        column.addWidget(self.back_key, 0, Qt.AlignmentFlag.AlignLeft)
        return box

    @staticmethod
    def _answer(answer) -> QWidget:
        box = QWidget()
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(3)
        head = Sign()
        if answer.fine:
            head.say(texts.PLAYS[answer.device])
        else:
            head.say(texts.MAY_NOT_PLAY[answer.device], 'warning', 'warning')
        column.addWidget(head)
        for reason in answer.reasons:
            why = label(reason, 'dim', wrap=True)
            why.setContentsMargins(26, 0, 0, 0)
            column.addWidget(why)
        return box

    @staticmethod
    def _inside(opened) -> QGridLayout:
        clip, grid = opened.clip, QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(1, 1)
        said = []
        if clip.video is not None:
            said.append((texts.VIDEO, [plays.video_line(clip)]))
        said.append((texts.SOUND, [plays.sound_line(track) for track in clip.audio] or [texts.NO_SOUND]))
        if clip.subtitles:
            said.append((texts.SUBTITLES, [plays.subtitle_line(track) for track in clip.subtitles]))
        if clip.chapters:
            said.append((texts.CHAPTERS, [str(clip.chapters)]))
        said.append((texts.FOLDER, [str(opened.path.parent)]))
        for row, (name, values) in enumerate(said):
            more = len(values) - MOST_TRACKS
            shown = values[:MOST_TRACKS] + ([texts.MORE_TRACKS.format(count=more)] if more > 0 else [])
            if name == texts.FOLDER:                    # one line: its end tells more than its middle
                value = short_label()
                value.set_words(shown[0])
            else:
                value = label('\n'.join(shown), None, wrap=True)
                if more > 0:
                    value.setToolTip('\n'.join(values))
            grid.addWidget(label(name, 'dim'), row, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(value, row, 1)
        return grid


class Working(QWidget):
    """A file is being saved: how far, and Stop."""
    stop = Signal()

    def __init__(self):
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(theme.SIDE, 10, theme.SIDE, theme.SIDE - 4)
        column.setSpacing(8)
        line = QHBoxLayout()
        line.setSpacing(12)
        self.title, self.percent = label('', 'strong', wrap=True), label('0%')
        self.percent.setProperty('kind', 'percent')
        line.addWidget(self.title, 1)
        line.addWidget(self.percent, 0, Qt.AlignmentFlag.AlignTop)
        self.note = label('', 'dim', wrap=True)
        self.key = button(texts.STOP, self.stop.emit, 'line')
        column.addLayout(line)
        column.addWidget(self.note)
        column.addStretch(1)
        column.addWidget(self.key, 0, Qt.AlignmentFlag.AlignRight)

    def tell(self, kind: str, share: float, stopping: bool, at: str = ''):
        """``at``: "3 of 12: name", when several files are saved one after another."""
        self.title.setText((texts.SEVERAL_WORKING if at else texts.WORKING)[kind])
        self.note.setText(f'{at}\n\n{texts.SEVERAL_WORKING_NOTE[kind]}' if at else texts.WORKING_NOTE[kind])
        self.percent.setText(f'{int(share * 100)}%')
        self.key.setText(texts.STOPPING if stopping else texts.STOP)
        self.key.setEnabled(not stopping)


class Panel(QWidget):
    """``page`` gives the answers to its buttons; this class only shows."""

    def __init__(self, bus):
        super().__init__()
        self.strip, self.name, self.figures = Strip(), short_label('row'), label('', 'data')
        self.cancel = button(texts.CANCEL, None, 'outlined', texts.CANCEL_TIP)
        self.look, self.form, self.working = Look(bus), Form(), Working()
        head = QVBoxLayout()
        head.setContentsMargins(theme.SIDE, 0, theme.SIDE, 0)
        head.setSpacing(4)
        head.addWidget(self.strip)
        named = QHBoxLayout()
        named.setSpacing(8)
        named.addStrut(self.cancel.sizeHint().height())     # nothing moves when Cancel comes and goes
        named.addWidget(self.name, 1)
        named.addWidget(self.cancel)
        head.addSpacing(6)
        head.addLayout(named)
        head.addWidget(self.figures)
        self.parts = QStackedWidget()
        for part in (self.look, self.form, self.working):
            self.parts.addWidget(part)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addLayout(head)
        column.addWidget(self.parts, 1)
        self.cancel.hide()
        self.shown_key = ''             # whose form or facts are shown

    def _show(self, part: QWidget):
        self.parts.setCurrentWidget(part)
        self.cancel.setVisible(part is self.form)

    def head(self, video):
        self.name.set_words(video.path.name if video is not None else '')
        said = [] if video is None else [words.clock(video.seconds) if video.seconds else '', words.size(video.size)]
        self.figures.setText('   '.join(filter(None, said)))
        self.figures.show()

    def nothing(self, text: str):
        self.strip.show_clip(None)
        self.strip.setVisible(False)
        self.head(None)
        self.look.say(None, text)
        self._show(self.look)

    def _several(self, text: str):
        """The head for more than one video: how many, and no strip."""
        self.strip.show_clip(None)
        self.strip.setVisible(False)
        self.name.set_words(text)
        self.figures.hide()

    def several(self, text: str, outcome, can_play: bool, can_edit: bool, busy: bool):
        self._several(text)
        self.look.several(outcome, can_play, can_edit, busy)
        self._show(self.look)

    def edit_several(self, text: str, videos, left_out: int):
        self._several(text)
        self.form.fill_several(videos, left_out)
        self._show(self.form)

    def work_several(self, text: str, kind: str, at: str, share: float, stopping: bool):
        self._several(text)
        self.working.tell(kind, share, stopping, at)
        self._show(self.working)

    def reading(self, video):
        self.strip.setVisible(True)
        self.strip.show_clip(None)
        self.head(video.now)
        self.look.say(video, texts.READING)
        self._show(self.look)

    def trouble(self, video, text: str):
        self.reading(video)
        self.look.say(video, text, 'warning')

    def tell(self, opened, outcome, can_convert: bool, busy: bool, can_play: bool = False, meant: str = '', folder: str = ''):
        self.strip.setVisible(True)
        if self.strip.frames is None or self.strip.frames.clip is not opened.clip:
            self.strip.show_clip(opened.clip)
        failed = outcome is not None and outcome.problem is not None and not outcome.stopped
        self.strip.set_state('failed' if failed else 'done')
        self.head(opened.video)
        self.look.tell(opened, outcome, can_convert, busy, can_play, meant, folder)
        self._show(self.look)

    def edit(self, opened, draft: dict | None, copy: bool = False):
        self.strip.setVisible(True)
        if self.strip.frames is None or self.strip.frames.clip is not opened.clip:
            self.strip.show_clip(opened.clip)
        self.strip.set_state('done')
        self.form.fill(opened, draft, copy)
        self._show(self.form)

    def work(self, kind: str, share: float, stopping: bool):
        self.strip.setVisible(True)
        self.strip.set_state('working', share)
        self.working.tell(kind, share, stopping)
        self._show(self.working)

    def let_go(self):
        """The file is written to or renamed now: no picture is read out of it any more."""
        if self.strip.frames is not None:
            self.strip.set_state('working', 0.0)

    def release(self):
        self.strip.release()
