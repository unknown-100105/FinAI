import json
from pathlib import Path
from urllib.parse import urlsplit

import sqlite3

from rag.hybrid_retriever import HybridRetriever
from scripts import build_rag_index as index_builder

ROOT = Path(__file__).resolve().parents[1]
SEED_FILE = ROOT / "data" / "rag_seed_corpus.jsonl"
TRUSTED_REFERENCE_HOSTS = {
    "investor.sebi.gov.in",
    "www.rbi.org.in",
    "www.incometax.gov.in",
    "www.cibil.com",
    "irdai.gov.in",
    "bimabharosa.irdai.gov.in",
}


def _load_seed_records():
    return [
        json.loads(line)
        for line in SEED_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _seed_db(tmp_path, monkeypatch):
    db_path = tmp_path / "seed.db"
    monkeypatch.setattr(index_builder, "RAG_DIR", tmp_path / "rag")
    monkeypatch.setattr(index_builder, "DB_FILE", db_path)
    connection = index_builder.create_database()
    inserted = index_builder.insert_file(connection, SEED_FILE)
    index_builder.rebuild_fts(connection)
    connection.close()
    return db_path, inserted


def test_seed_corpus_has_unique_ids_and_required_fields():
    records = _load_seed_records()
    required = {"source", "document_id", "chunk_id", "title", "text", "url"}
    assert len(records) >= 20
    assert all(required <= record.keys() for record in records)
    assert len({record["document_id"] for record in records}) == len(records)
    assert all(record["text"].strip() for record in records)
    assert SEED_FILE in index_builder.INPUT_FILES


def test_seed_corpus_has_https_official_reference_links():
    records = _load_seed_records()
    assert all(record["source"].startswith("FinAI summary — ") for record in records)
    for record in records:
        parsed = urlsplit(record["url"])
        assert parsed.scheme == "https"
        assert parsed.hostname in TRUSTED_REFERENCE_HOSTS
        assert not parsed.username and not parsed.password


def test_seed_corpus_supports_lexical_rag_without_semantic_model(tmp_path, monkeypatch):
    records = _load_seed_records()
    db_path, inserted = _seed_db(tmp_path, monkeypatch)
    assert inserted == len(records)

    retriever = HybridRetriever(
        db_path=db_path,
        faiss_index_path=tmp_path / "missing.faiss",
        document_ids_path=tmp_path / "missing.npy",
        embedding_adapter=None,
    )

    results = retriever.retrieve("SIP recurring investment", top_k=3)

    assert results
    assert any("SIP" in result.title for result in results)
    assert all(result.retrieval_method == "lexical_rrf" for result in results)
    assert all(result.retrieval_warning for result in results)
    sip_result = next(result for result in results if "SIP" in result.title)
    assert sip_result.url.startswith("https://investor.sebi.gov.in/")
    assert "SEBI Investor official reference" in sip_result.source


def test_fts_rebuild_is_idempotent_and_tracks_content_updates(tmp_path, monkeypatch):
    db_path, inserted = _seed_db(tmp_path, monkeypatch)
    assert inserted == len(_load_seed_records())

    with sqlite3.connect(db_path) as connection:
        # Rebuilding twice must not duplicate rowids or fail on the existing index.
        index_builder.rebuild_fts(connection)
        index_builder.rebuild_fts(connection)
        assert connection.execute(
            "SELECT COUNT(*) FROM documents_fts WHERE documents_fts MATCH ?",
            ("rebuildsentinelterm",),
        ).fetchone()[0] == 0

        connection.execute(
            "UPDATE documents SET text = text || ' rebuildsentinelterm' WHERE document_id = ?",
            ("seed-sip",),
        )
        connection.commit()
        index_builder.rebuild_fts(connection)
        assert connection.execute(
            "SELECT COUNT(*) FROM documents_fts WHERE documents_fts MATCH ?",
            ("rebuildsentinelterm",),
        ).fetchone()[0] == 1

        connection.execute(
            "UPDATE documents SET text = replace(text, 'rebuildsentinelterm', '') WHERE document_id = ?",
            ("seed-sip",),
        )
        connection.commit()
        index_builder.rebuild_fts(connection)
        assert connection.execute(
            "SELECT COUNT(*) FROM documents_fts WHERE documents_fts MATCH ?",
            ("rebuildsentinelterm",),
        ).fetchone()[0] == 0
