# -*- coding: utf-8 -*-
import wx
import sys
import threading
import json
import os
from pathlib import Path
from release import (
    read_init, bump, perform_release, run,
    build_frozen_app,
    list_repo_versions, remove_bundle_version, ftp_upload_dir, ftp_delete_setup_files,
    get_repo_dir_name,
    DEF_HOST, DEF_USER, DEF_PATH, DEF_PATH_BETA, DEF_SETUP_PATH, DEF_KEYSTORE_BETA,
    ReleaseTestError
)


# Skript liegt in build-tools/; Projektwurzel ist eine Ebene darüber.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Dateibasierte Konfiguration (ersetzt wx.Config/Registry).
CONFIG_PATH = PROJECT_ROOT / 'build-tools' / 'release_gui.ini'


def _open_config() -> wx.FileConfig:
    """Liefert eine wx.FileConfig, die in der lokalen INI-Datei CONFIG_PATH ablegt.

    Hinweis: Vor dem Aufruf muss ein wx.App-Objekt existieren.
    """
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    return wx.FileConfig(localFilename=str(CONFIG_PATH), style=wx.CONFIG_USE_LOCAL_FILE)


def _pytest_env(project_root: Path) -> dict:
    src_path = str(project_root / 'src')
    pythonpath = os.environ.get('PYTHONPATH')
    if pythonpath:
        src_path = src_path + os.pathsep + pythonpath
    return {'PYTHONPATH': src_path}


def run_release_tests() -> None:
    project_root = PROJECT_ROOT
    print(">>> F\u00fchre Tests vor dem Release aus ...")
    try:
        run([sys.executable, '-m', 'pytest', 'tests'], cwd=project_root, extra_env=_pytest_env(project_root))
    except SystemExit as e:
        if e.code == 0 or e.code is None:
            return
        raise ReleaseTestError(int(e.code)) from e
    print(">>> Tests erfolgreich abgeschlossen.")


class RedirectText:
    def __init__(self, text_ctrl):
        self.output = text_ctrl

    def write(self, string):
        string = string.replace('\r', '')
        wx.CallAfter(self.output.AppendText, string)

    def flush(self):
        pass

class ReleaseGui(wx.Frame):
    def __init__(self, parent, title, load_config=True):
        super(ReleaseGui, self).__init__(parent, title=title, size=wx.Size(800, 700))

        self._load_config = load_config
        self.InitUI()
        if load_config:
            self._restore_geometry()
        else:
            self.Centre()

        icon_path = os.path.join(str(PROJECT_ROOT), 'src', 'atl', 'images', 'Newsfire.ico')
        if os.path.exists(icon_path):
            self.SetIcon(wx.Icon(icon_path, wx.BITMAP_TYPE_ICO))

        self.redir = RedirectText(self.log_ctrl)
        sys.stdout = self.redir
        sys.stderr = self.redir

    def InitUI(self):
        self.Bind(wx.EVT_CLOSE, self._on_close)
        panel = wx.Panel(self)
        main_sizer = wx.BoxSizer(wx.VERTICAL)

        self.notebook = wx.Notebook(panel)

        # ── Tab 1: Release ──────────────────────────────────────────────────
        self.tab_release = wx.Panel(self.notebook)
        self.notebook.AddPage(self.tab_release, "Release")
        self._build_release_tab()

        # ── Tab 2: FTP / Details ────────────────────────────────────────────
        self.tab_details = wx.Panel(self.notebook)
        self.notebook.AddPage(self.tab_details, "FTP / Details")
        self._build_details_tab()

        # ── Tab 3: Repo-Verwaltung ──────────────────────────────────────────
        self.tab_repo = wx.Panel(self.notebook)
        self.notebook.AddPage(self.tab_repo, "Repo-Verwaltung (TUF)")
        self._build_repo_tab()

        pw_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.ftp_pw_label = wx.StaticText(panel, label="FTP Passwort:")
        pw_sizer.Add(self.ftp_pw_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.ftp_pw_ctrl = wx.TextCtrl(panel, style=wx.TE_PASSWORD)
        pw_sizer.Add(self.ftp_pw_ctrl, 1, wx.EXPAND)

        main_sizer.Add(pw_sizer, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 15)
        main_sizer.Add(self.notebook, 0, wx.EXPAND | wx.ALL, 5)

        # Log-Bereich (gemeinsam, unterhalb des Notebooks)
        log_box = wx.StaticBox(panel, label="Log")
        log_sizer = wx.StaticBoxSizer(log_box, wx.VERTICAL)
        self.log_ctrl = wx.TextCtrl(panel, style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL, size=wx.Size(-1, 180))
        font = wx.Font(9, wx.FONTFAMILY_TELETYPE, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL)
        self.log_ctrl.SetFont(font)
        log_sizer.Add(self.log_ctrl, 1, wx.EXPAND | wx.ALL, 5)
        main_sizer.Add(log_sizer, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 5)

        panel.SetSizer(main_sizer)

        if getattr(self, '_load_config', True):
            self._load_settings()
        self.UpdateNextVersion()
        self.OnToggleTufup()
        self.OnToggleUpload()
        self.OnToggleGitTag()
        self.OnRepoRefresh()

    # ── Einstellungen speichern/laden ────────────────────────────────────────

    def _load_settings(self):
        cfg = _open_config()
        self.bump_choice.SetStringSelection(cfg.Read('bump_type', 'patch'))
        self.channel_choice.SetStringSelection(cfg.Read('channel', 'Stable'))
        self.dry_run_cb.SetValue(cfg.ReadBool('dry_run', False))
        self.skip_tests_cb.SetValue(cfg.ReadBool('skip_tests', False))
        self.tufup_cb.SetValue(cfg.ReadBool('tufup', True))
        self.upload_cb.SetValue(cfg.ReadBool('upload', True))
        self.overwrite_cb.SetValue(cfg.ReadBool('overwrite', False))
        self.git_tag_cb.SetValue(cfg.ReadBool('git_tag', True))
        self.git_push_tag_cb.SetValue(cfg.ReadBool('git_push_tag', False))
        self.changelog_cb.SetValue(cfg.ReadBool('changelog', True))
        self.keystore_ctrl.SetValue(cfg.Read('keystore', '../ATLogger4-upd-repo/keystore'))
        self.ftp_host_ctrl.SetValue(cfg.Read('ftp_host', DEF_HOST))
        self.ftp_user_ctrl.SetValue(cfg.Read('ftp_user', DEF_USER))
        self.ftp_path_ctrl.SetValue(cfg.Read('ftp_path', DEF_PATH))
        self.ftp_setup_ctrl.SetValue(cfg.Read('ftp_setup_path', DEF_SETUP_PATH))
        self.repo_keystore_ctrl.SetValue(cfg.Read('repo_keystore', '../ATLogger4-upd-repo/keystore'))
        self.repo_channel_choice.SetStringSelection(cfg.Read('repo_channel', 'Stable'))

    def _save_settings(self):
        cfg = _open_config()
        cfg.Write('bump_type', self.bump_choice.GetStringSelection())
        cfg.Write('channel', self.channel_choice.GetStringSelection())
        cfg.WriteBool('dry_run', self.dry_run_cb.GetValue())
        cfg.WriteBool('skip_tests', self.skip_tests_cb.GetValue())
        cfg.WriteBool('tufup', self.tufup_cb.GetValue())
        cfg.WriteBool('upload', self.upload_cb.GetValue())
        cfg.WriteBool('overwrite', self.overwrite_cb.GetValue())
        cfg.WriteBool('git_tag', self.git_tag_cb.GetValue())
        cfg.WriteBool('git_push_tag', self.git_push_tag_cb.GetValue())
        cfg.WriteBool('changelog', self.changelog_cb.GetValue())
        cfg.Write('keystore', self.keystore_ctrl.GetValue())
        cfg.Write('ftp_host', self.ftp_host_ctrl.GetValue())
        cfg.Write('ftp_user', self.ftp_user_ctrl.GetValue())
        cfg.Write('ftp_path', self.ftp_path_ctrl.GetValue())
        cfg.Write('ftp_setup_path', self.ftp_setup_ctrl.GetValue())
        cfg.Write('repo_keystore', self.repo_keystore_ctrl.GetValue())
        cfg.Write('repo_channel', self.repo_channel_choice.GetStringSelection())
        cfg.Flush()

    def _restore_geometry(self):
        cfg = _open_config()
        x = cfg.ReadInt('win_x', -1)
        y = cfg.ReadInt('win_y', -1)
        w = cfg.ReadInt('win_w', 800)
        h = cfg.ReadInt('win_h', 700)
        if x == -1 or y == -1:
            self.Centre()
        else:
            # Sicherstellen, dass das Fenster auf einem sichtbaren Monitor liegt
            disp = wx.Display.GetFromPoint(wx.Point(x, y))
            if disp == wx.NOT_FOUND:
                self.Centre()
            else:
                self.SetPosition(wx.Point(x, y))
                self.SetSize(wx.Size(w, h))

    def _save_geometry(self):
        if self.IsIconized() or self.IsMaximized():
            return
        cfg = _open_config()
        pos = self.GetPosition()
        size = self.GetSize()
        cfg.WriteInt('win_x', pos.x)
        cfg.WriteInt('win_y', pos.y)
        cfg.WriteInt('win_w', size.width)
        cfg.WriteInt('win_h', size.height)
        cfg.Flush()

    def _on_close(self, event):
        self._save_geometry()
        self._save_settings()
        event.Skip()

    # ── Tab-Builder ─────────────────────────────────────────────────────────

    def _build_release_tab(self):
        p = self.tab_release
        vbox = wx.BoxSizer(wx.VERTICAL)

        # Version Info
        current_ver, app_name, _ = read_init()
        ver_box = wx.StaticBox(p, label="Version Info")
        ver_sizer = wx.StaticBoxSizer(ver_box, wx.VERTICAL)
        self.curr_ver_txt = wx.StaticText(ver_box, label=f"Aktuelle Version: {current_ver}")
        ver_sizer.Add(self.curr_ver_txt, 0, wx.ALL | wx.EXPAND, 5)
        self.next_ver_txt = wx.StaticText(ver_box, label="Nächste Version: -")
        ver_sizer.Add(self.next_ver_txt, 0, wx.ALL, 5)
        vbox.Add(ver_sizer, 0, wx.EXPAND | wx.ALL, 10)

        # Release Options
        opt_box = wx.StaticBox(p, label="Release Optionen")
        opt_sizer = wx.StaticBoxSizer(opt_box, wx.VERTICAL)

        bump_sizer = wx.BoxSizer(wx.HORIZONTAL)
        bump_sizer.Add(wx.StaticText(opt_box, label="Bump Type:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.bump_choice = wx.Choice(opt_box, choices=["patch", "minor", "major"])
        self.bump_choice.SetSelection(0)
        self.bump_choice.Bind(wx.EVT_CHOICE, self.UpdateNextVersion)
        bump_sizer.Add(self.bump_choice, 1, wx.EXPAND)
        opt_sizer.Add(bump_sizer, 0, wx.EXPAND | wx.ALL, 5)

        channel_sizer = wx.BoxSizer(wx.HORIZONTAL)
        channel_sizer.Add(wx.StaticText(opt_box, label="Release-Kanal:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.channel_choice = wx.Choice(opt_box, choices=['Stable', 'Beta'])
        self.channel_choice.SetSelection(0)
        self.channel_choice.Bind(wx.EVT_CHOICE, self.OnChannelChanged)
        channel_sizer.Add(self.channel_choice, 1, wx.EXPAND)
        opt_sizer.Add(channel_sizer, 0, wx.EXPAND | wx.ALL, 5)

        self.dry_run_cb = wx.CheckBox(opt_box, label="Dry Run (keine Änderungen)")
        opt_sizer.Add(self.dry_run_cb, 0, wx.ALL, 5)

        self.skip_tests_cb = wx.CheckBox(opt_box, label="Tests überspringen")
        opt_sizer.Add(self.skip_tests_cb, 0, wx.ALL, 5)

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
        self.git_tag_cb.Bind(wx.EVT_CHECKBOX, self.OnToggleGitTag)
        opt_sizer.Add(self.git_tag_cb, 0, wx.ALL, 5)

        self.git_push_tag_cb = wx.CheckBox(opt_box, label="Git Tag pushen (git push --tags)")
        self.git_push_tag_cb.SetValue(False)
        opt_sizer.Add(self.git_push_tag_cb, 0, wx.ALL, 5)

        self.changelog_cb = wx.CheckBox(opt_box, label="Changelog aus Git-Commits generieren")
        self.changelog_cb.SetValue(True)
        opt_sizer.Add(self.changelog_cb, 0, wx.ALL, 5)

        vbox.Add(opt_sizer, 0, wx.EXPAND | wx.ALL, 10)

        # Start-Buttons
        self.start_btn = wx.Button(p, label="Release starten")
        self.start_btn.Bind(wx.EVT_BUTTON, self.OnStartRelease)
        vbox.Add(self.start_btn, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        self.local_build_btn = wx.Button(p, label="Frozen-App lokal erstellen (ohne Versionsänderung)")
        self.local_build_btn.Bind(wx.EVT_BUTTON, self.OnStartLocalBuild)
        vbox.Add(self.local_build_btn, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        p.SetSizer(vbox)

    def _build_details_tab(self):
        p = self.tab_details
        vbox = wx.BoxSizer(wx.VERTICAL)

        details_box = wx.StaticBox(p, label="Details")
        self.details_sizer = wx.StaticBoxSizer(details_box, wx.VERTICAL)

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

        self.details_sizer.Add(fgs, 1, wx.EXPAND | wx.ALL, 5)
        vbox.Add(self.details_sizer, 0, wx.EXPAND | wx.ALL, 10)

        p.SetSizer(vbox)

    def _build_repo_tab(self):
        p = self.tab_repo
        vbox = wx.BoxSizer(wx.VERTICAL)

        repo_box = wx.StaticBox(p, label="Repo-Verwaltung (TUF)")
        repo_sizer = wx.StaticBoxSizer(repo_box, wx.VERTICAL)

        # Kanal + Keystore
        repo_channel_sizer = wx.BoxSizer(wx.HORIZONTAL)
        repo_channel_sizer.Add(wx.StaticText(repo_box, label="Kanal:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.repo_channel_choice = wx.Choice(repo_box, choices=['Stable', 'Beta'])
        self.repo_channel_choice.SetSelection(0)
        self.repo_channel_choice.Bind(wx.EVT_CHOICE, self.OnRepoChannelChanged)
        repo_channel_sizer.Add(self.repo_channel_choice, 0, wx.RIGHT, 15)
        repo_channel_sizer.Add(wx.StaticText(repo_box, label="Keystore:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.repo_keystore_ctrl = wx.TextCtrl(repo_box, value='../ATLogger4-upd-repo/keystore', size=(250, -1))
        self.repo_keystore_ctrl.Bind(wx.EVT_TEXT, self.OnRepoKeystoreChanged)
        repo_channel_sizer.Add(self.repo_keystore_ctrl, 1, wx.EXPAND | wx.RIGHT, 5)
        self.repo_keystore_pw_label = wx.StaticText(repo_box, label="Passwort:")
        repo_channel_sizer.Add(self.repo_keystore_pw_label, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 5)
        self.repo_keystore_pw_ctrl = wx.TextCtrl(repo_box, style=wx.TE_PASSWORD, size=(120, -1))
        repo_channel_sizer.Add(self.repo_keystore_pw_ctrl, 0)
        repo_sizer.Add(repo_channel_sizer, 0, wx.EXPAND | wx.ALL, 5)

        # Versionsliste
        versions_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.repo_versions_list = wx.CheckListBox(repo_box, size=(-1, 150))
        versions_sizer.Add(self.repo_versions_list, 1, wx.EXPAND | wx.RIGHT, 5)
        versions_btn_sizer = wx.BoxSizer(wx.VERTICAL)
        self.repo_refresh_btn = wx.Button(repo_box, label="Aktualisieren")
        self.repo_refresh_btn.SetToolTip(
            "Liest die im lokalen TUF-Repository vorhandenen Versionen neu ein "
            "und aktualisiert die Liste (nutzt Kanal und Keystore-Pfad oben).")
        self.repo_refresh_btn.Bind(wx.EVT_BUTTON, self.OnRepoRefresh)
        versions_btn_sizer.Add(self.repo_refresh_btn, 0, wx.EXPAND | wx.BOTTOM, 5)
        self.repo_delete_btn = wx.Button(repo_box, label="Markierte löschen (lokal)")
        self.repo_delete_btn.SetToolTip(
            "Entfernt die markierten Versionen aus dem lokalen TUF-Repository. "
            "Optional können bei gesetztem FTP-Passwort auch die zugehörigen "
            "Setup-Dateien auf dem Server gelöscht werden. Das Repo wird dabei "
            "NICHT per FTP synchronisiert.")
        self.repo_delete_btn.Bind(wx.EVT_BUTTON, self.OnRepoDelete)
        versions_btn_sizer.Add(self.repo_delete_btn, 0, wx.EXPAND | wx.BOTTOM, 5)
        self.repo_delete_sync_btn = wx.Button(repo_box, label="Löschen + Remote sync")
        self.repo_delete_sync_btn.SetToolTip(
            "Löscht die markierten Versionen lokal, synchronisiert anschließend das "
            "Repository per FTP auf den Server und löscht optional die zugehörigen "
            "Setup-Dateien. Erfordert ein FTP-Passwort im Tab 'FTP / Details'.")
        self.repo_delete_sync_btn.Bind(wx.EVT_BUTTON, self.OnRepoDeleteAndSync)
        versions_btn_sizer.Add(self.repo_delete_sync_btn, 0, wx.EXPAND | wx.BOTTOM, 5)
        versions_sizer.Add(versions_btn_sizer, 0, wx.ALIGN_TOP)
        repo_sizer.Add(versions_sizer, 1, wx.EXPAND | wx.ALL, 5)

        # FTP-Upload
        repo_ftp_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.repo_ftp_upload_btn = wx.Button(repo_box, label="Remote synchronisieren (FTP)")
        self.repo_ftp_upload_btn.SetToolTip(
            "Lädt das gesamte lokale TUF-Repository per FTP auf den Server hoch und "
            "gleicht so den Remote-Stand mit dem lokalen ab. Nutzt die "
            "FTP-Einstellungen aus dem Tab 'FTP / Details' (FTP-Passwort erforderlich).")
        self.repo_ftp_upload_btn.Bind(wx.EVT_BUTTON, self.OnRepoFtpUpload)
        repo_ftp_sizer.Add(self.repo_ftp_upload_btn, 0, wx.RIGHT, 10)
        repo_ftp_sizer.Add(wx.StaticText(repo_box, label="(nutzt FTP-Einstellungen aus 'FTP / Details')"), 0, wx.ALIGN_CENTER_VERTICAL)
        repo_sizer.Add(repo_ftp_sizer, 0, wx.ALL, 5)

        vbox.Add(repo_sizer, 1, wx.EXPAND | wx.ALL, 10)
        p.SetSizer(vbox)

    # ── Event-Handler ────────────────────────────────────────────────────────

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
        self.CheckKeystoreEncryption()
        self.overwrite_cb.Enable(enabled)
        if not enabled:
            self.upload_cb.SetValue(False)
            self.OnToggleUpload()
        self.upload_cb.Enable(enabled)

    def OnToggleGitTag(self, event=None):
        enabled = self.git_tag_cb.GetValue()
        self.git_push_tag_cb.Enable(enabled)
        if not enabled:
            self.git_push_tag_cb.SetValue(False)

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
        config_path = keystore_path.parent / '.tufup-repo-config'
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    if config.get('encrypted_keys', []):
                        is_encrypted = True
            except:
                pass
        if not is_encrypted:
            for key_name in ['targets', 'snapshot', 'timestamp']:
                key_path = keystore_path / key_name
                if key_path.exists():
                    try:
                        with open(key_path, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                            if "-----BEGIN ENCRYPTED PRIVATE KEY-----" in str(data.get('keyval', {}).get('private', '')):
                                is_encrypted = True
                                break
                    except:
                        pass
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
        skip_tests = self.skip_tests_cb.GetValue()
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
        git_push_tag = self.git_push_tag_cb.GetValue()
        changelog = self.changelog_cb.GetValue()
        channel = self.channel_choice.GetStringSelection().lower()

        if upload and not ftp_password and not dry_run:
            wx.MessageBox("Bitte FTP-Passwort eingeben!", "Eingabe fehlt", wx.OK | wx.ICON_WARNING)
            return

        self.start_btn.Disable()
        self.log_ctrl.Clear()

        thread = threading.Thread(target=self.RunRelease, args=(
            part, dry_run, tufup, upload, keystore, ftp_host, ftp_user, ftp_path,
            ftp_setup_path, ftp_password, keystore_password, overwrite, git_tag, git_push_tag,
            changelog, channel, skip_tests
        ))
        thread.daemon = True
        thread.start()

    def OnStartLocalBuild(self, event):
        self.start_btn.Disable()
        self.local_build_btn.Disable()
        self.log_ctrl.Clear()

        thread = threading.Thread(target=self.RunLocalBuild)
        thread.daemon = True
        thread.start()

    def RunRelease(self, *args):
        try:
            skip_tests = False
            release_args = args
            if args and isinstance(args[-1], bool):
                *release_args, skip_tests = args

            if not skip_tests:
                run_release_tests()

            perform_release(*release_args)
            wx.CallAfter(wx.MessageBox, "Release erfolgreich abgeschlossen!", "Erfolg", wx.OK | wx.ICON_INFORMATION)
        except ReleaseTestError as e:
            print(f"\nFEHLER: {e}")
            wx.CallAfter(wx.MessageBox, str(e), "Tests fehlgeschlagen", wx.OK | wx.ICON_ERROR)
        except (Exception, SystemExit) as e:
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
            if hasattr(self, 'local_build_btn'):
                wx.CallAfter(self.local_build_btn.Enable)
            wx.CallAfter(self.UpdateNextVersion)

    def RunLocalBuild(self):
        try:
            build_frozen_app()
            wx.CallAfter(wx.MessageBox, "Lokale Frozen-App erfolgreich erstellt!", "Erfolg", wx.OK | wx.ICON_INFORMATION)
        except (Exception, SystemExit) as e:
            if isinstance(e, SystemExit) and (e.code == 0 or e.code is None):
                wx.CallAfter(wx.MessageBox, "Lokale Frozen-App erfolgreich erstellt!", "Erfolg", wx.OK | wx.ICON_INFORMATION)
                return
            print(f"\nFEHLER: {e}")
            import traceback
            traceback.print_exc()
            msg = f"Fehler beim lokalen Frozen-App-Build:\n{e}"
            if isinstance(e, SystemExit):
                msg = f"Fehler beim lokalen Frozen-App-Build: Subprozess beendet mit Code {e.code}"
            wx.CallAfter(wx.MessageBox, msg, "Fehler", wx.OK | wx.ICON_ERROR)
        finally:
            wx.CallAfter(self.start_btn.Enable)
            wx.CallAfter(self.local_build_btn.Enable)
            wx.CallAfter(self.UpdateNextVersion)

    def OnRepoChannelChanged(self, event=None):
        channel = self.repo_channel_choice.GetStringSelection()
        if channel == 'Beta':
            self.repo_keystore_ctrl.SetValue(DEF_KEYSTORE_BETA)
        else:
            self.repo_keystore_ctrl.SetValue('../ATLogger4-upd-repo/keystore')
        self.OnRepoKeystoreChanged()
        self.OnRepoRefresh()

    def OnRepoKeystoreChanged(self, event=None):
        keystore_val = self.repo_keystore_ctrl.GetValue()
        if not keystore_val:
            return
        keystore_path = Path(keystore_val)
        is_encrypted = False
        config_path = keystore_path.parent / '.tufup-repo-config'
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    if config.get('encrypted_keys', []):
                        is_encrypted = True
            except:
                pass
        if not is_encrypted:
            for key_name in ['targets', 'snapshot', 'timestamp']:
                key_path = keystore_path / key_name
                if key_path.exists():
                    try:
                        with open(key_path, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                            if "-----BEGIN ENCRYPTED PRIVATE KEY-----" in str(data.get('keyval', {}).get('private', '')):
                                is_encrypted = True
                                break
                    except:
                        pass
        self.repo_keystore_pw_ctrl.Enable(is_encrypted)
        self.repo_keystore_pw_label.Enable(is_encrypted)
        if not is_encrypted:
            self.repo_keystore_pw_ctrl.SetValue('')

    def OnRepoRefresh(self, event=None):
        keystore_val = self.repo_keystore_ctrl.GetValue()
        if not keystore_val:
            return
        repo_root = Path(keystore_val).resolve().parent
        _, app_name, _ = read_init()
        try:
            versions = list_repo_versions(repo_root, app_name)
        except Exception as e:
            versions = []
            print(f"Fehler beim Laden der Versionen: {e}")
        self.repo_versions_list.Clear()
        for v in versions:
            self.repo_versions_list.Append(v)

    def _do_delete(self, checked, sync_after=False, delete_setup_on_server=False):
        """Löscht markierte Versionen lokal; optional danach FTP-Sync und Setup-Löschung auf Server."""
        keystore_val = self.repo_keystore_ctrl.GetValue()
        keystore_path = Path(keystore_val).resolve()
        repo_root = keystore_path.parent
        keystore_password = self.repo_keystore_pw_ctrl.GetValue() or None
        _, app_name, _ = read_init()
        self.repo_delete_btn.Disable()
        self.repo_delete_sync_btn.Disable()
        self.repo_refresh_btn.Disable()
        if sync_after:
            self.repo_ftp_upload_btn.Disable()
        self.log_ctrl.Clear()
        def run_delete():
            try:
                for version in checked:
                    print(f">>> Lösche Version {version} ...")
                    remove_bundle_version(repo_root, app_name, version, keystore_path, keystore_password)
                print(">>> Lokales Löschen abgeschlossen.")
                if delete_setup_on_server:
                    ftp_password = self.ftp_pw_ctrl.GetValue()
                    if not ftp_password:
                        wx.CallAfter(wx.MessageBox,
                            "Kein FTP-Passwort gesetzt (Tab 'FTP / Details'). Setup-Löschung auf Server übersprungen.",
                            "Hinweis", wx.OK | wx.ICON_WARNING)
                    else:
                        ftp_host = self.ftp_host_ctrl.GetValue()
                        ftp_user = self.ftp_user_ctrl.GetValue()
                        ftp_setup_path = self.ftp_setup_ctrl.GetValue()
                        channel = 'beta' if 'beta' in str(repo_root).lower() else 'stable'
                        print(f">>> Lösche Setup-Dateien auf Server ({ftp_host}{ftp_setup_path}) ...")
                        ftp_delete_setup_files(list(checked), ftp_host, ftp_user, ftp_password,
                                               ftp_setup_path, app_name, channel)
                if sync_after:
                    ftp_password = self.ftp_pw_ctrl.GetValue()
                    if not ftp_password:
                        wx.CallAfter(wx.MessageBox,
                            "Kein FTP-Passwort gesetzt (Tab 'FTP / Details'). Remote-Sync übersprungen.",
                            "Hinweis", wx.OK | wx.ICON_WARNING)
                    else:
                        repo_dir = repo_root / get_repo_dir_name(repo_root)
                        ftp_host = self.ftp_host_ctrl.GetValue()
                        ftp_user = self.ftp_user_ctrl.GetValue()
                        ftp_path = self.ftp_path_ctrl.GetValue()
                        print(f">>> Starte Remote-Sync nach {ftp_host}{ftp_path} ...")
                        ftp_upload_dir(repo_dir, ftp_host, ftp_user, ftp_password, ftp_path)
                        print(">>> Remote-Sync abgeschlossen.")
                wx.CallAfter(wx.MessageBox,
                    "Versionen erfolgreich gelöscht" + (" und Remote synchronisiert!" if sync_after else "!"),
                    "Erfolg", wx.OK | wx.ICON_INFORMATION)
            except Exception as e:
                print(f"FEHLER: {e}")
                import traceback; traceback.print_exc()
                wx.CallAfter(wx.MessageBox, f"Fehler:\n{e}", "Fehler", wx.OK | wx.ICON_ERROR)
            finally:
                wx.CallAfter(self.repo_delete_btn.Enable)
                wx.CallAfter(self.repo_delete_sync_btn.Enable)
                wx.CallAfter(self.repo_refresh_btn.Enable)
                wx.CallAfter(self.repo_ftp_upload_btn.Enable)
                wx.CallAfter(self.OnRepoRefresh)
        threading.Thread(target=run_delete, daemon=True).start()

    def OnRepoDelete(self, event):
        checked = self.repo_versions_list.GetCheckedStrings()
        if not checked:
            wx.MessageBox("Keine Versionen markiert.", "Hinweis", wx.OK | wx.ICON_INFORMATION)
            return
        ftp_password = self.ftp_pw_ctrl.GetValue()
        delete_setup = False
        if ftp_password:
            ans = wx.MessageBox(
                "Folgende Versionen werden lokal gelöscht:\n" + "\n".join(checked) +
                "\n\nSollen die zugehörigen Setup-Dateien auch auf dem Server gelöscht werden?",
                "Setup auf Server löschen?", wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION)
            if ans == wx.CANCEL:
                return
            delete_setup = (ans == wx.YES)
        else:
            msg = "Folgende Versionen werden nur lokal gelöscht:\n" + "\n".join(checked) + "\n\nFortfahren?"
            if wx.MessageBox(msg, "Bestätigung", wx.YES_NO | wx.ICON_WARNING) != wx.YES:
                return
        self._do_delete(checked, sync_after=False, delete_setup_on_server=delete_setup)

    def OnRepoDeleteAndSync(self, event):
        checked = self.repo_versions_list.GetCheckedStrings()
        if not checked:
            wx.MessageBox("Keine Versionen markiert.", "Hinweis", wx.OK | wx.ICON_INFORMATION)
            return
        ftp_password = self.ftp_pw_ctrl.GetValue()
        if not ftp_password:
            wx.MessageBox("Bitte FTP-Passwort im Tab 'FTP / Details' eingeben!", "Eingabe fehlt", wx.OK | wx.ICON_WARNING)
            return
        ans = wx.MessageBox(
            "Folgende Versionen werden lokal gelöscht, das Repo per FTP synchronisiert\n"
            "und die zugehörigen Setup-Dateien auf dem Server gelöscht:\n" + "\n".join(checked) +
            "\n\nSetup-Dateien auf Server ebenfalls löschen?",
            "Bestätigung", wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION)
        if ans == wx.CANCEL:
            return
        delete_setup = (ans == wx.YES)
        self._do_delete(checked, sync_after=True, delete_setup_on_server=delete_setup)

    def OnRepoFtpUpload(self, event):
        ftp_password = self.ftp_pw_ctrl.GetValue()
        if not ftp_password:
            wx.MessageBox("Bitte FTP-Passwort im Tab 'FTP / Details' eingeben!", "Eingabe fehlt", wx.OK | wx.ICON_WARNING)
            return
        keystore_val = self.repo_keystore_ctrl.GetValue()
        repo_root = Path(keystore_val).resolve().parent
        repo_dir = repo_root / get_repo_dir_name(repo_root)
        if not repo_dir.exists():
            wx.MessageBox(f"Repo-Verzeichnis nicht gefunden:\n{repo_dir}", "Fehler", wx.OK | wx.ICON_ERROR)
            return
        ftp_host = self.ftp_host_ctrl.GetValue()
        ftp_user = self.ftp_user_ctrl.GetValue()
        ftp_path = self.ftp_path_ctrl.GetValue()
        self.repo_ftp_upload_btn.Disable()
        self.log_ctrl.Clear()
        def run_upload():
            try:
                ftp_upload_dir(repo_dir, ftp_host, ftp_user, ftp_password, ftp_path)
                wx.CallAfter(wx.MessageBox, "FTP-Upload erfolgreich!", "Erfolg", wx.OK | wx.ICON_INFORMATION)
            except Exception as e:
                print(f"FEHLER: {e}")
                import traceback; traceback.print_exc()
                wx.CallAfter(wx.MessageBox, f"Fehler beim FTP-Upload:\n{e}", "Fehler", wx.OK | wx.ICON_ERROR)
            finally:
                wx.CallAfter(self.repo_ftp_upload_btn.Enable)
        threading.Thread(target=run_upload, daemon=True).start()


if __name__ == '__main__':
    # Skript liegt in build-tools/, arbeitet aber immer relativ zur Projektwurzel.
    os.chdir(PROJECT_ROOT)
    if '--reset-geometry' in sys.argv:
        # wx.FileConfig benötigt ein wx.App-Objekt.
        app = wx.App()
        c = _open_config()
        for key in ('win_x', 'win_y', 'win_w', 'win_h'):
            c.DeleteEntry(key)
        c.Flush()
        print("Fenster-Position und -Größe wurden zurückgesetzt.")
        sys.exit(0)
    load_config = '--no-config' not in sys.argv
    app = wx.App()
    frame = ReleaseGui(None, title="ATLogger Release Tool", load_config=load_config)
    frame.Show()
    app.MainLoop()
