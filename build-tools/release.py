# -*- coding: utf-8 -*-
"""
release.py — bump version, build with PyInstaller, create Inno Setup installer.

Usage (aus der Projektwurzel; das Skript liegt in build-tools/):
    python build-tools/release.py          # bump patch:  4.0.1 → 4.0.2
    python build-tools/release.py minor    # bump minor:  4.0.1 → 4.1.0
    python build-tools/release.py major    # bump major:  4.0.1 → 5.0.0
    python build-tools/release.py --dry-run            # show new version, do not change anything
"""

import argparse
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import logging
from ftplib import FTP, error_perm
from pathlib import Path

# ... (rest stays the same until patch functions)

# Verzeichnis dieses Skripts (build-tools) und Projektwurzel (eine Ebene darüber).
# Alle CWD-relativen Pfade (src/, dist/, changelog.json, tests, ...) beziehen sich
# auf die Projektwurzel; main()/GUI wechseln beim Start dorthin.
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

INIT_FILE = Path('src/atl/__init__.py')
VERSION_RE = re.compile(r'^__version__\s*=\s*"([^"]+)"', re.MULTILINE)
CHANNEL_RE = re.compile(r'^__channel__\s*=\s*["\']([^"\']+)["\']', re.MULTILINE)
APP_RE = re.compile(r'^__app__\s*=\s*["\']([^"\']+)["\']', re.MULTILINE)
URI_RE = re.compile(r'^__uri__\s*=\s*r?["\']([^"\']+)["\']', re.MULTILINE)

# xlbook-Submodul-Handling für das Changelog:
# - Automatische "xlbook aktualisiert auf <hash>"-Commits (erzeugt von
#   build-tools/update_xlbook.ps1) gehören NICHT in die ATLogger-Änderungsliste.
# - Stattdessen werden die tatsächlichen xlbook-Änderungen als eigener
#   Unterabschnitt (eingeleitet durch XLBOOK_SECTION_HEADER) angehängt.
XLBOOK_SUBMODULE_PATH = 'libs/xlbook'
XLBOOK_MARKER_RE = re.compile(r'^xlbook aktualisiert auf\b', re.IGNORECASE)
XLBOOK_SECTION_HEADER = 'xlbook-Änderungen:'

ISCC = r'c:\Program Files (x86)\Inno Setup 6\iscc.exe'
DEF_HOST = 'host249.alfahosting-server.de'
DEF_USER = 'web1010'
DEF_PATH = '/html/atlogger/upd-repo/'
DEF_PATH_BETA = '/html/atlogger/upd-repo-beta/'
DEF_KEYSTORE_BETA = '../ATLogger4-upd-repo-beta/keystore'
DEF_SETUP_PATH = '/html/atlogger/v4/'
DEF_PORT = 21
PATCHED_TUFUP_VERSION = "0.10.0"


def _match(pattern: re.Pattern, text: str, label: str) -> str:
    m = pattern.search(text)
    if not m:
        raise RuntimeError(f'{label} not found in {INIT_FILE}')
    return m.group(1)


def get_git_tag() -> str | None:
    """Return latest git tag or None."""
    try:
        res = subprocess.run(['git', 'describe', '--tags', '--abbrev=0'], capture_output=True, text=True, check=True)
        return res.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def get_git_commits(since_tag: str | None = None) -> list[str]:
    """Return list of commit messages since tag."""
    cmd = ['git', 'log', '--oneline']
    if since_tag:
        cmd.append(f'{since_tag}..HEAD')

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True, encoding='utf-8')
        lines = res.stdout.strip().split('\n')
        return [l.split(' ', 1)[1] for l in lines if ' ' in l]
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []


def split_xlbook_commits(commits: list[str]) -> tuple[list[str], list[str]]:
    """Trennt ATLogger-Commits von automatischen xlbook-Submodul-Zeiger-Commits.

    Rückgabe: (atlogger_commits, xlbook_marker_commits). Die Marker-Commits
    (z. B. "xlbook aktualisiert auf 1161cf6") stammen aus update_xlbook.ps1 und
    gehören nicht in die ATLogger-Änderungsliste.
    """
    main_commits: list[str] = []
    xlbook_markers: list[str] = []
    for c in commits:
        if XLBOOK_MARKER_RE.match(c.strip()):
            xlbook_markers.append(c)
        else:
            main_commits.append(c)
    return main_commits, xlbook_markers


def get_submodule_pointer(ref: str, submodule_path: str = XLBOOK_SUBMODULE_PATH) -> str | None:
    """Liefert den commit-Hash, auf den der Submodul-Zeiger bei ``ref`` verweist."""
    try:
        res = subprocess.run(
            ['git', 'rev-parse', f'{ref}:{submodule_path}'],
            capture_output=True, text=True, check=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None
    return res.stdout.strip() or None


def get_xlbook_commit_messages(old_ref: str | None, new_ref: str | None,
                               submodule_path: str = XLBOOK_SUBMODULE_PATH) -> list[str]:
    """Betreffs der xlbook-Commits zwischen zwei Submodul-Ständen (ohne Merges)."""
    if not old_ref or not new_ref or old_ref == new_ref:
        return []
    try:
        res = subprocess.run(
            ['git', '-C', submodule_path, 'log', '--no-merges', '--format=%s',
             f'{old_ref}..{new_ref}'],
            capture_output=True, text=True, check=True, encoding='utf-8',
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    return [l.strip() for l in res.stdout.strip().split('\n') if l.strip()]


def get_xlbook_changes(since_ref: str | None, new_ref: str = 'HEAD') -> list[str]:
    """xlbook-Änderungen zwischen ``since_ref`` und ``new_ref``.

    Vergleicht den Submodul-Zeiger von ``libs/xlbook`` bei beiden Refs. Hat sich
    der Zeiger nicht geändert (oder lässt er sich nicht ermitteln), wird eine
    leere Liste zurückgegeben.
    """
    old_ptr = get_submodule_pointer(since_ref) if since_ref else None
    new_ptr = get_submodule_pointer(new_ref)
    return get_xlbook_commit_messages(old_ptr, new_ptr)


def create_git_tag(version: str, dry_run: bool = False) -> None:
    tag = f'v{version}'
    print(f'>>> Git Tag: {tag}')
    if dry_run:
        return
    try:
        run(['git', 'tag', '-a', tag, '-m', f'Release {version}'])
        print(f'>>> Created tag {tag}')
    except (SystemExit, FileNotFoundError) as e:
        print(f'!!! Failed to create git tag: {e}')


def push_git_commit(dry_run: bool = False) -> None:
    print('>>> git push origin')
    if dry_run:
        return
    try:
        run(['git', 'push', 'origin'])
        print('>>> Commit erfolgreich gepusht.')
    except (SystemExit, FileNotFoundError) as e:
        print(f'!!! Failed to push git commit: {e}')


def push_git_tags(dry_run: bool = False) -> None:
    print('>>> git push origin --tags')
    if dry_run:
        return
    try:
        run(['git', 'push', 'origin', '--tags'])
        print('>>> Tags erfolgreich gepusht.')
    except (SystemExit, FileNotFoundError) as e:
        print(f'!!! Failed to push git tags: {e}')


def git_commit(version: str, files: list[Path], dry_run: bool = False, no_verify: bool = False) -> bool:
    """Commit specified files to git repository."""
    print(f'>>> Git Commit: Release {version}')
    if dry_run:
        return True
    try:
        # git add
        run(['git', 'add'] + [str(f) for f in files])
        # git commit
        cmd = ['git', 'commit', '-m', f'Release {version}']
        if no_verify:
            cmd.append('--no-verify')
        run(cmd)
        print(f'>>> Created commit for {version}')
        return True
    except (SystemExit, FileNotFoundError) as e:
        # Check if there is anything to commit (it might be that there were no changes,
        # though write_version should always change something)
        print(f'!!! Failed to commit: {e}')
        return False


def update_changelog_json(version: str, commits: list[str], dry_run: bool = False,
                          xlbook_changes: list[str] | None = None) -> Path:
    cl_path = Path('changelog.json')
    data = {}
    if cl_path.exists():
        try:
            import json
            data = json.loads(cl_path.read_text(encoding='utf-8'))
        except Exception:
            data = {}

    # Automatische xlbook-Submodul-Zeiger-Commits gehören nicht in die
    # ATLogger-Änderungsliste – defensiv herausfiltern.
    main_commits, _ = split_xlbook_commits(commits)

    # Änderungsliste zusammenbauen: zuerst die ATLogger-Commits, danach ein
    # eigener xlbook-Abschnitt (nur, wenn sich das xlbook-Submodul geändert hat).
    entries = list(main_commits)
    if xlbook_changes:
        entries.append(XLBOOK_SECTION_HEADER)
        entries.extend(xlbook_changes)

    # Only add if there are entries or version is new
    if entries or version not in data:
        data[version] = entries

    # Sort keys descending by version (rough sort, should be enough for simple versioning)
    import json
    sorted_keys = sorted(data.keys(), key=lambda v: [int(x) for x in v.split('.')], reverse=True)
    sorted_data = {k: data[k] for k in sorted_keys}

    print(f'>>> Updating {cl_path} for version {version}')
    if not dry_run:
        cl_path.write_text(json.dumps(sorted_data, indent=2, ensure_ascii=False), encoding='utf-8')

    return cl_path


def read_init() -> tuple[str, str, str]:
    """Return (version, app_name, uri) from src/atl/__init__.py."""
    text = INIT_FILE.read_text(encoding='utf-8')
    return (
        _match(VERSION_RE, text, '__version__'),
        _match(APP_RE, text, '__app__'),
        _match(URI_RE, text, '__uri__'),
    )


def read_version() -> str:
    return read_init()[0]


def bump(version: str, part: str) -> str:
    parts = version.split('.')
    if len(parts) != 3:
        raise ValueError(f'Expected MAJOR.MINOR.PATCH, got: {version!r}')
    major, minor, patch = int(parts[0]), int(parts[1]), int(parts[2])
    if part == 'minor':
        minor += 1
        patch = 0
    elif part == 'major':
        major += 1
        minor = 0
        patch = 0
    else:  # patch
        patch += 1
    return f'{major}.{minor}.{patch}'


def write_version(new_version: str, channel: str = 'stable') -> None:
    text = INIT_FILE.read_text(encoding='utf-8')
    new_text = VERSION_RE.sub(f'__version__ = "{new_version}"', text)
    if CHANNEL_RE.search(new_text):
        new_text = CHANNEL_RE.sub(f"__channel__ = '{channel}'", new_text)
    else:
        new_text += f"\n__channel__ = '{channel}'  # 'stable' or 'beta'\n"
    INIT_FILE.write_text(new_text, encoding='utf-8')


def zip_bundle(version: str, name: str) -> Path:
    dist_dir = Path('dist')
    zip_base = dist_dir / f'{name}-{version}'
    print(f'>>> Zipping dist/{name} to {zip_base}.zip')
    zip_path_str = shutil.make_archive(str(zip_base), 'zip', root_dir=str(dist_dir), base_dir=name)
    return Path(zip_path_str)


def build_installer(version: str, channel: str = 'stable') -> None:
    _, name, base_url = read_init()
    output_dir = str(PROJECT_ROOT / 'dist')
    is_beta = channel == 'beta'
    setup_filename = f'{name}-{version}-beta-Setup' if is_beta else f'{name}-{version}-Setup'
    cmd = [
        ISCC,
        f'/O{output_dir}',
        f'/F{setup_filename}',
        f'/dMyAppName={name}',
        f'/dMyAppExeName={name}.exe',
        f'/dMyAppPublisher=Torsten Pieper & ALARM-TEC GmbH',
        f'/dMyAppVersion={version}',
        f'/dMyAppVersionNumbersOnly={version}',
        f'/dMyAppPath=Version {version}',
        f'/dMyAppURL={base_url}',
    ]
    if is_beta:
        cmd.append('/dMyAppVersionType=beta')
    cmd.append(str(SCRIPT_DIR / 'installer.iss'))
    print(f'>>> {ISCC} (Inno Setup)')
    run(cmd)


def build_frozen_app() -> None:
    current, name, _ = read_init()
    print(f'>>> Erstelle lokale Frozen-App für {name} {current} (ohne Versionsänderung)')
    run(['uv', 'run', '--extra', 'dev', 'pyinstaller', '--clean', '-y', str(SCRIPT_DIR / 'ATLogger.spec')])
    print(f'>>> Lokale Frozen-App erstellt: dist/{name}')


def run(
    cmd: list[str],
    cwd: Path | str | None = None,
    input_str: str | None = None,
    extra_env: dict[str, str] | None = None,
) -> None:
    print(f'>>> {" ".join(cmd)}')
    sys.stdout.flush()
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    env['PYTHONUNBUFFERED'] = '1'
    env['PYTHONIOENCODING'] = 'utf-8'

    # Capture output and stream it to sys.stdout to ensure it's captured by RedirectText in GUI
    # If input_str is provided, we use a PIPE for stdin.
    # Otherwise, we use None (inherit) for CLI interactivity.
    stdin_mode = subprocess.PIPE if input_str is not None else None

    # Using binary mode (no text=True) and no buffering (bufsize=0)
    # to avoid blocking on line endings or internal TextIOWrapper buffers
    # especially on Windows where prompts often don't have newlines.
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=stdin_mode,
        bufsize=0,
    )

    def stream_output():
        buffer = b""
        while True:
            # Low-level read for 1 byte (binary)
            chunk = proc.stdout.read(1)
            if not chunk:
                break

            # Decode for the GUI/CLI output
            try:
                text = chunk.decode('utf-8', errors='replace')
            except:
                text = '?'

            sys.stdout.write(text)
            sys.stdout.flush()

            buffer += chunk

            # Search for password or overwrite prompts in the buffer
            low_buf = buffer.lower()
            if (b"enter password" in low_buf and b":" in buffer[-5:]) or \
               (b"overwrite?" in low_buf and b"?" in buffer[-5:]):

                if b"overwrite?" in low_buf:
                    # Always say "yes" to overwrite if we already deleted the file
                    # but somehow it still asks, or for other files (patches).
                    response = b"y\n"
                elif input_str:
                    # Send the keystore password
                    response = (input_str + '\n').encode('utf-8')
                else:
                    # No password provided, send empty line (will likely fail later)
                    response = b"\n"

                if proc.stdin:
                    proc.stdin.write(response)
                    proc.stdin.flush()

                # Clear buffer to avoid repeated triggers for the same prompt
                buffer = b""

            # Reset buffer on newlines to keep it manageable
            if chunk == b'\n':
                buffer = b""

    # Monitor the process in a separate thread to keep output flowing
    # even if we are temporarily blocked or waiting for input.
    t = threading.Thread(target=stream_output, daemon=True)
    t.start()

    return_code = proc.wait()
    # Wait a bit for the thread to finish reading any remaining buffered output
    t.join(timeout=2.0)

    if return_code != 0:
        sys.exit(return_code)


def ftp_delete_setup_files(versions: list, host: str, user: str, password: str, setup_path: str,
                           app_name: str, channel: str = 'stable') -> None:
    """Löscht Setup-Dateien der angegebenen Versionen auf dem FTP-Server."""
    suffix = '-beta-Setup.exe' if channel == 'beta' else '-Setup.exe'
    with FTP(host) as ftp:
        ftp.login(user=user, passwd=password)
        for part in setup_path.strip('/').split('/'):
            if not part:
                continue
            try:
                ftp.cwd(part)
            except error_perm:
                print(f"Verzeichnis nicht gefunden: {part}")
                return
        for version in versions:
            filename = f'{app_name}-{version}{suffix}'
            try:
                ftp.delete(filename)
                print(f">>> Gelöscht auf Server: {filename}")
            except error_perm:
                print(f">>> Nicht gefunden auf Server (übersprungen): {filename}")


def ftp_upload_dir(local_dir: Path, host: str, user: str, password: str, remote_path: str) -> None:
    print(f'>>> Uploading {local_dir} to ftp://{user}@{host}{remote_path}')

    with FTP(host) as ftp:
        ftp.login(user, password)

        # In den Zielordner wechseln (ggf. erstellen)
        for part in remote_path.strip('/').split('/'):
            if not part:
                continue
            try:
                ftp.cwd(part)
            except error_perm:
                print(f"Erstelle Verzeichnis: {part}")
                ftp.mkd(part)
                ftp.cwd(part)

        def upload_recursive(local_path: Path):
            # Remote-Dateien im aktuellen Verzeichnis auflisten
            remote_items = {}
            try:
                # MLSD liefert Name und Fakten (Größe, Typ, etc.)
                for name, facts in ftp.mlsd():
                    remote_items[name] = facts
            except (error_perm, Exception):
                # Fallback: NLST liefert nur Namen
                try:
                    for name in ftp.nlst():
                        remote_items[name] = {}
                except (error_perm, Exception):
                    pass

            for item in local_path.iterdir():
                if item.name.startswith('.') and item.name != '.htaccess':
                    continue
                if item.is_dir():
                    if item.name not in remote_items:
                        try:
                            ftp.mkd(item.name)
                        except error_perm:
                            pass # Existiert wahrscheinlich schon
                    ftp.cwd(item.name)
                    upload_recursive(item)
                    ftp.cwd('..')
                else:
                    should_upload = True
                    local_size = item.stat().st_size

                    if item.name in remote_items:
                        facts = remote_items[item.name]
                        remote_size = -1
                        if 'size' in facts:
                            remote_size = int(facts['size'])
                        else:
                            # Fallback: Einzelne SIZE Abfrage
                            try:
                                remote_size = ftp.size(item.name)
                            except (error_perm, Exception):
                                pass

                        if remote_size == local_size and item.suffix.lower() != '.json':
                            # Bei JSON-Dateien (Metadaten) sind wir vorsichtig,
                            # da sich die Version/Zeitstempel ändern kann, ohne die Größe zu ändern.
                            should_upload = False

                    if should_upload:
                        print(f"  {item.name} ... ", end='', flush=True)
                        with open(item, 'rb') as f:
                            ftp.storbinary(f'STOR {item.name}', f)
                        print("OK")
                    else:
                        # Überspringen
                        pass

        upload_recursive(local_dir)


def patch_tufup(password: str | None) -> None:
    """Patch tufup.repo to avoid interactive prompts and handle passwords."""
    try:
        import tufup
        import tufup.repo
        import tarfile
        from securesystemslib.interface import import_ed25519_privatekey_from_file
        from securesystemslib.signer import SSlibSigner
        from securesystemslib.exceptions import CryptoError
        from tufup.common import TargetMeta
    except ImportError:
        print("WARNUNG: tufup oder securesystemslib nicht installiert. Patch übersprungen.")
        return

    # Check version
    current_tufup = getattr(tufup, '__version__', 'unbekannt')
    if current_tufup != PATCHED_TUFUP_VERSION:
        print(f"\n!!! HINWEIS: Der tufup-Patch in release.py wurde für Version {PATCHED_TUFUP_VERSION} erstellt.")
        print(f"!!! Installiert ist Version {current_tufup}. Der Patch funktioniert möglicherweise nicht mehr korrekt.\n")

    # 1. Patch Roles.sign_role to use provided password
    def patched_sign_role(self, role_name, private_key_path):
        # Wenn password ein leerer String ist, behandle es wie None (für securesystemslib)
        active_password = password if password else None

        try:
            # Versuche mit Passwort (falls gesetzt), prompt=False
            ssl_key = import_ed25519_privatekey_from_file(
                filepath=str(private_key_path), prompt=False, password=active_password
            )
        except (CryptoError, Exception, ValueError):
            # Fallback 1: Falls Passwort falsch war oder Datei unverschlüsselt (ValueError)
            # Versuche es ohne Passwort, falls wir es gerade mit einem Passwort versucht hatten
            if active_password is not None:
                try:
                    ssl_key = import_ed25519_privatekey_from_file(
                        filepath=str(private_key_path), prompt=False, password=None
                    )
                except (CryptoError, Exception):
                    # Wenn das auch nicht geht, weiter zum interaktiven Fallback
                    pass
                else:
                    # Erfolg ohne Passwort
                    signer = SSlibSigner(ssl_key)
                    getattr(self, role_name).sign(signer, append=True)
                    return

            # Fallback 2: Interaktiv (nur wenn Terminal vorhanden)
            if sys.stdin.isatty():
                ssl_key = import_ed25519_privatekey_from_file(
                    filepath=str(private_key_path), prompt=True
                )
            else:
                # In der GUI oder ohne Terminal haben wir keine Chance mehr
                raise
        signer = SSlibSigner(ssl_key)
        getattr(self, role_name).sign(signer, append=True)

    tufup.repo.Roles.sign_role = patched_sign_role

    # 2. Patch Base.__init__ to avoid directory creation prompt
    def patched_base_init(self, dir_path):
        if dir_path is None:
            dir_path = Path.cwd()
        self.dir_path = Path(dir_path)
        if not self.dir_path.exists():
            self.dir_path.mkdir(parents=True, exist_ok=True)
            print(f'Verzeichnis erstellt: {self.dir_path}')

    tufup.repo.Base.__init__ = patched_base_init

    # 3. Patch make_gztar_archive to avoid "Overwrite? [n]/y" prompt
    def patched_make_gztar(src_dir, dst_dir, app_name, version, tar_format=tarfile.PAX_FORMAT):
        src_dir = Path(src_dir)
        dst_dir = Path(dst_dir)
        archive_filename = TargetMeta.compose_filename(
            name=app_name, version=version, is_archive=True
        )
        archive_path = dst_dir / archive_filename
        # No input() here, just overwrite (it's what make_gztar_archive does after input)
        import tarfile as tar_mod
        with tar_mod.open(archive_path, mode='w:gz', format=tar_format) as tar:
            tar.add(name=src_dir, arcname='.', recursive=True, filter=None)
        return TargetMeta(target_path=archive_path)

    tufup.repo.make_gztar_archive = patched_make_gztar


def get_repo_dir_name(repo_root: Path) -> str:
    """Ermittelt den Namen des Repo-Verzeichnisses aus der .tufup-repo-config.

    Fällt auf 'tufup-repo' zurück, falls keine Konfiguration gefunden wird.
    """
    config_path = repo_root / '.tufup-repo-config'
    if config_path.exists():
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            repo_dir = config.get('repo_dir')
            if repo_dir:
                return repo_dir
        except Exception:
            pass
    return 'tufup-repo'


def list_repo_versions(repo_root: Path, app_name: str) -> list[str]:
    """Listet alle Versionen im TUF-Repository auf (nur Archive, keine Patches)."""
    targets_dir = repo_root / get_repo_dir_name(repo_root) / 'targets'
    if not targets_dir.exists():
        return []
    versions = []
    for f in sorted(targets_dir.iterdir()):
        name = f.name
        # Nur Archive (*.tar.gz), keine Patches (*.patch)
        if name.startswith(app_name + '-') and name.endswith('.tar.gz'):
            # Version extrahieren: AppName-VERSION.tar.gz
            ver = name[len(app_name) + 1:-len('.tar.gz')]
            versions.append(ver)
    return versions


def remove_bundle_version(repo_root: Path, app_name: str, version: str,
                          keystore_path: Path, keystore_password: str | None = None) -> None:
    """Entfernt eine bestimmte Version (Archiv + Patch) aus dem lokalen TUF-Repository."""
    from tufup.repo import Repository
    patch_tufup(keystore_password)

    old_cwd = os.getcwd()
    os.chdir(repo_root)
    try:
        repository = Repository.from_config()
        if not repository:
            raise RuntimeError(f"Konnte TUF-Konfiguration in {repo_root} nicht laden.")

        targets_dir = repository.targets_dir
        archive_name = f"{app_name}-{version}.tar.gz"
        patch_name = f"{app_name}-{version}.patch"

        removed_any = False
        for fname in [archive_name, patch_name]:
            fpath = targets_dir / fname
            if fpath.exists():
                removed = repository.roles.remove_target(local_path=fpath)
                print(f">>> {'Entfernt' if removed else 'Nicht gefunden'}: {fname}")
                if removed:
                    removed_any = True
            else:
                print(f">>> Datei nicht gefunden (übersprungen): {fname}")

        if removed_any:
            repository.publish_changes(private_key_dirs=[keystore_path])
            print(f">>> TUF-Metadaten neu signiert und gespeichert.")
        else:
            print(f">>> Keine Dateien entfernt, publish_changes übersprungen.")
    finally:
        os.chdir(old_cwd)


class ReleaseTestError(Exception):
    def __init__(self, code: int):
        super().__init__(f"Tests fehlgeschlagen (Exit-Code {code}). Release wurde abgebrochen.")
        self.code = code


def _pytest_env(project_root: Path) -> dict[str, str]:
    src_path = str(project_root / 'src')
    pythonpath = os.environ.get('PYTHONPATH')
    if pythonpath:
        src_path = f'{src_path}{os.pathsep}{pythonpath}'
    return {'PYTHONPATH': src_path}


def run_release_tests() -> None:
    project_root = PROJECT_ROOT
    print(">>> Führe Tests vor dem Release aus ...")
    try:
        run([sys.executable, '-m', 'pytest', 'tests'], cwd=project_root, extra_env=_pytest_env(project_root))
    except SystemExit as e:
        if e.code == 0 or e.code is None:
            return
        raise ReleaseTestError(int(e.code)) from e
    print(">>> Tests erfolgreich abgeschlossen.")


def perform_release(part: str, dry_run: bool = False, tufup: bool = False, upload: bool = False,
                    keystore: str = '../ATLogger4-upd-repo/keystore', ftp_host: str = DEF_HOST,
                    ftp_user: str = DEF_USER, ftp_path: str = DEF_PATH,
                    ftp_setup_path: str = DEF_SETUP_PATH,
                    ftp_password: str = None,
                    keystore_password: str = None, overwrite: bool = False,
                    git_tag: bool = False, git_push_tag: bool = False, changelog: bool = False,
                    channel: str = 'stable', skip_tests: bool = True) -> None:
    current, name, _ = read_init()
    new = bump(current, part)
    print(f'Version: {current}  →  {new}')

    if dry_run:
        print('(dry-run, no changes made)')
        return

    if not skip_tests:
        run_release_tests()

    # Git info for changelog
    commits = []
    xlbook_changes = []
    if changelog:
        last_tag = get_git_tag()
        raw_commits = get_git_commits(last_tag)
        # xlbook-Submodul-Zeiger-Commits aus der ATLogger-Liste heraushalten und
        # stattdessen die echten xlbook-Änderungen als eigenen Abschnitt sammeln.
        commits, xlbook_markers = split_xlbook_commits(raw_commits)
        xlbook_changes = get_xlbook_changes(last_tag)
        print(f'>>> Found {len(commits)} commits since {last_tag or "beginning"}')
        if xlbook_markers:
            print(f'>>> {len(xlbook_markers)} xlbook-Submodul-Commit(s) aus der ATLogger-Liste ausgelassen')
        if xlbook_changes:
            print(f'>>> Found {len(xlbook_changes)} xlbook change(s) since {last_tag or "beginning"}')

    write_version(new, channel=channel)
    print(f'Updated __version__ and __channel__ in {INIT_FILE}')

    files_to_commit = [INIT_FILE]

    # Changelog
    if changelog:
        cl_file = update_changelog_json(new, commits, dry_run=dry_run, xlbook_changes=xlbook_changes)
        if cl_file and cl_file.exists():
            files_to_commit.append(cl_file)

    # Git Commit (must happen before tagging to include the changes in the tag)
    if git_tag or changelog:
        # If tests are explicitly skipped, also bypass local git hooks (pre-commit),
        # because they frequently run the same test suite.
        if not git_commit(new, files_to_commit, dry_run=dry_run, no_verify=skip_tests):
            # If commit fails, we might still want to continue with the build,
            # but we should probably not tag if git_tag was requested.
            git_tag = False

    # Git Tagging
    if git_tag:
        create_git_tag(new, dry_run=dry_run)
        if git_push_tag:
            push_git_commit(dry_run=dry_run)
            push_git_tags(dry_run=dry_run)

    # Build the bundle with PyInstaller
    run(['uv', 'run', '--extra', 'dev', 'pyinstaller', '--clean', '-y', str(SCRIPT_DIR / 'ATLogger.spec')])

    # version.txt ins Distributionsverzeichnis schreiben, damit die TrayApp
    # die installierte ATLogger-Version ermitteln kann (statt ihrer eigenen).
    version_txt = Path('dist') / name / 'version.txt'
    version_txt.write_text(new, encoding='utf-8')
    print(f'Wrote {version_txt}')

    # Create the zip archive requested by user
    zip_bundle(new, name)

    # Create the Inno Setup installer
    build_installer(new, channel=channel)

    # Optionally add to tufup
    if tufup:
        if keystore_password is None and sys.stdin.isatty():
            # Only ask if we're in a real terminal and don't have a password yet
            print("Das TUF-Repository erfordert möglicherweise ein Passwort zum Signieren.")
            keystore_password = getpass.getpass("Keystore-Passwort (leer lassen falls unverschlüsselt): ")

        keystore_path = Path(keystore).resolve()
        bundle_path = (Path('dist') / name).resolve()
        # The .tufup-repo-config is expected in the current working directory of tufup.
        # We assume it's in the parent directory of the keystore.
        repo_root = keystore_path.parent

        # Avoid "Overwrite? [n]/y" prompt by deleting existing archive if overwrite is True
        if overwrite:
            archive_name = f"{name}-{new}.tar.gz"
            archive_path = repo_root / get_repo_dir_name(repo_root) / "targets" / archive_name
            if archive_path.exists():
                print(f">>> Lösche existierendes Archiv {archive_name} zum Überschreiben...")
                archive_path.unlink()

        print(f'>>> Adding {new} to tufup repository in {repo_root} (direct call)')

        # Setup logging for tufup to use stdout (important for GUI visibility)
        tufup_logger = logging.getLogger('tufup')
        tufup_logger.setLevel(logging.INFO)
        if not tufup_logger.handlers:
            handler = logging.StreamHandler(sys.stdout)
            handler.setFormatter(logging.Formatter('%(message)s'))
            tufup_logger.addHandler(handler)

        old_cwd = os.getcwd()
        os.chdir(repo_root)
        try:
            from tufup.repo import Repository
            patch_tufup(keystore_password)

            repository = Repository.from_config()
            if not repository:
                raise RuntimeError(f"Konnte TUF-Konfiguration in {repo_root} nicht laden.")

            # 1. Add bundle
            # Note: repository.add_bundle already creates archive, creates patch, and adds targets
            repository.add_bundle(
                new_bundle_dir=bundle_path,
                new_version=new,
                skip_patch=False
            )

            # 2. Publish changes
            # This signs and saves metadata files
            repository.publish_changes(private_key_dirs=[keystore_path])

            print(">>> TUF update complete.")
        except Exception as e:
            print(f"FEHLER bei TUF-Update: {e}")
            import traceback
            traceback.print_exc()
            # Restore CWD before exiting
            os.chdir(old_cwd)
            sys.exit(1)
        finally:
            os.chdir(old_cwd)

    # Optionally upload via FTP
    if upload:
        # 1. Repository upload
        repo_dir = repo_root / get_repo_dir_name(repo_root)
        if not repo_dir.exists():
            print(f"WARNUNG: Repository-Verzeichnis {repo_dir} nicht gefunden!")
        else:
            if not ftp_password:
                ftp_password = getpass.getpass(f"FTP-Passwort für {ftp_user}@{ftp_host}: ")
            ftp_upload_dir(repo_dir, ftp_host, ftp_user, ftp_password, ftp_path)

        # 2. Setup upload (requested by user)
        setup_suffix = '-beta-Setup.exe' if channel == 'beta' else '-Setup.exe'
        setup_file = Path('dist') / f'{name}-{new}{setup_suffix}'
        if setup_file.exists():
            print(f">>> Uploading setup {setup_file.name} to {ftp_host}:{ftp_setup_path}")
            if not ftp_password:
                ftp_password = getpass.getpass(f"FTP-Passwort für {ftp_user}@{ftp_host}: ")

            with FTP(ftp_host) as ftp:
                ftp.login(user=ftp_user, passwd=ftp_password)
                # Navigiere zum Pfad
                for part in ftp_setup_path.strip('/').split('/'):
                    if not part: continue
                    try:
                        ftp.cwd(part)
                    except error_perm:
                        print(f"Erstelle Verzeichnis: {part}")
                        ftp.mkd(part)
                        ftp.cwd(part)

                with setup_file.open('rb') as f:
                    ftp.storbinary(f"STOR {setup_file.name}", f)
                    print(f">>> Uploading {setup_file.name} done!")
        else:
            print(f"WARNUNG: Setup-Datei {setup_file} nicht gefunden, Upload übersprungen.")

        # 3. Changelog upload (always to ftp_setup_path = /v4/, so index.html can find it)
        cl_file = Path('changelog.json')
        if cl_file.exists():
            print(f">>> Uploading {cl_file} to {ftp_host}:{ftp_setup_path}")
            if not ftp_password:
                ftp_password = getpass.getpass(f"FTP-Passwort für {ftp_user}@{ftp_host}: ")

            with FTP(ftp_host) as ftp:
                ftp.login(user=ftp_user, passwd=ftp_password)
                # Navigiere zum Setup-Pfad (/v4/)
                for part in ftp_setup_path.strip('/').split('/'):
                    if not part: continue
                    try:
                        ftp.cwd(part)
                    except error_perm:
                        pass

                with cl_file.open('rb') as f:
                    ftp.storbinary(f"STOR {cl_file.name}", f)
                    print(f">>> Uploading {cl_file} done!")


def main() -> None:
    # Skript liegt in build-tools/, arbeitet aber immer relativ zur Projektwurzel.
    os.chdir(PROJECT_ROOT)
    parser = argparse.ArgumentParser(description='Release script for ATLogger.')
    parser.add_argument('part', choices=['patch', 'minor', 'major'], default='patch', nargs='?',
                        help='Which version part to bump (default: patch)')
    parser.add_argument('--dry-run', action='store_true', help='Show new version without making changes')
    parser.add_argument('--tufup', action='store_true', help='Add the new version to the tufup repository')
    parser.add_argument('--upload', action='store_true', help='Upload the tufup repository via FTP')
    parser.add_argument('--keystore', type=str, default='../ATLogger4-upd-repo/keystore',
                        help='Path to the tufup keystore (default: ../ATLogger4-upd-repo/keystore)')
    parser.add_argument('--ftp-host', type=str, default=DEF_HOST, help=f'FTP host (default: {DEF_HOST})')
    parser.add_argument('--ftp-user', type=str, default=DEF_USER, help=f'FTP user (default: {DEF_USER})')
    parser.add_argument('--ftp-path', type=str, default=DEF_PATH, help=f'FTP path for repo (default: {DEF_PATH})')
    parser.add_argument('--ftp-setup-path', type=str, default=DEF_SETUP_PATH, help=f'FTP path for setup (default: {DEF_SETUP_PATH})')
    parser.add_argument('--keystore-password', type=str, help='Password for the tufup keystore')
    parser.add_argument('--overwrite', action='store_true', help='Overwrite existing archive in tufup repository')
    parser.add_argument('--git-tag', action='store_true', help='Create a git tag for the new version')
    parser.add_argument('--changelog', action='store_true', help='Generate/Update changelog.json from git commits')
    parser.add_argument('--skip-tests', action='store_true', help='Überspringe pytest vor dem Release')
    parser.add_argument('--channel', type=str, choices=['stable', 'beta'], default='stable',
                        help='Release-Kanal: stable (Standard) oder beta')

    args = parser.parse_args()

    # Kanal-spezifische Defaults setzen, falls nicht explizit überschrieben
    keystore = args.keystore
    ftp_path = args.ftp_path
    if args.channel == 'beta':
        if keystore == '../ATLogger4-upd-repo/keystore':
            keystore = DEF_KEYSTORE_BETA
        if ftp_path == DEF_PATH:
            ftp_path = DEF_PATH_BETA
        print(f">>> Release-Kanal: BETA (Keystore: {keystore}, FTP-Pfad: {ftp_path})")
    else:
        print(f">>> Release-Kanal: STABLE (Keystore: {keystore}, FTP-Pfad: {ftp_path})")

    perform_release(
        part=args.part,
        dry_run=args.dry_run,
        tufup=args.tufup,
        upload=args.upload,
        keystore=keystore,
        ftp_host=args.ftp_host,
        ftp_user=args.ftp_user,
        ftp_path=ftp_path,
        ftp_setup_path=args.ftp_setup_path,
        keystore_password=args.keystore_password,
        overwrite=args.overwrite,
        channel=args.channel,
        git_tag=args.git_tag,
        changelog=args.changelog,
        skip_tests=args.skip_tests
    )


if __name__ == '__main__':
    main()
