#!/usr/bin/env python3
import importlib.util
import pathlib
import tempfile
from unittest.mock import patch
import subprocess

spec = importlib.util.spec_from_file_location('live_disks', 'overlay/usr/local/bin/ruindows-live-disks.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
P = pathlib.Path
with tempfile.TemporaryDirectory() as tmp:
    r=P(tmp); sys=r/'sys'; sys.mkdir(); dev=r/'dev'; dev.mkdir()
    def node(name, number, parent=None):
        p=(parent or sys)/name; p.mkdir(); (p/'dev').write_text(number); (p/'slaves').mkdir(); (dev/number).symlink_to(p); return p
    usb=node('sdb','8:16'); part=node('sdb1','8:17',usb); (part/'partition').write_text('1')
    nvme=node('nvme0n1','259:0'); sat=node('sda','8:0'); dm=node('dm-0','253:0'); (dm/'slaves'/'sdb1').symlink_to(part)
    loop=node('loop0','7:0'); iso=r/'boot.iso'; iso.write_text('sample')
    cmdline=r/'cmdline'; cmdline.write_text('archisolabel=RUINDOWS95')
    def fake_path(*args):
        if args[0]=='/sys/dev/block': return dev.joinpath(*args[1:])
        if args[0]=='/proc/cmdline': return cmdline
        return P(*args)
    def command(*args):
        if args[0]=='losetup': return str(iso)
        if args[0]=='blkid': return '/dev/sdb1'
        raise AssertionError(args)
    with patch.object(m.pathlib,'Path',side_effect=fake_path), patch.object(m,'run',side_effect=command), patch.object(m,'mount_number',return_value='8:17'):
        assert m.backing_disks('8:17')=={'8:16'}
        assert m.backing_disks('253:0')=={'8:16'}
        assert m.backing_disks('7:0')=={'8:16'}
        assert m.backing_disks('259:0')=={'259:0'}
        assert m.boot_disks()=={'8:16'}
    with patch.object(m.pathlib,'Path',side_effect=fake_path), patch.object(m,'run',side_effect=command), patch.object(m,'mount_number',side_effect=subprocess.CalledProcessError(1,'findmnt')), patch.object(m,'block_number',return_value='8:17'):
        assert m.boot_disks()=={'8:16'}
        cmdline.write_text('quiet splash')
        try: m.boot_disks()
        except ValueError: pass
        else: raise AssertionError('Mídia desconhecida deveria bloquear')
print('OK: partição USB, disco direto, device mapper, loop ISO, fallback por rótulo e bloqueio sem origem.')
