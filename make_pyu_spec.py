# -*- coding: utf-8 -*-

import typing

import setuptools
from pyupdater.cli import main


meta = dict()
with open(r'./src/atl/__init__.py', 'rt') as fh:
    x = exec(fh.read(), meta)

make_spec_args = [
    'make-spec',
    # '--pyinstaller-log-info',
    '--onedir',
    '--windowed',
    '--name', meta['__app__'],
    '--distpath=./.dist',
    '--workpath=./.build',
    '--add-data=./src/atl/images/:atl/images',
]
device_packages: typing.List = setuptools.find_packages('./src/atl/devices/')
for device in device_packages:
    if device.startswith('_'):
        continue
    make_spec_args.extend([
        '--hidden-import', f'atl.devices.{device}',
        '--hidden-import', f'atl.devices.{device}.device',
        '--hidden-import', f'atl.devices.{device}.parser',
        '--add-data', f'./src/atl/devices/{device}/*.py:atl/devices/{device}/',
    ])

make_spec_args.extend([
    '--icon=src/atl/images/Newsfire.ico',
    'src/ATLogger.py',
])
main(make_spec_args)
