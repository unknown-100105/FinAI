import sqlite3

import pytest

from scripts.rebuild_rag_fts import rebuild_fts_index


def _make_fts_db(path):
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY, text TEXT)")
        connection.execute(
            "CREATE VIRTUAL TABLE documents_fts USING fts5(text, content='documents', content_rowid='id')"
        )
        connection.execute("INSERT INTO documents(id, text) VALUES (1, 'alpha reindexable token')")
        connection.execute("INSERT INTO documents(id, text) VALUES (2, 'beta corpus entry')")
        connection.execute("INSERT INTO documents_fts(documents_fts) VALUES ('rebuild')")


def _match_count(path, term):
    with sqlite3.connect(path) as connection:
        return connection.execute(
            "SELECT COUNT(*) FROM documents_fts WHERE documents_fts MATCH ?", (term,)
        ).fetchone()[0]


def test_index_refresh_is_repeatable_and_does_not_modify_documents(tmp_path):
    db = tmp_path / "knowledge.db"
    _make_fts_db(db)

    assert rebuild_fts_index(db) == 2
    assert rebuild_fts_index(db) == 2
    assert _match_count(db, "alpha") == 1
    with sqlite3.connect(db) as connection:
        assert connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == 2


def test_index_refresh_tracks_content_edits_and_removes_stale_terms(tmp_path):
    db = tmp_path / "knowledge.db"
    _make_fts_db(db)
    assert _match_count(db, "alpha") == 1

    with sqlite3.connect(db) as connection:
        connection.execute("UPDATE documents SET text='gamma updated content' WHERE id=1")
        connection.commit()

    assert rebuild_fts_index(db) == 2
    assert _match_count(db, "alpha") == 0
    assert _match_count(db, "gamma") == 1


def test_index_refresh_rejects_missing_database(tmp_path):
    with pytest.raises(FileNotFoundError, match="RAG database not found"):
        rebuild_fts_index(tmp_path / "missing.db")


def test_index_refresh_rejects_database_without_required_tables(tmp_path):
    db = tmp_path / "wrong-schema.db"
    with sqlite3.connect(db) as connection:
        connection.execute("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)")

    with pytest.raises(ValueError, match="missing required RAG table"):
        rebuild_fts_index(db)
