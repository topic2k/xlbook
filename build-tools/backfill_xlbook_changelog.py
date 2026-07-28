# -*- coding: utf-8 -*-
"""backfill_xlbook_changelog.py — nachträgliche xlbook-Umstellung im Changelog.

Passt die letzten drei ATLogger-Versionen in ``changelog.json`` an die neue
xlbook-Logik an:

* Automatische "xlbook aktualisiert auf <hash>"-Commits werden aus der
  ATLogger-Änderungsliste entfernt.
* Wo sich das xlbook-Submodul (``libs/xlbook``) zwischen der Vorgänger- und der
  jeweiligen Version tatsächlich geändert hat, wird ein eigener
  xlbook-Abschnitt (``xlbook-Änderungen:`` + die einzelnen xlbook-Commits)
  angehängt.

Aufruf aus der Projektwurzel::

    python build-tools/backfill_xlbook_changelog.py            # anwenden
    python build-tools/backfill_xlbook_changelog.py --dry-run  # nur anzeigen
"""

import json
import os
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

import release  # noqa: E402

# Anzahl der jüngsten Versionen, die nachträglich umgestellt werden.
NUM_VERSIONS = 3


def _sorted_versions(data: dict) -> list[str]:
    return sorted(data.keys(), key=lambda v: [int(x) for x in v.split('.')], reverse=True)


def backfill(dry_run: bool = False) -> None:
    cl_path = Path('changelog.json')
    data = json.loads(cl_path.read_text(encoding='utf-8'))
    versions = _sorted_versions(data)

    for i, version in enumerate(versions[:NUM_VERSIONS]):
        entries = list(data.get(version, []))

        # 1. Bereits vorhandenen xlbook-Abschnitt abtrennen (idempotenz).
        if release.XLBOOK_SECTION_HEADER in entries:
            entries = entries[:entries.index(release.XLBOOK_SECTION_HEADER)]

        # 2. Automatische xlbook-Submodul-Zeiger-Commits herausfiltern.
        main_commits, xlbook_markers = release.split_xlbook_commits(entries)

        # 3. Echte xlbook-Änderungen aus der Git-Historie ermitteln.
        prev_version = versions[i + 1] if i + 1 < len(versions) else None
        since_ref = f'v{prev_version}' if prev_version else None
        xlbook_changes = release.get_xlbook_changes(since_ref, f'v{version}')

        new_entries = list(main_commits)
        if xlbook_changes:
            new_entries.append(release.XLBOOK_SECTION_HEADER)
            new_entries.extend(xlbook_changes)

        print(f'>>> {version}: {len(xlbook_markers)} xlbook-Marker entfernt, '
              f'{len(xlbook_changes)} xlbook-Änderung(en) ergänzt '
              f'(Bereich {since_ref or "?"}..v{version})')
        data[version] = new_entries

    sorted_data = {k: data[k] for k in _sorted_versions(data)}
    if dry_run:
        print(json.dumps(sorted_data, indent=2, ensure_ascii=False))
        return
    cl_path.write_text(json.dumps(sorted_data, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'>>> {cl_path} aktualisiert.')


if __name__ == '__main__':
    os.chdir(PROJECT_ROOT)
    backfill(dry_run='--dry-run' in sys.argv)
