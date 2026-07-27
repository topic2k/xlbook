# -*- coding: utf-8 -*-
# Copyright (C) 2024 Junie
#
# One-off helper used to (re)generate the binary .xls fixture used by
# tests/test_read_xls.py. Requires ``xlwt`` (not a runtime dependency of
# xlbook). Run with: uv run python tests/_gen_sample_xls.py
import datetime
import os

import xlwt

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, 'data')
os.makedirs(DATA_DIR, exist_ok=True)

wb = xlwt.Workbook()

ws = wb.add_sheet('Data')

plain = xlwt.easyxf()
bold = xlwt.easyxf('font: bold on; align: horiz center, vert center')
date_style = xlwt.easyxf(num_format_str='DD.MM.YYYY')
num_style = xlwt.easyxf(num_format_str='0.00')
border_style = xlwt.easyxf('borders: top thin, bottom thin, left thin, right thin')

ws.write(0, 0, 'Hello', plain)
ws.write(0, 1, 'World', bold)
ws.write(1, 0, 42, plain)
ws.write(1, 1, 3.14159, num_style)
ws.write(2, 0, datetime.datetime(2024, 1, 15), date_style)
ws.write(3, 0, True, plain)
ws.write(4, 0, 'Bordered', border_style)

ws2 = wb.add_sheet('Second')
ws2.write(0, 0, 'Sheet2', plain)
ws2.write(1, 0, 100, plain)

out = os.path.join(DATA_DIR, 'sample.xls')
wb.save(out)
print('wrote', out)
