from core.toolkit import EXTRAS, ToolSpec

from . import texts

TOOL = ToolSpec(id='images', title=texts.TITLE, order=20, widget='tools.images.ui:ImagesPage',
                description=texts.DESCRIPTION, section=EXTRAS, output='Images', accepts=('image',), icon='image',
                explorer=texts.EXPLORER, folders=True)
