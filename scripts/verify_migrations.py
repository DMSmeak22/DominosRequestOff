"""Migrate a SQLite backup and assert pre-existing business data is unchanged."""

import hashlib
import os
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
source = ROOT / "db.sqlite3"
output = ROOT / ".artifacts" / "migration-check.sqlite3"
output.parent.mkdir(exist_ok=True)
if output.exists():
    raise SystemExit(
        "Verification copy already exists; choose a new output name before rerunning."
    )


# Fingerprint ordered business-table values for migration preservation checks.
# Inputs: connection: open SQLite connection; table: trusted table name; columns: trusted column names; table must have id.
# Output: Returns (row count, SHA-256 hex digest) from rows ordered by id; reads data without changing the table.
def digest(connection, table, columns):
    rows = connection.execute(
        f'SELECT {", ".join(chr(34) + c + chr(34) for c in columns)} FROM "{table}" ORDER BY id'
    ).fetchall()
    return len(rows), hashlib.sha256(repr(rows).encode()).hexdigest()


with sqlite3.connect(source) as original, sqlite3.connect(output) as copied:
    original.backup(copied)
    tables = [
        row[0]
        for row in original.execute("SELECT name FROM sqlite_master WHERE type='table'")
        if row[0].startswith("accounts_") or row[0] == "auth_user"
    ]
    baseline = {}
    for table in tables:
        columns = [row[1] for row in original.execute(f'PRAGMA table_info("{table}")')]
        baseline[table] = (columns, digest(original, table, columns))

os.environ["DJANGO_SETTINGS_MODULE"] = "configFiles.settings"
os.environ["DJANGO_DB_PATH"] = str(output)
import django

django.setup()
from django.core.management import call_command

call_command("migrate", interactive=False, verbosity=1)
with sqlite3.connect(output) as copied:
    for table, (columns, expected) in baseline.items():
        actual = digest(copied, table, columns)
        if actual != expected:
            raise SystemExit(f"Business data changed unexpectedly: {table}")
        print(f"Preserved {table}: {actual[0]} rows; original columns unchanged")
print(
    "Migration verification passed on disposable copy; working database was not modified."
)
