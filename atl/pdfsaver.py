# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging
import os

import fpdf
import wx
from pubsub import pub

from atl.version import APPNAME, VENDOR, VERSION


logger = logging.getLogger('atl.logbook')


def make_filename():
    dt = wx.DateTime()
    y = str(dt.GetCurrentYear())
    m = "{0:02} {1}".format(
        dt.GetCurrentMonth(),
        dt.GetMonthName(dt.GetCurrentMonth())
    )
    path = os.path.join(y, m)
    if not os.path.exists(path):
        os.makedirs(path)

    d1 = d2 = "{0:02} {1}".format(
        dt.Today().GetDay(),
        dt.GetWeekDayName(dt.Today().GetDay())
    )
    nr = 0
    while os.path.exists(os.path.join(path, d1 + ".pdf")):
        nr += 1
        d1 = "{0}-{1:02}".format(d2, nr)
    return os.path.join(path, d1 + ".pdf")


class PdfSaver(object):
    def __init__(self, logbook):
        self.logbook = logbook
        self._content = ''
        pub.subscribe(self.on_new_entry, 'NewEntry')
        pub.subscribe(self.on_save_daily, 'SaveTimer')

    def on_new_entry(self):
        for line in self.logbook[-1]['raw_event']:
            self._content += line + '\n'
        self._content += '\n'

    def on_save_daily(self):
        f = make_filename()
        logger.debug(f"on_save_daily, file: {f}")
        # TODO: Sicherstellen das Ereignisse nicht auf nächste Seite überlaufen

        pdf = LogPrinter('P', 'mm', 'A4')
        pdf.set_author(u'{0} {1}'.format(APPNAME, VERSION))
        pdf.set_creator(u'{0} {1} {2}'.format(APPNAME, VERSION, VENDOR))
        # pdf.set_subject(
        #     u'Ereignisspeicher der Brandmeldeanlage Werk Bremervörde'
        # )
        pdf.set_title(
            u'Ereignisspeicher der Brandmeldeanlage Werk Bremervörde')
        pdf.set_keywords(u'BMA Brandmeldeanlage Ereignisspeicher')
        pdf.set_margins(left=30, top=20, right=20)
        pdf.alias_nb_pages()
        pdf.add_page()
        # pdf.cell(w=160, h=250)
        pdf.set_font("Courier", style='', size=8)
        pdf.multi_cell(w=0, h=3, txt=self._content, border=0)
        # pdf.write(3, self._content)
        pdf.output(f, 'F')
        self._content = ''
        self._dirty = False


class LogPrinter(fpdf.FPDF):
    def __init__(self, *args, **kwargs):
        super(LogPrinter, self).__init__(*args, **kwargs)

    def header(self):
        return
        # self.set_y(5)
        # self.set_font('Arial', style='', size=8)
        # self.cell(
        #     w=0,
        #     h=10,
        #     txt='Ereignisspeicher vom '
        #         + wx.DateTime().Today().FormatDate(),
        #     border=0,
        #     ln=0,
        #     align='C',
        #     fill=0,
        #     link=''
        # )
        # self.line(0, 18, 210, 18)
        # self.ln(18)

    def footer(self):
        return
        # self.set_y(-13)
        # self.set_font('Arial', style='', size=8)
        # self.cell(
        #     w=0,
        #     h=10,
        #     txt='Seite ' + str(self.page_no()) + '/{nb}',
        #     border=0,
        #     ln=0,
        #     align='C',
        #     fill=0,
        #     link=''
        # )
        # self.line(0, 280, 210, 280)

