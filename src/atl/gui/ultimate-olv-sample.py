import wx
from wx.lib.mixins.inspection import InspectableApp
import atl.gui.ObjectListView2 as olv
import wx.lib.agw.ultimatelistctrl as ulc

note = "press the + button in the toolbar\nto resize/rearrange the toolbar"


class TestFrame(wx.Frame):
    def __init__(self):
        super().__init__(None, size=(600, 300))
        self.on_off = True
        columns = (
            olv.ColumnDefn(
                check_state_getter='is_on',
                check_state_setter='is_on',
            ),
            olv.ColumnDefn(
                title='text',
                value_getter='txt1',
                is_searchable=True,
            ),
            olv.ColumnDefn(
                title='more text',
                value_getter='txt2',
                is_space_filling=True,
            ),
        )
        self.olv = olv.ObjectListView(
            parent=self,
            agwStyle=ulc.ULC_REPORT | ulc.ULC_HEADER_IN_ALL_VIEWS,
            typing_searches_sort_column=True,
        )
        self.olv.SetColumns(columns)
        self.olv.SetSortColumn(1)
        self.olv.SetObjects([
            dict(txt1="value1", txt2="first", is_on=True),
            dict(txt1="value2", txt2="second", is_on=False),
            dict(txt1="value333", txt2="third", is_on=True),
            dict(txt1="gvalue1", txt2="first", is_on=True),
            dict(txt1="value2", txt2="second", is_on=False),
            dict(txt1="dvalue3", txt2="third", is_on=True),
            dict(txt1="bvfvalue1", txt2="first", is_on=True),
            dict(txt1="jvalue2", txt2="second", is_on=False),
            dict(txt1="kvalue3", txt2="third", is_on=True),
            dict(txt1="uvalue1", txt2="first", is_on=True),
            dict(txt1="tvalue2", txt2="second", is_on=False),
            dict(txt1="rvalue3", txt2="third", is_on=True),
            dict(txt1="wvalue1", txt2="first", is_on=True),
            dict(txt1="qvalue2", txt2="second", is_on=False),
            dict(txt1="avalue3", txt2="third", is_on=True),
            dict(txt1="yvalue1", txt2="first", is_on=True),
            dict(txt1="xvalue2", txt2="second", is_on=False),
            dict(txt1="vvalue3", txt2="third", is_on=True),
            dict(txt1="nvalue1", txt2="first", is_on=True),
            dict(txt1="mvalue2", txt2="second", is_on=False),
            dict(txt1="lvalue3", txt2="third", is_on=True),
        ])


        szr = wx.BoxSizer()
        szr.Add(self.olv, 1, wx.EXPAND)


if __name__ == '__main__':
    app = InspectableApp()
    win = TestFrame()
    win.Show()
    app.MainLoop()
