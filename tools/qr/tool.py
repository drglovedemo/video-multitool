from core.toolkit import EXTRAS, ToolSpec

from . import texts

TOOL = ToolSpec(id='qr', title=texts.TITLE, order=10, widget='tools.qr.ui:QrPage', description=texts.DESCRIPTION,
                section=EXTRAS, output='QR codes', accepts=(), icon='qr-code')
