from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(id='player', title=texts.TITLE, order=50, widget='tools.player.ui:PlayerPage', description=texts.DESCRIPTION,
                accepts=('video', 'audio'), icon='monitor-play',
                explorer=texts.EXPLORER, folders=True)
