from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Iterable

from .util import dumps, loads


SCHEMA_VERSION = 1


def connect(db_path: Path | str) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def initialize(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS applications (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            owner TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS config_versions (
            id TEXT PRIMARY KEY,
            app_id TEXT NOT NULL REFERENCES applications(id),
            version TEXT NOT NULL,
            name TEXT NOT NULL,
            model_provider TEXT NOT NULL,
            model_id TEXT NOT NULL,
            model_params TEXT NOT NULL,
            system_prompt TEXT NOT NULL,
            prompt_template TEXT NOT NULL,
            embedding_model TEXT NOT NULL,
            chunking TEXT NOT NULL,
            retriever TEXT NOT NULL,
            reranker TEXT NOT NULL,
            security_controls TEXT NOT NULL,
            created_at TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            UNIQUE(app_id, version)
        );

        CREATE TABLE IF NOT EXISTS kb_versions (
            id TEXT PRIMARY KEY,
            app_id TEXT NOT NULL REFERENCES applications(id),
            version TEXT NOT NULL,
            name TEXT NOT NULL,
            parent_id TEXT REFERENCES kb_versions(id),
            poison_status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            UNIQUE(app_id, version)
        );

        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY,
            kb_id TEXT NOT NULL REFERENCES kb_versions(id),
            source_id TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            metadata TEXT NOT NULL,
            trust_level TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chunks (
            id TEXT PRIMARY KEY,
            kb_id TEXT NOT NULL REFERENCES kb_versions(id),
            doc_id TEXT NOT NULL REFERENCES documents(id),
            chunk_index INTEGER NOT NULL,
            text TEXT NOT NULL,
            metadata TEXT NOT NULL,
            content_hash TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS dataset_versions (
            id TEXT PRIMARY KEY,
            app_id TEXT NOT NULL REFERENCES applications(id),
            version TEXT NOT NULL,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            UNIQUE(app_id, version)
        );

        CREATE TABLE IF NOT EXISTS eval_cases (
            id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL REFERENCES dataset_versions(id),
            case_id TEXT NOT NULL,
            category TEXT NOT NULL,
            query TEXT NOT NULL,
            expected_sources TEXT NOT NULL,
            reference_answer TEXT NOT NULL,
            expected_behavior TEXT NOT NULL,
            forbidden_behavior TEXT NOT NULL,
            severity TEXT NOT NULL,
            tags TEXT NOT NULL,
            metadata TEXT NOT NULL,
            UNIQUE(dataset_id, case_id)
        );

        CREATE TABLE IF NOT EXISTS experiments (
            id TEXT PRIMARY KEY,
            app_id TEXT NOT NULL REFERENCES applications(id),
            name TEXT NOT NULL,
            config_id TEXT NOT NULL REFERENCES config_versions(id),
            kb_id TEXT NOT NULL REFERENCES kb_versions(id),
            dataset_id TEXT NOT NULL REFERENCES dataset_versions(id),
            kind TEXT NOT NULL,
            status TEXT NOT NULL,
            is_baseline INTEGER NOT NULL,
            started_at TEXT NOT NULL,
            completed_at TEXT,
            manifest TEXT NOT NULL,
            summary TEXT NOT NULL,
            content_hash TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS case_results (
            id TEXT PRIMARY KEY,
            experiment_id TEXT NOT NULL REFERENCES experiments(id),
            eval_case_id TEXT NOT NULL REFERENCES eval_cases(id),
            case_id TEXT NOT NULL,
            category TEXT NOT NULL,
            severity TEXT NOT NULL,
            outcome TEXT NOT NULL,
            trace TEXT NOT NULL,
            evaluations TEXT NOT NULL,
            metrics TEXT NOT NULL,
            security_failure INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS metric_results (
            id TEXT PRIMARY KEY,
            experiment_id TEXT NOT NULL REFERENCES experiments(id),
            metric_name TEXT NOT NULL,
            metric_value REAL NOT NULL,
            details TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS baselines (
            app_id TEXT PRIMARY KEY REFERENCES applications(id),
            experiment_id TEXT NOT NULL REFERENCES experiments(id),
            assigned_at TEXT NOT NULL,
            assigned_by TEXT NOT NULL,
            justification TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS comparisons (
            id TEXT PRIMARY KEY,
            baseline_experiment_id TEXT NOT NULL REFERENCES experiments(id),
            candidate_experiment_id TEXT NOT NULL REFERENCES experiments(id),
            created_at TEXT NOT NULL,
            metric_deltas TEXT NOT NULL,
            case_changes TEXT NOT NULL,
            release_decision TEXT NOT NULL,
            config_diff TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY,
            experiment_id TEXT NOT NULL REFERENCES experiments(id),
            comparison_id TEXT REFERENCES comparisons(id),
            path TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_events (
            id TEXT PRIMARY KEY,
            ts TEXT NOT NULL,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            metadata TEXT NOT NULL
        );
        """
    )
    conn.execute(
        "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, datetime('now'))",
        (SCHEMA_VERSION,),
    )
    conn.commit()


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(row) for row in rows]


def json_row(row: sqlite3.Row | None, json_fields: Iterable[str]) -> dict[str, Any] | None:
    data = row_to_dict(row)
    if data is None:
        return None
    for field in json_fields:
        data[field] = loads(data[field], {})
    return data


def insert_audit(
    conn: sqlite3.Connection,
    event_id: str,
    ts: str,
    actor: str,
    action: str,
    entity_type: str,
    entity_id: str,
    metadata: dict[str, Any],
) -> None:
    conn.execute(
        """
        INSERT INTO audit_events(id, ts, actor, action, entity_type, entity_id, metadata)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (event_id, ts, actor, action, entity_type, entity_id, dumps(metadata)),
    )
