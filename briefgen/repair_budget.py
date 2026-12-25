"""A durable content-repair budget shared by the brief and story workers."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3

LIMIT = 3
ENVIRONMENT_KEY = "BRIEFGEN_REPAIR_LEDGER"


def repair_limit():
    """A job can opt into a smaller budget, up to the shared ceiling."""
    limit = int(os.getenv("BRIEFGEN_REPAIR_LIMIT", str(LIMIT)))
    if not 0 <= limit <= LIMIT:
        raise ValueError(f"BRIEFGEN_REPAIR_LIMIT must be between 0 and {LIMIT}")
    return limit


def claim(ledger: Path, stage: str, operation: str, revision: int) -> int | None:
    """Return the stable ticket for a repair, or None if no ticket remains.

    The initial content attempt is free. A resumed operation reuses its
    ticket; only transition to a new content attempt consumes another one.
    """
    limit = repair_limit()
    with closing(sqlite3.connect(ledger, isolation_level=None, timeout=30)) as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS repairs (
                ticket INTEGER PRIMARY KEY,
                stage TEXT NOT NULL,
                operation TEXT NOT NULL,
                revision INTEGER NOT NULL,
                UNIQUE (stage, operation, revision)
            )
        """)
        row = connection.execute(
            "SELECT ticket FROM repairs WHERE stage = ? AND operation = ? AND revision = ?",
            (stage, operation, revision),
        ).fetchone()
        if row is None:
            used, = connection.execute("SELECT COUNT(*) FROM repairs").fetchone()
            if used < limit:
                cursor = connection.execute(
                    "INSERT INTO repairs (stage, operation, revision) VALUES (?, ?, ?)",
                    (stage, operation, revision),
                )
                row = (cursor.lastrowid,)
        connection.commit()
        return row[0] if row else None
