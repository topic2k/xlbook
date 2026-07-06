# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging
import wx

from .. import ids
from .. import logger
from ..cli import cli_args
from ..images import get_bitmap


def create_menu_file():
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
        text='&Ereignisliste speichern unter...',
        helpString='Ereignisliste speichern unter...',
    )
    item.SetBitmap(get_bitmap('document_save_as.png'))
    mnu.Append(item)

    mnu.AppendSeparator()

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

    item = wx.MenuItem(
        id=ids.ID_COMPARE_SERVICE_TABLES,
        text='Wartungstabelle &vergleichen...',
        helpString='Aktuelle Wartungstabelle mit einer anderen Datei vergleichen (MG/EM)',
    )
    item.SetBitmap(get_bitmap('icons8-compare-24.png'))
    mnu.Append(item)

    # mnu.AppendSeparator()
    #
    # item = wx.MenuItem(
    #     id=wx.ID_PRINT,
    #     text='&Drucken...\tCtrl-P',
    #     helpString='Ereignisliste ausdrucken',
    # )
    # item.SetBitmap(get_bitmap(wx.ART_PRINT))
    # mnu.Append(item)
    #
    # item = wx.MenuItem(
    #     id=wx.ID_PREVIEW_PRINT,
    #     text='Druck&vorschau',
    #     helpString='Druckvorschau',
    # )
    # item.SetBitmap(get_bitmap(wx.ART_REPORT_VIEW))
    # mnu.Append(item)
    #
    # mnu.Append(
    #     id=wx.ID_PAGE_SETUP,
    #     item='Seite einrichten',
    #     helpString='Seite einrichten'
    # )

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


def create_menu_view(config=None):
    mnu = wx.Menu()

    lblitem = wx.MenuItem(
        id=wx.ID_ANY,
        text='Symbolleisten:',
        helpString='Symbolleisten anzeigen/ausblenden',
    )
    wx.CallAfter(lblitem.Enable, False)
    mnu.Append(lblitem)

    toolbars = [
        [ids.ID_TB_DEVICE, 'Anlage', 'Anlagentyp'],
        [ids.ID_TB_COMPORT, 'Schnittstelle', 'Verbindung zur Anlage'],
        [ids.ID_TB_NTFY, 'Mitteilungen', 'Benachrichtung von Ereignissen (MG/EM) über ntfy.sh'],
        [ids.ID_TB_LOGBOOK, 'Ereignisspeicher', 'Geräteauswahl und Ereignispeicher laden/speichern'],
        [ids.ID_TB_SERVICE, 'Wartungstabelle', 'Wartungstabelle laden/speichern/erstellen'],
        [ids.ID_TB_SEARCH, 'Suchleiste', 'Suchleiste'],
        [ids.ID_TB_EDITXL_ALIGN, 'Ausrichtung', 'Wartungstabelle: Zellen ausrichten'],
        [ids.ID_TB_EDITXL_FONT, 'Schrift', 'Schriftart, Farbe und Hindergrundfarbe'],
        [ids.ID_TB_TOOLS, 'Tools', 'Optionen und Werkzeuge'],
        [ids.ID_TB_DEBUG, 'Entwicklertools', 'Entwicklertools'],
    ]
    for item in toolbars:
        mn_item = wx.MenuItem(
            id=item[0],
            text=item[1],
            helpString=item[2],
            kind=wx.ITEM_CHECK
        )
        mnu.Append(mn_item)

    return mnu


def create_menu_tools():
    mnu = wx.Menu()
    mnu.Append(
        id=ids.ID_ACCUCALC,
        item='Akkurechner',
        helpString='Akkurechner'
    )
    mnu.Append(
        id=ids.ID_NTFY_CHAT,
        item='Chat (ntfy.sh)',
        helpString='Manuelle ntfy.sh-Nachricht senden'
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

    item = wx.MenuItem(
        id=ids.ID_LOGLIST_COLUMNS,
        text='Spalten der Ereignisliste...',
        helpString='Auswahl und Reihenfolge der Spalten in der Ansicht Ereignisliste',
    )
    mnu.Append(item)

    item = wx.MenuItem(
        id=ids.ID_SERVICE_COLUMNS,
        text='Spalten der Wartungs-Tabelle...',
        helpString='Spalten zum Ausfüllen der Tabelle zuordnen',
    )
    mnu.Append(item)
    mnu.Enable(ids.ID_SERVICE_COLUMNS, False)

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
        id=ids.ID_EMAIL_APP_MSG,
        item='Programm-&Meldungen an Entwickler senden...',
        helpString='Den Inhalt der Seite Programm-Meldungen an den Entwickler senden.'
    )
    mnu.Append(
        id=ids.ID_EMAIL_LOG_FILE,
        item='&Log-Datei(en) an Entwickler senden...',
        helpString='Die Debug-Log-Datei(en) per eMail an den Entwickler senden.'
    )
    mnu.Append(
        id=ids.ID_HISTORY,
        item='&Änderungen...',
        helpString='Die Geschichte des Programmes.'
    )
    mnu.Append(
        id=ids.ID_APPUPDATE,
        item='Auf &Aktualisierung prüfen',
        helpString='Prüfen, ob es eine neue Programmversion gibt.'
    )
    mnu.AppendSeparator()
    mnu.Append(
        id=ids.ID_RESET_LAYOUT,
        item='&Fenster-Layout zurücksetzen',
        helpString='Fenster-Layout zurücksetzen und Programm neu starten.'
    )
    mnu.Append(
        id=ids.ID_RESET_CONFIG,
        item='&Einstellungen zurücksetzen',
        helpString='Einstellungen zurücksetzen und Programm neu starten.'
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
        menubar.Append(create_menu_view(getattr(self, 'config', None)), '&Ansicht')
        menubar.Append(create_menu_tools(), '&Tools')
        menubar.Append(create_menu_help(), '&Hilfe')
        return menubar
