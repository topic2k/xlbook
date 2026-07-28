# -*- coding: utf-8 -*-
# Copyright (C) 2026 Junie

import wx
import pytest
from xlbook import XLCellAttr


@pytest.fixture(scope='module')
def wx_app():
    app = wx.App()
    yield app


def test_fresh_attr_get_alignment(wx_app):
    """Regression: GetAlignment() must not raise the wxWidgets assertion
    "Missing default cell attribute" on a fresh XLCellAttr (which has no
    default cell attribute attached)."""
    a = XLCellAttr()
    assert a.HasAlignment()
    # Must not raise.
    h, v = a.GetAlignment()


def test_copy_preserves_alignment(wx_app):
    """Regression: copying an attribute (as done by EnsureOwnAttr when applying
    the cell format dialog) must keep a valid wx-level alignment, so a later
    GetAlignment() does not assert."""
    a = XLCellAttr()
    b = a.copy()
    assert b.HasAlignment()
    # Must not raise.
    assert b.GetAlignment() == a.GetAlignment()
