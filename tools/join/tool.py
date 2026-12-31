from core.toolkit import ToolSpec

from . import texts

TOOL = ToolSpec(id='join', title=texts.TITLE, order=80, widget='tools.join.ui:JoinPage',
                description=texts.DESCRIPTION, output='Joined', accepts=('video',), icon='arrows-merge',
                explorer=texts.EXPLORER, folders=True)
