# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import os

import wx
from wx.adv import HyperlinkCtrl
from wx.lib.scrolledpanel import ScrolledPanel

from ..ids import ids
from ..images import get_logo
from ..metadata import __app__, __author__, __copyright_year__, \
    __vendor_full__, __version__
from ..utils import get_config_dir


class AboutDialog(wx.Dialog):
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=ids.DLG_ABOUT,
            title='Über',
            size=(650, 500),
            style=wx.CLOSE_BOX | wx.DEFAULT_FRAME_STYLE | wx.TAB_TRAVERSAL
        )
        self.SetSizeHints((650, 600), wx.DefaultSize)

        datadir = get_config_dir()
        cfg_layout = os.path.join(datadir, 'Layout.cfg')
        cfg_name = u'%s.cfg' % __app__
        cfg_prefs = os.path.join(datadir, cfg_name)
        cfg_empty = os.path.join(datadir, 'Empty.cfg')  # TODO: User-Documnets
        cfg_template = os.path.join(datadir, 'Template.cfg')
        logname = __app__ + u'.exe.log'
        ad = os.environ['APPDATA']
        logfile = os.path.join(ad, logname)

        font_normal = wx.Font(
            9,
            wx.FONTFAMILY_DEFAULT,
            wx.FONTSTYLE_NORMAL,
            wx.FONTWEIGHT_NORMAL
        )
        font_italic = wx.Font(
            9,
            wx.FONTFAMILY_DEFAULT,
            wx.FONTSTYLE_ITALIC,
            wx.FONTWEIGHT_NORMAL
        )
        font_fixed = wx.Font(
            9,
            wx.FONTFAMILY_MODERN,
            wx.FONTSTYLE_NORMAL,
            wx.FONTWEIGHT_NORMAL
        )

        szr_frame = wx.BoxSizer(wx.VERTICAL)
        pnl_main = wx.Panel(self, wx.ID_ANY)
        szr_main = wx.BoxSizer(wx.VERTICAL)
        szr_logo_info = wx.BoxSizer(wx.HORIZONTAL)

        bmp = get_logo()
        bitmap = wx.StaticBitmap(pnl_main, wx.ID_ANY, bmp)
        szr_logo_info.Add(bitmap, 0, wx.ALL, 15)

        szr_prog_info = wx.BoxSizer(wx.VERTICAL)

        st1 = wx.StaticText(pnl_main, wx.ID_ANY, __app__)
        st1.SetFont(wx.Font(
            28,
            wx.FONTFAMILY_DEFAULT,
            wx.FONTSTYLE_NORMAL,
            wx.FONTWEIGHT_NORMAL,
            False,
            'Segoe UI Semibold'
        ))
        szr_prog_info.Add(st1, 0, wx.ALIGN_CENTER_HORIZONTAL, 5)

        st2 = wx.StaticText(
            pnl_main,
            wx.ID_ANY,
            f'Version {__version__} (1.Q 2017)')
        st2.SetFont(font_normal)
        szr_prog_info.Add(st2, 0, wx.ALIGN_CENTER_HORIZONTAL, 5)

        st3 = wx.StaticText(
            pnl_main, wx.ID_ANY, __copyright_year__ + " " + __author__
        )
        st3.SetFont(font_normal)
        szr_prog_info.Add(st3, 0, wx.TOP | wx.ALIGN_CENTER_HORIZONTAL, 3)
        st3 = wx.StaticText(
            pnl_main, wx.ID_ANY, __copyright_year__ + " " + __vendor_full__
        )
        st3.SetFont(font_normal)
        szr_prog_info.Add(st3, 0, wx.TOP | wx.ALIGN_CENTER_HORIZONTAL, 3)

        szr_links = wx.BoxSizer(wx.HORIZONTAL)
        link1 = HyperlinkCtrl(
            pnl_main,
            wx.ID_ANY,
            'www.atlogger.de',
            'http://www.atlogger.de'
        )
        link1.SetFont(font_normal)
        szr_links.Add(link1, 0, wx.RIGHT, 5)

        link2 = HyperlinkCtrl(
            pnl_main,
            wx.ID_ANY,
            'info@atlogger.de',
            'mailto:info@atlogger.de'
        )
        link2.SetFont(font_normal)
        szr_links.Add(link2, 0, wx.LEFT, 5)
        szr_prog_info.Add(szr_links, 0, wx.ALIGN_CENTER_HORIZONTAL, 5)

        szr_logo_info.Add(
            szr_prog_info,
            0,
            wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.RIGHT,
            15
        )

        szr_main.Add(szr_logo_info, 0, wx.ALIGN_CENTER_HORIZONTAL, 5)

        scroll_panel = ScrolledPanel(pnl_main, wx.ID_ANY, style=wx.VSCROLL)

        szr_scroll = wx.BoxSizer(wx.VERTICAL)
        szr_scroll.AddSpacer(15)

        st16 = wx.StaticText(scroll_panel, wx.ID_ANY, 'Pfade && Dateien')
        st16.SetFont(font_italic)

        szr_scroll.Add(st16, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.ALL, 5)

        sl3 = wx.StaticLine(scroll_panel, wx.ID_ANY, style=wx.LI_HORIZONTAL)
        szr_scroll.Add(
            sl3,
            0,
            wx.ALIGN_CENTER_HORIZONTAL | wx.EXPAND | wx.LEFT | wx.RIGHT,
            120
        )

        szr_path = wx.FlexGridSizer(0, 2, 0, 30)

        st19 = wx.StaticText(scroll_panel, wx.ID_ANY, 'Fensterpositionen')
        szr_path.Add(st19, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        st20 = wx.StaticText(scroll_panel, wx.ID_ANY, cfg_layout)
        szr_path.Add(
            st20, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_RIGHT | wx.ALL, 5
        )

        st21 = wx.StaticText(scroll_panel, wx.ID_ANY, 'Einstellungen')
        szr_path.Add(st21, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        st22 = wx.StaticText(scroll_panel, wx.ID_ANY, cfg_prefs)
        szr_path.Add(
            st22, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_RIGHT | wx.ALL, 5
        )

        st23 = wx.StaticText(scroll_panel, wx.ID_ANY, 'Leere Tabellenvorlage')
        szr_path.Add(st23, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        st24 = wx.StaticText(scroll_panel, wx.ID_ANY, cfg_empty)
        szr_path.Add(
            st24, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_RIGHT | wx.ALL, 5
        )

        st25 = wx.StaticText(
            scroll_panel, wx.ID_ANY, 'Vorlage Wartungstabelle'
        )
        szr_path.Add(st25, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        st26 = wx.StaticText(scroll_panel, wx.ID_ANY, cfg_template)
        szr_path.Add(
            st26, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_RIGHT | wx.ALL, 5
        )

        st30 = wx.StaticText(scroll_panel, wx.ID_ANY, 'Fehlerprotokoll')
        szr_path.Add(st30, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        st31 = wx.StaticText(scroll_panel, wx.ID_ANY, logfile)
        szr_path.Add(
            st31, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_RIGHT | wx.ALL, 5
        )

        szr_scroll.Add(szr_path, 1, wx.ALIGN_CENTER_HORIZONTAL | wx.TOP, 5)

        szr_scroll.AddSpacer(35)

        st27 = wx.StaticText(scroll_panel, wx.ID_ANY, u"Lizenzinformationen")
        st27.SetFont(font_italic)
        szr_scroll.Add(st27, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.ALL, 5)

        sl4 = wx.StaticLine(scroll_panel, wx.ID_ANY, style=wx.LI_HORIZONTAL)
        szr_scroll.Add(
            sl4, 0,
            wx.ALIGN_CENTER_HORIZONTAL | wx.EXPAND | wx.LEFT | wx.RIGHT,
            120
        )

        st28 = wx.StaticText(
            scroll_panel,
            wx.ID_ANY,
            'Das Programm darf in unveränderter Form genutzt '
            'und weiterverbreitet werden.'
        )
        st28.SetFont(font_fixed)
        szr_scroll.Add(st28, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.ALL, 5)

        szr_scroll.AddSpacer(35)

        st29 = wx.StaticText(
            scroll_panel, wx.ID_ANY, 'weitere Lizenzinformationen'
        )
        st29.SetFont(font_italic)
        szr_scroll.Add(st29, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.ALL, 5)

        sl5 = wx.StaticLine(scroll_panel, wx.ID_ANY, style=wx.LI_HORIZONTAL)
        szr_scroll.Add(
            sl5, 0,
            wx.ALIGN_CENTER_HORIZONTAL | wx.EXPAND | wx.LEFT | wx.RIGHT,
            120
        )

        szr_licences = wx.FlexGridSizer(0, 2, 0, 30)
        for key in licences:
            obj = HyperlinkCtrl(
                scroll_panel,
                wx.ID_ANY,
                label=key,
                url=licences[key]['home']
            )
            lic = HyperlinkCtrl(
                scroll_panel,
                wx.ID_ANY,
                label=licences[key]['lictype'],
                url=licences[key]['licurl']
            )
            szr_licences.Add(obj, 0, wx.ALL | wx.ALIGN_RIGHT, 2)
            szr_licences.Add(lic, 0, wx.ALL, 2)

        szr_scroll.Add(szr_licences, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.ALL, 3)
        szr_scroll.AddSpacer(35)

        st30 = wx.StaticText(scroll_panel, wx.ID_ANY, 'Icons & Symbole')
        st30.SetFont(font_italic)
        szr_scroll.Add(st30, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.ALL, 5)

        sl6 = wx.StaticLine(scroll_panel, wx.ID_ANY, style=wx.LI_HORIZONTAL)
        szr_scroll.Add(
            sl6, 0,
            wx.ALIGN_CENTER_HORIZONTAL | wx.EXPAND | wx.LEFT | wx.RIGHT,
            120
        )

        st31 = wx.StaticText(scroll_panel, wx.ID_ANY, iconText)
        st31.SetFont(font_fixed)
        szr_scroll.Add(st31, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.ALL, 5)

        szr_scroll.AddSpacer(50)

        scroll_panel.SetSizerAndFit(szr_scroll)
        scroll_panel.SetupScrolling(False, True)

        szr_main.Add(scroll_panel, 1, wx.ALL | wx.EXPAND, 15)

        pnl_main.SetSizerAndFit(szr_main)

        szr_frame.Add(pnl_main, 1, wx.ALIGN_CENTER | wx.EXPAND, 0)

        self.SetSizer(szr_frame)
        self.Centre(wx.BOTH)


licences = {
    # '': {'home': '',
    #              'lictype': '',
    #              'licurl': ''
    # },
    'Python': {
        'home': 'https://www.python.org',
        'lictype': 'PSF - GPL compatible',
        'licurl': 'https://docs.python.org/3.6/license.html'
    },
    'wxPython': {
        'home': 'http://www.wxpython.org',
        'lictype': 'wxWindows Library Licence',
        'licurl': 'http://wxwidgets.org/about/licence/'
    },
    'xlrd': {
        'home': 'http://www.python-excel.org/',
        'lictype': 'BSD-style licence',
        'licurl': 'https://github.com/python-excel/'
                  'xlrd/blob/master/xlrd/licences.py'
    },
    'xlwt': {
        'home': 'http://www.python-excel.org/',
        'lictype': 'BSD-style licence',
        'licurl': 'https://github.com/python-excel/'
                  'xlwt/blob/master/docs/licenses.rst'
    },
    'pySerial': {
        'home': 'http://pyserial.sf.net/',
        'lictype': 'released under a free software license',
        'licurl': 'http://pyserial.sourceforge.net/appendix.html#license'
    },
    'pywin32': {
        'home': 'http://sourceforge.net/projects/pywin32/',
        'lictype': 'OSI Approved : Python Software Foundation License',
        'licurl': 'http://opensource.org/licenses/Python-2.0'
    },
    'adodbapi': {
        'home': 'http://adodbapi.sourceforge.net',
        'lictype': 'LGPL license',
        'licurl': 'http://opensource.org/licenses/LGPL-2.1'
    },
}

iconText = '''
Verwendete Symbole/Icons sind von folgenden Icon-Packs/Autoren:

    #  wxPython stock icons

    #  Newsfire icon by Jonas Rask, Free for commercial use
        (Contact author for permission)
        http://jonasraskphotography.com

    #  FatCow-Farm Fresh Icons v3.80 ,Creative Commons Attribution 3.0 License.
        http://www.fatcow.com/free-icons

    #  Oxygen Icons by Oxygen Team, GNU LGPL 3

    #  Aqua Gloss by Deziner Folio, unknown License
         http://www.dezinerfolio.com/2007/07/17/aqua-gloss-icons-the-psd

'''
