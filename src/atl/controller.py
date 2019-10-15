# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import multiprocessing
import os
import queue
import sys

import wx
import wx.py

from . import ids
from . import logger
from .atlevents import ComportStatusEvent, NewEntryEvent
from .cli import cli_args
from .comport import SerialProcess
from .devices import Devices
from .parser import ParserProcess
from . import utils


class MCP:
    def __init__(self, mainframe, config):
        super().__init__()

        self.toplevel = mainframe
        self.config = config

        self.raw_queue = raw_queue = multiprocessing.Queue()
        self.serial_queue = multiprocessing.Queue()
        self.event_queue = multiprocessing.Queue()

        self.devices = Devices(self.serial_queue, self.raw_queue, config)
        last_device = config.get('last_device', self.devices.get_names()[0])
        try:
            self.devices.set_device(last_device)
        except KeyError:
            last_device = self.devices.get_names()[0]
            self.devices.set_device(last_device)

        # start the thread for device_parser event parsing
        self.parser_proc_cmd, parser2mcp_cmd_pipe = multiprocessing.Pipe()
        self.parser_proc = ParserProcess(self.serial_queue, self.event_queue, parser2mcp_cmd_pipe)
        self.parser_proc_cmd.send(['set_device', self.devices.get_module_name()])
        self.parser_proc.start()

        # start the serial receiver process
        self.serial_proc_cmd, serial_cmd = multiprocessing.Pipe()
        self.serial_proc = SerialProcess(raw_queue, self.serial_queue, serial_cmd)
        self.serial_proc.start()

        self.serial_proc_cmd.send(('set_config', config.serialcfg))

        self.gui_logbook = mainframe.FindWindowByName('Logbook')
        self.gui_loglist = mainframe.FindWindowByName('Loglist')
        self.gui_filter = mainframe.FindWindowByName('LoglistPanel')
        self.gui_applog = mainframe.FindWindowByName('AppLog')
        self.gui_xlbook = mainframe.FindWindowByName('xlBook')
        self.gui_device_choice_ctrl = mainframe.FindWindowByName('DeviceChoiceCtrl')
        self.gui_toolbar = mainframe.FindWindowByName('Toolbar_Device')
        self.gui_event_filter = mainframe.FindWindowByName('EventFilter')
        self.gui_user_filter = mainframe.FindWindowByName('UserFilter')
        self.gui_menubar = mainframe.GetMenuBar()

        self.gui_user_filter.SetChoices(
            sorted(
                config.user_filter_active +
                config.user_filter_inactive
            )
        )
        # self.update_gui_event_filter()
        self.set_device(last_device)
        self.gui_user_filter.SetChecked(config.user_filter_active)
        self.gui_device_choice_ctrl.SetItems(self.devices.get_names())
        self.gui_device_choice_ctrl.SetStringSelection(last_device)

        self.update_device_choice_ctrl()
        self.gui_filter.refresh_filters()
        mainframe.aui_mgr.Update()

        # self.pdfsaver = PdfSaver(config)
        self.dailyTimer = wx.Timer(owner=mainframe, id=ids.ID_SAVE_TIMER)

        wx.CallAfter(self.init_timer)
        wx.CallAfter(self.check_for_temp_log)

    def do_on_close(self):
        self.toplevel.Unbind(wx.EVT_IDLE)
        self.toplevel.DeletePendingEvents()
        self.toplevel.on_config_close()

        if hasattr(self, 'pdfsaver'):
            self.pdfsaver.stop()  # make sure every received logs are saved

        self.toplevel.aui_mgr.UnInit()
        self.toplevel.persist_mgr.SaveAndUnregister()

        self.serial_proc_cmd.send("stop")
        if self.serial_proc:
            self.serial_proc.join()

        self.parser_proc_cmd.send("stop")
        if self.parser_proc:
            self.parser_proc.join()

        self.event_queue.close()
        self.event_queue.join_thread()

        self.raw_queue.close()
        self.raw_queue.join_thread()

        self.serial_queue.close()
        self.serial_queue.join_thread()

        self.config.event_filter[str(self.devices)] = self.gui_event_filter.GetChecked()
        self.config.user_filter_active = self.gui_user_filter.GetChecked()
        self.config.user_filter_inactive = list(
            set(self.gui_user_filter.GetChoices()).difference(
                self.config.user_filter_active
            )
        )
        self.config.save()

    def update_device_choice_ctrl(self):
        tb_item = self.gui_toolbar.FindToolByIndex(0)
        w, h = self.gui_device_choice_ctrl.GetBestSize()
        w += 10
        tb_item.SetMinSize((w, h))
        self.gui_toolbar.Realize()
        self.toplevel.aui_mgr.DoFrameLayout()
        self.toplevel.aui_mgr.Update()
        self.toplevel.aui_mgr.Update()  # a second Update() is needed

    @logger.log_it
    def check_for_temp_log(self):
        pass
        # if exists(self.config.temp_logfile):
        #   ask iif found temp should be opened and which device-type
        #   if yes:
        #       change device type
        #       self.device.open_log(self.config.temp_logfile)

    def do_on_idle(self):
        self.check_cmd_pipe(self.serial_proc_cmd)
        self.check_cmd_pipe(self.parser_proc_cmd)
        self.check_event_queue()
        self.check_raw_queue()

    def do_on_logging_switch(self, is_checked):
        self.serial_proc_cmd.send(('set_status', is_checked))

    def check_event_queue(self):
        try:
            obj = self.event_queue.get_nowait()
        except queue.Empty:
            return
        if not obj:
            return
        if isinstance(obj, list):
            new_events = []
            self.gui_loglist.stEmptyListMsg.SetName(
                self.gui_loglist.stEmptyListMsg.GetLabel()
            )
            self.gui_loglist.SetEmptyListMsg('lade Ereignisse...')
            self.gui_loglist.stEmptyListMsg.Show()

            for item in obj:
                new_events.append(self.devices.prepare_for_loglist(item))
            wx.QueueEvent(self.toplevel, NewEntryEvent(item=new_events))
        else:
            item = self.devices.prepare_for_loglist(obj)
            wx.QueueEvent(self.toplevel, NewEntryEvent(item=item))

    def check_raw_queue(self):
        try:
            rcv = self.raw_queue.get_nowait()
        except queue.Empty:
            return
        if not rcv:
            return
        if type(rcv) is not list:
            rcv = [rcv]
        for item in rcv:
            # decoded = self.devices.decode_text(item)
            # # if self.config.create_pdf or cli_args.create_pdf:
            # #     self.pdfsaver.append_text(decoded)
            # self.gui_logbook.append_text(decoded)
            self.gui_logbook.append_text(item)

    @staticmethod
    def error():
        logger.warning("Something is wrong")

    def check_cmd_pipe(self, cmd_pipe):
        if cmd_pipe.poll():
            func = None
            args = []
            cmd = cmd_pipe.recv()
            if isinstance(cmd, (list, tuple)):
                cmd, args = cmd[0], cmd[1:]
            if callable(cmd):
                if type(cmd) == type:
                    # cmd is a class
                    pass
                else:
                    # cmd is a function
                    func = cmd
            else:
                func = getattr(self, cmd)
            if func:
                wx.CallAfter(func, *args)

    @logger.log_it
    def do_device_cmd(self, cmd, *args):
        print("DEVICE COMMAND:", cmd, args)
        self.devices.do_cmd(cmd, *args)

    @logger.log_it
    def cmd_freeze_loglist(self):
        self.gui_loglist.Freeze()

    @logger.log_it
    def cmd_thaw_loglist(self):
        self.gui_loglist.Thaw()

    @logger.log_it
    def on_app_message(self, msg):
        self.gui_applog.append_text(msg + '\n')

    @logger.log_it
    def on_comport_status(self, status):
        wx.QueueEvent(self.toplevel, ComportStatusEvent(status=status))

    @logger.log_it
    def on_comport_error(self, ):
        wx.Bell()
        dlg = wx.MessageDialog(
            parent=self,
            message=
            f'Schnittstellenfehler ({self.config.serialcfg["port"]})!\n'
            f'Bitte Einstellungen überprüfen.',
            caption='Fehler',
            style=wx.OK | wx.ICON_EXCLAMATION
        )
        dlg.ShowModal()

    @logger.log_it
    def init_timer(self):
        """ Start timer for PDF save. """
        # call the timer method on each timer event...
        self.toplevel.Bind(wx.EVT_TIMER, self.on_timer, id=ids.ID_SAVE_TIMER)
        # and on start of the app.
        if self.config.create_pdf or cli_args.create_pdf:
            self.on_timer(self.dailyTimer)

    @logger.log_it
    def on_timer(self, event=None):
        """
        Will be called from timer event and on first start.
        On each call, calculate the time till 00:00 and start
        a timer with that value as intervall.
        """
        # if not event:  # and event.GetId() == ids.ID_SAVE_TIMER:
        #     return
        if isinstance(event, wx.TimerEvent):
            from wx.lib.pubsub import pub
            pub.sendMessage('DailyTimer')
        if hasattr(sys, 'frozen'):
            # Täglich um 00:00 Uhr
            span = (
                wx.DateTime().Today()
                + wx.DateSpan(days=1)
                - wx.DateTime().Now()
            )
        else:
            # zum Testen. Z.B. alle 10 Sekunden
            span = wx.TimeSpan().Minutes(60)
        self.dailyTimer.Start(span.GetMilliseconds(), wx.TIMER_ONE_SHOT)

    def save_eventfilter(self):
        self.config.event_filter[str(self.devices)] = self.gui_event_filter.GetChecked()
        self.config.save()

    @logger.log_it
    def set_device(self, device):
        if self.devices.current:
            self.save_eventfilter()
            idx = self.gui_menubar.FindMenu(self.devices.short_name)
            if idx != wx.NOT_FOUND:
                self.gui_menubar.Remove(idx)

        self.devices.set_device(device)
        self.config.last_device = device
        self.config.save()
        mnu = self.devices.get_device_menu()
        if mnu:
            self.gui_menubar.Insert(3, mnu, self.devices.short_name)
        self.gui_loglist.SetColumns(self.devices.get_columns())
        self.gui_filter.set_column_for_event_filter(self.devices.get_column_for_event_filter())
        self.parser_proc_cmd.send(['set_device', self.devices.get_module_name()])
        self.update_gui_event_filter()
        # self.serial_proc_cmd.send('get_status')

    def update_gui_event_filter(self):
        self.gui_event_filter.SetChoices(self.devices.get_list_of_events())
        wx.Yield()
        def upd_chkd():
            self.gui_event_filter.SetChecked(list(self.config.event_filter[str(self.devices)]))
        wx.CallAfter(upd_chkd)

    def update_serial_port(self):
        self.serial_proc_cmd.send(('set_config', self.config.serialcfg))

    @logger.log_it
    def start_stop_pdf(self):
        self.pdfsaver.start_stop(self.config.create_pdf or cli_args.create_pdf)
        if self.config.create_pdf or cli_args.create_pdf:
            self.on_timer(self.dailyTimer)
        else:
            self.dailyTimer.Stop()

        mn = self.toplevel.GetMenuBar().FindItemById(ids.ID_MN_PDF)
        mn.Check(self.config.create_pdf or cli_args.create_pdf)

        tool = self.tb_tools.FindTool(ids.ID_PDF)
        tool.SetState(
            aui.AUI_BUTTON_STATE_CHECKED
            if self.config.create_pdf or cli_args.create_pdf
            else aui.AUI_BUTTON_STATE_NORMAL
        )
        self.tb_tools.Refresh()

    def on_new_sheet_popup(self, popup_rc):
        if popup_rc == ids.ID_NEW_BOOK_EMPTY:
            self.mcp.new_service_file()  # self.get_file('Empty.xls'))
        elif popup_rc == ids.ID_NEW_BOOK_TEMPLATE:
            self.new_service_file_from_template()
        # elif popup_rc == ids.ID_NEW_SHEET_EMPTY:
        #     self.gui_gridxl.import_sheet(self.get_file(u'Empty.xls'))
        # elif popup_rc == ids.ID_NEW_SHEET_TEMPLATE:
        #     self.ImportTemplate()
        elif popup_rc == ids.ID_NEW_SHEET_DEVICE:
            self.sheet_from_device(self.devices.create_servicefile)
        elif popup_rc == ids.ID_MG_LIST_FROM_CONFIG:
            self.sheet_from_device(self.devices.create_mg_list)
        elif popup_rc == ids.ID_STATISTIC:
            self.sheet_from_device(self.devices.create_statistic)

    def sheet_from_device(self, func):
        new = not self.gui_xlbook.is_loaded()
        if new:
            self.gui_xlbook.create()
            self.config.last_servicefile = ''
            self.config.save()
        done = func(self.gui_xlbook)
        if new and not done:
            self.gui_xlbook.close()
        self.gui_xlbook.Refresh()

    def new_service_file(self, filename=None):
        if not filename:
            self.gui_xlbook.add_sheet('empty', 10, 10)
            return
        # result = self.AskSaveChanges()
        # if not result:
        #     return
        # self.gui_xlbook.Freeze()
        self.gui_xlbook.open(filename)
        # self.gui_xlbook.Thaw()
        # self.SetStatusText('* <neue Datei>', 2)
        self.config.last_servicefile = ''
        self.config.save()

    def new_service_file_from_template(self, event=None):
        self.new_service_file(self.get_file(u'Template.xls'))
        # excel.FindAndSetDefaultSheet(self.gui_gridxl)

    @logger.log_it
    def do_open_logfile(self, filename: str):
        self.devices.open_logfile(filename)

    def get_file(self, fname):
        """ Pfad für Vorlagedatei ermitteln: Programmpfad oder Appdata. """
        filename = os.path.join(utils.get_user_documents_dir(), fname)
        if not os.path.isfile(filename):
            filename = os.path.join(utils.get_user_data_dir(), fname)
            if not os.path.isfile(filename):
                filename = os.path.join(utils.get_prog_dir(), fname)
                if not os.path.isfile(filename):
                    dlg = wx.MessageDialog(
                        self.toplevel,
                        message=f'Die Vorlage {fname} wurde nicht gefunden. Diese muss\n'
                        f'in einem der folgenden Ordner liegen:\n\n'
                        f'{utils.get_user_documents_dir()}\n'
                        f'{utils.get_user_data_dir()}\n'
                        f'{utils.get_prog_dir()}',
                        caption="Achtung",
                        style=wx.OK | wx.ICON_ERROR
                    )
                    dlg.ShowModal()
                    dlg.Destroy()
                    filename = None
        return filename
