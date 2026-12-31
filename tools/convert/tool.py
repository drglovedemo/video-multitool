from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(id='convert', title=texts.TITLE, order=10, widget='tools.convert.ui:ConvertPage',
                description=texts.DESCRIPTION, output='Converted', accepts=('video',), icon='arrows-left-right',
                explorer=texts.EXPLORER, folders=True)
