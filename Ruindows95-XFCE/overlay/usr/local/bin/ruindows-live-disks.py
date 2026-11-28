#!/usr/bin/env python3
"""Resolve Archiso boot media to physical backing disks. Fail closed."""
import os
import pathlib
import re
import shlex
import stat
import subprocess
import sys


def run(*args):
    return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL).strip()


def block_number(path):
    s = os.stat(path)
    if not stat.S_ISBLK(s.st_mode):
        raise ValueError(f'Não é dispositivo de bloco: {path}')
    return f'{os.major(s.st_rdev)}:{os.minor(s.st_rdev)}'


def mount_number(path, exact=True):
    return run('findmnt', '-nro', 'MAJ:MIN', '-M' if exact else '-T', path)


def backing_disks(number, seen=frozenset()):
    if not re.fullmatch(r'\d+:\d+', number) or number in seen:
        raise ValueError(f'Dispositivo inválido ou circular: {number}')
    node = pathlib.Path('/sys/dev/block', number).resolve(strict=True)
    seen = seen | {number}
    if (node / 'partition').exists():
        return backing_disks((node.parent / 'dev').read_text().strip(), seen)
    slaves = list((node / 'slaves').glob('*'))
    if slaves:
        return set().union(*(backing_disks((s / 'dev').read_text().strip(), seen) for s in slaves))
    if node.name.startswith('loop'):
        path = run('losetup', '-nO', 'BACK-FILE', '/dev/' + node.name)
        if not path.startswith('/') or not os.path.isfile(path):
            raise ValueError(f'Arquivo de origem do loop inacessível: {path}')
        return backing_disks(mount_number(path, False), seen)
    if node.name.startswith(('ram', 'zram', 'dm-', 'md')):
        raise ValueError(f'Origem física desconhecida: {node.name}')
    # Use major:minor rather than assuming /dev/sdX or relying on labels.
    return {number}


def boot_disks():
    errors = []
    detected = set()
    for path in ('/run/archiso/bootmnt', '/run/archiso/img_dev'):
        try:
            number = mount_number(path)
        except subprocess.CalledProcessError:
            continue
        try:
            disks = backing_disks(number)
            detected.update(disks)
        except (OSError, ValueError, subprocess.CalledProcessError) as e:
            errors.append(str(e))
    if detected and not errors:
        return detected
    # Copy-to-RAM or different mount layout: resolve explicit boot parameters.
    args = dict(x.split('=', 1) for x in shlex.split(pathlib.Path('/proc/cmdline').read_text()) if '=' in x)
    devices = []
    for key in ('archisodevice', 'img_dev'):
        value = args.get(key, '')
        if value.startswith('/dev/'):
            devices.append(value)
        elif value.startswith(('UUID=', 'LABEL=', 'PARTUUID=', 'PARTLABEL=')):
            devices.extend(run('blkid', '-o', 'device', '-t', value).splitlines())
    for key, tag in [('archisolabel', 'LABEL'), ('archisosearchuuid', 'UUID')]:
        if args.get(key):
            try:
                devices.extend(run('blkid', '-o', 'device', '-t', tag+'='+args[key]).splitlines())
            except subprocess.CalledProcessError:
                pass
    if devices:
        return detected | set().union(*(backing_disks(block_number(d)) for d in devices))
    raise ValueError('Origem da mídia Live não identificada. '+ '; '.join(errors))


def main():
    try:
        disks = boot_disks()
        if not disks:
            raise ValueError('Nenhum dispositivo de origem encontrado')
        print('\n'.join(sorted(disks)))
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
