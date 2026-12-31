from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(id='subtitles', title=texts.TITLE, order=90, widget='tools.subtitles.ui:SubtitlesPage', description=texts.DESCRIPTION,
                output='Subtitles', accepts=('video',), icon='chat-text', extra='tools.subtitles.extra:EXTRA',
                explorer=texts.EXPLORER)
