#!/usr/bin/env python3
"""Remove only obsolete indicator and statusnotifier entries from an XFCE panel profile."""
import io
import re
import sys
import tarfile
from pathlib import Path


def clean(text):
    ids = set(re.findall(r"(?m)^/plugins/plugin-(\d+)\s+(?:string\s+)?['\"]?(?:indicator|statusnotifier)['\"]?\s*$", text))
    if not ids:
        return text
    result = []
    for line in text.splitlines(keepends=True):
        m = re.match(r'^/plugins/plugin-(\d+)(?:/|\s|$)', line)
        if m and m[1] in ids:
            continue
        if re.match(r'^/panels/panel-\d+/plugin-ids\s+', line):
            a, b, c = line.partition('[')
            values, end, tail = c.partition(']')
            if not b or not end:
                raise ValueError('Formato inesperado de plugin-ids')
            tokens = values.split(',') if values.strip() else []
            if any(not re.fullmatch(r'\s*<\s*(?:u?int32\s+)?\d+\s*>\s*', t) for t in tokens):
                raise ValueError('Formato inesperado de IDs de plugins')
            kept = [t for t in tokens if re.search(r'\d+\s*>', t).group().rstrip('> ').strip() not in ids]
            line = a+b+', '.join(t.strip() for t in kept)+end+tail
        result.append(line)
    return ''.join(result)


def patch(src, dst):
    with tarfile.open(src, 'r:*') as inp, tarfile.open(dst, 'w:bz2') as out:
        count = 0
        for member in inp:
            data = inp.extractfile(member) if member.isfile() else None
            if member.isfile() and Path(member.name).name == 'config.txt':
                raw = data.read().decode('utf-8')
                if not re.search(r'(?m)^/panels/panel-\d+/plugin-ids\s+', raw):
                    raise ValueError('Perfil XFCE sem lista de plugins reconhecível')
                new = clean(raw).encode('utf-8')
                member.size = len(new)
                data = io.BytesIO(new)
                count += 1
            out.addfile(member, data)
        if count != 1:
            raise ValueError('Esperado um config.txt no perfil Chicago95')

if __name__ == '__main__':
    patch(*sys.argv[1:])
