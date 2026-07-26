# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import importlib
import os
import sys
from collections import OrderedDict
from importlib.metadata import packages_distributions, version as pkg_version, PackageNotFoundError

import wx
from wx.adv import HyperlinkCtrl
from wx.lib.agw.infobar import AutoWrapStaticText
from wx.lib.scrolledpanel import ScrolledPanel

from .ultimatechecklist import UltimateChecklist
from .. import ids
from ..utils import get_data_dir
from ..images import get_logo
from .. import __app__, __author__, __channel__, __copyright_year__, \
    __vendor_full__, __version__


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
    # 'pywin32': {
    #     'home': 'http://sourceforge.net/projects/pywin32/',
    #     'lictype': 'OSI Approved : Python Software Foundation License',
    #     'licurl': 'http://opensource.org/licenses/Python-2.0'
    # },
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


# Zuordnung von Anzeige-/Distributionsname zum Import-Namen des Moduls.
# Wird als Fallback benötigt, wenn in einer gefrorenen Anwendung
# (PyInstaller/Nuitka) die dist-info-Metadaten fehlen und die Version daher
# nicht über importlib.metadata, sondern nur über das importierte Modul
# ermittelt werden kann.
_IMPORT_NAME_FALLBACK = {
    'wxPython': 'wx',
    'pyserial': 'serial',
    'serialx': 'serial',
    'PIL': 'PIL',
    'Pillow': 'PIL',
    'lxml': 'lxml.etree',
}


def _module_version(import_name):
    """Liest ein Versionsattribut aus dem importierten Modul.

    Gibt die Version als String zurück oder ``None``, wenn das Modul nicht
    importiert werden kann bzw. kein Versionsattribut besitzt.
    """
    try:
        module = importlib.import_module(import_name)
    except Exception:
        return None
    for attr in ('__version__', 'version', 'VERSION', '__VERSION__'):
        value = getattr(module, attr, None)
        if value:
            if isinstance(value, (tuple, list)):
                return '.'.join(str(part) for part in value)
            return str(value)
    return None


def _resolve_package_version(pkg, dist_map):
    """Ermittelt ``(Anzeigename, Version)`` für ein Paket möglichst robust.

    In gefrorenen Anwendungen fehlen häufig die dist-info-Metadaten, sodass
    ``importlib.metadata`` keine Version findet. In diesem Fall wird auf das
    Versionsattribut des importierten Moduls zurückgegriffen, damit die
    Version dennoch angezeigt werden kann. ``Version`` ist ``None``, wenn sie
    auf keinem Weg ermittelt werden konnte.
    """
    # 1) Paketname direkt als Distributionsname versuchen.
    try:
        return pkg, pkg_version(pkg)
    except PackageNotFoundError:
        pass
    # 2) Import-Name -> Distributionsname über die Metadaten-Karte auflösen.
    for dist in dist_map.get(pkg, ()) or ():
        try:
            return dist, pkg_version(dist)
        except PackageNotFoundError:
            continue
    # 3) Fallback: Version aus dem importierten Modul (frozen ohne Metadaten).
    import_name = _IMPORT_NAME_FALLBACK.get(pkg, pkg)
    version = _module_version(import_name)
    return pkg, version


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

        datadir = get_data_dir()
        cfg_layout = os.path.join(datadir, 'Layout.cfg')
        cfg_name = u'%s.cfg' % __app__
        cfg_prefs = os.path.join(datadir, cfg_name)
        cfg_empty = os.path.join(datadir, 'Empty.cfg')  # TODO: User-Documnets
        cfg_template = os.path.join(datadir, 'Template.cfg')
        logname = __app__ + u'.exe.log'
        # ad = os.environ['APPDATA']
        ad = wx.StandardPaths.Get().GetAppDocumentsDir()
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

        st1 = wx.StaticText(pnl_main, wx.ID_ANY, __app__ + (' (Beta)' if __channel__ == 'beta' else ''))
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
            f'Version {__version__}' + (' – Beta' if __channel__ == 'beta' else ''))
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
            wx.EXPAND | wx.LEFT | wx.RIGHT,
            # wx.ALIGN_CENTER_HORIZONTAL | wx.EXPAND | wx.LEFT | wx.RIGHT,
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
            wx.EXPAND | wx.LEFT | wx.RIGHT,
            # wx.ALIGN_CENTER_HORIZONTAL | wx.EXPAND | wx.LEFT | wx.RIGHT,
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
            wx.EXPAND | wx.LEFT | wx.RIGHT,
            # wx.ALIGN_CENTER_HORIZONTAL | wx.EXPAND | wx.LEFT | wx.RIGHT,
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
            wx.EXPAND | wx.LEFT | wx.RIGHT,
            # wx.ALIGN_CENTER_HORIZONTAL | wx.EXPAND | wx.LEFT | wx.RIGHT,
            120
        )

        st31 = wx.StaticText(scroll_panel, wx.ID_ANY, iconText)
        st31.SetFont(font_fixed)
        szr_scroll.Add(st31, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.ALL, 5)

        szr_scroll.AddSpacer(35)

        st_env = wx.StaticText(scroll_panel, wx.ID_ANY, 'Laufzeitumgebung')
        st_env.SetFont(font_italic)
        szr_scroll.Add(st_env, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.ALL, 5)

        sl7 = wx.StaticLine(scroll_panel, wx.ID_ANY, style=wx.LI_HORIZONTAL)
        szr_scroll.Add(sl7, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 120)

        szr_env = wx.FlexGridSizer(0, 2, 0, 30)

        py_ver = sys.version.split()[0]
        st_py_lbl = wx.StaticText(scroll_panel, wx.ID_ANY, 'Python')
        szr_env.Add(st_py_lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)
        st_py_ver = wx.StaticText(scroll_panel, wx.ID_ANY, py_ver)
        st_py_ver.SetFont(font_fixed)
        szr_env.Add(st_py_ver, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        packages_to_show = [
            'wxPython',
            # 'wx',
            'xlbook',
            'pyserial',
            # 'serial',
            'xlrd',
            'xlwt',
            'openpyxl',
            # 'Pillow',
            'PIL',
            'lxml',
            'odfdo',
            'tufup',
            'tuf',
            'cryptography',
            'requests',
        ]
        shown = set()
        dist_map = packages_distributions()
        for pkg in packages_to_show:
            # Version robust ermitteln: erst über die Metadaten (dist-info),
            # dann als Fallback über das importierte Modul. Letzteres greift in
            # der gefrorenen Anwendung, in der die Metadaten häufig fehlen.
            dist_name, ver = _resolve_package_version(pkg, dist_map)
            if not ver or dist_name in shown:
                continue
            shown.add(dist_name)
            st_pkg = wx.StaticText(scroll_panel, wx.ID_ANY, dist_name)
            szr_env.Add(st_pkg, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)
            st_ver = wx.StaticText(scroll_panel, wx.ID_ANY, ver)
            st_ver.SetFont(font_fixed)
            szr_env.Add(st_ver, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 5)

        szr_scroll.Add(szr_env, 1, wx.ALIGN_CENTER_HORIZONTAL | wx.TOP, 5)

        szr_scroll.AddSpacer(50)

        scroll_panel.SetSizerAndFit(szr_scroll)
        scroll_panel.SetupScrolling(False, True)

        szr_main.Add(scroll_panel, 1, wx.ALL | wx.EXPAND, 15)

        pnl_main.SetSizerAndFit(szr_main)

        szr_frame.Add(pnl_main, 1, wx.EXPAND, 0)
        # szr_frame.Add(pnl_main, 1, wx.ALIGN_CENTER | wx.EXPAND, 0)

        self.SetSizer(szr_frame)
        self.Centre(wx.BOTH)


class BaseDialog(wx.Dialog):
    def __init__(
        self,
        parent,
        wxid=wx.ID_ANY,
        caption='Base Dialog',
        pos=wx.DefaultPosition,
        style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.OK | wx.OK_DEFAULT,
        name='BaseDialog',
    ):
        super().__init__(
            parent=parent,
            id=wxid,
            title=caption,
            style=style,
            name=name,
            pos=pos
        )

        self.btn_check = None
        self.config = wx.GetApp().GetTopWindow().config
        self.dlgsizer = wx.BoxSizer(wx.VERTICAL)
        self.contentsizer = wx.BoxSizer(wx.HORIZONTAL)
        wx.CallAfter(self.CenterOnParent)

    def ShowModal(self):
        if self.GetId() > -1:
            show_again, rc = self.read_show_again_from_config()
            if not show_again:
                # Dialog soll nicht wieder angezeigt werden, also gleich zurück
                # zum Aufrufer mit dem ReturnCode vom letzten Anzeigen.
                return rc
        return wx.Dialog.ShowModal(self)

    def add(self, widget, proportion=0, style=wx.ALL, pixel=0):
        self.dlgsizer.Add(widget, proportion, style, pixel)

    def create_dialog(self):
        stdbtnbox = self.create_std_button_sizer()
        self.add(self.contentsizer, 1, wx.EXPAND)
        self.add(wx.StaticLine(self), 0, wx.EXPAND)
        self.add(stdbtnbox, 0, wx.EXPAND)
        self.SetSizerAndFit(self.dlgsizer)

    def on_button(self, event):
        btn_id = event.GetId()
        if self.config and self.GetId() > 0:
            self.save_show_again_value(btn_id)
        self.EndModal(btn_id)

    def get_content_sizer(self):
        return self.contentsizer

    def read_show_again_from_config(self):
        # Konfiguration für Dialoge laden
        key = self.get_id_name()
        if not key:
            return True, None
        return self.config.dialog_show_again[key]

    def save_show_again_value(self, rc):
        if rc in (wx.ID_YES, wx.ID_NO, wx.ID_OK):
            key = self.get_id_name()
            if not key:
                return
            show_again = not self.btn_check.GetValue()
            self.config.dialog_show_again[key] = show_again, rc

    def get_id_name(self):
        for k, v in ids.__dict__.items():
            if v == self.GetId():
                break
        else:
            return ''
        return k

    def create_std_button_sizer(self):
        stdbtnbox = wx.BoxSizer(wx.HORIZONTAL)
        self.btn_check = wx.CheckBox(
            self, wx.ID_ANY, 'Nicht wieder zeigen ', style=wx.ALIGN_RIGHT
        )
        stdbtnbox.Add(self.btn_check, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 10)
        stdbtnbox.AddStretchSpacer()

        style = self.GetWindowStyle()
        if style & wx.OK:
            btn = wx.Button(self, id=wx.ID_OK, label='&OK')
            stdbtnbox.Add(
                btn,
                0,
                wx.TOP | wx.RIGHT | wx.BOTTOM | wx.ALIGN_CENTER_VERTICAL,
                10
            )
            btn.SetFocus()
            btn.SetDefault()
            self.SetAffirmativeId(wx.ID_OK)
            btn.Bind(wx.EVT_BUTTON, self.on_button)

        if style & wx.YES or style & wx.YES_NO:
            btn = wx.Button(self, id=wx.ID_YES, label='&Ja')
            stdbtnbox.Add(
                btn,
                0,
                wx.TOP | wx.RIGHT | wx.BOTTOM | wx.ALIGN_CENTER_VERTICAL,
                10
            )
            btn.SetFocus()
            btn.SetDefault()
            self.SetAffirmativeId(wx.ID_YES)
            btn.Bind(wx.EVT_BUTTON, self.on_button)

        if style & wx.NO or style & wx.YES_NO:
            btn = wx.Button(self, id=wx.ID_NO, label='&Nein')
            stdbtnbox.Add(
                btn,
                0,
                wx.TOP | wx.RIGHT | wx.BOTTOM | wx.ALIGN_CENTER_VERTICAL,
                10
            )
            self.SetEscapeId(wx.ID_NO)
            btn.Bind(wx.EVT_BUTTON, self.on_button)

        if style & wx.CANCEL:
            btn = wx.Button(self, id=wx.ID_CANCEL, label='&Abbrechen')
            stdbtnbox.Add(
                btn,
                0,
                wx.TOP | wx.RIGHT | wx.BOTTOM | wx.ALIGN_CENTER_VERTICAL,
                10
            )
            self.SetEscapeId(wx.ID_CANCEL)
            btn.Bind(wx.EVT_BUTTON, self.on_button)

        return stdbtnbox


class MessageDialog(BaseDialog):
    def __init__(
        self,
        parent,
        message,
        caption='Message Dialog',
        style=(
            wx.DEFAULT_DIALOG_STYLE
            | wx.RESIZE_BORDER
            | wx.OK
            | wx.OK_DEFAULT
        ),
        name='MessageDialog',
        wxid=wx.ID_ANY,
        pos=wx.DefaultPosition,
    ):
        super().__init__(
            parent=parent,
            wxid=wxid,
            caption=caption,
            style=style,
            name=name,
            pos=pos,
        )
        self.add_content(message)
        self.create_dialog()

    def add_content(self, message):
        sizer = self.get_content_sizer()
        art_id = None
        style = self.GetWindowStyle()
        if style & wx.ICON_ERROR or style & wx.ICON_EXCLAMATION:
            art_id = wx.ART_WARNING
        elif style & wx.ICON_INFORMATION:
            art_id = wx.ART_INFORMATION
        elif style & wx.ICON_QUESTION:
            art_id = wx.ART_QUESTION
        if art_id:
            bmp = wx.StaticBitmap(
                parent=self,
                id=wx.ID_ANY,
                bitmap=wx.ArtProvider.GetBitmap(art_id)
            )
            sizer.AddSpacer(10)
            sizer.Add(bmp, 0, wx.ALL, 15)

        stxt = AutoWrapStaticText(self, message)
        sizer.Add(stxt, 1, wx.EXPAND | wx.ALL, 15)
        stxt.SetSize((500, -1))


class SingleChoiceDialog(BaseDialog):
    def __init__(
        self,
        parent,
        wxid,
        message,
        caption,
        choices,
        style=wx.CHOICEDLG_STYLE,
        pos=wx.DefaultPosition
    ):
        super().__init__(parent, wxid, caption=caption, style=style, pos=pos)
        self.choice_list = None
        self.add_content(message, choices)
        self.create_dialog()

    def add_content(self, message, choices):
        sizer = self.get_content_sizer()
        sizer.SetOrientation(wx.VERTICAL)

        stxt = AutoWrapStaticText(self, message)
        # col_bg = wx.SystemSettings.GetColour(wx.SYS_COLOUR_FRAMEBK)
        # stxt.SetBackgroundColour(col_bg)
        sizer.Add(stxt, 0, wx.EXPAND|wx.ALL, 15)

        style = wx.LB_SORT | wx.LB_SINGLE | wx.LB_NEEDED_SB | wx.LB_HSCROLL
        self.choice_list = wx.ListBox(
            self,
            wx.ID_ANY,
            choices=choices,
            style=style
        )
        self.set_selection(0)
        sizer.Add(
            self.choice_list,
            1,
            wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM,
            15
        )
        self.choice_list.Bind(wx.EVT_LISTBOX_DCLICK, self.on_double_click)

    def on_double_click(self, event):
        wxid = self.GetId()
        if wxid != wx.ID_ANY:
            self.save_show_again_value(id)
        self.EndModal(wx.ID_OK)

    def get_selection(self):
        """
        get_selection(self) -> int

        Get the index of the currently selected item.
        """
        return self.choice_list.GetSelection()

    def get_string_selection(self):
        """
        get_string_selection(self) -> String

        Returns the string value of the currently selected item
        """
        return self.choice_list.GetStringSelection()

    def set_selection(self, sel):
        """
        get_selection(self, int sel)

        Set the current selected item to sel
        """
        self.choice_list.SetSelection(sel)

    def set_string_selection(self, sel):
        """
        get_string_selection(self, int sel)

        Set the current selected item to sel
        """
        self.choice_list.GetStringSelection(sel)

    def get_strings(self):
        return self.choice_list.get_strings()

    selection = property(
        fget=get_selection,
        fset=set_selection,
        doc='See `GetSelection` and `SetSelection`'
    )
    string_selection = property(
        get_string_selection,
        set_string_selection,
        doc='See `GetStringSelection` and `SetStringSelection`'
    )


LCD_LINK_ALL = 1
LCD_ALLOW_NONE = 2


class LinkColumnsDialog(wx.Dialog):
    """
    Zuordnung der Spalten in ATLogger zu den Excel-Spalten durch den Benutzer.
    """

    # TODO: statt übergabe header/colidx direkt gridxl
    # TODO: übergeben (wg. Aushwahl Blatt)

    def __init__(
        self,
        parent=None,
        title='Spaltenzuordnung',
        info="",
        headers=None,
        colidx=None,
        labels=OrderedDict(),
        flags=LCD_LINK_ALL
    ):
        super().__init__(
            parent=parent,
            id=ids.DLG_LINK_COLUMNS,
            title=title,
            name='LinkColumnsDialog'
        )
        self.flags = flags
        self.colidx = colidx.copy()
        all_columns = headers.copy()
        all_columns.update({-1: u"<nicht zugeordnet>"})

        # Haupt-Sizer
        vbox_main = wx.BoxSizer(wx.VERTICAL)
        self.SetSizer(vbox_main)

        # Sizer fuer den oberen Bereich (horizontal)
        hbox_content = wx.BoxSizer(wx.VERTICAL)
        vbox_main.Add(hbox_content, 0, wx.EXPAND | wx.ALL, 5)

        txt_titel = wx.StaticText(self, label=info, style=wx.ALIGN_CENTRE)

        self.choice = dict()
        for key in labels:
            items = list(all_columns.values())
            for key2, col in colidx.items():
                if key2 != key:
                    if col[0] > -1:
                        if col[1] in items:
                            items.remove(col[1])
            btn = wx.Choice(self)
            self.choice.update({key: btn})
            self.Bind(wx.EVT_CHOICE, self.on_choice, self.choice[key])
            self.choice[key].SetItems(sorted(items))
            selected = all_columns[colidx[key][0]]
            self.choice[key].SetLabel(selected)
            self.choice[key].SetStringSelection(selected)
        self.headers = {v: k for k, v in all_columns.items()}

        grid_bag_sizer1 = wx.GridBagSizer(hgap=20, vgap=6)
        grid_bag_sizer1.SetCols(3)
        grid_bag_sizer1.SetRows(len(self.colidx) + 3)

        grid_bag_sizer1.Add(
            window=txt_titel,
            pos=wx.GBPosition(0, 0),
            border=0,
            flag=wx.GROW | wx.EXPAND | wx.ALIGN_CENTER,
            span=wx.GBSpan(1, 3)
        )
        grid_bag_sizer1.Add(
            size=wx.Size(10, 10),
            pos=wx.GBPosition(1, 0),
            border=0,
            flag=0,
            span=wx.GBSpan(1, 3)
        )
        grid_bag_sizer1.Add(
            size=wx.Size(10, 10),
            pos=wx.GBPosition(2, 0),
            border=0,
            flag=0,
            span=wx.GBSpan(1, 3)
        )


        t1 = wx.StaticText(self, label="Spalte in Ereignisliste")
        t2 = wx.StaticText(self, label="Spalte der Tabelle")
        grid_bag_sizer1.Add(
            window=t1,
            pos=wx.GBPosition(3, 0),
            border=0,
            flag=wx.ALIGN_CENTER,
            span=wx.GBSpan(1, 1)
        )
        grid_bag_sizer1.Add(
            window=t2,
            pos=wx.GBPosition(3, 1),
            border=0,
            flag=wx.ALIGN_CENTER,
            span=wx.GBSpan(1, 1)
        )
        grid_bag_sizer1.Add(
            window=wx.StaticLine(self),
            pos=wx.GBPosition(4, 0),
            border=0,
            flag=wx.ALIGN_CENTER,
            span=wx.GBSpan(1, 2)
        )

        row = 5
        for key in labels:
            t = wx.StaticText(self, label=labels[key])
            grid_bag_sizer1.Add(
                window=t,
                pos=wx.GBPosition(row, 0),
                border=0,
                flag=wx.ALIGN_LEFT,
                span=wx.GBSpan(1, 1)
            )
            grid_bag_sizer1.Add(
                window=self.choice[key],
                pos=wx.GBPosition(row, 1),
                border=0,
                flag=wx.ALIGN_CENTER,
                span=wx.GBSpan(1, 1)
            )
            row += 1

        hbox_content.Add(grid_bag_sizer1, 0, wx.ALL, 15)

        # Linie
        vbox_main.Add(wx.StaticLine(self), 0, wx.EXPAND)

        # Sizer fuer die Buttons
        hbox_buttons = wx.BoxSizer(wx.HORIZONTAL)
        vbox_main.Add(hbox_buttons, 0, wx.EXPAND | wx.ALL, 5)

        # Spacer
        hbox_buttons.AddStretchSpacer()

        # Cancel-Button
        btn_cancel = wx.Button(self, id=wx.ID_CANCEL, label='&Abbrechen')

        # OK-Button
        self.btn_ok = wx.Button(self, id=wx.ID_OK, label='&OK')
        if self.flags & LCD_LINK_ALL:
            for key in colidx:
                col, txt = colidx[key]
                if col == -1:
                    self.btn_ok.Disable()
                    break

        hbox_buttons.Add(btn_cancel, 0, wx.ALL, 5)
        hbox_buttons.Add(self.btn_ok, 0, wx.ALL, 5)

        # Layout
        self.MinSize = self.BestSize
        self.Fit()
        if parent:
            self.CenterOnParent()
        else:
            self.Center()

    def get_header_values(self):
        colidx = {}
        for key in self.choice.keys():
            selected = self.choice[key].GetStringSelection()
            colidx.update({key: [self.headers[selected], selected]})
        return colidx

    def on_choice(self, event):
        # TODO: in wx.Validate wandeln?
        obj = event.GetEventObject()
        new_value = obj.GetStringSelection()
        old_value = obj.GetLabel()
        if old_value == new_value:
            return
        self.Freeze()
        # items = self.headers.keys()
        obj.SetLabel(new_value)
        obj.SetStringSelection(new_value)
        ok = 0
        for key in self.choice.keys():
            items = self.choice[key].GetStrings()
            if self.choice[key] is not obj:
                if new_value in items and new_value != '<nicht zugeordnet>':
                    items.remove(new_value)
                if old_value not in items:
                    items.append(old_value)
                value = self.choice[key].GetStringSelection()
                items.sort()
                self.choice[key].SetItems(items)
                self.choice[key].SetStringSelection(value)
                if self.headers[value] > -1:
                    ok += 1
            else:
                if self.headers[new_value] > -1:
                    ok += 1
        if self.flags & LCD_LINK_ALL:
            if ok == len(self.choice):
                self.btn_ok.Enable()
            else:
                self.btn_ok.Disable()
        self.Thaw()


class UltimateCheckListDialog(wx.Dialog):
    def __init__(
        self,
        parent,
        columns,
        choices=list(),
        id=wx.ID_ANY,
        message='',
        title='',
        pos=wx.DefaultPosition,
        size=wx.DefaultSize,
        style=wx.DEFAULT_DIALOG_STYLE,
        name=wx.DialogNameStr
    ):
        super().__init__(
            parent,
            id=id,
            title=title,
            pos=pos,
            size=size,
            style=style | wx.RESIZE_BORDER,
            name=name
        )

        self._init_choices = choices
        self._init_columns = columns
        self.checklist = None

    def create_gui(self, message, choices, columns):
        txt = wx.StaticText(
            parent=self,
            id=wx.ID_ANY,
            style=wx.ALIGN_CENTRE,
            label=message
        )
        self.checklist = UltimateChecklist(self, wx.ID_ANY, choices, columns)
        self.checklist.AutoSizeColumns()
        self.checklist.SetDefaultSize()
        szr_main = wx.BoxSizer(wx.VERTICAL)
        szr_main.Add(txt, 0, wx.ALIGN_CENTER | wx.ALL, 5)
        szr_main.Add(self.checklist, 1, wx.ALL | wx.EXPAND, 5)
        szr_main.Add(
            self.CreateSeparatedButtonSizer(wx.OK | wx.CANCEL),
            0,
            wx.ALL | wx.EXPAND,
            5
        )
        self.SetSizerAndFit(szr_main)

    def get_checked_count(self):
        return self.checklist.GetCheckedItemCount()

    def get_checked(self):
        return self.checklist.GetCheckedItemsData()


class UpdateInfoDialog(BaseDialog):
    def __init__(self, parent, version, changelog):
        super().__init__(
            parent=parent,
            caption="Programm-Update verfügbar",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        # Override contentsizer to be vertical
        self.contentsizer = wx.BoxSizer(wx.VERTICAL)
        vbox = self.contentsizer

        # Titelzeile mit Icon
        header_szr = wx.BoxSizer(wx.HORIZONTAL)
        icon = wx.ArtProvider.GetBitmap(wx.ART_INFORMATION, wx.ART_MESSAGE_BOX)
        if icon.IsOk():
            header_szr.Add(wx.StaticBitmap(self, bitmap=icon), 0, wx.ALL, 10)

        title_font = self.GetFont()
        title_font.SetWeight(wx.FONTWEIGHT_BOLD)
        title_font.SetPointSize(title_font.GetPointSize() + 2)

        header_txt = wx.StaticText(self, label="Eine neue Version von ATLogger ist verfügbar!")
        header_txt.SetFont(title_font)
        header_szr.Add(header_txt, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 10)
        vbox.Add(header_szr, 0, wx.EXPAND)

        # Gitter für Versionsinformationen
        fgs = wx.FlexGridSizer(2, 2, 10, 20)

        fgs.Add(wx.StaticText(self, label="Aktuell installiert:"), 0, wx.ALIGN_CENTER_VERTICAL)
        curr_ver = wx.StaticText(self, label=__version__)
        fgs.Add(curr_ver, 0, wx.ALIGN_CENTER_VERTICAL)

        fgs.Add(wx.StaticText(self, label="Verfügbares Update:"), 0, wx.ALIGN_CENTER_VERTICAL)
        new_ver_txt = wx.StaticText(self, label=str(version))
        new_ver_txt.SetForegroundColour(wx.Colour(0, 128, 0)) # Dunkelgrün
        new_ver_font = new_ver_txt.GetFont()
        new_ver_font.SetWeight(wx.FONTWEIGHT_BOLD)
        new_ver_txt.SetFont(new_ver_font)
        fgs.Add(new_ver_txt, 0, wx.ALIGN_CENTER_VERTICAL)

        vbox.Add(fgs, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 20)

        # Changelog (falls vorhanden) am Ende
        if changelog:
            vbox.Add(wx.StaticText(self, label="Änderungen:"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
            self.log_ctrl = wx.TextCtrl(
                self,
                style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2 | wx.HSCROLL
            )
            self.log_ctrl.SetValue(changelog)
            vbox.Add(self.log_ctrl, 1, wx.EXPAND | wx.ALL, 10)

        # Abschluss-Frage
        ask_txt = wx.StaticText(self, label="Möchten Sie das Update jetzt herunterladen und installieren?")
        vbox.Add(ask_txt, 0, wx.ALL | wx.ALIGN_CENTER_HORIZONTAL, 15)

        self.create_dialog()
        self.SetMinSize(wx.Size(450, 400))
        self.SetSize(wx.Size(550, 500))
        self.CenterOnParent()

    def create_std_button_sizer(self):
        stdbtnbox = wx.BoxSizer(wx.HORIZONTAL)

        # "Nicht wieder zeigen" Checkbox hier nicht sinnvoll/gewünscht
        stdbtnbox.AddStretchSpacer()

        # Ja Button (Installieren)
        btn_yes = wx.Button(self, id=wx.ID_YES, label='&Jetzt installieren')
        btn_yes.SetDefault()
        btn_yes.Bind(wx.EVT_BUTTON, self.on_button)
        stdbtnbox.Add(btn_yes, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 10)

        # Ignorieren Button (Diese Version überspringen)
        btn_ignore = wx.Button(self, id=wx.ID_IGNORE, label='&Version überspringen')
        btn_ignore.Bind(wx.EVT_BUTTON, self.on_button)
        stdbtnbox.Add(btn_ignore, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 10)

        # Nein Button (Später erinnern)
        btn_no = wx.Button(self, id=wx.ID_NO, label='&Später')
        btn_no.Bind(wx.EVT_BUTTON, self.on_button)
        stdbtnbox.Add(btn_no, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 10)

        return stdbtnbox


class ChangelogDialog(BaseDialog):
    def __init__(self, parent, changelog_data):
        super().__init__(
            parent=parent,
            caption="Programmänderungen",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.OK
        )
        self.contentsizer = wx.BoxSizer(wx.VERTICAL)
        vbox = self.contentsizer

        self.log_ctrl = wx.TextCtrl(
            self,
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2 | wx.HSCROLL
        )
        self.log_ctrl.SetValue(self._format(changelog_data))
        vbox.Add(self.log_ctrl, 1, wx.EXPAND | wx.ALL, 10)

        self.create_dialog()
        self.SetMinSize(wx.Size(500, 400))
        self.SetSize(wx.Size(600, 550))
        self.CenterOnParent()

    @staticmethod
    def _format(changelog_data):
        lines = []
        for version, entries in changelog_data.items():
            lines.append(f"Version {version}")
            if entries:
                for entry in entries:
                    lines.append(f"  - {entry}")
            else:
                lines.append("  (keine Einträge)")
            lines.append("")
        return "\n".join(lines)


class UpdateDebugDialog(BaseDialog):
    def __init__(self, parent, results, changelog_data=None):
        super().__init__(
            parent=parent,
            caption="Update-Diagnose Ergebnis",
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.OK
        )
        # Override contentsizer to be vertical
        self.contentsizer = wx.BoxSizer(wx.VERTICAL)
        vbox = self.contentsizer

        # Titelzeile
        header_szr = wx.BoxSizer(wx.HORIZONTAL)
        icon = wx.ArtProvider.GetBitmap(wx.ART_INFORMATION, wx.ART_MESSAGE_BOX)
        if icon.IsOk():
            header_szr.Add(wx.StaticBitmap(self, bitmap=icon), 0, wx.ALL, 10)

        title_font = self.GetFont()
        title_font.SetWeight(wx.FONTWEIGHT_BOLD)

        header_txt = wx.StaticText(self, label="Diagnose der Update-Funktionalität")
        header_txt.SetFont(title_font)
        header_szr.Add(header_txt, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 10)
        vbox.Add(header_szr, 0, wx.EXPAND)

        # Diagnose-Ergebnisse in einem FlexGridSizer
        # Wir versuchen Key: Value zu trennen, wenn ein Doppelpunkt vorhanden ist
        fgs = wx.FlexGridSizer(0, 2, 5, 15)
        fgs.AddGrowableCol(1, 1)

        for line in results:
            if not line or line.startswith("==="):
                continue

            if ": " in line:
                key, val = line.split(": ", 1)
                st_key = wx.StaticText(self, label=key.strip() + ":")
                bold_font = st_key.GetFont()
                bold_font.SetWeight(wx.FONTWEIGHT_BOLD)
                st_key.SetFont(bold_font)
                fgs.Add(st_key, 0, wx.ALIGN_LEFT)

                # Wenn der Wert sehr lang ist (z.B. Pfad), AutoWrap nutzen oder einfach StaticText
                st_val = wx.StaticText(self, label=val.strip())
                fgs.Add(st_val, 1, wx.EXPAND)
            else:
                # Zeile ohne Doppelpunkt
                st_line = wx.StaticText(self, label=line.strip())
                fgs.Add(st_line, 0, wx.ALIGN_LEFT)
                fgs.Add((0, 0)) # Leere Zelle für die zweite Spalte

        vbox.Add(fgs, 0, wx.EXPAND | wx.ALL, 15)

        # Changelog (falls vorhanden) in Textfeld
        if changelog_data:
            vbox.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
            vbox.Add(wx.StaticText(self, label="Verfügbares Changelog am Server:"), 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)

            log_ctrl = wx.TextCtrl(
                self,
                style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2 | wx.HSCROLL
            )

            # Formatierte Anzeige des Changelogs
            log_text = ""
            for v, entries in changelog_data.items():
                log_text += f"Version {v}:\n"
                if isinstance(entries, list):
                    for entry in entries:
                        log_text += f"  - {entry}\n"
                else:
                    log_text += f"  {entries}\n"
                log_text += "\n"

            log_ctrl.SetValue(log_text.strip())
            vbox.Add(log_ctrl, 1, wx.EXPAND | wx.ALL, 10)

        self.create_dialog()
        self.SetMinSize(wx.Size(600, 400))
        self.SetSize(wx.Size(700, 600))
        self.CenterOnParent()

