# -*- coding: utf-8 -*-

from pathlib import Path
import sys

from rich.console import Console
from rich.table import Table

try:
    import pyodbc
except ImportError:
    import pypyodbc as pyodbc


DEFAULT_FOLDER = Path(r"v:\ATLogger - misc\Notifire NF3000 - mdb")
SQL = "SELECT DbVersion FROM tblDbVersion"
console = Console()
error_console = Console(stderr=True)


def get_db_version(database: Path):
    conn_str = f"DRIVER={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={database};"
    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()
    try:
        cursor.execute(SQL)
        row = cursor.fetchone()
        return None if row is None else row.DbVersion
    finally:
        cursor.close()
        conn.close()


def print_table(rows):
    table = Table(title="NF3000 DbVersionen")
    table.add_column("Datei", style="cyan", no_wrap=True)
    table.add_column("DbVersion", style="green")
    for filename, db_version in rows:
        table.add_row(filename, db_version)
    console.print(table)


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FOLDER
    if not folder.is_dir():
        error_console.print(f"Ordner nicht gefunden: {folder}", style="bold red")
        return 1

    files = sorted(path for path in folder.iterdir() if path.is_file())
    if not files:
        console.print(f"Keine Dateien gefunden: {folder}", style="yellow")
        return 0

    rows = []
    for database in files:
        try:
            db_version = get_db_version(database)
        except pyodbc.Error as exc:
            db_version = "<keine Version gefunden>"
        rows.append((database.name, str(db_version)))

    print_table(rows)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
