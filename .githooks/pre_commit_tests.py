# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def _env_with_src_pythonpath() -> dict[str, str]:
    env = os.environ.copy()
    src_path = str(Path(__file__).resolve().parents[1] / 'src')
    current_pythonpath = env.get('PYTHONPATH')
    if current_pythonpath:
        env['PYTHONPATH'] = src_path + os.pathsep + current_pythonpath
    else:
        env['PYTHONPATH'] = src_path
    return env


def main() -> int:
    print('>>> pre-commit: pytest tests')
    result = subprocess.run(
        [sys.executable, '-m', 'pytest', 'tests'],
        cwd=Path(__file__).resolve().parents[1],
        env=_env_with_src_pythonpath(),
    )
    if result.returncode != 0:
        print('!!! Tests fehlgeschlagen, Commit wird abgebrochen.', file=sys.stderr)
        return result.returncode
    print('>>> Tests erfolgreich.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())