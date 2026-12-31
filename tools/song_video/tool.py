from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(id='song_video', title=texts.TITLE, order=30, widget='tools.song_video.ui:SongVideoPage',
                description=texts.DESCRIPTION, output='Song videos', accepts=('audio', 'image'), icon='music-notes',
                explorer=texts.EXPLORER, folders=True)
