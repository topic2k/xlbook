# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os
import serialx as serial
import sys
import wx
import wx.lib.scrolledpanel as scrolled
import wx.propgrid as pg
from serialx.tools.list_ports import comports as list_ports
from wx.lib.agw import labelbook
from wx.lib.agw.ultimatelistctrl import ULC_AUTOSIZE_FILL

from ..config import DEFAULT_TIMEOUT
from .itemspicker import (
    IP_REMOVE_FROM_CHOICES,
    IP_SORT_CHOICES,
    IP_SORT_SELECTED,
    ItemsPicker,
)
from .ultimatechecklist import UltimateChecklist
from .. import logger
from ..cli import cli_args, is_atl_mode


DEFAULT_DIALOG_SIZE = wx.Size(1000, 700)


def apply_opt_in_selection(config, error_reports_enabled, unknown_components_enabled, is_frozen=False):
    config.sentry_error_reports_enabled = bool(error_reports_enabled)
    config.sentry_unknown_component_reports_enabled = (
        False if is_frozen else bool(unknown_components_enabled)
    )


class OptInDialog(wx.Dialog):
    def __init__(self, parent, config):
        super().__init__(
            parent=parent,
            id=wx.ID_ANY,
            title='Datenschutz & Fehlerberichte',
            style=wx.DEFAULT_DIALOG_STYLE,
            name='OptInDialog',
        )
        self.is_frozen = not is_atl_mode()

        title = wx.StaticText(self, label='Diagnosedaten senden?')
        title_font = title.GetFont()
        title_font.SetWeight(wx.FONTWEIGHT_BOLD)
        title.SetFont(title_font)

        info = wx.StaticText(
            self,
            label=(
                'ATLogger kann anonyme technische Fehlerberichte senden. '
                'Das hilft, Programmfehler schneller zu erkennen und zu beheben.\n\n'
                'Die Übertragung ist freiwillig und kann später jederzeit in den '
                'Einstellungen geändert werden.'
            ),
        )
        info.Wrap(520)

        self.sentry_error_reports = wx.CheckBox(
            self,
            label='Anonyme Fehlerberichte automatisch senden',
        )
        self.sentry_error_reports.SetValue(
            bool(getattr(config, 'sentry_error_reports_enabled', False))
        )

        self.sentry_unknown_components = wx.CheckBox(
            self,
            label=(
                'Zusätzlich unbekannte Komponenten melden '
                '(nur Hersteller, Modell, Typ)'
            ),
        )
        self.sentry_unknown_components.SetValue(
            bool(getattr(config, 'sentry_unknown_component_reports_enabled', False))
        )
        if self.is_frozen:
            self.sentry_unknown_components.Hide()

        privacy = wx.StaticText(
            self,
            label=(
                'Es werden keine Logzeilen, Kundendaten, vollständigen Pfade '
                'oder Nutzungsstatistiken übertragen.'
            ),
        )
        privacy.Wrap(520)

        btn_later = wx.Button(self, id=wx.ID_CANCEL, label='Nicht senden')
        btn_ok = wx.Button(self, id=wx.ID_OK, label='Auswahl speichern')
        btn_ok.SetDefault()

        btn_szr = wx.BoxSizer(wx.HORIZONTAL)
        btn_szr.AddStretchSpacer()
        btn_szr.Add(btn_later, 0, wx.RIGHT, 5)
        btn_szr.Add(btn_ok, 0)

        szr = wx.BoxSizer(wx.VERTICAL)
        szr.Add(title, 0, wx.ALL, 10)
        szr.Add(info, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        szr.Add(self.sentry_error_reports, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
        if not self.is_frozen:
            szr.Add(self.sentry_unknown_components, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
        szr.Add(privacy, 0, wx.ALL, 10)
        szr.Add(wx.StaticLine(self), 0, wx.EXPAND)
        szr.Add(btn_szr, 0, wx.EXPAND | wx.ALL, 10)

        self.SetSizerAndFit(szr)
        self.SetMinSize(self.GetSize())
        self.CenterOnParent()

    def get_config(self, config):
        apply_opt_in_selection(
            config,
            self.sentry_error_reports.IsChecked(),
            self.sentry_unknown_components.IsChecked(),
            self.is_frozen,
        )


class ConfigDialog(wx.Dialog):
    def __init__(self, parent, config, devices):
        super().__init__(
            parent=parent,
            id=wx.ID_ANY,
            title='Einstellungen',
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
            name='ConfigDialog',
            size=DEFAULT_DIALOG_SIZE,
        )
        self.config = config
        self.device = devices

        self.book = book = labelbook.LabelBook(
            parent=self,
            id=wx.ID_ANY,
            agwStyle=labelbook.INB_LEFT
            | labelbook.INB_FIT_LABELTEXT
            | labelbook.INB_NO_RESIZE
            | labelbook.INB_SHOW_ONLY_TEXT
            | labelbook.INB_USE_PIN_BUTTON,
            name='PrefsBook'
        )
        self.page_general = GeneralPage(book, config)
        book.AddPage(
            page=self.page_general,
            text='Allgemein',
            select=True,
            imageId=-1
        )

        self.page_comport = ComPortPage(book, config)
        book.AddPage(
            page=self.page_comport,
            text='Schnittstelle',
            select=False,
            imageId=-1
        )

        self.device_options = DeviceSpecialSettingsPage(
            parent=book,
            devices=devices,
            config=config.device_cfg
        )
        book.AddPage(
            page=self.device_options,
            text='Anlage',
            select=False,
            imageId=-1
        )

        self.page_loglist_items = ItemsPage(
            parent=book,
            devices=devices,
            config=config,
            selections=config.event_filter,
            infotext=
            "Nur die ausgewählten Ereignisse werden in der Liste "
            "auf der Seite 'Ereignisliste' angezeigt.",
        )
        book.AddPage(
            page=self.page_loglist_items,
            text='Ereignisliste',
            select=False,
            imageId=-1
        )

        self.page_servicefile_items = ItemsPage(
            parent=book,
            devices=devices,
            config=config,
            selections=config.service_filter,
            infotext=
            'Hier wird festgelegt, welche Ereignisse als \'geprüft\'-Kriterium '
            'verwendet werden. Diese erzeugen dann beim automatischen Ausfüllen '
            'der Wartungstabelle einen Datumseintrag.',
        )
        self.book.AddPage(
            page=self.page_servicefile_items,
            text='Wartungstabelle',
            select=False,
            imageId=-1
        )

        self.page_synochat = SynoChatPage(book, config)
        self.book.AddPage(
            page=self.page_synochat,
            text='Synology Chat',
            select=False,
            imageId=-1
        )

        self.page_ntfy = NtfyPage(book, config)
        self.book.AddPage(
            page=self.page_ntfy,
            text='Push (ntfy)',
            select=False,
            imageId=-1
        )

        self.page_ntfy_filter = NtfyFilterPage(
            parent=book,
            devices=devices,
            config=config,
            selections=config.ntfy_filter,
        )
        self.book.AddPage(
            page=self.page_ntfy_filter,
            text='Push-Ereignisse',
            select=False,
            imageId=-1
        )

        self.page_ntfy_msg_format = NtfyMsgFormatPage(
            parent=book,
            devices=devices,
            config=config,
        )
        self.book.AddPage(
            page=self.page_ntfy_msg_format,
            text='Push-Format',
            select=False,
            imageId=-1
        )

        # std dialog buttons
        btn_help = wx.BitmapButton(self, bitmap=wx.ArtProvider.GetBitmap(wx.ART_HELP, size=wx.Size(20, 20)))
        self._btn_help = btn_help
        self._help_popup = None
        btn_help.Bind(wx.EVT_BUTTON, self._on_help)
        btn_cancel = wx.Button(self, id=wx.ID_CANCEL, label='&Abbruch')
        # self.Bind(wx.EVT_BUTTON, self.OnLeaveDialog, btn_cancel)
        btn_ok = wx.Button(self, id=wx.ID_OK, label='&OK')
        # btn_ok.Bind(wx.EVT_BUTTON, self.on_ok)
        # self.Bind(wx.EVT_CLOSE, self.OnLeaveDialog)
        
        # Sizer fuer die Buttons
        hbox_buttons = wx.BoxSizer(wx.HORIZONTAL)
        hbox_buttons.Add(btn_help, 0, wx.ALL, 5)
        hbox_buttons.AddStretchSpacer()
        hbox_buttons.Add(btn_cancel, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        hbox_buttons.Add(btn_ok, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)

        # Book sizer
        szr_book = wx.BoxSizer(wx.HORIZONTAL)
        szr_book.Add(self.book, 1, wx.EXPAND)

        # Haupt-Sizer
        szr_main = wx.BoxSizer(wx.VERTICAL)
        szr_main.Add(szr_book, 1, wx.EXPAND)
        szr_main.Add(wx.StaticLine(self), 0, wx.EXPAND)
        szr_main.Add(hbox_buttons, 0, wx.EXPAND | wx.ALL, 5)

        # Layout
        self.SetSizerAndFit(szr_main)
        self.SetMinSize(DEFAULT_DIALOG_SIZE)
        self.SetSize(DEFAULT_DIALOG_SIZE)
        self.CenterOnParent()

    def _get_current_help_text(self) -> str:
        page = None
        try:
            page = self.book.GetCurrentPage()
        except Exception:
            page = None

        if page is None:
            return ''

        get_txt = getattr(page, 'get_help_text', None)
        if callable(get_txt):
            try:
                return str(get_txt() or '')
            except Exception:
                return ''
        return str(getattr(page, 'help_text', '') or '')

    def _on_help(self, event):
        text = self._get_current_help_text().strip()
        if not text:
            return

        if self._help_popup is not None:
            try:
                self._help_popup.Dismiss()
            except Exception:
                pass
            try:
                self._help_popup.Destroy()
            except Exception:
                pass
            self._help_popup = None

        popup = wx.PopupTransientWindow(self, wx.BORDER_SIMPLE)
        self._help_popup = popup

        pnl = wx.Panel(popup)
        txt = wx.StaticText(pnl, label=text)
        # Einfache Wort-Umbrüche; Breite wird unten fixiert.
        txt.Wrap(420)
        szr = wx.BoxSizer(wx.VERTICAL)
        szr.Add(txt, 0, wx.ALL, 10)
        pnl.SetSizerAndFit(szr)
        popup.SetSize(pnl.GetSize())

        # Popup oberhalb des Help-Buttons positionieren.
        try:
            btn_screen = self._btn_help.ClientToScreen(wx.Point(0, 0))
            btn_size = self._btn_help.GetSize()
            pop_size = popup.GetSize()

            # Untenkante Popup an Oberkante Button ausrichten.
            gap = 2
            x = int(btn_screen.x)
            y = int(btn_screen.y - pop_size.height - gap)

            # Wenn oben nicht genug Platz ist, alternativ unterhalb anzeigen.
            if y < 0:
                y = int(btn_screen.y + btn_size.height + gap)

            # Innerhalb des sichtbaren Display-Bereichs klemmen.
            try:
                display = wx.Display.GetFromWindow(self)
                if display == wx.NOT_FOUND:
                    display = 0
                area = wx.Display(display).GetClientArea()
                x = max(area.x, min(x, area.x + area.width - pop_size.width))
                y = max(area.y, min(y, area.y + area.height - pop_size.height))
            except Exception:
                pass

            origin = wx.Point(x, y)
        except Exception:
            origin = wx.GetMousePosition()
        popup.SetPosition(origin)
        popup.Popup()

    def get_config(self):
        self.page_general.get_config(self.config)
        self.page_comport.get_config(self.config)
        self.config.event_filter = self.page_loglist_items.get_config()
        self.config.service_filter = self.page_servicefile_items.get_config()
        self.config.device_cfg = self.device_options.get_config()
        self.page_synochat.get_config(self.config)
        self.page_ntfy.get_config(self.config)
        self.config.ntfy_filter = self.page_ntfy_filter.get_config()
        self.config.ntfy_msg_format, self.config.ntfy_free_texts, self.config.ntfy_humanize_dates = self.page_ntfy_msg_format.get_config()


class BasePage(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)

        self.scroll_panel = scrolled.ScrolledPanel(self)
        self.help_text = ''

        self.prefsarea = wx.BoxSizer(wx.VERTICAL)
        self.scroll_panel.SetSizer(self.prefsarea)

        page_sizer = wx.BoxSizer(wx.VERTICAL)
        page_sizer.Add(self.scroll_panel, 1, wx.EXPAND)
        self.SetSizer(page_sizer)

    def get_help_text(self) -> str:
        return self.help_text

    def do_layout(self):
        self.scroll_panel.Layout()
        self.scroll_panel.SetupScrolling()


class ItemsPage(BasePage):
    def __init__(self, parent, devices, config, selections, infotext):
        super().__init__(parent)

        self.devices = devices

        self.selections = {str(dev): selections[str(dev)] for dev in list(devices)}
        self.device = str(devices)

        devs = devices.get_names()

        btn_device = wx.Choice(self.scroll_panel, wx.ID_ANY, choices=devs)
        btn_device.SetStringSelection(self.device)
        btn_device.Bind(wx.EVT_CHOICE, self._on_device_changed)

        self.itemspicker = ItemsPicker(
            parent=self.scroll_panel,
            ip_style=IP_SORT_CHOICES
            | IP_SORT_SELECTED
            | IP_REMOVE_FROM_CHOICES,
            choices=self.devices.get_list_of_events(),
            selections=self.selections[self.device],
            src_label='verfügbare Elemente',
            dst_label='ausgewählte Elemente',
        )
        self.help_text = infotext

        self.prefsarea.Add(btn_device, 0, wx.CENTER | wx.TOP | wx.BOTTOM, 5)
        self.prefsarea.Add(self.itemspicker, 1, wx.EXPAND)
        self.do_layout()

    def _on_device_changed(self, event):
        # aktuelle Liste übernehmen
        self.selections[self.device] = self.itemspicker.get_selections()
        # Liste aus neuem Device anzeigen
        self.device = event.GetString()
        items = list(
            set(self.devices[self.device].get_list_of_events()) -
            set(self.selections[self.device])
        )
        self.itemspicker.set_items(items)
        self.itemspicker.set_selections(self.selections[self.device])

    def get_selection(self):
        # letzte Änderungen übernehmen
        self.selections[self.device] = self.itemspicker.get_selections()
        return self.selections

    def get_config(self):
        return self.get_selection()


class ComPortPage(BasePage):
    def __init__(self, parent, config):
        BasePage.__init__(self, parent)

        self.help_text = (
            'Einstellungen für die serielle Schnittstelle, um'
            ' eine Verbindung mit der Anlage herzustellen.'
        )
        self.serialConfig = SerialConfig(self.scroll_panel, serialcfg=config.serialcfg, config=config)
        self.prefsarea.Add(self.serialConfig, 1, wx.EXPAND)
        self.do_layout()

    def get_config(self, config):
        self.serialConfig.get_config(config)


class GeneralPage(BasePage):
    dialoge = dict(
        DLG_ASK_SAVE_LOGBOOK="Ereignisspeicher sichern",
    )

    def __init__(self, parent, config):
        BasePage.__init__(self, parent)
        self.config = config

        self.help_text = "Ein paar allgemeine Einstellungen."

        # box_pdf = wx.StaticBox(self.scroll_panel, label="Ordner für PDF-Dateien")
        # self.create_pdf = wx.CheckBox(
        #     parent=box_pdf,
        #     label="Ereignisspeicher automatisch als PDF sichern \n"
        #           "(tägliche und monatliche Sicherung)"
        # )
        # self.create_pdf.SetValue(config.create_pdf)
        # self.pdf_dir = wx.DirPickerCtrl(parent=box_pdf, path=config.pdf_dir)

        box_upd = wx.StaticBox(self.scroll_panel, label="Programm-Updates")
        self.check_update = wx.CheckBox(
            parent=box_upd,
            label="Bei Programmstart auf neue Version prüfen.",
            style=wx.CHK_2STATE,
            name='CheckForUpdate'
        )
        self.check_update.SetValue(config.update_check)
        txt_freq = wx.StaticText(box_upd, label="Abstand der Prüfung:")
        self.upd_interval = wx.Choice(
            parent=box_upd,
            choices=['Bei jedem Start', 'Täglich', 'Wöchentlich', 'Monatlich'],
            name='UpdateInterval'
        )
        self.upd_interval.SetStringSelection(config.update_interval)
        self.upd_beta = wx.CheckBox(
            parent=box_upd,
            label="Beta-Versionen anzeigen (Vorab-Versionen)",
            style=wx.CHK_2STATE,
            name='UpdateBeta'
        )
        self.upd_beta.SetValue(config.update_beta)
        # txt_url_stable = wx.StaticText(box_upd, label="Update-URL (Stable):")
        # self.upd_url = wx.TextCtrl(parent=box_upd, value=config.update_url, name='UpdateUrl')
        # txt_url_beta = wx.StaticText(box_upd, label="Update-URL (Beta):")
        # self.upd_url_beta = wx.TextCtrl(parent=box_upd, value=config.update_url_beta, name='UpdateUrlBeta')

        box_dlg = wx.StaticBox(self.scroll_panel, wx.ID_ANY, label='Dialoge an-/abschalten')
        self.checklist = UltimateChecklist(
            parent=box_dlg,
            wxid=wx.ID_ANY,
            columns=['Dialog Titel', 'anzeigen/verbergen']
        )
        self.checklist.SetColumnWidth(0, ULC_AUTOSIZE_FILL)
        for dlg, descr in self.dialoge.items():
            self.checklist.AddChoice(
                choice=[descr, 'anzeigen'],
                checked=config.dialog_show_again[dlg],
                item_data=dlg,
            )

        # box_pdf_szr = wx.StaticBoxSizer(box_pdf, wx.VERTICAL)
        # box_pdf_szr.Add(self.pdf_dir, 1, wx.EXPAND | wx.ALL, 5)
        # box_pdf_szr.Add(self.create_pdf, 0, wx.ALL, 5)

        box_upd_szr = wx.StaticBoxSizer(box_upd, wx.VERTICAL)
        box_upd_szr.Add(self.check_update, 0, wx.ALL, 5)
        box_upd_szr.AddSpacer(5)
        box_upd_szr.Add(txt_freq, 0, wx.LEFT | wx.TOP | wx.RIGHT, 5)
        box_upd_szr.Add(self.upd_interval, 0, wx.ALL, 5)
        box_upd_szr.AddSpacer(5)
        box_upd_szr.Add(self.upd_beta, 0, wx.ALL, 5)
        # box_upd_szr.AddSpacer(5)
        # box_upd_szr.Add(txt_url_stable, 0, wx.LEFT | wx.TOP | wx.RIGHT, 5)
        # box_upd_szr.Add(self.upd_url, 0, wx.ALL | wx.EXPAND, 5)
        # box_upd_szr.Add(txt_url_beta, 0, wx.LEFT | wx.TOP | wx.RIGHT, 5)
        # box_upd_szr.Add(self.upd_url_beta, 0, wx.ALL | wx.EXPAND, 5)

        box_dlg_szr = wx.StaticBoxSizer(box_dlg, wx.VERTICAL)
        box_dlg_szr.Add(self.checklist, 1, wx.ALL | wx.EXPAND, 5)

        box_list = wx.StaticBox(self.scroll_panel, label="Ereignisliste")
        txt_max = wx.StaticText(box_list, label="Maximale Anzahl Einträge in der Liste:")
        self.spin_max_entries = wx.SpinCtrl(
            parent=box_list,
            min=1000,
            max=500000,
            initial=getattr(config, 'max_log_entries', 50000),
            name='MaxLogEntries'
        )
        txt_hint = wx.StaticText(
            box_list,
            label="(Älteste Einträge werden automatisch entfernt, wenn die Grenze erreicht wird.)"
        )
        box_list_szr = wx.StaticBoxSizer(box_list, wx.VERTICAL)
        row_szr = wx.BoxSizer(wx.HORIZONTAL)
        row_szr.Add(txt_max, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)
        row_szr.Add(self.spin_max_entries, 0, wx.ALIGN_CENTER_VERTICAL)
        box_list_szr.Add(row_szr, 0, wx.ALL, 5)
        box_list_szr.Add(txt_hint, 0, wx.LEFT | wx.BOTTOM, 5)

        box_debug = wx.StaticBox(self.scroll_panel, label="Debug && Entwicklung")
        self.debug_mode = wx.CheckBox(
            parent=box_debug,
            label="Debug-Modus (zeigt Debugger-Toolbar)",
        )
        self.debug_mode.SetValue(config.debug)
        self.verbose_mode = wx.CheckBox(
            parent=box_debug,
            label="Ausführliches Logging (Verbose)",
        )
        self.verbose_mode.SetValue(config.verbose)
        self.is_frozen = not is_atl_mode()
        self.sentry_error_reports = wx.CheckBox(
            parent=box_debug,
            label="Anonyme Fehlerberichte automatisch senden",
        )
        self.sentry_error_reports.SetValue(
            bool(getattr(config, 'sentry_error_reports_enabled', False))
        )
        self.sentry_unknown_components = wx.CheckBox(
            parent=box_debug,
            label=(
                "Zusätzlich unbekannte Komponenten melden "
                "(nur Hersteller, Modell, Typ)"
            ),
        )
        self.sentry_unknown_components.SetValue(
            bool(getattr(config, 'sentry_unknown_component_reports_enabled', False))
        )
        if self.is_frozen:
            self.sentry_unknown_components.Hide()
        sentry_hint = wx.StaticText(
            box_debug,
            label=(
                "Es werden keine Logzeilen, Kundendaten, vollständigen Pfade "
                "oder Nutzungsstatistiken übertragen."
            ),
        )
        sentry_hint.Wrap(360)
        self.btn_open_log = wx.Button(box_debug, label="Log-Verzeichnis öffnen")
        self.btn_open_log.Bind(wx.EVT_BUTTON, self.on_open_log)
        self.btn_send_log = wx.Button(box_debug, label="Log-Datei(en) senden...")
        self.btn_send_log.Bind(wx.EVT_BUTTON, self.on_send_log)

        btn_log_szr = wx.BoxSizer(wx.HORIZONTAL)
        btn_log_szr.Add(self.btn_open_log, 0, wx.RIGHT, 5)
        btn_log_szr.Add(self.btn_send_log, 0)

        box_debug_szr = wx.StaticBoxSizer(box_debug, wx.VERTICAL)
        box_debug_szr.Add(self.debug_mode, 0, wx.ALL, 5)
        box_debug_szr.Add(self.verbose_mode, 0, wx.ALL, 5)
        box_debug_szr.Add(self.sentry_error_reports, 0, wx.LEFT | wx.RIGHT | wx.TOP, 5)
        if not self.is_frozen:
            box_debug_szr.Add(self.sentry_unknown_components, 0, wx.LEFT | wx.RIGHT | wx.TOP, 5)
        box_debug_szr.Add(sentry_hint, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 5)
        box_debug_szr.Add(btn_log_szr, 0, wx.ALL, 5)

        # self.prefsarea.Add(box_pdf_szr, 0, wx.ALL | wx.EXPAND, 5)
        szr = wx.BoxSizer(wx.HORIZONTAL)
        szr.Add(box_upd_szr, 0, wx.ALL | wx.EXPAND, 5)
        szr.AddSpacer(10)
        szr.Add(box_debug_szr, 0, wx.ALL | wx.EXPAND, 5)
        # self.prefsarea.Add(box_upd_szr, 0, wx.ALL, 5)
        # self.prefsarea.Add(box_debug_szr, 0, wx.ALL | wx.EXPAND, 5)
        self.prefsarea.Add(szr, 0, wx.ALL | wx.EXPAND, 5)
        self.prefsarea.Add(box_list_szr, 0, wx.ALL | wx.EXPAND, 5)
        self.prefsarea.Add(box_dlg_szr, 1, wx.ALL | wx.EXPAND, 5)
        # self.prefsarea.AddStretchSpacer()
        self.do_layout()

    def on_send_log(self, event):
        # Mainframe über die Parent-Kette ermitteln und send_log_file_email aufrufen
        win = self
        while win is not None:
            if hasattr(win, 'send_log_file_email'):
                wx.CallAfter(win.send_log_file_email)
                return
            win = win.GetParent()
        wx.MessageBox(
            'Diese Funktion ist nur im Hauptfenster verfügbar.',
            'Nicht verfügbar',
            wx.OK | wx.ICON_INFORMATION,
            self
        )

    def on_open_log(self, event):
        from ..utils import get_data_dir
        log_dir = get_data_dir()
        if os.path.exists(log_dir):
            if sys.platform == 'win32':
                os.startfile(log_dir)
            else:
                import subprocess
                if sys.platform == 'darwin':
                    subprocess.Popen(['open', log_dir])
                else:
                    subprocess.Popen(['xdg-open', log_dir])

    def get_config(self, config):
        # config.create_pdf = self.create_pdf.IsChecked()
        # config.pdf_dir = self.pdf_dir.GetPath()
        config.update_interval = self.upd_interval.GetStringSelection()
        config.update_check = self.check_update.IsChecked()
        config.update_beta = self.upd_beta.IsChecked()
        # config.update_url = self.upd_url.GetValue().strip()
        # config.update_url_beta = self.upd_url_beta.GetValue().strip()
        config.debug = self.debug_mode.IsChecked()
        config.verbose = self.verbose_mode.IsChecked()
        config.sentry_error_reports_enabled = self.sentry_error_reports.IsChecked()
        config.sentry_unknown_component_reports_enabled = self.sentry_unknown_components.IsChecked()
        config.max_log_entries = self.spin_max_entries.GetValue()

        # _config = wx.GetApp()._config
        # for idx in range(self.checklist.GetItemCount()):
        #     showAgain = self.checklist.IsItemChecked(idx)
        #     dlg = self.checklist.GetItemPyData(idx)
        #     _config.SetPath(
        #         '/Dialoge/%s' % ids.dialogConfigs[dlg]['ConfigPath'])
        #     _config.WriteBool("ShowAgain", showAgain)


class SerialConfig(wx.Panel):
    def __init__(self, parent, serialcfg, config=None):
        super().__init__(parent)
        self.serialcfg = serialcfg
        self.parent = parent
        self.config = config  # gesamte Config (für serial_urls)
        self.__create_controls()
        self.__do_layout()
        self.__set_values()

    def __create_controls(self):
        logger.debug("Creating Property Grid")
        self.prop = pg.PropertyGrid(self, style=pg.PG_SPLITTER_AUTO_CENTER)
        add = self.prop.Append
        add(pg.PropertyCategory("Basics"))
        # Editierbares Enum: erlaubt Auswahl aus Liste (COM-Ports + URLs) sowie freie Texteingabe
        self.pg_port = add(pg.EditEnumProperty("Port", "port"))
        self.pg_baud = add(pg.EnumProperty("Baudrate", "baudrate"))
        add(pg.PropertyCategory("Data Format"))
        self.pg_data = add(pg.EnumProperty("Data Bits", "bytesize"))
        self.pg_stop = add(pg.EnumProperty("Stop Bits", "stopbits"))
        self.pg_parity = add(pg.EnumProperty("Parity", "parity"))
        add(pg.PropertyCategory("FlowControl"))
        self.pg_rts = add(pg.BoolProperty("RTS/CTS", "rtscts", False))
        self.pg_xon = add(pg.BoolProperty("XON/XOFF", "xonxoff", False))
        self.prop.SetPropertyAttribute("rtscts", "UseCheckbox", True)
        self.prop.SetPropertyAttribute("xonxoff", "UseCheckbox", True)

        # Sichtbare Port/URL-Eingabe: Textfeld + nur Benutzer-URL-Liste (keine Standard-COM-Ports)
        self.lbl_port = wx.StaticText(self, label="Port/URL:")
        self.txt_port = wx.TextCtrl(self, style=wx.TE_PROCESS_ENTER)
        self.list_urls = wx.ListBox(self)

        # Buttons zum Verwalten der Benutzer-URLs
        self.btn_add_url = wx.Button(self, label="URL hinzufügen")
        self.btn_remove_url = wx.Button(self, label="URL entfernen")
        self.btn_add_url.Bind(wx.EVT_BUTTON, self._on_add_url)
        self.btn_remove_url.Bind(wx.EVT_BUTTON, self._on_remove_url)
        # Auswahl aus Liste in Textfeld spiegeln
        self.list_urls.Bind(wx.EVT_LISTBOX, lambda e: self.txt_port.SetValue(self.list_urls.GetStringSelection() or ""))

    def __do_layout(self):
        sizer_main = wx.BoxSizer(wx.VERTICAL)
        # PropertyGrid größer machen: proportion=1 und vollständige Flags/Border setzen
        sizer_main.Add(self.prop, 1, wx.EXPAND | wx.ALL, 10)
        # horizontale Linie
        sizer_main.AddSpacer(15)
        sizer_main.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 50)
        sizer_main.AddSpacer(10)
        # Port/URL-Eingabezeile unterhalb
        szr_port = wx.BoxSizer(wx.HORIZONTAL)
        szr_port.Add(self.lbl_port, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
        szr_port.Add(self.txt_port, 1, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)
        szr_port.Add(self.btn_add_url, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 10)
        szr_port.Add(self.btn_remove_url, 0, wx.ALIGN_CENTER_VERTICAL)
        sizer_main.Add(szr_port, 0, wx.EXPAND | wx.ALL, 10)
        # Liste der gespeicherten URLs (nur benutzerdefiniert)
        sizer_main.Add(self.list_urls, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)

        self.SetSizer(sizer_main)

    def __set_values(self):
        # Standard-COM-Ports + gespeicherte Benutzer-URLs im PropertyGrid anbieten
        urls = []
        if self.config is not None:
            urls = list(dict.fromkeys(getattr(self.config, 'serial_urls', []) or []))
        # COM-Ports abrufen
        try:
            ports = [p.device for p in list_ports()]
        except Exception:
            ports = []
        # Kombination: zuerst Ports, dann URLs (stabile Reihenfolge, Duplikate entfernen)
        combined = list(dict.fromkeys([*(str(p) for p in ports), *urls]))
        self.pg_port.SetChoices(pg.PGChoices(combined))
        # Liste füllen
        self.list_urls.Clear()
        for c in urls:
            self.list_urls.Append(str(c))
        # Vorauswahl bestimmen
        current = self.serialcfg.get('path') or self.serialcfg.get('port')
        if current:
            # In der Grid-Combo setzen (auch wenn nicht in URLs)
            self.pg_port.SetValueFromString(str(current))
            # Auswahl in Liste, falls vorhanden, und ins Eingabefeld spiegeln
            try:
                idx = urls.index(str(current))
                self.list_urls.SetSelection(idx)
            except ValueError:
                pass
            self.txt_port.SetValue(str(current))
        elif combined:
            # Fallback: ersten kombinierten Eintrag setzen; Liste zeigt weiterhin nur URLs
            self.pg_port.SetValueFromString(str(combined[0]))
            if urls:
                self.list_urls.SetSelection(0)
                self.txt_port.SetValue(str(urls[0]))
        # SerialX stellt keine BAUDRATES/BYTESIZES/STOPBITS/PARITY_NAMES Konstanten bereit.
        # Wir bieten daher gängige Auswahlwerte an und mappen direkt auf primitive Typen.
        baudrates = [110, 300, 600, 1200, 2400, 4800, 9600,
                     19200, 38400, 57600, 115200, 230400, 460800, 921600]
        bytesizes = [5, 6, 7, 8]
        stopbits_vals = [1, 2]  # 1.5 wird selten benötigt; bei Bedarf ergänzbar
        # Paritäts-Labels (EnumProperty erwartet numerische Values)
        # Wir halten eine eigene Key-Liste (N/E/O/M/S) und mappen über Indizes
        parity_keys = ['N', 'E', 'O', 'M', 'S']
        parity_labels = ['Keine', 'Gerade', 'Ungerade', 'Mark', 'Space']

        # Baudrate
        self.__set_property(self.pg_baud, baudrates, self.serialcfg.get('baudrate', 9600))
        # Datenbits
        self.__set_property(self.pg_data, bytesizes, self.serialcfg.get('bytesize', 8))
        # Stopbits
        self.pg_stop.SetChoices(wx.propgrid.PGChoices(labels=[str(v) for v in stopbits_vals], values=stopbits_vals))
        if self.serialcfg.get('stopbits') in stopbits_vals:
            self.pg_stop.SetValue(self.serialcfg['stopbits'])
        else:
            self.pg_stop.SetChoiceSelection(0)
        # Parität (EnumProperty numerische Werte 0..n-1)
        self._parity_keys = parity_keys
        parity_values = list(range(len(parity_keys)))
        self.pg_parity.SetChoices(wx.propgrid.PGChoices(labels=parity_labels, values=parity_values))
        current_parity = str(self.serialcfg.get('parity', 'N')).upper()
        if current_parity in parity_keys:
            self.pg_parity.SetValue(parity_keys.index(current_parity))
        else:
            self.pg_parity.SetChoiceSelection(0)
        self.pg_rts.SetValue(self.serialcfg['rtscts'])
        self.pg_xon.SetValue(self.serialcfg['xonxoff'])

    @staticmethod
    def __set_property(pg_property, choices, value):
        labels = []
        values = []
        for val in choices:
            labels.append(str(val))
            values.append(val)
        pgchoices = pg.PGChoices()
        pgchoices.Set(labels, values)
        pg_property.SetChoices(pg.PGChoices(pgchoices))
        if value in choices:
            pg_property.SetValue(value)
        else:
            pg_property.SetChoiceSelection(0)

    def get_config(self, config):
        # Wert aus ListBox/Textfeld bevorzugen; Fallback: PropertyGrid
        sel = self.list_urls.GetSelection() if hasattr(self, 'list_urls') else wx.NOT_FOUND
        if sel != wx.NOT_FOUND:
            port_val = self.list_urls.GetString(sel).strip()
        else:
            txt = self.txt_port.GetValue().strip() if hasattr(self, 'txt_port') else ''
            port_val = txt if txt else self.pg_port.GetValueAsString().strip()
        # Schema-losen Host:Port automatisch in socket://… umwandeln
        normalized = self._normalize_url_if_needed(port_val)
        if normalized is not None:
            port_val = normalized
        config.serialcfg['port'] = port_val
        # serialx bevorzugt 'path'
        config.serialcfg['path'] = port_val
        config.serialcfg['baudrate'] = self.pg_baud.GetValue()
        config.serialcfg['bytesize'] = self.pg_data.GetValue()
        config.serialcfg['stopbits'] = self.pg_stop.GetValue()
        # Parität zurück auf Key ('N','E',...)
        try:
            parity_idx = int(self.pg_parity.GetValue())
        except Exception:
            parity_idx = 0
        if not hasattr(self, '_parity_keys'):
            self._parity_keys = ['N', 'E', 'O', 'M', 'S']
        if parity_idx < 0 or parity_idx >= len(self._parity_keys):
            parity_idx = 0
        config.serialcfg['parity'] = self._parity_keys[parity_idx]
        config.serialcfg['rtscts'] = self.pg_rts.GetValue()
        config.serialcfg['xonxoff'] = self.pg_xon.GetValue()
        config.serialcfg['timeout'] = DEFAULT_TIMEOUT

        # URLs verwalten: eingegebene URL hinzufügen (falls gültig bzw. normalisiert)
        if self._is_url(port_val):
            urls = list(getattr(config, 'serial_urls', []) or [])
            if port_val not in urls:
                urls.insert(0, port_val)
            # Länge begrenzen (z. B. 10 letzte Einträge)
            config.serial_urls = urls[:10]

    # --- URL-Helfer & Events ---
    @staticmethod
    def _is_url(text: str) -> bool:
        if not isinstance(text, str):
            return False
        low = text.strip().lower()
        if low.startswith('socket://') or low.startswith('rfc2217://'):
            return True
        # schema-loser host:port wird auch akzeptiert
        # einfache Heuristik: enthält genau einen ':' und keine Leerzeichen
        if ' ' in low:
            return False
        if low.count(':') == 1:
            host, port = low.split(':', 1)
            if host and port.isdigit():
                return True
        return False

    @staticmethod
    def _normalize_url_if_needed(text: str) -> str | None:
        """Gibt eine normalisierte URL zurück oder None, wenn keine URL."""
        if not isinstance(text, str):
            return None
        s = text.strip()
        if not s:
            return None
        low = s.lower()
        if low.startswith('socket://') or low.startswith('rfc2217://'):
            return s
        # schema-losen host:port in socket://host:port wandeln
        if ' ' not in s and s.count(':') == 1:
            host, port = s.split(':', 1)
            if host and port.isdigit():
                return f"socket://{host}:{port}"
        return None

    def _refresh_port_choices(self):
        # PropertyGrid: COM-Ports + gespeicherte URLs; ListBox: nur URLs
        urls = []
        if self.config is not None:
            urls = list(dict.fromkeys(getattr(self.config, 'serial_urls', []) or []))
        try:
            ports = [p.device for p in list_ports()]
        except Exception:
            ports = []
        combined = list(dict.fromkeys([*(str(p) for p in ports), *urls]))
        self.pg_port.SetChoices(pg.PGChoices(combined))
        # Liste aktualisieren (nur URLs)
        current_txt = self.txt_port.GetValue().strip()
        self.list_urls.Clear()
        for c in urls:
            self.list_urls.Append(str(c))
        # Eingabefeld beibehalten
        if current_txt:
            self.txt_port.SetValue(current_txt)

    def _on_add_url(self, evt):
        raw = self.txt_port.GetValue().strip()
        # Normalisieren (erlaubt auch schemalose host:port)
        val = self._normalize_url_if_needed(raw) or raw
        if not self._is_url(val):
            wx.MessageBox('Bitte eine gültige URL eingeben (z. B. host:port, socket://host:port oder rfc2217://host:port)',
                          'Ungültige URL', wx.OK | wx.ICON_WARNING, self)
            return
        if self.config is None:
            return
        urls = list(getattr(self.config, 'serial_urls', []) or [])
        norm_for_store = self._normalize_url_if_needed(val) or val
        if norm_for_store not in urls:
            urls.insert(0, norm_for_store)
        self.config.serial_urls = urls[:10]
        self._refresh_port_choices()
        # Auswahl setzen
        try:
            idx = urls.index(norm_for_store)
            if 0 <= idx < self.list_urls.GetCount():
                self.list_urls.SetSelection(idx)
        except ValueError:
            pass

    def _on_remove_url(self, evt):
        # zuerst Auswahl aus der Liste, sonst Textfeld
        sel = self.list_urls.GetSelection()
        if sel != wx.NOT_FOUND:
            val = self.list_urls.GetString(sel)
        else:
            val = self.txt_port.GetValue().strip()
        if self.config is None or not self._is_url(val):
            return
        urls = list(getattr(self.config, 'serial_urls', []) or [])
        if val in urls:
            urls.remove(val)
        self.config.serial_urls = urls
        self._refresh_port_choices()
        # Auswahl zurücksetzen
        if self.list_urls.GetCount():
            self.list_urls.SetSelection(0)
            self.txt_port.SetValue(self.list_urls.GetString(0))
        else:
            self.txt_port.SetValue("")


class DeviceSpecialSettingsPage(BasePage):
    def __init__(self, parent, config, devices):
        super().__init__(parent)

        self.config = config
        self.devices = devices
        self.selected_dev = str(devices)
        self.selected_str = str(devices)

        devs = devices.get_names()
        btn_device = wx.Choice(self.scroll_panel, wx.ID_ANY, choices=devs)
        btn_device.SetStringSelection(self.selected_str)
        btn_device.Bind(wx.EVT_CHOICE, self._on_device_changed)
        self.help_text = "Geräteabhängige Einstellungen"

        self.dev_prefs = devices.get_options_panel(
            parent=self.scroll_panel,
            config=config[self.selected_str]
        )
        self.prefsarea.Add(btn_device, 0, wx.CENTER | wx.TOP | wx.BOTTOM, 5)
        self.prefsarea.Add(self.dev_prefs, 1, wx.EXPAND)
        self.do_layout()

    def _on_device_changed(self, event):
        # aktuelle Einstellungen übernehmen
        self.config[self.selected_str] = self.dev_prefs.get_config()
        # Config panel von neuem Device anzeigen
        selected = event.GetString()
        self.selected_dev = self.devices[selected]
        self.selected_str = str(self.selected_dev)

        self.Freeze()
        self.scroll_panel.RemoveChild(self.dev_prefs)
        self.dev_prefs.Destroy()
        self.dev_prefs = self.selected_dev.get_options_panel(
            parent=self.scroll_panel,
            config=self.config[self.selected_str]
        )
        self.prefsarea.Add(self.dev_prefs, 1, wx.EXPAND)
        self.do_layout()
        self.Thaw()
        self.Refresh()

    def get_config(self):
        # letzte Änderungen übernehmen
        self.config[self.selected_str] = self.dev_prefs.get_config()
        return self.config


class SynoChatPage(BasePage):
    """Einstellungsseite für Synology Chat Incoming Webhook Benachrichtigungen."""

    def __init__(self, parent, config):
        super().__init__(parent)
        from ..synochat import send_notification
        self._send_notification = send_notification

        self.help_text = (
            "Ereignisbenachrichtigungen an einen Synology Chat Kanal senden.\n"
            "Webhook-URL im Synology Chat unter Integrationen → Eingehender Webhook anlegen\n"
            "und die vollständige URL hier eintragen."
        )

        box = wx.StaticBox(self.scroll_panel, label="Synology Chat Benachrichtigungen")

        self.chk_enabled = wx.CheckBox(box, label="Synology Chat Benachrichtigungen aktivieren")
        self.chk_enabled.SetValue(getattr(config, 'synochat_enabled', False))

        lbl_url = wx.StaticText(box, label="Webhook-URL:")
        self.txt_url = wx.TextCtrl(
            box,
            value=getattr(config, 'synochat_webhook_url', ''),
            style=wx.TE_PROCESS_ENTER,
            size=(400, -1),
        )
        self.txt_url.SetToolTip(
            "Vollständige Webhook-URL aus Synology Chat,\n"
            "z. B. https://meinserver/webapi/entry.cgi?api=SYNO.Chat.External&method=incoming&version=2&token=..."
        )

        self.btn_test = wx.Button(box, label="Test-Nachricht senden")
        self.btn_test.Bind(wx.EVT_BUTTON, self._on_test)

        fgs = wx.FlexGridSizer(cols=2, vgap=8, hgap=10)
        fgs.AddGrowableCol(1)
        fgs.Add(lbl_url, 0, wx.ALIGN_CENTER_VERTICAL)
        fgs.Add(self.txt_url, 1, wx.EXPAND)

        box_szr = wx.StaticBoxSizer(box, wx.VERTICAL)
        box_szr.Add(self.chk_enabled, 0, wx.ALL, 5)
        box_szr.Add(wx.StaticLine(box), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 5)
        box_szr.Add(fgs, 0, wx.EXPAND | wx.ALL, 8)
        box_szr.Add(self.btn_test, 0, wx.LEFT | wx.BOTTOM, 8)

        self.prefsarea.Add(box_szr, 0, wx.EXPAND | wx.ALL, 8)
        self.do_layout()

    def _on_test(self, event):
        url = self.txt_url.GetValue().strip()
        if not url:
            wx.MessageBox(
                "Bitte zuerst eine Webhook-URL eintragen.",
                "Synology Chat – Konfiguration unvollständig",
                wx.OK | wx.ICON_WARNING,
                self,
            )
            return
        ok, err = self._send_notification(url, "ATLogger Test-Nachricht 🔔")
        if ok:
            wx.MessageBox(
                "Test-Nachricht erfolgreich gesendet!",
                "Synology Chat",
                wx.OK | wx.ICON_INFORMATION,
                self,
            )
        else:
            wx.MessageBox(
                f"Fehler beim Senden:\n{err}",
                "Synology Chat – Fehler",
                wx.OK | wx.ICON_ERROR,
                self,
            )

    def get_config(self, config):
        config.synochat_enabled = self.chk_enabled.IsChecked()
        config.synochat_webhook_url = self.txt_url.GetValue().strip()


class NtfyPage(BasePage):
    """Einstellungsseite für ntfy.sh Push-Benachrichtigungen."""

    def __init__(self, parent, config):
        super().__init__(parent)
        from ..ntfy import PRIORITIES, PRIORITY_LABELS, send_notification
        self._send_notification = send_notification

        self._qr_url = ''
        self._qr_topic = ''

        self.help_text = (
            "Push-Benachrichtigungen via ntfy.sh auf das Smartphone senden.\n"
            "Kanal-Name (Topic) frei wählen – je länger, desto sicherer.\n"
            "QR-Code scannen → URL kopieren → in der ntfy-App unter 'Subscribe' "
            "den Kanal-Namen eintragen.\n"
        )

        # --- Aktivieren ---
        box_main = wx.StaticBox(self.scroll_panel, label="ntfy Push-Benachrichtigungen")

        self.chk_enabled = wx.CheckBox(box_main, label="Push-Benachrichtigungen aktivieren")
        self.chk_enabled.SetValue(config.ntfy_enabled)
        self.chk_enabled.Bind(wx.EVT_CHECKBOX, self._on_toggle)

        # --- Server ---
        lbl_server = wx.StaticText(box_main, label="Server-URL:")
        self.txt_server = wx.TextCtrl(box_main, value=config.ntfy_server)
        self.txt_server.SetToolTip(
            "ntfy.sh Cloud: https://ntfy.sh\n"
            "Eigener Server: z. B. https://push.meinserver.de"
        )

        # --- Topic mit Zufalls-Button ---
        lbl_topic = wx.StaticText(box_main, label="Kanal (Topic):")
        self.txt_topic = wx.TextCtrl(box_main, value=config.ntfy_topic)
        self.txt_topic.SetToolTip(
            "Frei wählbarer Kanal-Name, z. B. 'atlogger-feuerwehr-xyz42'.\n"
            "Denselben Namen in der ntfy-App auf dem iPhone abonnieren."
        )
        self.txt_topic.Bind(wx.EVT_TEXT, self._on_topic_changed)
        self.btn_random = wx.Button(box_main, label="🎲 Zufällig", style=wx.BU_EXACTFIT)
        self.btn_random.SetToolTip("Zufälligen, sicheren Kanal-Namen generieren")
        self.btn_random.Bind(wx.EVT_BUTTON, self._on_random_topic)

        # --- Priorität ---
        lbl_prio = wx.StaticText(box_main, label="Priorität:")
        self.cho_priority = wx.Choice(box_main, choices=PRIORITY_LABELS)
        try:
            idx = PRIORITIES.index(config.ntfy_priority)
        except ValueError:
            idx = 2  # 'default'
        self.cho_priority.SetSelection(idx)

        # --- Hinweis TTS ---
        lbl_tts_info = wx.StaticText(
            box_main,
            label=(
                "ℹ️  Vorlesen/Sprachausgabe: Ob und wie Benachrichtigungen vorgelesen werden, ist iOS/Endgerät-"
                "abhängig (z. B. Siri 'Mitteilungen ankündigen' mit unterstützten AirPods/Beats oder CarPlay)."
            )
        )
        lbl_tts_info.Wrap(400)

        # --- QR-Codes ---
        self.qr_bitmap = wx.StaticBitmap(box_main, size=(160, 160))
        lbl_qr = wx.StaticText(box_main, label="QR-Code\n(Kanal-URL,\nöffnet Browser):")
        self.qr_bitmap2 = wx.StaticBitmap(box_main, size=(160, 160))
        lbl_qr2 = wx.StaticText(box_main, label="QR-Code\n(nur Kanal-Name):")

        # QR-Interaktion
        self.qr_bitmap.Bind(wx.EVT_LEFT_UP, self._on_qr_url_open)
        self.qr_bitmap.Bind(wx.EVT_CONTEXT_MENU, lambda evt, kind='url': self._on_qr_context_menu(evt, kind))
        self.qr_bitmap.Bind(wx.EVT_RIGHT_UP, lambda evt, kind='url': self._on_qr_context_menu(evt, kind))

        self.qr_bitmap2.Bind(wx.EVT_CONTEXT_MENU, lambda evt, kind='topic': self._on_qr_context_menu(evt, kind))
        self.qr_bitmap2.Bind(wx.EVT_RIGHT_UP, lambda evt, kind='topic': self._on_qr_context_menu(evt, kind))

        # --- Test-Button ---
        self.btn_test = wx.Button(box_main, label="Test-Benachrichtigung senden")
        self.btn_test.Bind(wx.EVT_BUTTON, self._on_test)

        # Layout: Eingabefelder links, QR-Code rechts
        topic_row = wx.BoxSizer(wx.HORIZONTAL)
        topic_row.Add(self.txt_topic, 1, wx.EXPAND | wx.RIGHT, 4)
        topic_row.Add(self.btn_random, 0, wx.ALIGN_CENTER_VERTICAL)

        fgs = wx.FlexGridSizer(cols=2, vgap=8, hgap=10)
        fgs.AddGrowableCol(1)
        fgs.Add(lbl_server, 0, wx.ALIGN_CENTER_VERTICAL)
        fgs.Add(self.txt_server, 1, wx.EXPAND)
        fgs.Add(lbl_topic, 0, wx.ALIGN_CENTER_VERTICAL)
        fgs.Add(topic_row, 1, wx.EXPAND)
        fgs.Add(lbl_prio, 0, wx.ALIGN_CENTER_VERTICAL)
        fgs.Add(self.cho_priority, 0)

        qr_szr = wx.FlexGridSizer(rows=2, cols=2, vgap=4, hgap=40)
        qr_szr.Add(lbl_qr, 0, wx.ALIGN_LEFT | wx.ALIGN_BOTTOM)
        qr_szr.Add(lbl_qr2, 0, wx.ALIGN_LEFT | wx.ALIGN_BOTTOM)
        qr_szr.Add(self.qr_bitmap, 0, wx.ALIGN_LEFT)
        qr_szr.Add(self.qr_bitmap2, 0, wx.ALIGN_LEFT)

        content_szr = wx.BoxSizer(wx.VERTICAL)
        content_szr.Add(fgs, 0, wx.EXPAND | wx.BOTTOM, 8)
        content_szr.Add(qr_szr, 0)

        box_szr = wx.StaticBoxSizer(box_main, wx.VERTICAL)
        box_szr.Add(self.chk_enabled, 0, wx.ALL, 5)
        box_szr.Add(wx.StaticLine(box_main), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 5)
        box_szr.Add(content_szr, 0, wx.EXPAND | wx.ALL, 8)
        box_szr.Add(lbl_tts_info, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        box_szr.Add(self.btn_test, 0, wx.LEFT | wx.BOTTOM, 8)

        self.prefsarea.Add(box_szr, 0, wx.ALL | wx.EXPAND, 5)
        self.do_layout()
        self._on_toggle(None)
        self._update_qr()

    def _on_toggle(self, event):
        enabled = self.chk_enabled.IsChecked()
        for ctrl in (self.txt_server, self.txt_topic,
                     self.cho_priority, self.btn_test, self.btn_random):
            ctrl.Enable(enabled)

    def _on_random_topic(self, event):
        import secrets
        import string
        # 64 Zeichen: "atlogger" (8 Zeichen) wird an zufälligen Positionen verteilt
        alphabet = string.ascii_lowercase + string.digits
        word = 'atlogger'
        total = 64
        filler_len = total - len(word)
        # Zufällige Füllzeichen
        filler = [secrets.choice(alphabet) for _ in range(filler_len)]
        # 8 zufällige Positionen (0..63) für die Buchstaben von "atlogger"
        positions = sorted(secrets.SystemRandom().sample(range(total), len(word)))
        chars = [''] * total
        for i, pos in enumerate(positions):
            chars[pos] = word[i]
        filler_iter = iter(filler)
        for i in range(total):
            if chars[i] == '':
                chars[i] = next(filler_iter)
        topic = ''.join(chars)
        self.txt_topic.SetValue(topic)
        self._update_qr()

    def _on_topic_changed(self, event):
        self._update_qr()

    def _make_qr_bitmap(self, data: str, size: int = 160):
        """Erzeugt ein wx.Bitmap aus einem QR-Code-String."""
        import qrcode
        import io
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=4,
            border=2,
        )
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(fill_color='black', back_color='white')
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        buf.seek(0)
        wx_img = wx.Image(buf, wx.BITMAP_TYPE_PNG)
        wx_img = wx_img.Scale(size, size, wx.IMAGE_QUALITY_NEAREST)
        return wx.Bitmap(wx_img)

    def _update_qr(self):
        """QR-Codes für den aktuellen ntfy-Kanal generieren und anzeigen."""
        try:
            server = self.txt_server.GetValue().strip() or 'https://ntfy.sh'
            topic = self.txt_topic.GetValue().strip()
            if not topic:
                self.qr_bitmap.SetBitmap(wx.NullBitmap)
                self.qr_bitmap2.SetBitmap(wx.NullBitmap)
                self._qr_url = ''
                self._qr_topic = ''
                return
            server_clean = server.rstrip('/')
            ntfy_url = f'{server_clean}/{topic}'
            # QR 1: vollständige Kanal-URL
            self.qr_bitmap.SetBitmap(self._make_qr_bitmap(ntfy_url))
            self.qr_bitmap.SetToolTip(f'Kanal-URL: {ntfy_url}')
            # QR 2: nur Kanal-Name (Topic)
            self.qr_bitmap2.SetBitmap(self._make_qr_bitmap(topic))
            self.qr_bitmap2.SetToolTip(f'Kanal-Name: {topic}')

            self._qr_url = ntfy_url
            self._qr_topic = topic
        except Exception:
            self.qr_bitmap.SetBitmap(wx.NullBitmap)
            self.qr_bitmap2.SetBitmap(wx.NullBitmap)
            self._qr_url = ''
            self._qr_topic = ''

    def _copy_to_clipboard(self, text: str) -> bool:
        if not text:
            return False
        if not wx.TheClipboard.Open():
            return False
        try:
            wx.TheClipboard.SetData(wx.TextDataObject(text))
            wx.TheClipboard.Flush()
            return True
        finally:
            wx.TheClipboard.Close()

    def _on_qr_url_open(self, event):
        """Linksklick auf QR-Code (Kanal-URL) öffnet Browser."""
        url = (self._qr_url or '').strip()
        if not url:
            return
        try:
            wx.LaunchDefaultBrowser(url)
        except Exception:
            # Fallback: zumindest kopierbar machen
            self._copy_to_clipboard(url)

    def _on_qr_context_menu(self, event, kind: str):
        """Rechtsklick-Menü: Text kopieren (und optional URL öffnen)."""
        if kind == 'url':
            text = (self._qr_url or '').strip()
            label_copy = 'Kanal-URL kopieren'
        else:
            text = (self._qr_topic or '').strip()
            label_copy = 'Kanal-Name kopieren'

        menu = wx.Menu()
        mid_copy = wx.NewIdRef()
        item_copy = menu.Append(mid_copy, label_copy)
        item_copy.Enable(bool(text))

        mid_open = None
        if kind == 'url':
            mid_open = wx.NewIdRef()
            item_open = menu.Append(mid_open, 'URL im Browser öffnen')
            item_open.Enable(bool(text))

        def _on_menu(evt):
            if evt.GetId() == int(mid_copy):
                self._copy_to_clipboard(text)
            elif mid_open and evt.GetId() == int(mid_open):
                try:
                    wx.LaunchDefaultBrowser(text)
                except Exception:
                    self._copy_to_clipboard(text)

        self.Bind(wx.EVT_MENU, _on_menu)
        try:
            self.PopupMenu(menu)
        finally:
            menu.Destroy()

    def _on_test(self, event):
        from ..ntfy import PRIORITIES
        server = self.txt_server.GetValue().strip() or 'https://ntfy.sh'
        topic = self.txt_topic.GetValue().strip()
        idx = self.cho_priority.GetSelection()
        priority = PRIORITIES[idx] if idx >= 0 else 'default'

        if not topic:
            wx.MessageBox(
                "Bitte zuerst einen Kanal-Namen (Topic) eingeben.",
                "Kein Topic angegeben",
                wx.OK | wx.ICON_WARNING,
                self
            )
            return

        # Sende synchron für sofortiges Feedback
        server_url = server.rstrip('/')
        url = f'{server_url}/{topic}'
        import urllib.request, urllib.error
        hdrs = {
            'Priority': priority,
            'Title': 'ATLogger',
            'Content-Type': 'text/plain; charset=utf-8',
        }
        try:
            data = 'Push-Test'.encode('utf-8')
            req = urllib.request.Request(url, data=data, headers=hdrs, method='POST')
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status in (200, 201):
                    wx.MessageBox(
                        f"Test-Benachrichtigung erfolgreich gesendet!\n\n"
                        f"Server: {server}\nKanal: {topic}",
                        "Erfolg",
                        wx.OK | wx.ICON_INFORMATION,
                        self
                    )
                else:
                    wx.MessageBox(
                        f"Unerwartete Antwort: HTTP {resp.status}",
                        "Fehler",
                        wx.OK | wx.ICON_ERROR,
                        self
                    )
        except urllib.error.HTTPError as e:
            wx.MessageBox(
                f"HTTP-Fehler {e.code}: {e.reason}\n\n"
                f"Bitte Server-URL und Topic prüfen.",
                "Fehler",
                wx.OK | wx.ICON_ERROR,
                self
            )
        except urllib.error.URLError as e:
            wx.MessageBox(
                f"Verbindungsfehler: {e.reason}\n\n"
                f"Bitte Internetverbindung und Server-URL prüfen.",
                "Verbindungsfehler",
                wx.OK | wx.ICON_ERROR,
                self
            )
        except Exception as e:
            wx.MessageBox(
                f"Fehler: {e}",
                "Fehler",
                wx.OK | wx.ICON_ERROR,
                self
            )

    def get_config(self, config):
        from ..ntfy import PRIORITIES
        config.ntfy_enabled = self.chk_enabled.IsChecked()
        config.ntfy_server = self.txt_server.GetValue().strip() or 'https://ntfy.sh'
        config.ntfy_topic = self.txt_topic.GetValue().strip()
        idx = self.cho_priority.GetSelection()
        config.ntfy_priority = PRIORITIES[idx] if idx >= 0 else 'default'




class _DragEventFilter(wx.EventFilter):
    """Globaler Event-Filter der Mouse-Move und Mouse-Up während eines Drags abfängt."""

    def __init__(self, on_motion, on_up):
        super().__init__()
        self._on_motion = on_motion
        self._on_up = on_up
        wx.EvtHandler.AddFilter(self)

    def FilterEvent(self, evt):
        t = evt.GetEventType()
        if t == wx.EVT_MOTION.typeId:
            self._on_motion(evt)
            return self.Event_Skip
        if t == wx.EVT_LEFT_UP.typeId:
            self._on_up(evt)
            return self.Event_Skip
        return self.Event_Skip

    def stop(self):
        wx.EvtHandler.RemoveFilter(self)


class _ChipDragState:
    """Hält den Zustand eines laufenden Chip-Drag-Vorgangs."""
    def __init__(self, label, source_line, source_token, is_copy):
        self.label = label
        self.source_line = source_line   # None wenn aus Bausteine-Box
        self.source_token = source_token  # None wenn aus Bausteine-Box
        self.is_copy = is_copy           # True = Baustein-Box (Kopie), False = Token (Move)
        self.drag_image = None
        self.dragging = False
        self.start_pos = None
        self.insert_index = None         # Einfügeposition in der Zielzeile


class NtfyMsgFormatPage(BasePage):
    """Einstellungsseite für das Nachrichtenformat der ntfy Push-Benachrichtigungen."""

    # Mindest-Drag-Distanz in Pixeln bevor Drag startet
    _DRAG_THRESHOLD = 5

    def __init__(self, parent, devices, config):
        super().__init__(parent)
        self.devices = devices
        self.config = config
        self._formats = {str(dev): [list(row) for row in config.ntfy_msg_format.get(str(dev), [])]
                         for dev in list(devices)}
        self._current_dev = str(devices)
        # device-übergreifende Freitexte (werden als "literal" Tokens behandelt)
        self._free_texts = list(config.ntfy_free_texts)
        # Pausen-Zeichen (Siri / TTS): sollen immer als Baustein verfügbar sein
        self._pause_tokens = [',', '.', '—', '…']
        for t in self._pause_tokens:
            if t not in self._free_texts:
                self._free_texts.append(t)
        self._drag_state = None  # _ChipDragState oder None
        # Liste der (line_panel, line_idx, tokens_panel) für Hit-Test beim Drop
        self._line_panels = []
        self._drag_filter = None  # _DragEventFilter oder None
        self._caret_frame = None  # kleines wx.Frame als senkrechte Einfügemarke
        self._caret_rect = None           # zuletzt gezeichnetes Caret-Rect (screen coords)

        self.help_text = (
            "Nachrichtenformat für Push-Benachrichtigungen je Anlage festlegen.\n"
            "Bausteine per Drag & Drop in eine Nachrichtenzeile ziehen. "
            "Token-Chips können zwischen Zeilen verschoben werden. "
            "Zum Entfernen einen Token-Chip aus dem Nachrichtenblock herausziehen.\n\n"
            "Hinweis: Die 1. Zeile wird als Titel gesendet, weitere Zeilen als Nachricht (Body). "
            "Leerer Titel → in der App wird meist der Kanal-Name als Titel angezeigt (App-abhängig). "
            "Leerer Body → ntfy ersetzt den Body standardmäßig durch 'triggered'."
        )

        # --- Device-Auswahl ---
        devs = devices.get_names()
        self._dev_choice = wx.Choice(self.scroll_panel, wx.ID_ANY, choices=devs)
        self._dev_choice.SetStringSelection(self._current_dev)
        self._dev_choice.Bind(wx.EVT_CHOICE, self._on_device_changed)

        # --- Datum-Humanisierung ---
        self._chk_humanize = wx.CheckBox(self.scroll_panel, wx.ID_ANY,
                                         label="Relative Datumsangaben verwenden (heute, gestern, vorgestern)")
        self._chk_humanize.SetValue(getattr(config, 'ntfy_humanize_dates', True))
        self._chk_humanize.SetToolTip(
            "Aktiviert: Datum wird als 'heute', 'gestern' oder 'vorgestern' angesagt.\n"
            "Deaktiviert: Datum wird immer vollständig angesagt, z. B. '3. Mai 2026'."
        )

        # --- Freitext-Box (device-übergreifend) ---
        self._box_freitext = wx.StaticBox(self.scroll_panel, label="Freitext")
        self._freitext_szr = wx.StaticBoxSizer(self._box_freitext, wx.VERTICAL)
        freitext_row = wx.BoxSizer(wx.HORIZONTAL)
        lbl_freitext = wx.StaticText(self.scroll_panel, label="Freitext:")
        freitext_row.Add(lbl_freitext, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self._txt_free = wx.TextCtrl(self.scroll_panel, wx.ID_ANY, size=(-1, -1))
        self._txt_free.SetToolTip("Freien Text eingeben und mit 'Hinzufügen' als Baustein ergänzen")
        btn_add_free = wx.Button(self.scroll_panel, wx.ID_ANY, label="hinzufügen")
        btn_add_free.Bind(wx.EVT_BUTTON, self._on_add_free_text)
        freitext_row.Add(self._txt_free, 1, wx.EXPAND | wx.RIGHT, 5)
        freitext_row.Add(btn_add_free, 0, wx.ALIGN_CENTER_VERTICAL)
        self._freitext_szr.Add(freitext_row, 0, wx.EXPAND | wx.ALL, 4)

        self._free_chips_win = wx.Panel(self.scroll_panel)
        self._free_chips_panel = wx.WrapSizer(wx.HORIZONTAL)
        self._free_chips_win.SetSizer(self._free_chips_panel)
        self._freitext_szr.Add(self._free_chips_win, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

        # --- Siri-Pause-Box (immer sichtbar) ---
        self._box_pause = wx.StaticBox(self.scroll_panel, label="Siri-Pause")
        self._pause_szr = wx.StaticBoxSizer(self._box_pause, wx.VERTICAL)

        self._pause_chips_win = wx.Panel(self.scroll_panel)
        self._pause_chips_panel = wx.WrapSizer(wx.HORIZONTAL)
        self._pause_chips_win.SetSizer(self._pause_chips_panel)
        self._pause_szr.Add(self._pause_chips_win, 0, wx.EXPAND | wx.ALL, 6)

        # --- Bausteine-Box ---
        self._box_bausteine = wx.StaticBox(self.scroll_panel, label="Bausteine")
        self._bausteine_szr = wx.StaticBoxSizer(self._box_bausteine, wx.VERTICAL)
        self._chips_win = wx.Panel(self.scroll_panel)
        self._chips_panel = wx.WrapSizer(wx.HORIZONTAL)
        self._chips_win.SetSizer(self._chips_panel)
        self._bausteine_szr.Add(self._chips_win, 0, wx.EXPAND | wx.ALL, 6)

        # --- Nachrichten-Editor ---
        self._box_msg = wx.StaticBox(self.scroll_panel, label="Nachricht")
        self._msg_szr = wx.StaticBoxSizer(self._box_msg, wx.VERTICAL)

        self._lbl_title_body_hint = wx.StaticText(
            self.scroll_panel,
            label="1. Zeile = Titel   |   ab 2. Zeile = Body"
        )
        self._lbl_title_body_hint.SetToolTip(
            "Titel: wird als Push-Titel gesetzt.\n"
            "Body: der Nachrichtentext.\n"
            "Sprachausgabe (Vorlesen) hängt vom iOS/Endgerät ab."
        )
        self._msg_szr.Add(self._lbl_title_body_hint, 0, wx.LEFT | wx.RIGHT | wx.TOP, 6)

        self._lines_panel = wx.ScrolledWindow(self.scroll_panel, style=wx.VSCROLL)
        self._lines_panel.SetScrollRate(0, 10)
        self._lines_szr = wx.BoxSizer(wx.VERTICAL)
        self._lines_panel.SetSizer(self._lines_szr)
        self._lines_panel.SetMinSize((-1, 150))
        self._msg_szr.Add(self._lines_panel, 1, wx.EXPAND | wx.ALL, 4)

        btn_add_line = wx.Button(self.scroll_panel, wx.ID_ANY, label="+ Zeile hinzufügen")
        btn_add_line.Bind(wx.EVT_BUTTON, self._on_add_line)
        self._msg_szr.Add(btn_add_line, 0, wx.ALL, 4)

        # --- Haupt-Layout ---
        self.prefsarea.Add(self._dev_choice, 0, wx.CENTER | wx.TOP | wx.BOTTOM, 5)
        self.prefsarea.Add(self._chk_humanize, 0, wx.LEFT | wx.BOTTOM, 5)
        self.prefsarea.Add(self._freitext_szr, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 5)
        self.prefsarea.Add(self._pause_szr, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 5)
        self.prefsarea.Add(self._bausteine_szr, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 5)
        self.prefsarea.Add(self._msg_szr, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 5)

        # kein CaptureMouse mehr nötig – _DragEventFilter übernimmt globales Tracking
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)

        self._rebuild_bausteine()
        self._rebuild_pause_chips()
        self._rebuild_free_chips()
        self._rebuild_lines()
        self.do_layout()

    # ------------------------------------------------------------------
    # Interne Hilfsmethoden
    # ------------------------------------------------------------------

    def _get_column_names(self):
        dev = self.devices[self._current_dev]
        cols = dev.get_columns() if hasattr(dev, 'get_columns') else []
        return [col.id for col in cols]

    def _get_name_to_title_map(self):
        dev = self.devices[self._current_dev]
        cols = dev.get_columns() if hasattr(dev, 'get_columns') else []
        return {col.id: col.title for col in cols}

    def _rebuild_bausteine(self):
        self._chips_win.DestroyChildren()
        self._chips_panel.Clear(False)
        name_to_title = self._get_name_to_title_map()
        for name in self._get_column_names():
            self._add_chip(name, display_label=name_to_title.get(name, name))
        self._chips_win.Layout()
        self.scroll_panel.Layout()

    def _rebuild_free_chips(self):
        """Baut die Freitext-Chips-Box neu auf."""
        self._free_chips_win.DestroyChildren()
        self._free_chips_panel.Clear(False)
        for ft in self._free_texts:
            if ft in self._pause_tokens:
                continue
            self._add_free_chip(ft, removable=True)
        self._free_chips_win.Layout()
        self.scroll_panel.Layout()

    def _rebuild_pause_chips(self):
        """Baut die fest eingeblendeten Pausen-Bausteine neu auf."""
        self._pause_chips_win.DestroyChildren()
        self._pause_chips_panel.Clear(False)
        labels = {
            ',': 'Komma  ,',
            '.': 'Punkt  .',
            '—': 'Gedankenstrich  —',
            '…': 'Ellipse  …',
        }
        tooltips = {
            ',': 'Kurze Pause (Komma)',
            '.': 'Satzende-Pause (Punkt)',
            '—': 'Mittlere Pause (Gedankenstrich)',
            '…': 'Lange Pause (Ellipse)',
        }
        for tok in self._pause_tokens:
            panel, lbl_ctrl = self._make_pill_panel(self._pause_chips_win, labels.get(tok, tok), with_x=False)
            panel.SetToolTip(tooltips.get(tok, 'Pause-Zeichen'))
            for w in (panel, lbl_ctrl):
                w.Bind(wx.EVT_LEFT_DOWN, lambda evt, lbl=tok, b=panel: self._on_chip_mouse_down(evt, lbl, b))
            self._pause_chips_panel.Add(panel, 0, wx.ALL, 5)
        self._pause_chips_win.Layout()
        self.scroll_panel.Layout()

    # Chip-Farben
    _CHIP_BG     = wx.Colour(51, 117, 69)   # Grün
    _CHIP_FG     = wx.Colour(255, 255, 255)  # Weiß
    _CHIP_RADIUS = 14

    def _make_chip_bitmap(self, label):
        """Erstellt eine Bitmap für den DragImage-Cursor (grüner rechteckiger Chip)."""
        font = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
        dc = wx.MemoryDC()
        dc.SetFont(font)
        tw, th = dc.GetTextExtent(label)
        pad_x, pad_y = 18, 6
        w, h = tw + pad_x * 2, th + pad_y * 2
        bmp = wx.Bitmap(w, h, 32)
        dc.SelectObject(bmp)
        dc.SetBackground(wx.Brush(self._CHIP_BG))
        dc.Clear()
        dc.SetTextForeground(self._CHIP_FG)
        dc.SetFont(font)
        dc.DrawText(label, pad_x, pad_y)
        dc.SelectObject(wx.NullBitmap)
        return bmp

    def _make_pill_panel(self, parent, label, with_x=False, on_x=None):
        """Erstellt ein grünes rechteckiges Chip-Panel mit optionalem X-Button."""
        panel = wx.Panel(parent)
        panel._is_chip = True
        panel.SetBackgroundColour(self._CHIP_BG)
        szr = wx.BoxSizer(wx.HORIZONTAL)
        lbl_ctrl = wx.StaticText(panel, label=label)
        lbl_ctrl.SetForegroundColour(self._CHIP_FG)
        lbl_ctrl.SetBackgroundColour(self._CHIP_BG)
        szr.Add(lbl_ctrl, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 10)
        if with_x and on_x:
            btn_x = wx.Button(panel, wx.ID_ANY, label=u"\u2715", style=wx.BU_EXACTFIT | wx.BORDER_NONE)
            btn_x.SetForegroundColour(self._CHIP_FG)
            btn_x.SetBackgroundColour(self._CHIP_BG)
            btn_x.SetToolTip(f'"{label}" entfernen')
            btn_x.Bind(wx.EVT_BUTTON, lambda evt, f=on_x: f())
            szr.Add(btn_x, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 4)
            szr.AddSpacer(6)
        else:
            szr.AddSpacer(10)
        panel.SetSizer(szr)
        szr.Fit(panel)
        # Höhe explizit auf Bitmap-Höhe setzen: TextHöhe + 2*pad_y (6px)
        font = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
        dc = wx.MemoryDC()
        dc.SetFont(font)
        _, th = dc.GetTextExtent(label)
        chip_h = th + 6 * 2
        best = panel.GetBestSize()
        panel.SetMinSize((best.width, chip_h))
        return panel, lbl_ctrl

    def _add_chip(self, label, display_label=None):
        """Fügt einen Baustein-Chip zur Bausteine-Box hinzu (mit Drag-Support).
        label: der gespeicherte Name (col.id), display_label: der angezeigte Titel (col.title)."""
        if display_label is None:
            display_label = label
        panel, lbl_ctrl = self._make_pill_panel(self._chips_win, display_label, with_x=False)
        panel.SetToolTip(f'"{display_label}" per Drag in eine Zeile ziehen')
        for w in (panel, lbl_ctrl):
            w.Bind(wx.EVT_LEFT_DOWN, lambda evt, lbl=label, b=panel: self._on_chip_mouse_down(evt, lbl, b))
        self._chips_panel.Add(panel, 0, wx.ALL, 5)

    def _add_free_chip(self, label, removable: bool = True):
        """Fügt einen Freitext-Chip zur Freitext-Box hinzu (Drag-Support, optional mit X zum Löschen)."""
        panel, lbl_ctrl = self._make_pill_panel(
            self._free_chips_win, label,
            with_x=bool(removable),
            on_x=(lambda lbl=label: self._on_remove_free_text(lbl)) if removable else None
        )
        panel.SetToolTip(f'"{label}" per Drag in eine Zeile ziehen')
        for w in (panel, lbl_ctrl):
            w.Bind(wx.EVT_LEFT_DOWN, lambda evt, lbl=label, b=panel: self._on_chip_mouse_down(evt, lbl, b))
        self._free_chips_panel.Add(panel, 0, wx.ALL, 5)

    def _rebuild_lines(self):
        self._lines_szr.Clear(True)
        self._line_panels = []
        rows = self._formats.get(self._current_dev, [])
        if not rows:
            rows = [[]]
            self._formats[self._current_dev] = rows
        for idx, row in enumerate(rows):
            self._add_line_widget(idx, row)
            # Visuelle Trennung zwischen Titel (Zeile 1) und Body (ab Zeile 2)
            if idx == 0 and len(rows) > 1:
                self._lines_szr.Add(wx.StaticLine(self._lines_panel), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 6)
        self._lines_panel.Layout()
        self._lines_szr.Layout()

    def _add_line_widget(self, idx, tokens):
        # Äußeres Panel für die gesamte Zeile (Hit-Test + Hervorhebung)
        line_panel = wx.Panel(self._lines_panel)
        line_panel._default_bg = line_panel.GetBackgroundColour()
        line_panel._drop_highlight = False
        line_outer_szr = wx.BoxSizer(wx.HORIZONTAL)
        line_panel.SetSizer(line_outer_szr)

        if idx == 0:
            lbl = wx.StaticText(line_panel, label=f"{idx + 1}. Titel")
        else:
            lbl = wx.StaticText(line_panel, label=f"{idx + 1}.")
        # Platz für "1. Titel" und die Zeilennummern
        lbl.SetMinSize((70, -1))
        line_outer_szr.Add(lbl, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)

        tokens_panel = wx.Panel(line_panel)
        tokens_panel.SetMinSize((-1, 40))
        tokens_szr = wx.WrapSizer(wx.HORIZONTAL)
        tokens_panel.SetSizer(tokens_szr)

        name_to_title = self._get_name_to_title_map()
        for tidx, token in enumerate(tokens):
            display = name_to_title.get(token, token)
            self._add_token_chip(tokens_panel, tokens_szr, idx, tidx, token, display_label=display)

        line_outer_szr.Add(tokens_panel, 1, wx.EXPAND)

        btn_del = wx.Button(line_panel, wx.ID_ANY, label="✕", style=wx.BU_EXACTFIT)
        btn_del.SetToolTip("Zeile löschen")
        btn_del.Bind(wx.EVT_BUTTON, lambda evt, i=idx: self._on_delete_line(i))
        line_outer_szr.Add(btn_del, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 4)

        self._lines_szr.Add(line_panel, 0, wx.EXPAND | wx.BOTTOM, 4)
        self._line_panels.append((line_panel, idx, tokens_panel))

    def _add_token_chip(self, parent, szr, line_idx, token_idx, label, display_label=None):
        """label: gespeicherter Name, display_label: angezeigter Titel."""
        if display_label is None:
            display_label = label
        border, lbl = self._make_pill_panel(
            parent, display_label, with_x=True,
            on_x=lambda li=line_idx, ti=token_idx: self._on_remove_token(li, ti)
        )
        szr.Add(border, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 4)

        # Drag-Events: nur LEFT_DOWN auf border und lbl
        for widget in (border, lbl):
            widget.Bind(wx.EVT_LEFT_DOWN,
                        lambda evt, li=line_idx, ti=token_idx, lbl_=label, w=border:
                        self._on_token_mouse_down(evt, li, ti, lbl_, w))

    # ------------------------------------------------------------------
    # Drag & Drop – Mouse-Event-Handler
    # ------------------------------------------------------------------

    def _on_chip_mouse_down(self, evt, label, widget):
        """Startet einen potentiellen Drag von der Bausteine-Box."""
        self._drag_state = _ChipDragState(
            label=label,
            source_line=None,
            source_token=None,
            is_copy=True,
        )
        self._drag_state.start_pos = widget.ClientToScreen(evt.GetPosition())
        self._start_filter()
        evt.Skip()

    def _on_token_mouse_down(self, evt, line_idx, token_idx, label, widget):
        """Startet einen potentiellen Drag eines Token-Chips."""
        self._drag_state = _ChipDragState(
            label=label,
            source_line=line_idx,
            source_token=token_idx,
            is_copy=False,
        )
        self._drag_state.start_pos = widget.ClientToScreen(evt.GetPosition())
        self._start_filter()
        evt.Skip()

    def _on_mouse_motion(self, evt):
        if not wx.GetMouseState().LeftIsDown():
            self._stop_filter()
            self._cancel_drag()
            return
        if self._drag_state is None:
            return

        ds = self._drag_state
        screen_pos = wx.GetMousePosition()

        if not ds.dragging:
            # Schwellwert prüfen
            dx = abs(screen_pos.x - ds.start_pos.x)
            dy = abs(screen_pos.y - ds.start_pos.y)
            if dx < self._DRAG_THRESHOLD and dy < self._DRAG_THRESHOLD:
                return
            # Drag starten
            ds.dragging = True
            bmp = self._make_chip_bitmap(ds.label)
            ds.drag_image = wx.DragImage(bmp, wx.NullCursor)
            ds.drag_image.BeginDrag(wx.Point(0, 0), self.scroll_panel, False)
            ds.drag_image.Move(self.scroll_panel.ScreenToClient(screen_pos))
            ds.drag_image.Show()

        if ds.dragging and ds.drag_image:
            client_pos = self.scroll_panel.ScreenToClient(screen_pos)
            ds.drag_image.Move(client_pos)

        # Zeilen-Panels visuell hervorheben
        self._highlight_drop_target(screen_pos)

    def _on_mouse_up(self, evt):
        self._stop_filter()

        if self._drag_state is None:
            return

        ds = self._drag_state
        screen_pos = wx.GetMousePosition()

        if ds.drag_image:
            ds.drag_image.Hide()
            ds.drag_image.EndDrag()
            ds.drag_image = None

        if ds.dragging:
            # Hit-Test: in welcher Zeile wurde gedroppt?
            target_line = self._hit_test_line(screen_pos)
            if target_line is not None:
                self._do_drop(ds, target_line)
            else:
                # Außerhalb → Token entfernen (nur bei Move, nicht bei Copy)
                if not ds.is_copy and ds.source_line is not None:
                    self._on_remove_token(ds.source_line, ds.source_token)
                    self._drag_state = None
                    return

        self._drag_state = None
        self._reset_line_highlights()

    def _hit_test_line(self, screen_pos):
        """Gibt den line_idx zurück, über dem screen_pos liegt, oder None."""
        for panel, line_idx, _tp in self._line_panels:
            rect = panel.GetScreenRect()
            if rect.Contains(screen_pos):
                return line_idx
        return None

    def _calc_insert_index(self, line_idx, screen_pos):
        """Berechnet die Einfügeposition (0..n) in der Zeile anhand der X-Koordinate."""
        for panel, li, tokens_panel in self._line_panels:
            if li != line_idx:
                continue
            chips = [c for c in tokens_panel.GetChildren() if getattr(c, '_is_chip', False)]
            if not chips:
                return 0
            for i, chip in enumerate(chips):
                rect = chip.GetScreenRect()
                mid_x = rect.x + rect.width // 2
                if screen_pos.x < mid_x:
                    return i
            return len(chips)
        return 0

    def _show_caret(self, line_idx, insert_index, screen_pos):
        """Zeigt eine senkrechte Einfügemarke als schwebendes wx.Frame."""
        for panel, li, tokens_panel in self._line_panels:
            if li != line_idx:
                continue
            chips = [c for c in tokens_panel.GetChildren() if getattr(c, '_is_chip', False)]
            line_rect = panel.GetScreenRect()
            # X-Position der Einfügemarke berechnen
            if not chips:
                ref_rect = tokens_panel.GetScreenRect()
                caret_x = ref_rect.x + 4
            elif insert_index == 0:
                ref_rect = chips[0].GetScreenRect()
                caret_x = ref_rect.x - 8
            elif insert_index >= len(chips):
                ref_rect = chips[-1].GetScreenRect()
                caret_x = ref_rect.x + ref_rect.width + 6
            else:
                prev_rect = chips[insert_index - 1].GetScreenRect()
                next_rect = chips[insert_index].GetScreenRect()
                gap = next_rect.x - (prev_rect.x + prev_rect.width)
                caret_x = prev_rect.x + prev_rect.width + gap // 2 - 1
            # Höhe anhand der Chip-Höhe bestimmen, aber über den Rand hinausragen
            if chips:
                chip_rect = chips[0].GetScreenRect()
                caret_y = chip_rect.y - 4
                caret_h = chip_rect.height + 8
            else:
                caret_y = line_rect.y + 2
                caret_h = line_rect.height - 4
            caret_w = 3
            # Caret-Frame erstellen oder verschieben
            if self._caret_frame is None:
                self._caret_frame = wx.Frame(
                    None, style=wx.FRAME_NO_TASKBAR | wx.STAY_ON_TOP | wx.BORDER_NONE
                )
                self._caret_frame.SetBackgroundColour(wx.Colour(0, 0, 0))
            self._caret_frame.SetSize(caret_x, caret_y, caret_w, caret_h)
            self._caret_frame.Show()
            self._caret_rect = (caret_x, caret_y, caret_h)
            return

    def _hide_caret(self):
        if self._caret_frame is not None:
            self._caret_frame.Hide()
        self._caret_rect = None

    def _highlight_drop_target(self, screen_pos):
        """Zeigt Einfügemarke in der Zeile unter dem Cursor."""
        target_line = None
        for panel, line_idx, _tp in self._line_panels:
            rect = panel.GetScreenRect()
            if rect.Contains(screen_pos):
                target_line = line_idx
        if target_line is not None:
            insert_idx = self._calc_insert_index(target_line, screen_pos)
            if self._drag_state:
                self._drag_state.insert_index = insert_idx
            self._show_caret(target_line, insert_idx, screen_pos)
        else:
            self._hide_caret()
            if self._drag_state:
                self._drag_state.insert_index = None

    def _set_line_bg(self, line_panel, colour):
        """Setzt Hintergrundfarbe rekursiv auf line_panel und alle Kinder, außer Token-Chips."""
        def _apply(win):
            if getattr(win, '_is_chip', False):
                return  # Token-Chip-Panels behalten ihre eigene Farbe
            win.SetBackgroundColour(colour)
            win.Refresh()
            for child in win.GetChildren():
                _apply(child)
        _apply(line_panel)

    def _reset_line_highlights(self):
        self._hide_caret()

    def _start_filter(self):
        """Installiert den globalen Event-Filter für Mouse-Move und Mouse-Up."""
        if self._drag_filter is None:
            self._drag_filter = _DragEventFilter(self._on_mouse_motion, self._on_mouse_up)

    def _stop_filter(self):
        """Entfernt den globalen Event-Filter."""
        if self._drag_filter is not None:
            self._drag_filter.stop()
            self._drag_filter = None

    def _on_destroy(self, event):
        self._stop_filter()
        if self._caret_frame is not None:
            self._caret_frame.Destroy()
            self._caret_frame = None
        event.Skip()

    def _cancel_drag(self):
        if self._drag_state and self._drag_state.drag_image:
            self._drag_state.drag_image.Hide()
            self._drag_state.drag_image.EndDrag()
        self._drag_state = None
        self._reset_line_highlights()

    def _do_drop(self, ds, target_line):
        """Führt den Drop aus: Token an berechneter Position einfügen, ggf. Quelle entfernen."""
        rows = self._formats.setdefault(self._current_dev, [[]])
        while len(rows) <= target_line:
            rows.append([])

        insert_idx = ds.insert_index

        if not ds.is_copy and ds.source_line is not None:
            # Move: erst aus Quelle entfernen, dann Einfügeindex anpassen
            src_row = rows[ds.source_line]
            if ds.source_token < len(src_row):
                src_row.pop(ds.source_token)
                # Wenn Quelle und Ziel dieselbe Zeile sind und source_token vor insert_idx lag,
                # muss insert_idx um 1 verringert werden
                if ds.source_line == target_line and insert_idx is not None and ds.source_token < insert_idx:
                    insert_idx -= 1

        target_row = rows[target_line]
        if insert_idx is None or insert_idx >= len(target_row):
            target_row.append(ds.label)
        else:
            target_row.insert(max(0, insert_idx), ds.label)

        self._hide_caret()
        self._drag_state = None
        self._rebuild_lines()
        self.do_layout()

    # ------------------------------------------------------------------
    # Event-Handler
    # ------------------------------------------------------------------

    def _on_device_changed(self, event):
        self._current_dev = event.GetString()
        self._rebuild_bausteine()
        self._rebuild_pause_chips()
        self._rebuild_free_chips()
        self._rebuild_lines()
        self.do_layout()

    def _on_add_free_text_direct(self, text):
        """Fügt einen vordefinierten Freitext-Baustein direkt hinzu (ohne Texteingabe)."""
        if text in self._free_texts:
            return
        self._free_texts.append(text)
        self._rebuild_free_chips()

    def _on_add_free_text(self, event):
        text = self._txt_free.GetValue().strip()
        if not text:
            return
        titles = self._get_column_names()
        if text in titles:
            wx.MessageBox(
                f'Der Text "{text}" ist bereits als Spalten-Baustein vorhanden.',
                'Freitext hinzufügen', wx.OK | wx.ICON_WARNING
            )
            return
        if text in self._free_texts:
            wx.MessageBox(
                f'Der Freitext "{text}" ist bereits vorhanden.',
                'Freitext hinzufügen', wx.OK | wx.ICON_WARNING
            )
            return
        self._txt_free.SetValue('')
        self._free_texts.append(text)
        self._rebuild_free_chips()

    def _on_remove_free_text(self, label):
        """Entfernt einen Freitext-Baustein. Warnt wenn er noch in Verwendung ist."""
        if label in self._pause_tokens:
            return
        in_use = any(
            label in row
            for rows in self._formats.values()
            for row in rows
        )
        if in_use:
            dlg = wx.MessageDialog(
                self,
                f'Der Freitext "{label}" wird noch in einer Nachrichtenzeile verwendet.\n'
                'Er wird beim Löschen auch aus allen Nachrichtenzeilen entfernt.\n'
                'Trotzdem löschen?',
                'Freitext löschen',
                wx.YES_NO | wx.ICON_WARNING | wx.NO_DEFAULT
            )
            if dlg.ShowModal() != wx.ID_YES:
                dlg.Destroy()
                return
            dlg.Destroy()
            # Freitext aus allen Nachrichtenzeilen entfernen
            for rows in self._formats.values():
                for row in rows:
                    while label in row:
                        row.remove(label)
        if label in self._free_texts:
            self._free_texts.remove(label)
        self._rebuild_free_chips()
        self._rebuild_lines()
        self.do_layout()

    def _on_add_line(self, event):
        rows = self._formats.setdefault(self._current_dev, [])
        rows.append([])
        self._rebuild_lines()
        self.do_layout()
        wx.CallAfter(self._scroll_to_bottom)

    def _on_delete_line(self, idx):
        rows = self._formats.get(self._current_dev, [])
        if len(rows) > 1:
            rows.pop(idx)
        else:
            rows[0] = []
        self._rebuild_lines()
        self.do_layout()

    def _on_remove_token(self, line_idx, token_idx):
        rows = self._formats.get(self._current_dev, [])
        if line_idx < len(rows) and token_idx < len(rows[line_idx]):
            rows[line_idx].pop(token_idx)
        self._rebuild_lines()
        self.do_layout()

    # ------------------------------------------------------------------
    # Config
    # ------------------------------------------------------------------

    def _scroll_to_bottom(self):
        """Scrollt die Nachrichtenzeilen-Box ans Ende, damit die neue Zeile sichtbar ist."""
        self._lines_panel.Scroll(0, self._lines_panel.GetVirtualSize().height)

    def get_config(self):
        from collections import defaultdict
        result = defaultdict(list)
        for dev, rows in self._formats.items():
            result[dev] = [list(row) for row in rows]
        return result, list(self._free_texts), self._chk_humanize.IsChecked()


class NtfyFilterPage(ItemsPage):
    """Einstellungsseite für die Auswahl der Ereignisse, die per Push gesendet werden."""

    def __init__(self, parent, devices, config, selections):
        super().__init__(
            parent=parent,
            devices=devices,
            config=config,
            selections=selections,
            infotext=(
                "Nur die ausgewählten Ereignisse werden als Push-Benachrichtigung "
                "an das Smartphone gesendet. Ist die Liste leer, werden alle Ereignisse gesendet."
            ),
        )
