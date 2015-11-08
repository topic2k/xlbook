import wx
import wx.lib.agw.hypertreelist as HTL

__author__ = 'topic'


class PropertyCtrl(HTL.HyperTreeList):
    def __init__(self, parent):
        super(PropertyCtrl, self).__init__(parent=parent, agwStyle=HTL.TR_COLUMN_LINES | HTL.TR_ROW_LINES |
                                           HTL.TR_NO_HEADER | HTL.TR_HIDE_ROOT)
        self.category = {}
        self.AddColumn('Column 1', 200) #, width=wx.LIST_AUTOSIZE)
        self.AddColumn('Column 2', 200) #, width=100) #HTL.LIST_AUTOSIZE_CONTENT_OR_HEADER)
        self.SetMainColumn(0)
        self.root = self.AddRoot('Root Item')

    def AddCategory(self, category):
        item = self.AppendItem(self.root, category)
        self.category.update({category: {'__category__': item}})

    def AddProperty(self, category, property, defaultValue=''):
        cat = self.category[category]['__category__']
        prp = self.AppendItem(cat, property)
        self.SetItemText(prp, defaultValue, 1)
        self.category[category].update({property: prp})
        #self.SetColumnWidth(1, wx.LIST_AUTOSIZE)

    def SetPropertyValue(self, category, property, value):
        prp = self.category[category][property]
        self.SetItemText(prp, value, 1)
        #self.SetColumnWidth(0, wx.LIST_AUTOSIZE)
        #self.SetColumnWidth(1, wx.LIST_AUTOSIZE)

    def Expand(self, category):
        HTL.HyperTreeList.Expand(self, self.category[category]['__category__'])