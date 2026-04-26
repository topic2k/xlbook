# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os
import serial
import sys
import wx
import wx.lib.scrolledpanel as scrolled
import wx.propgrid as pg
from serial.tools.list_ports import comports as list_ports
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
from ..cli import cli_args


class ConfigDialog(wx.Dialog):
    def __init__(self, parent, config, devices):
        super().__init__(
            parent=parent,
            id=wx.ID_ANY,
            title='Einstellungen',
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
            name='ConfigDialog',
            size=wx.Size(600, 650),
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

        self.page_comport = ComPortPage(book, config.serialcfg)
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

        # std dialog buttons
        btn_cancel = wx.Button(self, id=wx.ID_CANCEL, label='&Abbruch')
        # self.Bind(wx.EVT_BUTTON, self.OnLeaveDialog, btn_cancel)
        btn_ok = wx.Button(self, id=wx.ID_OK, label='&OK')
        # btn_ok.Bind(wx.EVT_BUTTON, self.on_ok)
        # self.Bind(wx.EVT_CLOSE, self.OnLeaveDialog)

        # Sizer fuer die Buttons
        hbox_buttons = wx.BoxSizer(wx.HORIZONTAL)
        hbox_buttons.AddStretchSpacer()
        hbox_buttons.Add(btn_cancel, 0, wx.ALL, 5)
        hbox_buttons.Add(btn_ok, 0, wx.ALL, 5)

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
        self.SetMinSize(wx.Size(600, 650))
        self.SetSize(wx.Size(600, 650))
        self.CenterOnParent()

    def get_config(self):
        self.page_general.get_config(self.config)
        self.page_comport.get_config(self.config)
        self.config.event_filter = self.page_loglist_items.get_config()
        self.config.service_filter = self.page_servicefile_items.get_config()
        self.config.device_cfg = self.device_options.get_config()
        self.page_ntfy.get_config(self.config)
        self.config.ntfy_filter = self.page_ntfy_filter.get_config()


class BasePage(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)

        self.scroll_panel = scrolled.ScrolledPanel(self)
        self.infotext = wx.TextCtrl(
            self,
            wx.ID_ANY,
            size=(-1, 60),
            style=wx.TE_READONLY | wx.TE_MULTILINE
        )
        self.infotext.SetMaxSize((-1, 60))

        self.prefsarea = wx.BoxSizer(wx.VERTICAL)
        self.scroll_panel.SetSizer(self.prefsarea)

        page_sizer = wx.BoxSizer(wx.VERTICAL)
        page_sizer.Add(self.scroll_panel, 1, wx.EXPAND)
        page_sizer.Add(self.infotext, 0, wx.EXPAND | wx.ALL, 10)
        self.SetSizer(page_sizer)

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
        self.infotext.SetValue(infotext)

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
    def __init__(self, parent, comport):
        BasePage.__init__(self, parent)

        self.infotext.SetValue(
            'Einstellungen für die serielle Schnittstelle, um'
            ' eine Verbindung mit der Anlage herzustellen.'
        )
        self.serialConfig = SerialConfig(self.scroll_panel, serialcfg=comport)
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

        self.infotext.SetValue("Ein paar allgemeine Einstellungen.")

        box_pdf = wx.StaticBox(self.scroll_panel, label="Ordner für PDF-Dateien")
        self.create_pdf = wx.CheckBox(
            parent=box_pdf,
            label="Ereignisspeicher automatisch als PDF sichern \n"
                  "(tägliche und monatliche Sicherung)"
        )
        self.create_pdf.SetValue(config.create_pdf)
        self.pdf_dir = wx.DirPickerCtrl(parent=box_pdf, path=config.pdf_dir)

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
        txt_chnnl = wx.StaticText(box_upd, label="Update-Kanal:")
        self.upd_channel = wx.Choice(parent=box_upd, choices=['Stabil', 'Test'])
        self.upd_channel.SetStringSelection(config.update_channel)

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

        box_pdf_szr = wx.StaticBoxSizer(box_pdf, wx.VERTICAL)
        box_pdf_szr.Add(self.pdf_dir, 1, wx.EXPAND | wx.ALL, 5)
        box_pdf_szr.Add(self.create_pdf, 0, wx.ALL, 5)

        box_upd_szr = wx.StaticBoxSizer(box_upd, wx.VERTICAL)
        box_upd_szr.Add(self.check_update, 0, wx.ALL, 5)
        box_upd_szr.AddSpacer(5)
        box_upd_szr.Add(txt_freq, 0, wx.LEFT | wx.TOP | wx.RIGHT, 5)
        box_upd_szr.Add(self.upd_interval, 0, wx.ALL, 5)
        box_upd_szr.AddSpacer(5)
        box_upd_szr.Add(txt_chnnl, 0, wx.LEFT | wx.TOP | wx.RIGHT, 5)
        box_upd_szr.Add(self.upd_channel, 0, wx.ALL, 5)

        box_dlg_szr = wx.StaticBoxSizer(box_dlg, wx.VERTICAL)
        box_dlg_szr.Add(self.checklist, 1, wx.ALL | wx.EXPAND, 5)

        box_debug = wx.StaticBox(self.scroll_panel, label="Debug & Entwicklung")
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
        self.btn_open_log = wx.Button(box_debug, label="Log-Verzeichnis öffnen")
        self.btn_open_log.Bind(wx.EVT_BUTTON, self.on_open_log)

        box_debug_szr = wx.StaticBoxSizer(box_debug, wx.VERTICAL)
        box_debug_szr.Add(self.debug_mode, 0, wx.ALL, 5)
        box_debug_szr.Add(self.verbose_mode, 0, wx.ALL, 5)
        box_debug_szr.Add(self.btn_open_log, 0, wx.ALL, 5)

        self.prefsarea.Add(box_pdf_szr, 0, wx.ALL | wx.EXPAND, 5)
        self.prefsarea.Add(box_upd_szr, 0, wx.ALL, 5)
        self.prefsarea.Add(box_debug_szr, 0, wx.ALL | wx.EXPAND, 5)
        self.prefsarea.Add(box_dlg_szr, 1, wx.ALL | wx.EXPAND, 5)
        # self.prefsarea.AddStretchSpacer()
        self.do_layout()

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
        config.create_pdf = self.create_pdf.IsChecked()
        config.pdf_dir = self.pdf_dir.GetPath()
        config.update_interval = self.upd_interval.GetStringSelection()
        config.update_check = self.check_update.IsChecked()
        config.update_channel = self.upd_channel.GetStringSelection()
        config.debug = self.debug_mode.IsChecked()
        config.verbose = self.verbose_mode.IsChecked()

        # _config = wx.GetApp()._config
        # for idx in range(self.checklist.GetItemCount()):
        #     showAgain = self.checklist.IsItemChecked(idx)
        #     dlg = self.checklist.GetItemPyData(idx)
        #     _config.SetPath(
        #         '/Dialoge/%s' % ids.dialogConfigs[dlg]['ConfigPath'])
        #     _config.WriteBool("ShowAgain", showAgain)


class SerialConfig(wx.Panel):
    def __init__(self, parent, serialcfg):
        super().__init__(parent)
        self.serialcfg = serialcfg
        self.parent = parent
        self.__create_controls()
        self.__do_layout()
        self.__set_values()

    def __create_controls(self):
        logger.debug("Creating Property Grid")
        self.prop = pg.PropertyGrid(self, style=pg.PG_SPLITTER_AUTO_CENTER)
        add = self.prop.Append
        add(pg.PropertyCategory("Basics"))
        self.pg_port = add(pg.EnumProperty("Port", "port"))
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

    def __do_layout(self):
        sizer_main = wx.BoxSizer()
        sizer_main.Add(self.prop, 1, wx.EXPAND)
        self.SetSizer(sizer_main)

    def __set_values(self):
        # ports = [i for i, j, k in list_ports()]
        ports = [p.device for p in list_ports()]
        self.pg_port.SetChoices(pg.PGChoices(sorted(ports)))
        if self.serialcfg['port'] in ports:
            self.pg_port.SetValueFromString(self.serialcfg['port'])
        else:
            if ports:
                self.pg_port.SetChoiceSelection(0)
        self.__set_property(
            self.pg_baud,
            serial.Serial.BAUDRATES,
            self.serialcfg['baudrate']
        )
        self.__set_property(
            self.pg_data,
            serial.Serial.BYTESIZES,
            self.serialcfg['bytesize']
        )
        self.pg_stop.SetChoices(
            wx.propgrid.PGChoices(
                labels=[str(val) for val in serial.Serial.STOPBITS],
            )
        )
        self.pg_stop.SetChoiceSelection(
            serial.Serial.STOPBITS.index(self.serialcfg['stopbits'])
            if self.serialcfg['stopbits'] in serial.Serial.STOPBITS
            else 0
        )
        self.pg_parity.SetChoices(
            wx.propgrid.PGChoices(
                labels=list(serial.PARITY_NAMES.values()),
                values=[ord(k) for k in serial.PARITY_NAMES.keys()]
            )
        )
        if self.serialcfg['parity'] in serial.PARITY_NAMES:
            self.pg_parity.SetValueFromString(
                serial.PARITY_NAMES[self.serialcfg['parity']]
            )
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
        config.serialcfg['port'] = self.pg_port.GetValueAsString()
        config.serialcfg['baudrate'] = self.pg_baud.GetValue()
        config.serialcfg['bytesize'] = self.pg_data.GetValue()
        config.serialcfg['stopbits'] = serial.Serial.STOPBITS[self.pg_stop.GetValue()]
        config.serialcfg['parity'] = chr(self.pg_parity.GetValue())
        config.serialcfg['rtscts'] = self.pg_rts.GetValue()
        config.serialcfg['xonxoff'] = self.pg_xon.GetValue()
        config.serialcfg['timeout'] = DEFAULT_TIMEOUT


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
        self.infotext.SetValue("Geräteabhängige Einstellungen")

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


class NtfyPage(BasePage):
    """Einstellungsseite für ntfy.sh Push-Benachrichtigungen."""

    def __init__(self, parent, config):
        super().__init__(parent)
        from ..ntfy import PRIORITIES, PRIORITY_LABELS, send_notification
        self._send_notification = send_notification

        self.infotext.SetValue(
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
            label="ℹ️  Vorlesen: Die ntfy iOS-App (v1.4.1) unterstützt kein automatisches"
                  " Vorlesen. Diese Funktion ist nur in der Android-App verfügbar."
                  " Alternativ: iOS-Fokus-Modus mit Siri-Ankündigungen nutzen."
        )
        lbl_tts_info.Wrap(400)

        # --- QR-Codes ---
        self.qr_bitmap = wx.StaticBitmap(box_main, size=(160, 160))
        lbl_qr = wx.StaticText(box_main, label="QR-Code\n(Kanal-URL,\nöffnet Browser):")
        self.qr_bitmap2 = wx.StaticBitmap(box_main, size=(160, 160))
        lbl_qr2 = wx.StaticText(box_main, label="QR-Code\n(nur Kanal-Name):")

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
                return
            server_clean = server.rstrip('/')
            ntfy_url = f'{server_clean}/{topic}'
            # QR 1: vollständige Kanal-URL
            self.qr_bitmap.SetBitmap(self._make_qr_bitmap(ntfy_url))
            self.qr_bitmap.SetToolTip(f'Kanal-URL: {ntfy_url}')
            # QR 2: nur Kanal-Name (Topic)
            self.qr_bitmap2.SetBitmap(self._make_qr_bitmap(topic))
            self.qr_bitmap2.SetToolTip(f'Kanal-Name: {topic}')
        except Exception:
            self.qr_bitmap.SetBitmap(wx.NullBitmap)
            self.qr_bitmap2.SetBitmap(wx.NullBitmap)

    def _on_test(self, event):
        from ..ntfy import PRIORITIES, PRIORITY_LABELS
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
            'Content-Type': 'text/plain; charset=utf-8',
        }
        try:
            data = 'MG-EM'.encode('utf-8')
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
