# -*- coding: utf-8 -*-

import typing

import PyInstaller.__main__
import setuptools


meta = dict()
with open(r'./src/atl/__init__.py', 'rt') as fh:
    x = exec(fh.read(), meta)

cli_args = [
    # '--debug', 'imports',
    '--noconfirm',
    '--clean',
    # '--onedir',
    '--onefile',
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
    cli_args.extend([
        '--hidden-import', f'atl.devices.{device}',
        '--hidden-import', f'atl.devices.{device}.device',
        '--hidden-import', f'atl.devices.{device}.parser',
        '--add-data', f'./src/atl/devices/{device}/*.py:atl/devices/{device}/',
    ])

cli_args.extend([
    '--icon=src/atl/images/Newsfire.ico',
    'src/ATLogger.py',
])

PyInstaller.__main__.run(cli_args)
