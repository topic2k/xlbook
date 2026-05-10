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
SQL = """
SELECT PhysicalDevType
FROM tblDevices
WHERE PhysicalDevType IS NOT NULL
"""
console = Console()
error_console = Console(stderr=True)


# Entspricht der Klassifizierung in src\atl\components\importers\nf3000.py.
_MELDER_HINTS = (
    "optisch", "ion", "view", "thermo", "multi", "smt",
    "rauch", "waerme", "flame", "flamm",
)
_MODUL_HINTS = (
    "modul", "steuer", "aux", "ueb", "übw", "akustik",
    "dkm", "monitor", "eingang", "ausgang", "relais", "control",
)


def classify(physical_type: str) -> str:
    if not physical_type:
        return "Melder"
    text = physical_type.strip().lower()
    for hint in _MELDER_HINTS:
        if hint in text:
            return "Melder"
    for hint in _MODUL_HINTS:
        if hint in text:
            return "Modul"
    return "Melder"


def get_device_types(database: Path) -> set[str]:
    conn_str = f"DRIVER={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={database};"
    conn = pyodbc.connect(conn_str)
    cursor = conn.cursor()
    try:
        cursor.execute(SQL)
        result = set()
        for row in cursor.fetchall():
            physical_type = str(row[0] or "").strip()
            if physical_type:
                result.add(physical_type)
        return result
    finally:
        cursor.close()
        conn.close()


def collect_device_types(files):
    types_by_category = {"Melder": set(), "Modul": set()}
    errors = []
    for database in files:
        try:
            device_types = get_device_types(database)
        except pyodbc.Error as exc:
            errors.append((database.name, str(exc)))
            continue
        for physical_type in device_types:
            types_by_category[classify(physical_type)].add(physical_type)
    return types_by_category, errors


def print_device_types(types_by_category):
    for category in ("Melder", "Modul"):
        table = Table(title=f"NF3000 {category}-Typen")
        table.add_column(category, style="cyan", no_wrap=True)
        for physical_type in sorted(types_by_category[category], key=str.casefold):
            table.add_row(physical_type)
        console.print(table)


def print_errors(errors):
    if not errors:
        return
    table = Table(title="Nicht auswertbare Dateien")
    table.add_column("Datei", style="cyan", no_wrap=True)
    table.add_column("Fehler", style="red")
    for filename, message in errors:
        table.add_row(filename, message)
    error_console.print(table)


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FOLDER
    if not folder.is_dir():
        error_console.print(f"Ordner nicht gefunden: {folder}", style="bold red")
        return 1

    files = sorted(path for path in folder.iterdir() if path.is_file())
    if not files:
        console.print(f"Keine Dateien gefunden: {folder}", style="yellow")
        return 0

    types_by_category, errors = collect_device_types(files)
    if any(types_by_category.values()):
        print_device_types(types_by_category)
    else:
        console.print("Keine Melder-/Modul-Typen gefunden.", style="yellow")
    print_errors(errors)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())