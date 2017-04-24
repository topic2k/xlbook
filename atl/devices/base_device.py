# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import codecs
import os
import re
from collections import OrderedDict

import wx
from ObjectListView import ColumnDefn

from atl.atlevents import EvaluateEvent
from ..logger import get_logger

logger = get_logger()

# all_chars = (chr(i) for i in range(sys.maxunicode))
# control_chars = ''.join(c for c in all_chars if unicodedata.category(c) == 'Cc')
lst = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12]
lst.extend(range(14, 32))
lst.extend(range(127,160))
control_chars = ''.join(map(chr, lst))
control_char_re = re.compile('[%s]' % re.escape(control_chars))


def remove_control_chars(s):
    return control_char_re.sub('', s)


class GenericBase:
    def __init__(self, event_queue, cmd_pipe):
        self.event_queue = event_queue
        self.cmd_pipe = cmd_pipe
        self.codepage = 'cp850'
        self.parent = None

    def decode_text(self, text):
        try:
            return text.decode(self.codepage)
        except UnicodeDecodeError:
            self.post_app_msg(f'Decodierfehler: {repr(text)}')
            return repr(text)

    def post_new_entry(self, new_entry):
        logger.debug("post_new_entry: " + repr(new_entry))
        self.event_queue.put_nowait(new_entry)

    def post_app_msg(self, app_msg):
        logger.warning(f"{str(self)}: {app_msg}")
        self.cmd_pipe.send(('on_app_message', app_msg))
        self.reset_parser()

    def reset_parser(self):
        pass


class GenericParser(GenericBase):
    pass


class GenericDeviceBase(wx.EvtHandler):
    def __str__(self):
        return 'Base Device'

    def __repr__(self):
        return 'Base Device'

    def __init__(self, parent):
        super().__init__()

        self.parent = parent
        self.deviceMenu = None

        self.codepage = "cp850"
        self.has_fill_service = False
        self.has_seriell_support = False
        self.has_reviewer_report = False
        self.can_create_servicefile = False
        self.relativ_to_date = wx.DateTime.Today()

        # Liste der möglichen Ereignisse
        self.events = {}

        # RegEx-Pattern zur Auswertung der Erieignisse
        self.pattern = ()

        # Spalten die mit Daten aus dem Ereignisspeicher gefüllt werden können
        self.extrainfoItems = {}

        # Liste der Spalten
        self.columns = [
            ColumnDefn(title=u'Datum', valueGetter='Datum', align='left', width=80, minimumWidth=40, stringConverter='%x'),
            ColumnDefn(title=u'Uhrzeit', valueGetter='Uhrzeit', align='left', width=80, minimumWidth=40, stringConverter='%X'),
            ColumnDefn(title=u'Meldergruppe', valueGetter='MG', align='left', width=80, minimumWidth=40),
            ColumnDefn(title=u'Meldernummer', valueGetter='EM', align='left', width=80, minimumWidth=40),
        ]

        self.loglistEventFilterColumn = 0
        self.serviceFilter = None
        # self.Reset()

    def PostInit(self):
        self.columnList = [col.title for col in self.columns]
        self.eventList = [v[0] for v in self.events.values()]
        self.eventList.sort()
        self.loglistFilter = self.eventList[:]
    #     self.Reset()

    # def Reset(self):
    #     self.evententry = {}
    #     self.raw_event = []
    #     self.do_eval = self.event_start

    def Disable(self):
        logger.info('Disable Device')
        if self.deviceMenu:
            for item in self.deviceMenu.GetMenuItems():
                self.deviceMenu.Remove(item.GetId())
        # self.Unbind(EVT_EVALUATE)
        # wx.PostEvent(self.parent, DeviceDisabledEvent())

    def Enable(self, deviceMenu=None):
        logger.info('Enable Device')
        # self.Bind(EVT_EVALUATE, self.GetEventEntry)
        # if deviceMenu:
        #     self.deviceMenu = deviceMenu
        #     self.SetupDeviceMenu()
        # wx.PostEvent(self.parent, DeviceEnabledEvent())

    def SetupDeviceMenu(self):
        pass

    def GetColumns(self):
        return None

    def GetColumnLinkItems(self):
        return False
        #return self.extrainfoItems


    def GetEventEntry(self, event):
        self.Evaluate(remove_control_chars(event))

    def Evaluate(self, eventstring):
        logger.debug('EventString: %s' % eventstring)
        self.FinalizeEntry()

    def event_start(self):
        pass

    def FinalizeEntry(self):
        # evententry _MUSS_ folgendes enthalten:
        #   'Event', 'MG, 'EM', 'Datum', 'Uhrzeit'

        # MG ohne führende Nullen
        #if self.evententry['MG']:
        #    self.evententry['MG'] = repr(int(self.evententry['MG']))

        # Datum anpassen
        # try:
        #     dt = wx.DateTime()
        #     dt.ParseDateTime(u'%s %s' %
        #                (self.evententry["Datum"], self.evententry["Uhrzeit"]))
        #     self.evententry["Datum"] = dt
        # except KeyError:
        #     self.PostAppMsg('Kein Datum: %s' % repr(self.evententry))

        # Uhrzeit anpassen
        # try:
        #     t = wx.DateTime()
        #     t.ParseTime(self.evententry['Uhrzeit'])
        #     self.evententry['Uhrzeit'] = t
        # except:
        #     self.evententry['Uhrzeit'] = wx.DateTime()
        #     self.PostAppMsg('Keine Uhrzeit: %s' % repr(self.evententry))

        # "Liste" informieren
        self.PostNewEntry(self.evententry)

    def OnBeforeReadLogFile(self, filename):
        '''
        Wird aufgerufen bevor ein Ereignisspeicher aus einer Datei geladen wird.
        z.B. um das Jahr zu ermitteln, in dem die Datei gespeichert wurde und damit
        das Jahr für die Ereignisse festzulegen.

        :type filename: unicode
        :return:
        '''

        # get self.relativ_to_date from file (or eventually from User?)
        # self.relativ_to_date = wx.DateTimeFromTimeT(os.path.getctime(filename))
        mode, ino, dev, nlink, uid, gid, size, atime, mtime, ctime = os.stat(filename)
        self.relativ_to_date = wx.DateTimeFromTimeT(mtime)
        self.logger.info("relativ_to_date: %s" % repr(self.relativ_to_date))

    def OpenLog(self, logfile, codec='utf16'):
        _statusbar = wx.GetApp().GetTopWindow().GetStatusBar()
        try:
            size = os.path.getsize(logfile)
        except WindowsError:
            dlg = wx.MessageDialog(self.parent,
                                   u"Die Datei konnte nicht geöffnet werden.",
                                   u"Fehler", wx.OK | wx.ICON_ERROR)
            dlg.ShowModal()
            dlg.Destroy()
            return
        _statusbar.SetGaugeRange(size)
        self.OnBeforeReadLogFile(logfile)
        logger.debug(u'OpenLog()')
        wx.BeginBusyCursor()
        disable_app_window = wx.WindowDisabler()
        size = 0
        ca = chr(27) + "`"
        cb = chr(27) + "a"
        # default codec: "utf16"
        logger.debug(u'try with given codec: %s' % codec)
        f = codecs.open(logfile, "r", codec)
        try:
            f.readline()
        except (UnicodeError, UnicodeDecodeError):
            f.close()
            logger.debug(u'try codec utf8')
            f = codecs.open(logfile, "r", "utf8")
            try:
                f.readline()
            except (UnicodeError, UnicodeDecodeError):
                f.close()
                logger.debug(u'try codec latin1')
                f = codecs.open(logfile, "r", "latin1")
                try:
                    f.readline()
                except (UnicodeError, UnicodeDecodeError):
                    f.close()
                    logger.debug(u'Fehler beim lesen der Datei.')
                    _statusbar.StopPulse()
                    dlg = wx.MessageDialog(self.parent,
                                           u"Fehler beim lesen der Datei.",
                                           u"Fehler", wx.OK | wx.ICON_ERROR)
                    dlg.ShowModal()
                    dlg.Destroy()
                    return

        f.seek(0)
        try:
            txt = f.readline()
        except UnicodeDecodeError:
            f.close()
            logger.debug(u'second try with latin1')
            f = codecs.open(logfile, "r", "latin1")
            txt = f.readline()
        while txt:
            wx.Yield()
            size += len(txt)
            txt = txt.replace(ca, '')
            txt = txt.replace(cb, '')
            txt = txt.replace('\n', ' ')  # NL/CR durch Leerzeichen ersetzen
            txt = txt.replace(u'\ufeff', '')
            self.parent.FillLogbook(txt)
            #self.Evaluate(txt.strip())
            wx.PostEvent(self, EvaluateEvent(eventstring=txt.strip()))
            _statusbar.SetGaugeValue(size)
            wx.Yield()
            try:
                txt = f.readline()
            except UnicodeDecodeError:
                f.close()
                self.parent.ClearLogbook()
                self.Reset()
                logger.debug(u'decode error while reading. Try latin1')
                self.OpenLog(logfile, codec="latin1")
                break
            wx.Yield()
        else:
            f.close()
        _statusbar.StopPulse()
        wx.EndBusyCursor()
        del disable_app_window

    def CreateServiceFile(self):
        raise NotImplementedError

    def GetDeviceMenu(self, parent):
        """
        :param parent: the parent window
        :type parent: wx.Window()

        :returns: menu with device specific functions
        :rtype: wx.Menu() or None
        """
        return None

    def FillServiceFile(self, loglist, gridxl, dat1, dat2):
        self.parent.gui_StatusBar.StartPulse()
        self.parent.NewStatusText(u"Die Wartungs-Tabelle wird ausgefüllt...")
        found = {}
        dnf_mg = {}
        dnf_em = {}
        checked = 0
        logbook = loglist.GetObjects()
        gridxl.Freeze()
        self.parent.gui_StatusBar.SetGaugeRange(len(logbook))
        gauge_size = 0
        for entry in logbook:
            gauge_size += 1
            self.parent.gui_StatusBar.SetGaugeValue(gauge_size)
            if entry["Event"] in self.serviceFilter:
                mg, em = self.MG_EM_From_Entry(entry)
                if mg != None:
                    try:
                        rc = entry["Datum"].IsBetween(dat1, dat2)
                    except AssertionError:
                        rc = False
                    if rc:
                        checked += 1
                        try:
                            excel.SetChecked(gridxl, mg, em, entry["Datum"])
                        except excel.XlMgNotFound as err:
                            if type(mg) == int:
                                ky = "%04d-%02d" % (err.MG, err.EM)
                            else:
                                ky = "%s-%s" % (err.MG, err.EM)
                            try:
                                dnf_mg[ky].append(entry)
                            except KeyError:
                                dnf_mg.update({ky: [entry, ]})
                        except excel.XlEmNotFound as err:
                            if type(mg) == int:
                                if err.EM:
                                    ky = "%s-%s" % (unicode(err.MG), unicode(err.EM))
                                else:
                                    ky = "%04d" % err.MG
                            else:
                                ky = "%s-%s" % (err.MG, err.EM)
                            try:
                                dnf_em[ky].append(entry)
                            except KeyError:
                                dnf_em.update({ky: [entry, ]})
                        else:
                            if type(mg) == int:
                                if em:
                                    ky = "%04d-%02d" % (mg, em)
                                else:
                                    ky = "%04d" % mg
                            else:
                                ky = "%s-%s" % (mg, em)
                            found.update({ky: None})
                            # else:
                            # print "-----------------------"
                            # print "nicht im Bereich"
                            # print 'dat1:',dat1
                            # print 'dat:', entry["Datum"]
                            # print 'dat2:',dat2
                            # else:
                            # print 'keine MG-EM.'

        gridxl.Thaw()
        self.parent.gui_StatusBar.StopPulse()
        dat = wx.DateTime()
        dat.SetToCurrent()
        daystr = dat.Format()  # '%d.%m.%Y')

        dlg = wx.MessageDialog(self.parent, u"Prüfungsergebnis vom %s\n"
                                     u"-------------------------------\n"
                                     u"Meldungen bearbeitet: % 5d\n"
                                     u"Geprüfte Melder     : % 5d\n"
                                     u"eingetragene Melder : % 5d\n"
                                     u"nicht gefundene MG  : % 5d\n"
                                     u"nicht gefundene EM  : % 5d\n" %
                               (daystr, checked, len(found) + len(dnf_mg) + len(dnf_em),
                                len(found), len(dnf_mg), len(dnf_em)),
                               u"Wartungs-Tabelle ausfüllen beendet", wx.OK)
        dlg.ShowModal()
        dlg.Destroy()

        notfound = dnf_mg
        notfound_keys = notfound.keys()
        for key in dnf_em:
            if key in notfound_keys:
                notfound[key].append(dnf_em[key])
            else:
                notfound.update({key: dnf_em[key]})

        if len(notfound) > 0:
            keylst = notfound.keys()
            dlg = gui.ItemsPickerDialog(self.parent, u"Für die faulen :-)", u"Fehlende Melder in die Liste eintragen?", keylst,
                                    keylst)
            if dlg.ShowModal() == wx.ID_OK:
                selections = dlg.GetSelections()
                gauge_size = 0
                self.parent.gui_StatusBar.SetGaugeRange(len(selections))
                self.parent.NewStatusText(u"Wartungstabelle ergänzen...")

                gridxl.Freeze()
                extra_items = self.GetExtraItems(gridxl)
                for key in selections:
                    gauge_size += 1
                    self.parent.gui_StatusBar.SetGaugeValue(gauge_size)
                    entry = notfound[key][0]
                    mg, em = self.MG_EM_From_Entry(entry)
                    excel.AddAndSetChecked(gridxl, mg, em, entry["Datum"],
                                           entry, extra_items)
                    for idx in range(1, len(notfound[key])):
                        entry = notfound[key][idx]
                        mg, em = self.MG_EM_From_Entry(entry)
                        try:
                            excel.SetChecked(gridxl, mg, em, entry["Datum"])
                        except:
                            pass
                gridxl.Thaw()
                self.parent.gui_StatusBar.StopPulse()
            dlg.Destroy()
        self.parent.NewStatusText("Fertig.")

    def GetExtraItems(self, gridxl):
        link_items = self.extrainfoItems
        if not link_items:
            return {}
        free_col_idx = {i: (-1, "") for i in link_items.keys()}
        colidx = gridxl.colIdx
        headers = excel.GetHeaders(gridxl.GetPage(gridxl.defaultSheet))
        for key in colidx:
            headers.pop(colidx[key][0], None)
        dlg = gui.LinkColumnsDialog(self.parent, #wx.GetApp().AppDisplayName,
                         info=u'Zuordnung weiterer Tabellenspalten möglich',
                         headers=headers, colidx=free_col_idx,
                         labels=link_items, flags=gui.LCD_ALLOW_NONE)
        dlg.ShowModal()
        extra_items = dlg.GetHeaderValues()
        extra_items.pop(-1, None)
        dlg.Destroy()
        return extra_items

    def MG_EM_From_Entry(self, entry):
        logger.debug('MG_EM_From_Entry called')
        if 'MG' in entry:
            mg = entry["MG"]
            if mg and isinstance(mg, basestring):
                if mg.isdigit():
                    mg = int(mg)
                #else:
                #    mg = None
            if 'EM' in entry:
                em = entry["EM"]
                if em and isinstance(em, basestring):
                    if em.isdigit():
                        em = int(em)
                    #else:
                    #    em = None  # keine Meldernummer vorhanden
                #else:
                #    em = None  # keine Meldernummer vorhanden
            else:
                em = None  # keine Meldernummer vorhanden
        elif str(self) == 'Complex 400':
            mg = "{0}{1}{2}".format(
                entry.get('Node', ""),
                '-' if entry.get('Node') else "",
                entry['HWTyp']
            )
            em = entry['Adr']
        else:
            mg = em = None
        return mg, em

    def ReviewerReport(self, gridxl, dat1, logbook):
        self.parent.gui_StatusBar.StartPulse()
        self.parent.NewStatusText(u"Der Prüfbericht wird erstellt...")
        gridxl.Freeze()
        self.parent.gui_StatusBar.SetGaugeRange(len(logbook))
        gauge_size = 0
        check_list = OrderedDict()
        for entry in logbook:
            gauge_size += 1
            self.parent.gui_StatusBar.SetGaugeValue(gauge_size)
            if entry["Event"] in self.serviceFilter:
                dat = entry["Datum"]
                if dat.IsSameDate(dat1):
                    mg, em = self.MG_EM_From_Entry(entry)
                    mg = str(mg)
                    em = str(em)
                    key = mg + '-' + em
                    if key in check_list:
                        # cnt = check_list[key]['count'] + 1
                        # first = check_list[key]['first']
                        check_list.update({
                            key: {
                                'mg': mg,  # entry['MG'],
                                'em': em,  # entry['EM'],
                                'type': entry["Typ"] if 'Typ' in entry else '',
                                'count': check_list[key]['count'] + 1,  # cnt,
                                'first': check_list[key]['first'],  # first,
                                'last': entry["Uhrzeit"].FormatTime(),
                                'mgtext': entry["MGText"] if 'MGText' in entry else '',
                                'emtext': entry["EMText"] if 'EMText' in entry else '',
                            }
                        })
                    else:
                        check_list.update({
                            key: {
                                'mg': mg,  # entry['MG'],
                                'em': em,  # entry['EM'],
                                'type': entry["Typ"] if 'Typ' in entry else '',
                                'count': 1,
                                'first': entry["Uhrzeit"].FormatTime(),
                                'last': '',
                                'mgtext': entry["MGText"] if 'MGText' in entry else '',
                                'emtext': entry["EMText"] if 'EMText' in entry else '',
                            }
                        })
        gridxl.AddSheet(u'Prüfbericht ' + dat1.Format("%d.%m.%Y"), 0, 8)
        gridxl.SetDefaultCellAlignment(wx.ALIGN_CENTER_HORIZONTAL, wx.ALIGN_CENTER_VERTICAL)
        excel.WriteRow(gridxl, 0, ['Meldergruppe', 'Melder', 'Typ', u'erste Auslösung',
                                   u'letzte Auslösung', u'Anzahl Auslösungen', u'Gruppentext', u'Meldertext'])
        for row, item in enumerate(check_list.itervalues()):
            line = [
                item['mg'],
                item['em'],
                item['type'],
                item['first'],
                item['last'],
                str(item['count']),
                item['mgtext'],
                item['emtext']
            ]
            excel.WriteRow(gridxl, row + 1, line)
        gridxl.AutoSizeColumns()

        gridxl.Thaw()
        self.parent.gui_StatusBar.StopPulse()
        self.parent.NewStatusText("Fertig.")
        dlg = wx.MessageDialog(
            self.parent, u"Prüfliste vom %s wurde erstellt.\n"
                  u"Geprüfte Melder     : % 5d\n" %
            (str(dat1)[0:10], len(check_list)),
            u"Fertig",
            wx.OK
        )
        dlg.ShowModal()
        dlg.Destroy()
