from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(id='trim', title=texts.TITLE, order=20, widget='tools.trim.ui:TrimPage', description=texts.DESCRIPTION,
                output='Trimmed', accepts=('video',), icon='scissors',
                explorer=texts.EXPLORER)
