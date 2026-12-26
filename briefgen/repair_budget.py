"""A durable content-repair budget shared by the brief and story workers."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3

from .contracts import digest, read, save

LIMIT = 3
ENVIRONMENT_KEY = "BRIEFGEN_REPAIR_LEDGER"


def repair_limit():
    """A job can opt into a smaller budget, up to the shared ceiling."""
    try:
        limit = int(os.getenv("BRIEFGEN_REPAIR_LIMIT", str(LIMIT)))
    except ValueError:
        raise ValueError(f"BRIEFGEN_REPAIR_LIMIT must be between 0 and {LIMIT}") from None
    if not 0 <= limit <= LIMIT:
        raise ValueError(f"BRIEFGEN_REPAIR_LIMIT must be between 0 and {LIMIT}")
    return limit


def repair_settings(out, *, inherited=None):
    """Preserve a job's path on handoff and require the same configuration on resume."""
    pin = out / "repair-budget.json"
    pinned = pin.exists()
    default = read(pin) if pinned else inherited
    if (pinned or inherited is not None) and (
            not isinstance(default, dict) or type(default.get("limit")) is not int
            or not isinstance(default.get("ledger"), str)):
        raise ValueError("invalid shared repair budget")
    path = os.environ.get(ENVIRONMENT_KEY, default["ledger"] if default else out / "repair-ledger.sqlite3")
    if not path or Path(path).is_dir():
        raise ValueError(f"{ENVIRONMENT_KEY} must name a ledger file")
    settings = {"limit": repair_limit(), "ledger": str(Path(path).resolve())}
    if any(previous is not None and settings != previous for previous in (default, inherited)):
        raise ValueError("shared repair budget changed")
    return settings


def ticket_history(settings):
    """Fingerprint the ordered prefix so new tickets can be added but old ones cannot disappear."""
    ledger = Path(settings["ledger"])
    if not ledger.exists():
        return []
    try:
        with closing(sqlite3.connect(f"{ledger.as_uri()}?mode=ro", uri=True)) as connection:
            rows = connection.execute(
                "SELECT ticket,stage,operation,revision FROM repairs ORDER BY ticket").fetchall()
    except sqlite3.Error as error:
        raise ValueError("unreadable repair ledger") from error
    if len(rows) > LIMIT or any(row[0] != i for i, row in enumerate(rows, 1)):
        raise ValueError("inconsistent repair ledger")
    return [digest(row) for row in rows]


def verify_budget(settings, receipt, *, charges=()):
    """Check the saved prefix and each expected (ticket, stage, operation, revision)."""
    history = receipt.get("repair_history")
    if (receipt.get("repair_budget") != settings or not isinstance(history, list)
            or receipt.get("repaired") and not history or ticket_history(settings)[:len(history)] != history):
        raise ValueError("shared repair budget or prior tickets changed")
    previous = 0
    for charge in charges:
        ticket = charge[0]
        if (type(ticket) is not int or not previous < ticket <= len(history)
                or history[ticket - 1] != digest(charge)):
            raise ValueError("repair ticket does not match the recorded operation and revision")
        previous = ticket


def bind_budget(out, *, source=None, returning=False, ledger=None):
    """Bind a new web stage before selecting a model, including after interruption."""
    previous = None
    if source is not None:
        terminal = source / "terminal.json"
        receipt = read(terminal) if terminal.is_file() else {}
        if (source / "repair-budget.json").exists() or "repair_budget" in receipt:
            previous = repair_settings(source)
            if receipt:
                verify_budget(previous, receipt)
        elif returning or (source / "repair-ledger.sqlite3").exists():
            raise ValueError("no durable repair budget for the previous stage")
    if ledger is not None:
        specified = {"limit": repair_limit(), "ledger": str(Path(ledger).resolve())}
        if previous is not None and specified != previous:
            raise ValueError("shared repair budget changed")
        previous = specified
    settings = repair_settings(out, inherited=previous)
    ticket_history(settings)
    path = out / "repair-budget.json"
    if not path.exists():
        save(path, settings)
    return settings


def claim(ledger: Path, stage: str, operation: str, revision: int) -> int | None:
    """Return the stable ticket for a repair, or None if no ticket remains.

    The initial content attempt is free. A resumed operation reuses its
    ticket; only transition to a new content attempt consumes another one.
    """
    limit = repair_limit()
    with closing(sqlite3.connect(ledger, isolation_level=None, timeout=30)) as connection:
        connection.execute("BEGIN IMMEDIATE")
        # Even a caller without the original job receipt cannot raise a spent limit.
        connection.execute("CREATE TABLE IF NOT EXISTS policy (id INTEGER PRIMARY KEY, ceiling INTEGER NOT NULL)")
        connection.execute("INSERT INTO policy VALUES (1, ?) ON CONFLICT(id) DO UPDATE "
                           "SET ceiling = min(ceiling, excluded.ceiling)", (limit,))
        limit, = connection.execute("SELECT ceiling FROM policy WHERE id=1").fetchone()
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
