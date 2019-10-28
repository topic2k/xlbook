# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging
import sys

import wx

from .. import ids
from .. import logger
from ..cli import cli_args
from ..images import get_bitmap


def create_menu_file():
    submenu = wx.Menu()
    submenu.Append(
        id=ids.ID_NEW_BOOK_EMPTY,
        item='leere Tabelle',
        helpString='Neue Leere Wartungstabelle'
    )
    submenu.Append(
        id=ids.ID_NEW_BOOK_TEMPLATE,
        item='von Vorlage\tCtrl-N',
        helpString='Neue Wartungstabelle von Vorlage'
    )
    # submenu.Append(
    #     id=ids.ID_NEW_BOOK_DEVICE,
    #     item='aus Programmierung (NF300 - NF5000',
    #     helpString='Neue Wartungstabelle auf Grundlage '
    #                'einer Anlagenprogrammierung'
    # )

    mnu = wx.Menu()
    item = wx.MenuItem(
        id=ids.ID_CLEAR_LOG,
        text='Ereignisspeicher/-Liste löschen',
        helpString='Ereignisspeicher, -Liste & Programmmeldungen löschen',
    )
    item.SetBitmap(get_bitmap('empty.png'))
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_OPEN_LOG,
        text='Ereignisspeicher &laden...',
        helpString='Ereignisspeicher laden...',
    )
    item.SetBitmap(get_bitmap('document_open.png'))
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_SAVE_LOG_AS,
        text='Ereignisspeicher speichern unter...',
        helpString='Ereignisspeicher speichern unter...',
    )
    item.SetBitmap(get_bitmap('document_save_as.png'))
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_SAVE_LOGLIST_AS,
        text='&Ereignis-Liste speichern unter...',
        helpString='Ereignis-Liste speichern unter...',
    )
    item.SetBitmap(get_bitmap('document_save_as.png'))
    mnu.Append(item)

    mnu.AppendSeparator()

    mnu.AppendSubMenu(
        submenu=submenu,
        text='&Neue Wartungstabelle...',
        help='Neue Wartungstabelle...'
    )

    item = wx.MenuItem(
        id=ids.ID_OPEN_SERVICE,
        text='&Wartungstabelle laden...\tCtrl-O',
        helpString='Wartungstabelle laden...',
    )
    item.SetBitmap(get_bitmap('document_open.png'))
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_SAVE_SERVICE,
        text='Wartungstabelle &speichern\tCtrl-S',
        helpString='Wartungstabelle speichern',
    )
    item.SetBitmap(get_bitmap('document_save.png'))
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_SAVE_SERVICE_AS,
        text='Wartungstabelle speichern &unter...\tCtrl-Shift-S',
        helpString='Wartungstabelle speichern unter...',
    )
    item.SetBitmap(get_bitmap('document_save_as.png'))
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_CLOSE_SERVICE,
        text='Wartungstabelle s&chließen',
        helpString='Wartungstabelle schließen',
    )
    item.SetBitmap(get_bitmap('fileclose.png'))
    mnu.Append(item)

    mnu.AppendSeparator()

    item = wx.MenuItem(
        id=wx.ID_PRINT,
        text='&Drucken\tCtrl-P',
        helpString='Ereignis-Liste ausdrucken',
    )
    item.SetBitmap(get_bitmap(wx.ART_PRINT))
    mnu.Append(item)

    item = wx.MenuItem(
        id=wx.ID_PREVIEW_PRINT,
        text='Druck&vorscha',
        helpString='Druckvorschau',
    )
    item.SetBitmap(get_bitmap(wx.ART_REPORT_VIEW))
    mnu.Append(item)

    mnu.Append(
        id=wx.ID_PRINT_SETUP,
        item='Druckeinstellungen',
        helpString='Druckeinstellungen'
    )
    mnu.Append(
        id=wx.ID_PAGE_SETUP,
        item='Seite einrichten',
        helpString='Seite einrichten'
    )
    mnu.AppendSeparator()

    item = wx.MenuItem(
        id=wx.ID_EXIT,
        text='Beenden',
        helpString='Programm beenden',
    )
    item.SetBitmap(get_bitmap(wx.ART_QUIT))
    mnu.Append(item)

    return mnu


def create_menu_edit():
    mnu = wx.Menu()

    item = wx.MenuItem(
        id=ids.ID_FILL_SERVICE,
        text='&Wartungstabelle ausfüllen...',
        helpString='Wartungstabelle ausfüllen'
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_REVIEW,
        text='&Prüfbericht erstellen...',
        helpString='Prüfbericht erstellen'
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_MG_COLOUR,
        text='&Meldergruppen farblich markieren',
        helpString='Meldergruppen farblich markieren'
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    mnu.Append(item)

    # mnu.AppendSeparator()
    # mnu.Append(wx.NewId(), 'Rückgängig\tStrg+Z')
    # mnu.Append(wx.NewId(), 'Wiederherstellen\tStrg+Y')
    # mnu.AppendSeparator()
    # mnu.Append(wx.NewId(), 'Ausschneiden\tStrg+X')
    # mnu.Append(wx.NewId(), 'Kopieren\tStrg+C')
    # mnu.Append(wx.NewId(), 'Einfügen\tStrg+V')
    # mnu.AppendSeparator()
    # mnu.Append(wx.NewId(), 'Alles markieren\tStrg+Y')

    mnu.AppendSeparator()

    item = wx.MenuItem(
        id=ids.ID_SEARCH_DLG,
        text='Suchen...\tCtrl-F'
    )
    item.SetBitmap(get_bitmap(wx.ART_FIND))
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_SEARCH_NEXT,
        text='Weitersuchen\tF3'
    )
    item.SetBitmap(get_bitmap(wx.ART_PLUS))
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_SEARCH_PREV,
        text='Rückwärts weitersuchen\tShift-F3'
    )
    item.SetBitmap(get_bitmap(wx.ART_MINUS))
    mnu.Append(item)

    # mnu.Append(wx.NewId(), 'Ersetzen\tStrg+H')
    return mnu


def create_menu_view():
    submenu = wx.Menu()

    item = wx.MenuItem(
        id=ids.ID_TB_DEVICE,
        text='Anlage',
        helpString='Anlagentyp und Verbindung zur Anlage',
        kind=wx.ITEM_CHECK
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    submenu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_TB_LOGBOOK,
        text='Ereignisspeicher',
        helpString='Geräteauswahl und Ereignispeicher laden/speichern',
        kind=wx.ITEM_CHECK
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    submenu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_TB_SERVICE,
        text='Wartungstabelle',
        helpString='Wartungstabelle laden/speichern/erstellen',
        kind=wx.ITEM_CHECK
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    submenu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_TB_SEARCH,
        text='Suchleiste',
        helpString='Suchleiste',
        kind=wx.ITEM_CHECK
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    submenu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_TB_EDITXL_ALIGN,
        text='Ausrichtung',
        helpString='Wartungstabelle: Zellen ausrichten',
        kind=wx.ITEM_CHECK
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    submenu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_TB_EDITXL_FONT,
        text='Schrift',
        helpString='Schriftart, Farbe und Hindergrundfarbe',
        kind=wx.ITEM_CHECK
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    submenu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_TB_TOOLS,
        text='Tools',
        helpString='Kleine Helferlein',
        kind=wx.ITEM_CHECK
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    submenu.Append(item)

    if cli_args.debug or cli_args.verbose:
        item = wx.MenuItem(
            id=ids.ID_TB_DEBUG,
            text='Entwicklertools',
            helpString='Entwicklertools',
            kind=wx.ITEM_CHECK
        )
        # item.SetBitmap(get_bitmap(wx.ART_QUIT))
        submenu.Append(item)

    mnu = wx.Menu()

    mnu.AppendSubMenu(
        submenu=submenu,
        text='Symbolleisten',
        help='Symbolleisten ein-/ausschalten'
    )

    mnu.AppendSeparator()

    item = wx.MenuItem(
        id=ids.ID_QUICKFILTER,
        text='Filter für Ereignisse',
        helpString='Schnellfilter-Panel anzeigen/ausblenden',
        kind=wx.ITEM_CHECK
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_LOGLIST_COLUMNS,
        text='Spalten der Ereignis-Liste...',
        helpString='Auswahl und Reihenfolge der Spalten in der Ansicht Ereignis-Liste',
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    mnu.Append(item)

    mnu.AppendSeparator()

    item = wx.MenuItem(
        id=ids.ID_SERVICE_COLUMNS,
        text='Spalten der Wartungs-Tabelle...',
        helpString='Spalten zum Ausfüllen der Tabelle zuordnen',
    )
    # item.SetBitmap(get_bitmap(wx.ART_QUIT))
    mnu.Append(item)
    mnu.Enable(ids.ID_SERVICE_COLUMNS, False)

    return mnu


def create_menu_tools():
    mnu = wx.Menu()
    mnu.Append(
        id=ids.ID_ACCUCALC,
        item='Akkurechner',
        helpString='Akkurechner'
    )

    # item = wx.MenuItem(
    #     id=ids.ID_MN_PDF,
    #     text='&PDF erstellen',
    #     helpString='Tägliche und monatliche PDF-Logdateien erstellen',
    #     kind=wx.ITEM_CHECK
    # )
    # # item.Check(config.create_pdf or cli_args.create_pdf)
    # # item.SetBitmap(get_bitmap(wx.ART_PDF))
    # mnu.Append(item)

    mnu.AppendSeparator()

    mnu.Append(
        id=ids.ID_CONFIG,
        item='Einstellun&gen',
        helpString='Einstellungen-Dialog öffnen'
    )
    if logger.LOGLEVEL in (logging.DEBUG, logging.INFO):
        mnu.AppendSeparator()
        mnu.Append(ids.ID_PYCRUST, 'Py&Crust', 'Python Shell')
        mnu.Append(ids.ID_WIT, '&WidgetInspectionTool', 'Baumstruktur der GUI')
    return mnu


def create_menu_help():
    mnu = wx.Menu()
    mnu.Append(
        id=wx.ID_HELP,
        item='&Hilfe',
        helpString='Anleitung für das Programm.'
    )
    mnu.Append(
        id=ids.ID_EMAIL,
        item='Inhalt von Hinweise an Entwickler senden',
        helpString='Inhalt von Hinweise an Entwickler senden'
    )
    mnu.Append(
        id=ids.ID_HISTORY,
        item='&Änderungsgeschichte',
        helpString='Die Geschichte des Programmes.'
    )
    if hasattr(sys, 'frozen'):
        mnu.Append(
            id=ids.ID_APPUPDATE,
            item='Auf &Aktualisierung prüfen',
            helpString='Prüfen, ob es eine neue Programmversion gibt.'
        )
    mnu.Append(
        id=wx.ID_ABOUT,
        item='&Über',
        helpString='Informationen über das Programm.'
    )
    return mnu


class UIMenubar:

    def create_menubar(self):
        menubar = wx.MenuBar()
        menubar.Append(create_menu_file(), '&Datei')
        menubar.Append(create_menu_edit(), '&Bearbeiten')
        menubar.Append(create_menu_view(), '&Ansicht')
        menubar.Append(create_menu_tools(), '&Tools')
        menubar.Append(create_menu_help(), '&Hilfe')

        for wxid in (
            ids.ID_TB_DEVICE,
            ids.ID_TB_LOGBOOK,
            ids.ID_TB_SERVICE,
            ids.ID_TB_SEARCH,
            ids.ID_TB_TOOLS,
            ids.ID_TB_EDITXL_ALIGN,
            ids.ID_TB_EDITXL_FONT,
        ):
            tb = wx.FindWindowById(wxid)
            pane = self.aui_mgr.GetPaneByWidget(tb)
            menubar.Check(wxid, pane.IsShown())

        if cli_args.debug or cli_args.verbose:
            tb = wx.FindWindowById(ids.ID_TB_DEBUG)
            pane = self.aui_mgr.GetPaneByWidget(tb)
            menubar.Check(ids.ID_TB_DEBUG, pane.IsShown())

        return menubar
