# -*- coding: utf-8 -*-

import os
from pyupdater.cli import main
from dsdev_utils.system import get_system

os.environ['PYTHONHASHSEED'] = '8'

meta = dict()
with open(r'src/atl/__init__.py', 'rt') as fh:
    x = exec(fh.read(), meta)

main([
    'build',
    '--pyinstaller-log-info',
    '--app-version', meta['__version__'],
    f'{get_system()}.spec',
])

main([
    'pkg',
    '--process',
    '--sign',
])

main([
    'upload',
    # '--keep',
    '--service', 'SCP',
])
