# -*- coding: utf-8 -*-

import logging
import threading
import multiprocessing

import atexit
import wx
from ObjectListView import ObjectListView
from wx.lib.agw import aui
from wx.lib.inspection import InspectionTool

from . import atlevents
from .device_NF3000 import Device as Nf3000
from .comport import SerialProcess
from .logbook import Logbook
from .parser import ParserThread


logger = logging.getLogger("atl")
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s - %(filename)s:%(lineno)d - %(processName)s:%(threadName)s - '
    '%(levelname)s - %(message)s'
)

# fh = logging.FileHandler("threading.log")
# fh.setFormatter(formatter)
# logger.addHandler(fh)

sh = logging.StreamHandler()
sh.setFormatter(formatter)
logger.addHandler(sh)


class ATLogger(wx.App):
    def __init__(self, redirect=None, filename=None):
        self.parser_thread = None
        self.serial_proc = None
        self.serial_queue = None
        super().__init__(redirect=None, filename=None)

    def OnInit(self):
        logger.info('OnInit')
        _prog_stop = threading.Event()
        self.serial_queue = serial_queue = multiprocessing.Queue()

        # start the thread for device event parsing
        self.parser_thread = ParserThread(serial_queue)
        self.parser_thread.start()

        # start the serial receiver process
        self.serial_proc = SerialProcess(serial_queue)

        win = MainFrame(self.parser_thread, self.serial_proc)
        win.Show()

        return True

    def OnExit(self):
        self.serial_proc.close_comport()
        self.serial_proc.stop()
        self.serial_proc.process.join()

        self.parser_thread.stop()
        self.parser_thread.join()

        self.serial_queue.close()
        self.serial_queue.join_thread()

        return super().OnExit()


class MainFrame(wx.Frame):
    def __init__(self, parser_thread, serial_proc):
        super().__init__(None, size=(800, 600))
        logger.info('MainFrame init')
        self.serial_proc = serial_proc
        self.parser_thread = parser_thread
        self.aui_mgr = aui.AuiManager_DCP(
            agwFlags=(
                aui.AUI_MGR_ALLOW_FLOATING
                | aui.AUI_MGR_ALLOW_ACTIVE_PANE
                | aui.AUI_MGR_AUTONB_NO_CAPTION
            )
        )
        self.aui_mgr.SetManagedWindow(self)
        atexit.register(self.aui_mgr.UnInit)
        self.create_mainbook_pane()
        self.aui_mgr.Update()
        self.Refresh()
        self.Bind(wx.EVT_CLOSE, self.on_close)

        parser_thread.set_device(Nf3000(self))
        InspectionTool().Show()

    def on_close(self, event):
        self.aui_mgr.UnInit()
        event.Skip()

    def create_mainbook_pane(self):

        self.create_logbook_pane()
        #self.create_loglist_pane()
        # lb = self.aui_mgr.GetPaneByName('EreignisspeicherPane')
        #ll = self.aui_mgr.GetPaneByName('EreignislistePane')
        # nbid = self.aui_mgr.CreateNotebookBase([ll, lb], lb)
        #ll.NotebookPage(0)
        #lb.NotebookPage(nbid)
        # mainbook = Mainbook(self)
        # mainbook.AddPage(Logbook(mainbook), 'Ereignisspeicher', True)
        # mainbook.AddPage(Loglist(mainbook), 'Ereignisliste')
        # self.aui_mgr.AddPane1(
        #     window=mainbook,
        #     pane_info=aui.AuiPaneInfo()
        #         .Name('MainbookPane')
        #         .CaptionVisible(False)
        #         .Floatable(True)
        #         .CenterPane()
        # )

    def create_logbook_pane(self):
        #self.aui_mgr.CreateNotebook()
        logbook = Logbook(self)
        pane_info = (
            aui.AuiPaneInfo()
            .Caption('Ereignisspeicher')
            .Name('EreignisspeicherPane')
            .CaptionVisible(True)
            .Floatable(False)
            .Center()
            #.NotebookControl(0)
        )
        self.lb = self.aui_mgr.AddPane(
            window=logbook,
            arg1=pane_info,
        )
        self.aui_mgr.Update()

    def create_loglist_pane(self):
        loglist = Loglist(self)
        self.aui_mgr.AddPane(
            window=loglist,
            arg1=aui.AuiPaneInfo()
                .Caption('Ereignisliste')
                .Name('EreignislistePane')
                .CaptionVisible(True)
                .Floatable(True)
                #.NotebookControl(0)
                # .CenterPane()
            ,
            target=self.lb
        )
        self.aui_mgr.Update()


class Mainbook(aui.AuiNotebook):
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=wx.ID_ANY,
            agwStyle=aui.AUI_NB_TOP
                     | aui.AUI_NB_TAB_SPLIT
                     | aui.AUI_NB_TAB_MOVE
                     | aui.AUI_NB_SMART_TABS
                     | aui.AUI_NB_TAB_FLOAT,
            name='Mainbook'
        )




class Loglist(ObjectListView):
    def __init__(self, parent):
        super().__init__(parent=parent, id=wx.ID_ANY, name='Loglist')

