# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import datetime
import os
from os import makedirs, remove, rmdir, stat, walk
from os.path import exists, join

import fpdf
import wx
from pubsub import pub

from .atlevents import EVT_NEW_ENTRY
from .logger import get_logger
from .version import APPNAME, VENDOR, VERSION

logger = get_logger()


def cleanup(path, span):
    logger.info("cleaning up cache")
    cdate = datetime.datetime.now()
    for (dirpath, dirnames, filenames) in walk(path, topdown=False):
        # delete files in dirs
        for fname in filenames:
            f = join(dirpath, fname)
            stat_result = stat(f)
            mtime = stat_result.st_mtime
            fdate = datetime.datetime.fromtimestamp(mtime)
            if cdate - fdate >= datetime.timedelta(days=span):
                try:
                    remove(f)
                except OSError:
                    pass
                else:
                    logger.info(f"deleted file {f}")
        # now delete empty dirs
        try:
            rmdir(dirpath)
        except OSError:
            pass
            # if sys.exc_info()[1].errno == errno.ENOTEMPTY:
            #     pass
            # else:
            #     raise
        else:
            logger.info(f"deleted dir {dirpath}")
    logger.info("cache cleanup done")


def make_path(path, dt):
    y = str(datetime.datetime.now().year)
    m = "{0:02}_{1}".format(
        dt.GetMonth(),
        dt.GetMonthName(dt.GetMonth())
    )
    newpath = join(path, y, m)
    if not exists(newpath):
        makedirs(newpath)
    return newpath


def make_daily_filename(path, ext, dt):
    d1 = d2 = "{0:02}_{1}".format(
        dt.GetDay(),
        dt.GetWeekDayName(dt.GetWeekDay())
    )

    fpath = join(make_path(path, dt), d1 + ext)
    nr = 0
    while exists(fpath):
        nr += 1
        d1 = "{0}-{1:02}".format(d2, nr)
        fpath = join(make_path(path, dt), d1 + ext)
    return fpath


def make_monthly_filename(path, ext, dt):
    y = str(dt.GetCurrentYear())
    m = "{0:02}_{1}".format(
        dt.GetMonth(),
        dt.GetMonthName(dt.GetMonth())
    )
    fname = join(path, y, m + ext)

    nr = 0
    while exists(fname):
        nr += 1
        m2 = f"{m}-{nr:02}{ext}"
        fname = join(path, y, m2)
    return fname


def make_filename2():
    dt = wx.DateTime()
    return f"{dt.GetCurrentYear()} " \
           f"{dt.GetCurrentMonth():02} " \
           f"{dt.GetMonthName(dt.GetCurrentMonth())}" \
           f".pdf"


def create_pdf(fname, title, content):
    pdf = LogPrinter('P', 'mm', 'A4')
    pdf.set_author('{0} {1}'.format(APPNAME, VERSION))
    pdf.set_creator('{0} {1} {2}'.format(APPNAME, VERSION, VENDOR))
    # pdf.set_subject(
    #     u'Ereignisspeicher der Brandmeldeanlage Werk Bremervörde'
    # )

    pdf.set_title(title)
    pdf.set_keywords('BMA,Brandmeldeanlage,Ereignisspeicher')
    pdf.set_margins(left=30, top=20, right=20)
    pdf.alias_nb_pages()
    pdf.add_page()
    # pdf.cell(w=160, h=250)
    pdf.set_font('Courier', style='', size=8)
    pdf.multi_cell(w=0, h=3, txt=content, border=0)
    # pdf.write(3, self._content)
    pdf.output(fname, 'F')
    logger.info(f"pdf written to {fname}")


class PdfSaver(object):
    def __init__(self, parent, logbook, data_dir):
        self.parent = parent
        self.logbook = logbook
        self._content = ''
        self._last_dt = wx.DateTime().Today()  # date of last saving
        self.cache_dir = os.path.join(
            wx.StandardPaths.Get().GetTempDir(), '.atl-cache'
        )
        self.pdf_dir = os.path.join(data_dir, 'Ereignisspeicher')
        parent.Bind(EVT_NEW_ENTRY, self.on_new_entry)
        pub.subscribe(self.save_and_cleanup_when_needed, 'DailyTimer')

    def on_new_entry(self, event):
        event.Skip()
        for line in self.logbook[-1]['raw_event']:
            self._content += line + '\n'
        self._content += '\n'
        # TODO: create temp cache file and check on startup if it exists
        #       (could happen in case of app crash)

    def save_and_cleanup_when_needed(self):
        logger.debug('save_and_cleanup_when_needed')
        dt = wx.DateTime().Now()

        if self._content:
            # create a daily cache file
            txt_file = make_daily_filename(self.cache_dir, '.log', dt)
            with open(txt_file, 'w', encoding='utf8') as fh:
                fh.writelines(self._content)

            # create daily pdf
            self.daily_pdf(dt)

        # create a monthly pdf if we have a month(/year) change
        if (
            dt.GetMonth() > self._last_dt.GetMonth() or
            (
                dt.GetYear() > self._last_dt.GetYear() and
                dt.GetMonth() > self._last_dt.GetMonth() - 12
            )
        ):
            self._last_dt = wx.DateTime().Today()
            # pepare the monthly pdf document
            self.monthly_pdf(dt)

        # delete files older than x days
        cleanup(self.pdf_dir, 33)  # TODO: make span configurable
        cleanup(self.cache_dir, 33)  # keep at least 31 days for monthly

    def monthly_pdf(self, dt):
        logger.debug('monthly_pdf')
        dt -= wx.DateSpan(months=1)
        src_path = make_path(self.cache_dir, dt)
        pdf_file = make_monthly_filename(self.pdf_dir, '.pdf', dt)

        files = []
        for (dirpath, dirnames, filenames) in walk(src_path):
            files.extend(filenames)
            break
        content = ''
        for fname in files:
            with open(join(src_path, fname), 'r', encoding='utf8') as fh:
                txt = fh.read()
                content += txt
        title = f"Ereignisspeicher " \
                f"{dt.GetMonthName(dt.GetMonth())} {dt.GetYear()}"
        create_pdf(pdf_file, title, content)

    def daily_pdf(self, dt):
        logger.debug('daily_pdf')
        pdf_file = make_daily_filename(self.pdf_dir, '.pdf', dt)

        # TODO: Sicherstellen das Ereignisse nicht auf nächste Seite überlaufen
        date = dt - wx.DateSpan(days=1)
        title = f'Ereignisspeicher vom {date.FormatDate()}'
        create_pdf(pdf_file, title, self._content)
        self._content = ''


class LogPrinter(fpdf.FPDF):
    def __init__(self, *args, **kwargs):
        super(LogPrinter, self).__init__(*args, **kwargs)

    def header(self):
        self.set_y(5)
        self.set_font('Arial', style='', size=8)
        self.cell(
            w=0,
            h=10,
            txt='Ereignisspeicher vom '
                + wx.DateTime().Today().FormatDate(),
            border=0,
            ln=0,
            align='C',
            fill=0,
            link=''
        )
        self.line(0, 18, 210, 18)
        self.ln(18)

    def footer(self):
        self.set_y(-13)
        self.set_font('Arial', style='', size=8)
        self.cell(
            w=0,
            h=10,
            txt='Seite ' + str(self.page_no()) + '/{nb}',
            border=0,
            ln=0,
            align='C',
            fill=0,
            link=''
        )
        self.line(0, 280, 210, 280)
