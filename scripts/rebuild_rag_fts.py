"""Rebuild only the FTS5 index for an existing FinAI RAG database.

This operation leaves documents untouched. It is safe to run repeatedly and is
useful after manually importing or editing corpus rows.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = Path(os.environ.get("FINAI_RAG_DB_PATH", ROOT / "data" / "rag" / "finai_rag.db"))


def rebuild_fts_index(db_path: str | Path = DEFAULT_DB) -> int:
    """Rebuild the external-content FTS5 index and return document count."""
    path = Path(db_path)
    if not path.is_file():
        raise FileNotFoundError(f"RAG database not found: {path}")

    connection = sqlite3.connect(str(path), timeout=30)
    try:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
            )
        }
        missing = {"documents", "documents_fts"} - tables
        if missing:
            raise ValueError(
                "Database is missing required RAG table(s): "
                + ", ".join(sorted(missing))
            )

        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "INSERT INTO documents_fts(documents_fts) VALUES ('rebuild')"
        )
        count = int(connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0])
        connection.commit()
        return count
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Rebuild FinAI's FTS5 index without re-importing or deleting documents."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help=f"SQLite database path (default: {DEFAULT_DB})",
    )
    args = parser.parse_args()
    try:
        count = rebuild_fts_index(args.db)
    except (FileNotFoundError, ValueError, sqlite3.Error) as exc:
        parser.exit(2, f"ERROR: {exc}\n")
    print(f"FTS5 index rebuilt successfully. Documents indexed: {count}")
    print(f"Database: {args.db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
