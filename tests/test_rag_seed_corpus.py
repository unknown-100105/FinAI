import json
import sqlite3
from pathlib import Path

from rag.hybrid_retriever import HybridRetriever

ROOT = Path(__file__).resolve().parents[1]
SEED_FILE = ROOT / "data" / "rag_seed_corpus.jsonl"


def _load_seed_records():
    return [
        json.loads(line)
        for line in SEED_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _seed_db(tmp_path, records):
    db_path = tmp_path / "seed.db"
    with sqlite3.connect(db_path) as con:
        con.execute("""
            CREATE TABLE documents (
                id INTEGER PRIMARY KEY,
                source TEXT,
                document_id TEXT,
                chunk_id TEXT,
                title TEXT,
                company TEXT,
                ticker TEXT,
                exchange TEXT,
                date TEXT,
                url TEXT,
                text TEXT,
                sentiment TEXT,
                summary TEXT
            )
        """)
        con.execute("""
            CREATE VIRTUAL TABLE documents_fts
            USING fts5(text, content='documents', content_rowid='id')
        """)
        con.executemany(
            """
            INSERT INTO documents(
                source, document_id, chunk_id, title, company, ticker, exchange,
                date, url, text, sentiment, summary
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    record["source"], record["document_id"], record["chunk_id"],
                    record["title"], record["company"], record["ticker"],
                    record["exchange"], record["date"], record["url"],
                    record["text"], record["sentiment"], record["summary"],
                )
                for record in records
            ],
        )
        con.execute("INSERT INTO documents_fts(rowid, text) SELECT id, text FROM documents")
    return db_path


def test_seed_corpus_has_unique_ids_and_required_fields():
    records = _load_seed_records()
    required = {"source", "document_id", "chunk_id", "title", "text"}
    assert len(records) >= 20
    assert all(required <= record.keys() for record in records)
    assert len({record["document_id"] for record in records}) == len(records)
    assert all(record["text"].strip() for record in records)


def test_seed_corpus_supports_lexical_rag_without_semantic_model(tmp_path):
    records = _load_seed_records()
    db_path = _seed_db(tmp_path, records)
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
