import wx
import wx.adv
from wx.lib.mixins.inspection import InspectableApp
from xlbook import Book
import logging


__author__ = 'topic'


logger = logging.getLogger('xlbook')
logger.setLevel(logging.WARN)
sh = logging.StreamHandler()
fmt = logging.Formatter('%(asctime)s - %(name)s (%(lineno)d): %(message)s')
sh.setFormatter(fmt)
#sh.setLevel(logging.DEBUG)
logger.addHandler(sh)

class MainFrame(wx.Frame):
    def __init__(self):
        super(MainFrame, self).__init__(None, title='xlbook Test App (Ctrl-Alt-I  =  WIT)', size=(900,600))
        logger.debug('Initialisiere MainFrame')

        self.panel = wx.Panel(self)

        self.book = Book(self.panel)

        self.szr = wx.BoxSizer(wx.VERTICAL)
        self.szr.Add(self.book, 1, wx.EXPAND)
        self.panel.SetSizerAndFit(self.szr)


if __name__ == '__main__':
    app = InspectableApp()
    win = MainFrame()
    win.Show()
    #win.book.LoadBook('Test 01.xls')
    #win.book.LoadBook('Test 02.xls')
    win.book.LoadBook('Megatest.xls')
    #win.book.CreateBook()
    #win.book.AddSheet(label='Tabelle 1', nrows=5, ncols=5)
    app.MainLoop()
