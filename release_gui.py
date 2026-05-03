# -*- coding: utf-8 -*-
import wx
import wx.lib.scrolledpanel as scrolled
import sys
import threading
import json
from pathlib import Path
from release import (
    read_init, bump, perform_release,
    DEF_HOST, DEF_USER, DEF_PATH, DEF_PATH_BETA, DEF_SETUP_PATH, DEF_KEYSTORE_BETA
)

class RedirectText:
    def __init__(self, text_ctrl):
        self.output = text_ctrl

    def write(self, string):
        # Remove carriage returns to avoid double newlines in wx.TextCtrl on Windows
        string = string.replace('\r', '')
        wx.CallAfter(self.output.AppendText, string)

    def flush(self):
        pass

class ReleaseGui(wx.Frame):
    def __init__(self, parent, title):
        super(ReleaseGui, self).__init__(parent, title=title, size=wx.Size(800, 1000))

        self.InitUI()
        self.Centre()
        
        # Redirect stdout to text control
        self.redir = RedirectText(self.log_ctrl)
        sys.stdout = self.redir
        sys.stderr = self.redir

    def InitUI(self):
        # Main Panel as ScrolledPanel
        self.main_panel = scrolled.ScrolledPanel(self)
        vbox = wx.BoxSizer(wx.VERTICAL)

        # Version Info
        current_ver, app_name, _ = read_init()
        ver_box = wx.StaticBox(self.main_panel, label="Version Info")
        ver_sizer = wx.StaticBoxSizer(ver_box, wx.VERTICAL)
        
        self.curr_ver_txt = wx.StaticText(ver_box, label=f"Aktuelle Version: {current_ver}")
        ver_sizer.Add(self.curr_ver_txt, 0, wx.ALL | wx.EXPAND, 5)
        
        self.next_ver_txt = wx.StaticText(ver_box, label="Nächste Version: -")
        ver_sizer.Add(self.next_ver_txt, 0, wx.ALL, 5)
        
        vbox.Add(ver_sizer, 0, wx.EXPAND | wx.ALL, 10)

        # Release Options
        opt_box = wx.StaticBox(self.main_panel, label="Release Optionen")
        opt_sizer = wx.StaticBoxSizer(opt_box, wx.VERTICAL)

        # Bump Part
        bump_sizer = wx.BoxSizer(wx.HORIZONTAL)
        bump_sizer.Add(wx.StaticText(opt_box, label="Bump Type:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.bump_choice = wx.Choice(opt_box, choices=["patch", "minor", "major"])
        self.bump_choice.SetSelection(0)
        self.bump_choice.Bind(wx.EVT_CHOICE, self.UpdateNextVersion)
        bump_sizer.Add(self.bump_choice, 1, wx.EXPAND)
        opt_sizer.Add(bump_sizer, 0, wx.EXPAND | wx.ALL, 5)

        self.dry_run_cb = wx.CheckBox(opt_box, label="Dry Run (keine Änderungen)")
        opt_sizer.Add(self.dry_run_cb, 0, wx.ALL, 5)

        self.tufup_cb = wx.CheckBox(opt_box, label="In tufup Repository aufnehmen")
        self.tufup_cb.SetValue(True)
        self.tufup_cb.Bind(wx.EVT_CHECKBOX, self.OnToggleTufup)
        opt_sizer.Add(self.tufup_cb, 0, wx.ALL, 5)

        self.upload_cb = wx.CheckBox(opt_box, label="FTP Upload")
        self.upload_cb.SetValue(True)
        self.upload_cb.Bind(wx.EVT_CHECKBOX, self.OnToggleUpload)
        opt_sizer.Add(self.upload_cb, 0, wx.ALL, 5)

        self.overwrite_cb = wx.CheckBox(opt_box, label="Vorhandene Version überschreiben")
        self.overwrite_cb.SetValue(False)
        opt_sizer.Add(self.overwrite_cb, 0, wx.ALL, 5)

        self.git_tag_cb = wx.CheckBox(opt_box, label="Git Tag erstellen")
        self.git_tag_cb.SetValue(True)
        opt_sizer.Add(self.git_tag_cb, 0, wx.ALL, 5)

        self.changelog_cb = wx.CheckBox(opt_box, label="Changelog aus Git-Commits generieren")
        self.changelog_cb.SetValue(True)
        opt_sizer.Add(self.changelog_cb, 0, wx.ALL, 5)

        channel_sizer = wx.BoxSizer(wx.HORIZONTAL)
        channel_sizer.Add(wx.StaticText(opt_box, label="Release-Kanal:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.channel_choice = wx.Choice(opt_box, choices=['Stable', 'Beta'])
        self.channel_choice.SetSelection(0)
        self.channel_choice.Bind(wx.EVT_CHOICE, self.OnChannelChanged)
        channel_sizer.Add(self.channel_choice, 1, wx.EXPAND)
        opt_sizer.Add(channel_sizer, 0, wx.EXPAND | wx.ALL, 5)

        vbox.Add(opt_sizer, 0, wx.EXPAND | wx.ALL, 10)

        # Details
        details_box = wx.StaticBox(self.main_panel, label="Details")
        self.details_sizer = wx.StaticBoxSizer(details_box, wx.VERTICAL)
        
        # Use FlexGridSizer for better alignment of labels and inputs
        fgs = wx.FlexGridSizer(rows=0, cols=2, vgap=10, hgap=10)
        fgs.AddGrowableCol(1, 1)

        self.keystore_label = wx.StaticText(details_box, label="Keystore:")
        fgs.Add(self.keystore_label, 0, wx.ALIGN_CENTER_VERTICAL)
        self.keystore_ctrl = wx.TextCtrl(details_box, value='../ATLogger4-upd-repo/keystore')
        self.keystore_ctrl.Bind(wx.EVT_TEXT, self.CheckKeystoreEncryption)
        fgs.Add(self.keystore_ctrl, 1, wx.EXPAND)

        self.keystore_pw_label = wx.StaticText(details_box, label="Keystore Passwort:")
        fgs.Add(self.keystore_pw_label, 0, wx.ALIGN_CENTER_VERTICAL)
        self.keystore_pw_ctrl = wx.TextCtrl(details_box, style=wx.TE_PASSWORD)
        fgs.Add(self.keystore_pw_ctrl, 1, wx.EXPAND)

        self.ftp_host_label = wx.StaticText(details_box, label="FTP Host:")
        fgs.Add(self.ftp_host_label, 0, wx.ALIGN_CENTER_VERTICAL)
        self.ftp_host_ctrl = wx.TextCtrl(details_box, value=DEF_HOST)
        fgs.Add(self.ftp_host_ctrl, 1, wx.EXPAND)

        self.ftp_user_label = wx.StaticText(details_box, label="FTP User:")
        fgs.Add(self.ftp_user_label, 0, wx.ALIGN_CENTER_VERTICAL)
        self.ftp_user_ctrl = wx.TextCtrl(details_box, value=DEF_USER)
        fgs.Add(self.ftp_user_ctrl, 1, wx.EXPAND)

        self.ftp_path_label = wx.StaticText(details_box, label="FTP Pfad (Repo):")
        fgs.Add(self.ftp_path_label, 0, wx.ALIGN_CENTER_VERTICAL)
        self.ftp_path_ctrl = wx.TextCtrl(details_box, value=DEF_PATH)
        fgs.Add(self.ftp_path_ctrl, 1, wx.EXPAND)

        self.ftp_setup_label = wx.StaticText(details_box, label="FTP Pfad (Setup):")
        fgs.Add(self.ftp_setup_label, 0, wx.ALIGN_CENTER_VERTICAL)
        self.ftp_setup_ctrl = wx.TextCtrl(details_box, value=DEF_SETUP_PATH)
        fgs.Add(self.ftp_setup_ctrl, 1, wx.EXPAND)

        self.ftp_pw_label = wx.StaticText(details_box, label="FTP Passwort:")
        fgs.Add(self.ftp_pw_label, 0, wx.ALIGN_CENTER_VERTICAL)
        self.ftp_pw_ctrl = wx.TextCtrl(details_box, style=wx.TE_PASSWORD)
        fgs.Add(self.ftp_pw_ctrl, 1, wx.EXPAND)

        self.details_sizer.Add(fgs, 1, wx.EXPAND | wx.ALL, 5)
        vbox.Add(self.details_sizer, 0, wx.EXPAND | wx.ALL, 10)

        # Log Output (Fixed height or proportion)
        log_box = wx.StaticBox(self.main_panel, label="Log")
        log_sizer = wx.StaticBoxSizer(log_box, wx.VERTICAL)
        self.log_ctrl = wx.TextCtrl(log_box, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL, size=(-1, 200))
        font = wx.Font(9, wx.FONTFAMILY_TELETYPE, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL)
        self.log_ctrl.SetFont(font)
        log_sizer.Add(self.log_ctrl, 1, wx.EXPAND | wx.ALL, 5)
        vbox.Add(log_sizer, 1, wx.EXPAND | wx.ALL, 10)

        # Buttons
        btn_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.start_btn = wx.Button(self.main_panel, label="Release starten")
        self.start_btn.Bind(wx.EVT_BUTTON, self.OnStartRelease)
        btn_sizer.Add(self.start_btn, 1, wx.EXPAND | wx.ALL, 5)
        
        vbox.Add(btn_sizer, 0, wx.EXPAND | wx.BOTTOM | wx.LEFT | wx.RIGHT, 10)

        self.main_panel.SetSizer(vbox)
        self.main_panel.SetupScrolling()
        
        self.UpdateNextVersion()
        self.OnToggleTufup()
        self.OnToggleUpload()

    def UpdateNextVersion(self, event=None):
        current_ver, _, _ = read_init()
        self.curr_ver_txt.SetLabel(f"Aktuelle Version: {current_ver}")
        part = self.bump_choice.GetStringSelection()
        try:
            next_ver = bump(current_ver, part)
            self.next_ver_txt.SetLabel(f"Nächste Version: {next_ver}")
        except Exception as e:
            self.next_ver_txt.SetLabel(f"Fehler: {e}")

    def OnToggleTufup(self, event=None):
        enabled = self.tufup_cb.GetValue()
        self.keystore_label.Enable(enabled)
        self.keystore_ctrl.Enable(enabled)
        # CheckKeystoreEncryption updates the enable state of the password field and label
        self.CheckKeystoreEncryption()
        self.overwrite_cb.Enable(enabled)
        if not enabled:
            self.upload_cb.SetValue(False)
            self.OnToggleUpload()
        self.upload_cb.Enable(enabled)

    def OnChannelChanged(self, event=None):
        channel = self.channel_choice.GetStringSelection()
        if channel == 'Beta':
            self.keystore_ctrl.SetValue(DEF_KEYSTORE_BETA)
            self.ftp_path_ctrl.SetValue(DEF_PATH_BETA)
        else:
            self.keystore_ctrl.SetValue('../ATLogger4-upd-repo/keystore')
            self.ftp_path_ctrl.SetValue(DEF_PATH)
        self.CheckKeystoreEncryption()

    def OnToggleUpload(self, event=None):
        enabled = self.upload_cb.GetValue()
        self.ftp_host_label.Enable(enabled)
        self.ftp_host_ctrl.Enable(enabled)
        self.ftp_user_label.Enable(enabled)
        self.ftp_user_ctrl.Enable(enabled)
        self.ftp_path_label.Enable(enabled)
        self.ftp_path_ctrl.Enable(enabled)
        self.ftp_setup_label.Enable(enabled)
        self.ftp_setup_ctrl.Enable(enabled)
        self.ftp_pw_label.Enable(enabled)
        self.ftp_pw_ctrl.Enable(enabled)

    def CheckKeystoreEncryption(self, event=None):
        keystore_val = self.keystore_ctrl.GetValue()
        if not keystore_val:
            return
            
        keystore_path = Path(keystore_val)
        is_encrypted = False
        
        # 1. Versuche .tufup-repo-config im Parent-Verzeichnis zu finden
        config_path = keystore_path.parent / '.tufup-repo-config'
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    encrypted_keys = config.get('encrypted_keys', [])
                    if encrypted_keys:
                        is_encrypted = True
            except:
                pass
        
        # 2. Falls nicht gefunden oder leer, stichprobenartig in Schlüsseldatei schauen
        if not is_encrypted:
            # Prüfe 'targets', 'snapshot' oder 'timestamp' (private keys)
            for key_name in ['targets', 'snapshot', 'timestamp']:
                key_path = keystore_path / key_name
                if key_path.exists():
                    try:
                        with open(key_path, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                            private_key = data.get('keyval', {}).get('private', '')
                            # Verschlüsselte Keys haben diesen Header
                            if "-----BEGIN ENCRYPTED PRIVATE KEY-----" in str(private_key):
                                is_encrypted = True
                                break
                    except:
                        pass
        
        # UI aktualisieren (nur wenn tufup aktiviert ist)
        if self.tufup_cb.GetValue():
            self.keystore_pw_ctrl.Enable(is_encrypted)
            self.keystore_pw_label.Enable(is_encrypted)
            if not is_encrypted:
                self.keystore_pw_ctrl.SetValue("")
        else:
            self.keystore_pw_ctrl.Enable(False)
            self.keystore_pw_label.Enable(False)

    def OnStartRelease(self, event):
        part = self.bump_choice.GetStringSelection()
        dry_run = self.dry_run_cb.GetValue()
        tufup = self.tufup_cb.GetValue()
        upload = self.upload_cb.GetValue()
        keystore = self.keystore_ctrl.GetValue()
        ftp_host = self.ftp_host_ctrl.GetValue()
        ftp_user = self.ftp_user_ctrl.GetValue()
        ftp_path = self.ftp_path_ctrl.GetValue()
        ftp_setup_path = self.ftp_setup_ctrl.GetValue()
        ftp_password = self.ftp_pw_ctrl.GetValue()
        keystore_password = self.keystore_pw_ctrl.GetValue()
        overwrite = self.overwrite_cb.GetValue()
        git_tag = self.git_tag_cb.GetValue()
        changelog = self.changelog_cb.GetValue()

        if upload and not ftp_password and not dry_run:
            wx.MessageBox("Bitte FTP-Passwort eingeben!", "Eingabe fehlt", wx.OK | wx.ICON_WARNING)
            return

        self.start_btn.Disable()
        self.log_ctrl.Clear()
        
        # Run in thread to keep GUI responsive
        thread = threading.Thread(target=self.RunRelease, args=(
            part, dry_run, tufup, upload, keystore, ftp_host, ftp_user, ftp_path, 
            ftp_setup_path, ftp_password, keystore_password, overwrite, git_tag, changelog
        ))
        thread.daemon = True
        thread.start()

    def RunRelease(self, *args):
        try:
            perform_release(*args)
            wx.CallAfter(wx.MessageBox, "Release erfolgreich abgeschlossen!", "Erfolg", wx.OK | wx.ICON_INFORMATION)
        except (Exception, SystemExit) as e:
            # SystemExit(0) is not an error
            if isinstance(e, SystemExit) and (e.code == 0 or e.code is None):
                wx.CallAfter(wx.MessageBox, "Release erfolgreich abgeschlossen!", "Erfolg", wx.OK | wx.ICON_INFORMATION)
                return

            print(f"\nFEHLER: {e}")
            import traceback
            traceback.print_exc()
            msg = f"Fehler während des Releases:\n{e}"
            if isinstance(e, SystemExit):
                msg = f"Fehler während des Releases: Subprozess beendet mit Code {e.code}"
            wx.CallAfter(wx.MessageBox, msg, "Fehler", wx.OK | wx.ICON_ERROR)
        finally:
            wx.CallAfter(self.start_btn.Enable)
            wx.CallAfter(self.UpdateNextVersion)

if __name__ == '__main__':
    app = wx.App()
    frame = ReleaseGui(None, title="ATLogger Release Tool")
    frame.Show()
    app.MainLoop()
