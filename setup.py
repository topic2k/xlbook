# -*- coding: utf-8 -*-

# pip install --no-deps -e .

from setuptools import setup

# import xlbook

setup(
    name='xlbook',
    version='0.1.6',  # xlbook.__version__,
    description='spreadsheet widget based on wxPython',
    packages=['xlbook'],
    options={},
    scripts=[],
    data_files=[],
    install_requires=['xlwt', 'xlrd', 'wx', 'defaultlist']
)
