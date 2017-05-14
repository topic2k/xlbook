# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import datetime
import os
import tempfile
from os import makedirs, remove, rmdir, stat, walk
from os.path import exists, join

import fpdf
from pubsub import pub

from . import logger
from .metadata import __app__, __vendor__, __version__


@logger.log_it
def cleanup(path, span):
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


@logger.log_it_with_return
def make_path(path, dt):
    y = str(datetime.datetime.now().year)
    m = "{0:02}_{1}".format(dt.month, dt.strftime('%B'))
    newpath = join(path, y, m)
    if not exists(newpath):
        makedirs(newpath)
    return newpath


@logger.log_it_with_return
def make_daily_filename(path, ext, dt):
    d1 = d2 = "{0:02}_{1}".format(
        dt.day
        ,
        dt.strftime('%A')
    )

    fpath = join(make_path(path, dt), d1 + ext)
    nr = 0
    while exists(fpath):
        nr += 1
        d1 = "{0}-{1:02}".format(d2, nr)
        fpath = join(make_path(path, dt), d1 + ext)
    return fpath


@logger.log_it_with_return
def make_monthly_filename(path, ext, dt):
    y = str(datetime.datetime.now().year)
    m = "{0:02}_{1}".format(dt.month, dt.strftime("%B"))
    fname = join(path, y, m + ext)

    nr = 0
    while exists(fname):
        nr += 1
        m2 = f"{m}-{nr:02}{ext}"
        fname = join(path, y, m2)
    return fname


# @logger.log_it_with_return
# def make_filename2():
#     dt = datetime.datetime.now()
#     return f"{dt.year} " \
#            f"{dt.month:02} " \
#            f"{dt.strftime('%B')}" \
#            f".pdf"


@logger.log_it
def create_pdf(fname, title, content):
    pdf = LogPrinter('P', 'mm', 'A4')
    pdf.set_author('{0} {1}'.format(__app__, __version__))
    pdf.set_creator('{0} {1} {2}'.format(__app__, __version__, __vendor__))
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
    @logger.log_it
    def __init__(self, parent, pdf_dir, status):
        self.parent = parent
        self._content = ''
        self._is_running = status
        self._last_dt = datetime.datetime.now()  # date of last saving
        self.cache_dir = os.path.join(tempfile.gettempdir(), '.atl-cache')
        self.pdf_dir = pdf_dir
        if status:
            self.start()

    @logger.log_it
    def start(self):
        if self._is_running:
            return
        self._is_running = True
        self._content = ''
        self._last_dt = datetime.datetime.now()  # date of last saving
        pub.subscribe(self.save_and_cleanup_when_needed, 'DailyTimer')

    @logger.log_it
    def stop(self):
        if self._is_running:
            self._is_running = False
            pub.unsubscribe(self.save_and_cleanup_when_needed, 'DailyTimer')
        self.save_and_cleanup_when_needed()

    @logger.log_it
    def start_stop(self, status):
        if self._is_running and not status:
            self.stop()
        elif not self._is_running and status:
            self.start()

    def set_data_dir(self, path):
        self.pdf_dir = path

    def append_text(self, txt):
        self._content += txt
        # TODO: create temp cache file and check on startup if it exists
        #       (could happen in case of app crash)

    @logger.log_it
    def save_and_cleanup_when_needed(self):
        dt = datetime.datetime.now()

        if self._content:
            # create a daily cache file
            txt_file = make_daily_filename(self.cache_dir, '.log', dt)
            with open(txt_file, 'w', encoding='utf8') as fh:
                fh.writelines(self._content)

            # create daily pdf
            self.daily_pdf(dt)

        # create a monthly pdf if we have a month(/year) change
        if (
            dt.month > self._last_dt.month or
            (
                dt.year > self._last_dt.year and
                dt.month > self._last_dt.month - 12
            )
        ):
            self._last_dt = datetime.datetime.now()
            # pepare the monthly pdf document
            self.monthly_pdf(dt)

        # delete files older than x days
        cleanup(self.pdf_dir, 33)  # TODO: make span configurable
        cleanup(self.cache_dir, 33)  # keep at least 31 days for monthly

    @logger.log_it
    def monthly_pdf(self, dt):
        mdt = dt.replace(month=dt.month-1)

        src_path = make_path(self.cache_dir, mdt)
        pdf_file = make_monthly_filename(self.pdf_dir, '.pdf', mdt)

        files = []
        for (dirpath, dirnames, filenames) in walk(src_path):
            files.extend(filenames)
            break
        content = ''
        for fname in files:
            with open(join(src_path, fname), 'r', encoding='utf8') as fh:
                txt = fh.read()
                content += txt
        title = f"Ereignisspeicher {mdt.strftime('%B')} {mdt.year}"
        create_pdf(pdf_file, title, content)

    @logger.log_it
    def daily_pdf(self, dt):
        pdf_file = make_daily_filename(self.pdf_dir, '.pdf', dt)

        # TODO: Sicherstellen das Ereignisse nicht auf nächste Seite überlaufen
        date = dt - datetime.timedelta(days=1)
        title = f'Ereignisspeicher vom {date.strftime("%x")}'
        create_pdf(pdf_file, title, self._content)
        self._content = ''


class LogPrinter(fpdf.FPDF):
    @logger.log_it
    def __init__(self, *args, **kwargs):
        super(LogPrinter, self).__init__(*args, **kwargs)

    @logger.log_it
    def header(self):
        self.set_y(5)
        self.set_font('Arial', style='', size=8)
        self.cell(
            w=0,
            h=10,
            txt='Ereignisspeicher vom '
                + datetime.date.today().strftime("%x"),
            border=0,
            ln=0,
            align='C',
            fill=0,
            link=''
        )
        self.line(0, 18, 210, 18)
        self.ln(18)

    @logger.log_it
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
