# -*- coding: utf-8 -*-

# pip install --no-deps -e .

from setuptools import setup


with open(r'src/xlbook/__init__.py') as fh:
    while fh.readable():
        v = fh.readline()
        print(repr(v))
        if v.strip().startswith('__version__'):
            version = eval(v.split()[2])
            break
        elif v == '':
            raise NameError('__version__ string not found')

setup(
    name='xlbook',
    version=version,
    description='spreadsheet widget based on wxPython',
    packages=['xlbook'],
    options={},
    scripts=[],
    data_files=[],
    install_requires=['xlwt', 'xlrd', 'defaultlist', 'openpyxl', 'lxml']  # , 'wx'
)
