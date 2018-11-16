# -*- coding: utf-8 -*-

from setuptools import setup
from distutils.util import convert_path

meta = {}
ver_path = convert_path('xlbook/metadata.py')
with open(ver_path) as ver_file:
    exec(ver_file.read(), meta)

setup(
    name='xlbook',
    version=meta['__version__'],
    description='spreadsheet widget based on wxPython',
    packages=['xlbook'],
    options={},
    scripts=[],
    data_files=[],
    install_requires=[]
)
