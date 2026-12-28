from core.toolkit import EXTRAS, ToolSpec

from . import texts

TOOL = ToolSpec(id='size_calc', title=texts.TITLE, order=50, widget='tools.size_calc.ui:SizeCalcPage',
                description=texts.DESCRIPTION, section=EXTRAS, output='', accepts=(), icon='calculator')
