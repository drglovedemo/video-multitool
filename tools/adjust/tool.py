from core.toolkit import VIDEO, ToolSpec

from . import texts

TOOL = ToolSpec(id='adjust', title=texts.TITLE, order=70, section=VIDEO, widget='tools.adjust.ui:AdjustPage',
                description=texts.DESCRIPTION, output='Adjusted', accepts=('video',), icon='sliders-horizontal',
                explorer=texts.EXPLORER)
