from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(id='gifs', title=texts.TITLE, order=40, widget='tools.gifs.ui:GifsPage', description=texts.DESCRIPTION,
                output='GIFs and frames', accepts=('video',), icon='images',
                explorer=texts.EXPLORER)
