import os, sys
import pytest
@pytest.mark.skipif(sys.platform != 'darwin', reason='Mac')
def test_it(tmp_path):
    from PIL import Image
    import pillow_heif
    pillow_heif.register_heif_opener()
    said = [('start', os.getpriority(os.PRIO_PROCESS, 0))]
    picture = Image.effect_noise((3000, 2000), 60).convert('RGB')
    import time
    for name, more in (('jpg', {}), ('pools none', {'enc_params': {'x265:pools': 'none'}}), ('plain', {}), ('again', {})):
        begun = time.time()
        try:
            picture.save(tmp_path / f'{name}.{"jpg" if name == "jpg" else "heic"}', **more)
            said.append((name, os.getpriority(os.PRIO_PROCESS, 0), round(time.time() - begun, 2)))
        except Exception as e:
            said.append((name, repr(e)))
    raise AssertionError(said)
