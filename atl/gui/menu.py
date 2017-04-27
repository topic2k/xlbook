# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import logging

import sys
import wx

from .. import logger
from ..ids import ids


def get_menubar():
    menubar = wx.MenuBar()
    # menubar.Append(CreateFileMenu(), '&Datei')
    # menubar.Append(CreateEditMenu(), '&Bearbeiten')
    # menubar.Append(CreateViewMenu(), '&Ansicht')
    menubar.Append(get_menu_tools(), '&Tools')
    menubar.Append(get_menu_help(), '&Hilfe')
    return menubar


def CreateFileMenu():
    submenu = wx.Menu()
    submenu.Append(ids.ID_NEW_BOOK_EMPTY, u'leere Tabelle', u'Neue Leere Wartungstabelle')
    submenu.Append(ids.ID_NEW_BOOK_TEMPLATE, u'von Vorlage\tCtrl-N', u'Neue Wartungstabelle von Vorlage')
    submenu.Append(ids.ID_NEW_BOOK_DEVICE, u'aus Programmierung', u'Neue Wartungstabelle aus Programmierungsdatei der Anlage')

    mnu = wx.Menu()
    item = mnu.Append(ids.ID_CLEAR_LOG, u"Ereignisspeicher/-Liste löschen", u"Ereignisspeicher/-Liste löschen")
    item.SetBitmap(GetBitmap(TB_NEW_FILE))
    mnu.Append(ids.ID_OPEN_LOGFILE, u"Ereignisspeicher &laden...", u"Ereignisspeicher laden...")
    mnu.Append(ids.ID_SAVE_LOGFILE, u"Ereignisspeicher speichern unter...", u"Ereignisspeicher speichern unter...")
    mnu.Append(ids.ID_SAVE_LOGLIST, u"&Ereignis-Liste speichern unter...", u"Ereignis-Liste speichern unter...")
    mnu.AppendSeparator()
    mnu.AppendSubMenu(submenu, u"&Neue Wartungstabelle...", u"Neue Wartungstabelle...")
    mnu.Append(ids.ID_LOAD_SERVICE, u"&Wartungstabelle laden...\tCtrl-O", u"Wartungstabelle laden...")
    mnu.Append(ids.ID_SAVE_SERVICE, u"Wartungstabelle &speichern\tCtrl-S", u"Wartungstabelle speichern")
    mnu.Append(ids.ID_SAVE_AS_SERVICE, u"Wartungstabelle speichern &unter...\tCtrl-Shift-S", u"Wartungstabelle speichern unter...")
    mnu.Append(ids.ID_CLOSE_SERVICE, u"Wartungstabelle s&chließen", u"Wartungstabelle schließen")
    mnu.AppendSeparator()
    mnu.Append(wx.ID_PRINT, u"&Drucken\tCtrl-P", u"Ereignis-Liste ausdrucken")
    mnu.Append(wx.ID_PREVIEW_PRINT, u"Druck&vorschau", u"Druckvorschau")
    mnu.Append(wx.ID_PRINT_SETUP, u'Druckeinstellungen', u'Druckeinstellungen')
    mnu.Append(wx.ID_PAGE_SETUP, u"Seite einrichten", u"Seite einrichten")
    mnu.AppendSeparator()
    mnu.Append(wx.ID_CLOSE, u"Beenden", u"Programm beenden")
    return mnu


def CreateEditMenu():
    mnu = wx.Menu()
    mnu.Append(ids.ID_FILL_SERVICE, u"&Wartungstabelle ausfüllen...", u"Wartungstabelle ausfüllen")
    mnu.Append(ids.ID_CHECKLIST, u"&Prüfbericht erstellen...", u"Prüfbericht erstellen")
    mnu.Append(ids.ID_COLORIZE_MG, u"&Meldergruppen farblich markieren", u"Meldergruppen farblich markieren")
    #mnu.AppendSeparator()
    #mnu.Append(wx.NewId(), u'Rückgängig\tStrg+Z')
    #mnu.Append(wx.NewId(), u'Wiederherstellen\tStrg+Y')
    #mnu.AppendSeparator()
    #mnu.Append(wx.NewId(), u'Ausschneiden\tStrg+X')
    #mnu.Append(wx.NewId(), u'Kopieren\tStrg+C')
    #mnu.Append(wx.NewId(), u'Einfügen\tStrg+V')
    #mnu.AppendSeparator()
    #mnu.Append(wx.NewId(), u'Alles markieren\tStrg+Y')
    mnu.AppendSeparator()
    mnu.Append(ids.ID_SEARCH_DLG, u'Suchen...\tCtrl-F')
    mnu.Append(ids.ID_SEARCH_NEXT, u'Weitersuchen\tF3')
    mnu.Append(ids.ID_SEARCH_PREV, u'Rückwärts weitersuchen\tShift-F3')
    #mnu.Append(wx.NewId(), u'Ersetzen\tStrg+H')
    return mnu


def CreateViewMenu():
    submenu = wx.Menu()
    submenu.Append(ids.ID_TB_DEVICE, u"Anlage", u"Anlagentyp und Verbindung zur Anlage", wx.ITEM_CHECK )
    submenu.Append(ids.ID_TB_LOGBOOK, u"Ereignisspeicher", u"Geräteauswahl und Ereignispeicher laden/speichern", wx.ITEM_CHECK )
    submenu.Append(ids.ID_TB_SERVICE, u"Wartungstabelle", u"Wartungstabelle laden/speichern/erstellen", wx.ITEM_CHECK )
    submenu.Append(ids.ID_TB_SEARCH, u"Suchleiste", u"Suchleiste", wx.ITEM_CHECK )
    submenu.Append(ids.ID_TB_ALIGN, u"Ausrichtung", u"Wartungstabelle: Zellen ausrichten", wx.ITEM_CHECK )
    submenu.Append(ids.ID_TB_FONT, u"Schrift", u"Schriftart, Farbe und Hindergrundfarbe", wx.ITEM_CHECK )
    submenu.Append(ids.ID_TB_TOOLS, u"Tools", u"Kleine Helferlein", wx.ITEM_CHECK )
    if ids.DEBUG:
        submenu.Append(ids.ID_TB_DEBUG, u"Entwicklertools", u"Entwicklertools", wx.ITEM_CHECK )

    mnu = wx.Menu()
    mnu.AppendSubMenu(submenu, u"Symbolleisten", u"Symbolleisten ein-/ausschalten")
    mnu.AppendSeparator()
    mnu.Append(ids.ID_QUICKFILTER, u'Filter für Ereignisse', u'Schnellfilter-Panel anzeigen/ausblenden', wx.ITEM_CHECK)
    mnu.Append(ids.ID_MN_COLUMNS_LOGLIST, u'Spalten der Ereignis-Liste...', u'Auswahl und Reihenfolge der Spalten in der Ansicht Ereignis-Liste.')
    mnu.AppendSeparator()
    mnu.Append(ids.ID_MN_COLUMNS_SERVICE, u'Spalten der Wartungs-Tabelle...', u'Spalten zum Ausfüllen der Tabelle zuordnen.')
    mnu.Enable(ids.ID_MN_COLUMNS_SERVICE, False)
    return mnu


def get_menu_tools():
    mnu = wx.Menu()
    mnu.Append(
        id=ids.ID_ACCUCALC,
        item='Akkurechner',
        helpString='Akkurechner'
    )
    mnu.AppendSeparator()
    mnu.Append(
        id=ids.ID_CONFIG,
        item='Einstellun&gen',
        helpString='Einstellungen-Dialog öffnen'
    )
    # if logger.LOGLEVEL in (logging.DEBUG, logging.INFO):
    #     mnu.AppendSeparator()
    #     mnu.Append(ids.ID_PYCRUST, 'PyCrust', 'Python Shell')
    #     mnu.Append(ids.WIT, 'WidgetInspectionTool', 'Baumstruktur der GUI')
    return mnu


def get_menu_help():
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
