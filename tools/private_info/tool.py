from core.toolkit import EXTRAS, ToolSpec

from . import texts

TOOL = ToolSpec(id='private_info', title=texts.TITLE, order=30, widget='tools.private_info.ui:PrivateInfoPage',
                description=texts.DESCRIPTION, section=EXTRAS, output='Without private info',
                accepts=('video', 'image', 'audio'), icon='eye-slash',
                explorer=texts.EXPLORER, folders=True)
