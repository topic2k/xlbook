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
from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter
import pdfminer

from pubsub import pub

from atl.version import APPNAME, VENDOR, VERSION


logger = logging.getLogger('atl.logbook')


def make_filename1():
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


def make_filename2():
    dt = wx.DateTime()
    return f"{dt.GetCurrentYear()} " \
           f"{dt.GetCurrentMonth():02} " \
           f"{dt.GetMonthName(dt.GetCurrentMonth())}" \
           f".pdf"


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
        pdf_file = make_filename1()
        logger.debug(f"on_save_daily, file: {pdf_file}")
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
        pdf.output(pdf_file, 'F')

        self._content = ''
        self._dirty = False

    def merge(self):
        from os import walk
        from os.path import join

        files = []
        for (dirpath, dirnames, filenames) in walk("2017/02 March"):
            files.extend(filenames)
            break


        contents = ''
        for filename in files:
            fname = join("2017/02 March", filename)
            reader = PdfFileReader(fname)
            for page_nr in range(reader.getNumPages()):
                page = reader.getPage(page_nr)
                txt = page.extractText()
                contents += txt

        # merger = PdfFileMerger()
        # for filename in files:
        #     fname = join("2017/02 March", filename)
        #     merger.append(PdfFileReader(open(fname, 'rb')))
        # merger.write("document-output.pdf")
        #

        pdf_file = make_filename2()
        logger.debug(f"on_save_monthly, file: {pdf_file}")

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
        pdf.multi_cell(w=0, h=3, txt=contents, border=0)
        # pdf.write(3, self._content)
        pdf.output(pdf_file, 'F')

def pdf_to_csv(filename):
    from io import StringIO
    from pdfminer.converter import LTChar, TextConverter
    from pdfminer.layout import LAParams
    from pdfminer.pdfparser import PDFDocument, PDFParser
    from pdfminer.pdfinterp import PDFResourceManager, PDFPageInterpreter

    class CsvConverter(TextConverter):
        def __init__(self, *args, **kwargs):
            TextConverter.__init__(self, *args, **kwargs)

        def end_page(self, i):
            from collections import defaultdict
            lines = defaultdict(lambda : {})
            for child in self.cur_item._objs:                #<-- changed
                if isinstance(child, LTChar):
                    (_,_,x,y) = child.bbox
                    line = lines[int(-y)]
                    line[x] = child._text.encode(self.codec) #<-- changed

            for y in sorted(lines.keys()):
                line = lines[y]
                self.outfp.write(";".join(line[x] for x in sorted(line.keys())))
                self.outfp.write("\n")

    # ... the following part of the code is a remix of the
    # convert() function in the pdfminer/tools/pdf2text module
    rsrc = PDFResourceManager()
    outfp = StringIO()
    device = CsvConverter(rsrc, outfp, codec="utf-8", laparams=LAParams())
        # becuase my test documents are utf-8 (note: utf-8 is the default codec)

    doc = PDFDocument()
    fp = open(filename, 'rb')
    parser = PDFParser(fp)
    parser.set_document(doc)
    doc.set_parser(parser)
    doc.initialize('')

    interpreter = PDFPageInterpreter(rsrc, device)

    for i, page in enumerate(doc.get_pages()):
        outfp.write("START PAGE %d\n" % i)
        if page is not None:
            interpreter.process_page(page)
        outfp.write("END PAGE %d\n" % i)

    device.close()
    fp.close()

    return outfp.getvalue()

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

