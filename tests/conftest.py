# -*- coding: utf-8 -*-
# Copyright (C) 2026 Junie

import pytest
import wx


@pytest.fixture(scope='session')
def wx_app():
    app = wx.GetApp()
    if app is None:
        app = wx.App()
    yield app