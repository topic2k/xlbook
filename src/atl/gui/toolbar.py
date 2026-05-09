# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.lib.agw import aui
from wx.adv import DP_DROPDOWN, DatePickerCtrl
from serial.tools.list_ports_windows import comports

from .colourchoice import ColourChoice
from .. import ids
from ..atlevents import EVT_COMPORT_STATUS, EVT_NTFY_STATUS
from ..images import get_bitmap, make_qr_bitmap


class UIToolbars:
    def __init__(self):
        super().__init__()
        self.aui_mgr = wx.GetApp().GetTopWindow().aui_mgr

    def create_toolbars(self):
        self.create_toolbar_logbook()
        self.create_toolbar_device()
        self.create_toolbar_comport()
        self.create_toolbar_ntfy()
        self.create_toolbar_service()
        self.create_toolbar_tools()
        # self.create_toolbar_search()
        # self.create_toolbar_editxl_font()
        # self.create_toolbar_editxl_align()
        self.create_toolbar_debug()
        if not (self.config.debug or self.config.verbose):
            self.aui_mgr.GetPane('Pane_Debug').Hide()

    def create_toolbar_debug(self):
        tb = aui.AuiToolBar(
            parent=self,
            id=ids.ID_TB_DEBUG,
            agwStyle=aui.AUI_TB_OVERFLOW
        )
        tb.SetName('Toolbar_Debug')

        def on_button(event):
            event.Skip()
            wx.GetApp().ShowInspectionTool()
        tb.Bind(wx.EVT_TOOL, on_button, id=ids.ID_WIT)

        hlpbtn = wx.ContextHelpButton(tb, id=wx.ID_CONTEXT_HELP)

        tb.AddSimpleTool(
            tool_id=ids.ID_PYCRUST,
            label='PyCrust',
            bitmap=get_bitmap('PyCrust.ico'),
            short_help_string='PyCrust'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_WIT,
            label='Widget Inspection Tool',
            bitmap=get_bitmap('WIT'),
            short_help_string='Widget Inspection Tool'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_TEST,
            label='Test',
            bitmap=get_bitmap('wizard-256.png'),
            short_help_string='Test'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_EMAIL_LOG_FILE,
            label='Log-Datei(en) senden',
            bitmap=get_bitmap('email_attach.png'),
            short_help_string='Log-Datei(en) an Entwickler senden'
        )
        tb.AddControl(control=hlpbtn, label='Hilfe-Button')

        tb.Realize()
        self.aui_mgr.AddPane(
            tb,
            aui.AuiPaneInfo().
            Name('Pane_Debug').
            Caption('Debugger').
            Top().Row(1).
            ToolbarPane().
            Gripper(True).
            CloseButton(True).
            Floatable(True)
        )
        return tb

    def create_toolbar_device(self):
        tb = aui.AuiToolBar(
            parent=self,
            id=ids.ID_TB_DEVICE,
            agwStyle=aui.AUI_TB_OVERFLOW
        )
        tb.SetName('Toolbar_Device')

        dev_select = wx.Choice(
            parent=tb,
            id=ids.ID_DEVICE,
            name='DeviceChoiceCtrl',
            # size=(wx.Size(220, 32))
        )
        dev_select.SetToolTip("Anlagentyp")
        tb.AddControl(control=dev_select, label='Anlagentyp')
        tb.Realize()

        self.aui_mgr.AddPane(
            tb,
            aui.AuiPaneInfo().
            Name('Pane_Device').
            Caption('Device').
            Top().
            ToolbarPane().
            Gripper(True).
            CloseButton(True).
            Floatable(True)
        )

    def create_toolbar_comport(self):
        tb = aui.AuiToolBar(
            parent=self,
            id=ids.ID_TB_COMPORT,
            agwStyle=aui.AUI_TB_OVERFLOW
        )
        tb.SetName('Toolbar_Comport')

        ports = [x.name for x in comports()]
        ports.sort()
        port_select = wx.Choice(
            parent=tb,
            id=ids.ID_COMPORT,
            name='ComportChoiceCtrl',
            choices=ports,
            # size=(wx.Size(220, 32))
        )
        port_select.SetToolTip('COM-Port')
        tb.AddControl(control=port_select, label='COM-Port')

        tb.AddCheckTool(
            tool_id=ids.ID_LOGGING_ON_OFF,
            label='protokollieren',
            bitmap=get_bitmap('control_power.png'),
            disabled_bitmap=get_bitmap('control_power_x.png'),
            short_help_string='protokollieren an/aus',
            long_help_string='Serielle Schnittstelle verbinden//freigeben'
        )
        tb.Realize()

        def on_comport_status(event):
            event.Skip()
            tb.ToggleTool(ids.ID_LOGGING_ON_OFF, event.status)
            tb.SetToolBitmap(
                ids.ID_LOGGING_ON_OFF,
                get_bitmap(
                    icon_name=('control_power.png', 'control_power_green.png')[event.status],
                    size=24
                )
            )
            tb.Refresh()

        tb.Bind(EVT_COMPORT_STATUS, on_comport_status)

        self.aui_mgr.AddPane(
            tb,
            aui.AuiPaneInfo().
            Name('Pane_Comport').
            Caption('COM-Port').
            Top().
            ToolbarPane().
            Gripper(True).
            CloseButton(True).
            Floatable(True)
        )

    def create_toolbar_ntfy(self):
        tb = aui.AuiToolBar(
            parent=self,
            id=ids.ID_TB_NTFY,
            agwStyle=aui.AUI_TB_OVERFLOW
        )
        tb.SetName('Toolbar_ntfy')

        tb.AddCheckTool(
            tool_id=ids.ID_NTFY_ON_OFF,
            label='Mitteilung',
            bitmap=get_bitmap('icons8-push-benachrichtigungen-64-gn.png'),
            disabled_bitmap=get_bitmap('icons8-push-benachrichtigungen-64-og.png'),
            short_help_string='Mitteilungen senden an/aus',
            long_help_string='Ereignisbenachrichtigung (MG/EM) über ntfy.sh'
        )

        # QR-Tool nur hinzufügen wenn Config-Daten vorhanden
        ntfy_server = (getattr(self.config, 'ntfy_server', '') or '').strip()
        ntfy_topic = (getattr(self.config, 'ntfy_topic', '') or '').strip()
        if ntfy_server and ntfy_topic:
            tb.AddSimpleTool(
                tool_id=ids.ID_NTFY_QR,
                label='QR-Codes',
                bitmap=make_qr_bitmap(ntfy_topic),
                short_help_string='Verbindungs-QR-Codes anzeigen',
            )

        tb.Realize()

        def on_ntfyt_status(event):
            tb.ToggleTool(ids.ID_NTFY_ON_OFF, event.status)
            tb.SetToolBitmap(
                ids.ID_NTFY_ON_OFF,
                get_bitmap(
                    icon_name=(
                        'icons8-push-benachrichtigungen-64-og.png',
                        'icons8-push-benachrichtigungen-64-gn.png'
                    )[event.status],
                    size=24
                )
            )
            tb.Refresh()

        tb.Bind(EVT_NTFY_STATUS, on_ntfyt_status)

        self.aui_mgr.AddPane(
            tb,
            aui.AuiPaneInfo().
            Name('Pane_ntfy').
            Caption('Mitteilungen').
            Top().
            ToolbarPane().
            Gripper(True).
            CloseButton(True).
            Floatable(True)
        )

    def create_toolbar_logbook(self):
        tb = aui.AuiToolBar(
            parent=self,
            id=ids.ID_TB_LOGBOOK,
            agwStyle=aui.AUI_TB_OVERFLOW
        )
        tb.SetName('Toolbar_Logbook')

        tb.AddSimpleTool(
            tool_id=ids.ID_CLEAR_LOG,
            label='Ereignisspeicher/-Liste löschen',
            bitmap=get_bitmap('empty.png'),
            short_help_string='Ereignisspeicher/-Liste löschen',
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_OPEN_LOG,
            label='Ereignisspeicher laden...',
            bitmap=get_bitmap('document_open.png'),
            short_help_string='Ereignisspeicher laden...',
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_SAVE_LOG,
            label='Ereignisspeicher sichern',
            bitmap=get_bitmap('document_save.png'),
            short_help_string='Ereignisspeicher sichern'
        )
        tool = tb.AddSimpleTool(
            tool_id=ids.ID_SAVE_LOG_AS,
            bitmap=get_bitmap('document_save_as.png'),
            short_help_string='Ereignisspeicher sichern als...',
            label='Ereignisspeicher sichern als...',
        )
        tool.SetHasDropDown(True)

        tb.Realize()
        self.aui_mgr.AddPane(
            tb,
            aui.AuiPaneInfo().
            Name('Pane_Logbook').
            Caption('Ereignisspeicher').
            Top().
            ToolbarPane().
            Gripper(True).
            CloseButton(True).
            Floatable(True)
        )

    def create_toolbar_service(self):
        tb = aui.AuiToolBar(
            parent=self,
            id=ids.ID_TB_SERVICE,
            agwStyle=aui.AUI_TB_OVERFLOW
        )
        tb.SetName('Toolbar_Service')

        tool = tb.AddSimpleTool(
            tool_id=ids.ID_NEW_SHEET,
            label='Neue Tabelle',
            bitmap=get_bitmap('empty.png'),
            short_help_string='Neue Tabelle'
        )
        tool.SetHasDropDown(True)
        tb.AddSimpleTool(
            tool_id=ids.ID_OPEN_SERVICE,
            label='Tabelle laden...',
            bitmap=get_bitmap('document_open.png'),
            short_help_string='Tabelle laden...'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_CLOSE_SERVICE,
            label='Tabelle schließen',
            bitmap=get_bitmap('fileclose.png'),
            short_help_string='Tabelle schließen'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_SAVE_SERVICE,
            label='Tabelle speichern',
            bitmap=get_bitmap('document_save.png'),
            short_help_string='Tabelle speichern'
        )
        tool = tb.AddSimpleTool(
            tool_id=ids.ID_SAVE_SERVICE_AS,
            label='Tabelle speichern als...',
            bitmap=get_bitmap('document_save_as.png'),
            short_help_string='Tabelle speichern als...'
        )
        tool.SetHasDropDown(True)
        tb.AddSeparator()
        tb.AddSimpleTool(
            tool_id=ids.ID_FILL_SERVICE,
            label='Wartungstabelle ausfüllen...',
            bitmap=get_bitmap('Spreadsheet.png'),
            short_help_string='Wartungstabelle ausfüllen...'
        )

        # row_colour = ColourChoice(
        #     parent=tb,
        #     wxid=ids.ID_MG_COLOUR,
        #     # choices=palette,
        #     size=(50, 24),
        #     name='ServiceMGColor'
        # )
        # row_colour.SetToolTip(wx.ToolTip('Farbe für MG-Markierung'))
        # row_colour.SetValue(palette[0])
        # tb.AddSeparator()
        # tb.AddControl(control=row_colour, label='Farbe für MG-Markierung')
        # tb.AddSimpleTool(
        #     tool_id=ids.ID_COLOURIZE_MG,
        #     label='MG farblich markieren',
        #     bitmap=get_bitmap('table_colored_rows.png'),
        #     short_help_string='MG farblich markieren'
        # )

        tb.Realize()
        tb.EnableTool(ids.ID_SAVE_SERVICE_AS, False)
        tb.EnableTool(ids.ID_SAVE_SERVICE, False)
        tb.EnableTool(ids.ID_CLOSE_SERVICE, False)
        tb.EnableTool(ids.ID_COLOURIZE_MG, False)
        self.aui_mgr.AddPane(
            tb,
            aui.AuiPaneInfo().
            Name('Pane_Service').
            Caption('Service').
            Top().Row(1).
            ToolbarPane().
            Gripper(True).
            CloseButton(True).
            Floatable(True)
        )

    def create_toolbar_search(self):
        tb = aui.AuiToolBar(
            parent=self,
            id=ids.ID_TB_SEARCH,
            agwStyle=aui.AUI_TB_OVERFLOW
        )
        tb.SetName('Toolbar_Search')

        ctrl = wx.TextCtrl(
            parent=tb,
            id=ids.ID_SEARCH_STRING,
            style=wx.TE_PROCESS_ENTER,
            size=(200, -1),
            name='SearchString'
        )

        tb.AddSimpleTool(
            tool_id=ids.ID_SEARCH_DLG,
            label='Suchen-Dialog',
            bitmap=get_bitmap('search_field.png'),
            short_help_string='Suchen-Dialog'
        )
        tb.AddSeparator()
        tb.AddSimpleTool(
            tool_id=ids.ID_SEARCH_NEXT,
            label='Suche vorwärts',
            bitmap=get_bitmap('search_plus.png'),
            short_help_string='Suche vorwärts'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_SEARCH_PREV,
            label='Suche rückwärts',
            bitmap=get_bitmap('search_minus.png'),
            short_help_string='Suche rückwärts'
        )
        tb.AddControl(control=ctrl, label='SuchString')

        tb.Realize()
        self.aui_mgr.AddPane(
            tb,
            aui.AuiPaneInfo().
            Name('Pane_Search').
            Caption('Search').
            Top().Row(1).
            ToolbarPane().
            Gripper(True).
            CloseButton(True).
            Floatable(True)
        )

    def create_toolbar_tools(self):
        tb = aui.AuiToolBar(
            parent=self,
            id=ids.ID_TB_TOOLS,
            agwStyle=aui.AUI_TB_OVERFLOW
        )
        tb.SetName('Toolbar_Tools')

        # item = tb.AddCheckTool(
        #     tool_id=ids.ID_PDF,
        #     label='PDF-Logdatei erstellen',
        #     bitmap=get_bitmap('file_extension_pdf.png'),
        #     disabled_bitmap=get_bitmap('file_extension_pdf.png'),
        #     short_help_string='Tägliche/Monatliche PDF-Datei erstellen.'
        # )
        # item.SetState(aui.AUI_BUTTON_STATE_NORMAL)
        # # item.SetState(
        # #     [
        # #         aui.AUI_BUTTON_STATE_NORMAL,
        # #         aui.AUI_BUTTON_STATE_CHECKED
        # #     ][config.create_pdf or cli_args.create_pdf]
        # # )

        tb.AddSeparator()

        ctrl = DatePickerCtrl(
            parent=tb,
            id=ids.ID_REVIEW_DATE,
            style=DP_DROPDOWN,
            name='ServiceCalendar'
        )
        ctrl.SetToolTip(wx.ToolTip('Datum der (PVO-)Prüfung'))

        tb.AddControl(control=ctrl, label='Datum der Prüfung')
        tb.AddSimpleTool(
            tool_id=ids.ID_REVIEW,
            label='Prüfbericht erstellen...',
            bitmap=get_bitmap('to_do_list_cheked_all.png'),
            short_help_string='Prüfbericht erstellen...'
        )
        tb.AddSeparator()
        tb.AddSimpleTool(
            tool_id=ids.ID_ACCUCALC,
            label='Akku-Rechner',
            bitmap=get_bitmap('calculator.png'),
            short_help_string='Akku-Rechner'
        )
        tb.AddSeparator()
        tb.AddSimpleTool(
            tool_id=ids.ID_EMAIL_APP_MSG,
            label='Hinweise versenden',
            bitmap=get_bitmap('email_attach.png'),
            short_help_string='Inhalt der Hinweise-Seite an Entwickler senden'
        )

        tb.Realize()
        self.aui_mgr.AddPane(
            tb,
            aui.AuiPaneInfo().
            Name('Pane_Tools').
            Caption('Tools').
            Top().Row(1).
            ToolbarPane().
            Gripper(True).
            CloseButton(True).
            Floatable(True)
        )

    def create_toolbar_editxl_font(self) -> None:
        tb = aui.AuiToolBar(
            parent=self,
            id=ids.ID_TB_EDITXL_FONT,
            agwStyle=aui.AUI_TB_OVERFLOW
        )
        tb.SetName('Toolbar_EditXl_Font')

        bg_colour = ColourChoice(
            parent=tb,
            wxid=ids.ID_BG_COLOUR,
            # choices=palette,
            size=(50, 24),
            name='TB_Background_Colour'
        )
        bg_colour.SetToolTip(wx.ToolTip('Hintergrundfarbe'))
        # bg_colour.SetValue(palette[0])

        font_colour = ColourChoice(
            parent=tb,
            wxid=ids.ID_TXT_COLOUR,
            # choices=palette,
            size=(50, 24),
            name='TB_Text_Colour'
        )
        font_colour.SetToolTip(wx.ToolTip('Schriftfarbe'))
        # font_colour.SetValue(palette[0])

        tb.AddSimpleTool(
            tool_id=ids.ID_BOLD,
            label='Fett',
            bitmap=get_bitmap('text_bold.png'),
            short_help_string='Fett'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_ITALIC,
            label='Kursiv',
            bitmap=get_bitmap('text_italic.png'),
            short_help_string='Kursiv'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_UNDERLINE,
            label='Unterstrichen',
            bitmap=get_bitmap('text_underline.png'),
            short_help_string='Unterstrichen'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_STRIKETHROUGH,
            label='Durchgestrichen',
            bitmap=get_bitmap('text_strikethrough.png'),
            short_help_string='Durchgestrichen'
        )
        tb.AddSeparator()
        tb.AddControl(control=bg_colour, label="Farbe für Zellenhintergrund")
        tb.AddControl(control=font_colour, label="Schriftfarbe")
        tb.AddSimpleTool(
            tool_id=ids.ID_FONT,
            label='Schriftauswahl',
            bitmap=get_bitmap('font.png'),
            short_help_string='Schriftauswahl'
        )

        tb.Realize()
        self.aui_mgr.AddPane(
            tb,
            aui.AuiPaneInfo()
            .Name('Pane_EditXl_Font')
            # .Caption('Font & Colour')
            .Top()
            .Row(1)
            .ToolbarPane()
            .Gripper(True)
            .CloseButton(True)
            .Floatable(True)
        )

    def create_toolbar_editxl_align(self) -> None:
        tb = aui.AuiToolBar(
            parent=self,
            id=ids.ID_TB_EDITXL_ALIGN,
            agwStyle=aui.AUI_TB_OVERFLOW
        )
        tb.SetName('Toolbar_EditXl_Align')

        tb.AddSimpleTool(
            tool_id=ids.ID_ALIGN_LEFT,
            label='Linksbündig',
            bitmap=get_bitmap('text_align_left.png'),
            short_help_string='Linksbündig'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_ALIGN_HCENTER,
            label='Horizontal zentrieren',
            bitmap=get_bitmap('text_align_center.png'),
            short_help_string='Horizontal zentrieren'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_ALIGN_RIGHT,
            label='Rechtsbündig',
            bitmap=get_bitmap('text_align_right.png'),
            short_help_string='Rechtsbündig'
        )
        tb.AddSeparator()
        tb.AddSimpleTool(
            tool_id=ids.ID_ALIGN_TOP,
            label='Oben',
            bitmap=get_bitmap('align_above.png'),
            short_help_string='Oben'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_ALIGN_VCENTER,
            label='Vertikal zentrieren',
            bitmap=get_bitmap('align_middle.png'),
            short_help_string='Vertikal zentrieren'
        )
        tb.AddSimpleTool(
            tool_id=ids.ID_ALIGN_BOTTOM,
            label='Unten',
            bitmap=get_bitmap('align_below.png'),
            short_help_string='Unten'
        )

        tb.Realize()
        self.aui_mgr.AddPane(
            tb,
            aui.AuiPaneInfo()
            .Name('Pane_EditXl_Align')
            # .Caption('Text Alignment')
            .Top().Row(1)
            .ToolbarPane()
            .Gripper(True)
            .CloseButton(True)
            .Floatable(True)
        )
