import wx
import wx.adv
import wx.grid
from wx.lib.mixins.inspection import InspectableApp
from xlbook import Book, defs
import logging
from property import PropertyCtrl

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
        super(MainFrame, self).__init__(None, title='xlbook Test App (Ctrl-Alt-I  =  WIT)', size=(1200,600))
        logger.debug('Initialisiere MainFrame')

        self.splitter = wx.SplitterWindow(self)

        self.book = Book(self.splitter)
        txt = wx.TextCtrl(self.splitter)
        self.props = PropertyCtrl(self.splitter)
        self.splitter.SplitVertically(self.book, self.props, -420)

        self.book.Bind(wx.grid.EVT_GRID_CELL_LEFT_CLICK, self.onSelected)

        self.props.AddCategory('Book')
        self.props.AddCategory('Sheet')
        self.props.AddCategory('RowInfo')
        self.props.AddCategory('ColInfo')
        self.props.AddCategory('Zelle')
        self.props.AddProperty('Zelle', 'Zeile, Spalte', '')
        self.props.AddProperty('Zelle', 'Value', '')
        self.props.AddProperty('Zelle', 'Value Type', '')
        self.props.AddProperty('Zelle', 'Format Type', '')
        self.props.AddProperty('Zelle', 'Format String', '')
        self.props.AddProperty('Zelle', 'DateTime Format String', '')
        self.props.Expand('Zelle')

        self.CenterOnScreen()

    def onSelected(self, event):
        event.Skip()

        grid = event.GetEventObject()
        row = event.GetRow()
        col = event.GetCol()

        cell = grid.GetCell(row, col)
        cell_valuetype = type(cell.value)
        cell_formattype = defs.XLGRID_FORMAT_TYPE[cell.format_type]

        self.props.SetPropertyValue('Zelle', 'Zeile, Spalte', '%d, %d' %(row, col))
        self.props.SetPropertyValue('Zelle', 'Value', repr(cell.value))
        self.props.SetPropertyValue('Zelle', 'Value Type', repr(cell_valuetype))
        self.props.SetPropertyValue('Zelle', 'Format Type', cell_formattype)
        self.props.SetPropertyValue('Zelle', 'Format String', cell.format_str)
        self.props.SetPropertyValue('Zelle', 'DateTime Format String', cell.dt_format_str)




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
