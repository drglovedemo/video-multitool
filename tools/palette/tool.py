from core.toolkit import EXTRAS, ToolSpec

from . import texts

TOOL = ToolSpec(id='palette', title=texts.TITLE, order=40, widget='tools.palette.ui:PalettePage',
                description=texts.DESCRIPTION, section=EXTRAS, output='Palettes', accepts=('image', 'video'),
                icon='palette',
                explorer=texts.EXPLORER)
