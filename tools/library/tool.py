from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(id='library', title=texts.TITLE, order=60, widget='tools.library.ui:LibraryPage',
                description=texts.DESCRIPTION, output='Library', accepts=('video',), icon='books',
                explorer=texts.EXPLORER, folders=True)
