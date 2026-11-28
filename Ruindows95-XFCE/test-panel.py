import importlib.util
import io
import tarfile
import tempfile
from pathlib import Path
spec=importlib.util.spec_from_file_location('patch_panel','patch-panel.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
original="""/panels/panel-1/plugin-ids [<1>, <2>, <3>, <12>, <15>]
/panels/panel-2/plugin-ids [<2>, <4>, <15>]
/plugins/plugin-1 'applicationsmenu'
/plugins/plugin-2 'indicator'
/plugins/plugin-2/foo true
/plugins/plugin-3 'clock'
/plugins/plugin-12 'indicator'
/plugins/plugin-15 'statusnotifier'
/plugins/plugin-15/foo true
/plugins/plugin-4 'systray'
"""
expected="""/panels/panel-1/plugin-ids [<1>, <3>]
/panels/panel-2/plugin-ids [<4>]
/plugins/plugin-1 'applicationsmenu'
/plugins/plugin-3 'clock'
/plugins/plugin-4 'systray'
"""
assert m.clean(original)==expected
assert m.clean(expected)==expected
with tempfile.TemporaryDirectory() as tmp:
    a,b=Path(tmp)/'a.tar.bz2',Path(tmp)/'b.tar.bz2'
    with tarfile.open(a,'w:bz2') as t:
        for name,raw in [('config.txt',original.encode()),('launcher-1/item.desktop',b'test')]:
            i=tarfile.TarInfo(name); i.size=len(raw); t.addfile(i,io.BytesIO(raw))
    m.patch(a,b)
    with tarfile.open(b) as t:
        assert t.extractfile('config.txt').read().decode()==expected
        assert t.extractfile('launcher-1/item.desktop').read()==b'test'
print('OK: remoção seletiva de indicator e statusnotifier, referências e preservação dos demais plugins e atalhos.')
