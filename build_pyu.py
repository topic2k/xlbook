# -*- coding: utf-8 -*-

from pyupdater.cli import main


meta = dict()
with open(r'./src/atl/__init__.py', 'rt') as fh:
    x = exec(fh.read(), meta)

main([
    'build',
    # '--pyinstaller-log-info',
    '--app-version', meta['__version__'],
    'nix64.spec',
])

main([
    'pkg',
    '--process',
    '--sign',
])

main([
    'upload',
    '--keep',
    '--service', 'SCP',
])
