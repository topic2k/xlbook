# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import threading
import wx


class NtfyChatFrame(wx.Dialog):
    """Unabhängiges Fenster zum manuellen Senden von ntfy.sh-Nachrichten."""

    def __init__(self, parent, config):
        super().__init__(
            parent,
            title='Chat (ntfy.sh)',
            size=(520, 520),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self._config = config

        # --- Ausgabebereich ---
        box_out = wx.StaticBox(self, label='Gesendete Nachrichten')
        self.txt_output = wx.TextCtrl(
            box_out,
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_AUTO_URL | wx.HSCROLL
        )
        self.txt_output.SetMinSize((-1, 100))
        sizer_out = wx.StaticBoxSizer(box_out, wx.VERTICAL)
        sizer_out.Add(self.txt_output, 1, wx.EXPAND | wx.ALL, 4)

        # --- Eingabebereich ---
        box_in = wx.StaticBox(self, label='Neue Nachricht')

        lbl_title = wx.StaticText(box_in, label='Titel:')
        self.txt_title = wx.TextCtrl(box_in)
        self.txt_title.SetToolTip(
            'Leer lassen, um die erste Zeile der Nachricht als Titel zu verwenden.'
        )

        lbl_msg = wx.StaticText(box_in, label='Nachricht:')
        self.txt_message = wx.TextCtrl(
            box_in,
            style=wx.TE_MULTILINE | wx.TE_PROCESS_ENTER
        )
        self.txt_message.SetMinSize((-1, 80))

        self.btn_send = wx.Button(box_in, label='Senden')
        self.btn_send.SetDefault()

        self.lbl_status = wx.StaticText(box_in, label='')

        grid = wx.FlexGridSizer(rows=2, cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1, 1)
        grid.Add(lbl_title, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_RIGHT)
        grid.Add(self.txt_title, 0, wx.EXPAND)
        grid.Add(lbl_msg, 0, wx.ALIGN_TOP | wx.ALIGN_RIGHT | wx.TOP, 2)
        grid.Add(self.txt_message, 1, wx.EXPAND)

        sizer_in = wx.StaticBoxSizer(box_in, wx.VERTICAL)
        sizer_in.Add(grid, 1, wx.EXPAND | wx.ALL, 4)
        sizer_in.Add(self.btn_send, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 4)
        sizer_in.Add(self.lbl_status, 0, wx.LEFT | wx.BOTTOM, 4)

        # --- Haupt-Layout ---
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        main_sizer.Add(sizer_out, 1, wx.EXPAND | wx.ALL, 8)
        main_sizer.Add(sizer_in, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        self.SetSizer(main_sizer)
        self.Layout()

        # --- Bindings ---
        self.btn_send.Bind(wx.EVT_BUTTON, self.on_send)

    # ------------------------------------------------------------------
    def on_send(self, _event):
        title = self.txt_title.GetValue().strip()
        message = self.txt_message.GetValue().strip()

        if not message:
            wx.MessageBox(
                'Bitte eine Nachricht eingeben.',
                'Hinweis',
                wx.OK | wx.ICON_INFORMATION,
                self
            )
            return

        # Wenn Titel leer, erste Zeile der Nachricht als Titel verwenden
        effective_title = title if title else message.splitlines()[0]

        server = (getattr(self._config, 'ntfy_server', '') or 'https://ntfy.sh').strip()
        topic = (getattr(self._config, 'ntfy_topic', '') or '').strip()
        token = (getattr(self._config, 'ntfy_token', '') or '').strip()
        username = (getattr(self._config, 'ntfy_username', '') or '').strip()
        password = (getattr(self._config, 'ntfy_password', '') or '').strip()
        priority = (getattr(self._config, 'ntfy_priority', 'default') or 'default').strip()

        if not topic:
            wx.MessageBox(
                'Kein ntfy-Topic konfiguriert.\n'
                'Bitte in den Einstellungen (Push-Reiter) einen Kanal angeben.',
                'Kein Topic',
                wx.OK | wx.ICON_WARNING,
                self
            )
            return

        self.btn_send.Disable()
        self.lbl_status.SetLabel('Wird gesendet …')
        self.Layout()

        def _do_send():
            from ..ntfy import send_notification
            ok, err = send_notification(
                server=server,
                topic=topic,
                title=effective_title,
                message=message,
                priority=priority,
                token=token,
                username=username,
                password=password,
            )
            wx.CallAfter(self._on_send_result, ok, err, effective_title, message)

        threading.Thread(target=_do_send, daemon=True).start()

    def _on_send_result(self, ok: bool, err: str, title: str, message: str):
        if not self:
            return
        self.btn_send.Enable()
        if ok:
            self.lbl_status.SetLabel('✓ Gesendet.')
            # In Ausgabebereich eintragen
            import datetime
            ts = datetime.datetime.now().strftime('%H:%M:%S')
            self.txt_output.AppendText(f'[{ts}] {title}: {message}\n')
            self.txt_message.SetValue('')
        else:
            self.lbl_status.SetLabel(f'Fehler: {err}')
        self.Layout()
