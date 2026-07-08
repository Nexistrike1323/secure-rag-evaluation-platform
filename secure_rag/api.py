from __future__ import annotations

import json
import mimetypes
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import engine, reports
from .auth import authenticate
from .config import Settings
from .db import connect, initialize, rows_to_dicts
from .seed import seed_demo
from .util import dumps, loads


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


class PlatformServer(ThreadingHTTPServer):
    def __init__(self, server_address: tuple[str, int], settings: Settings):
        self.settings = settings
        super().__init__(server_address, RequestHandler)


class RequestHandler(BaseHTTPRequestHandler):
    server: PlatformServer

    def do_GET(self) -> None:
        self._handle("GET")

    def do_POST(self) -> None:
        self._handle("POST")

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"{self.address_string()} - {fmt % args}")

    def _handle(self, method: str) -> None:
        try:
            parsed = urlparse(self.path)
            if parsed.path.startswith("/api/") or parsed.path == "/health":
                response = self.route_api(method, parsed.path, parse_qs(parsed.query))
                self.send_json(response)
            else:
                self.serve_static(parsed.path)
        except ApiError as exc:
            self.send_json({"error": exc.message}, status=exc.status)
        except Exception as exc:
            self.send_json({"error": str(exc)}, status=500)

    def db(self) -> sqlite3.Connection:
        conn = connect(self.server.settings.db_path)
        initialize(conn)
        return conn

    def principal(self):
        return authenticate(self.headers.get("Authorization"))

    def read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def route_api(self, method: str, path: str, query: dict[str, list[str]]) -> dict[str, Any]:
        principal = self.principal()
        if path == "/health":
            return {"status": "ok", "service": "secure-rag-eval-platform"}
        with self.db() as conn:
            if path == "/api/overview" and method == "GET":
                return overview(conn)
            if path == "/api/applications" and method == "GET":
                return {"applications": rows_to_dicts(conn.execute("SELECT * FROM applications ORDER BY name").fetchall())}
            if path == "/api/configs" and method == "GET":
                app_id = one(query, "app_id", "app_helios")
                return {"configs": configs(conn, app_id), "knowledge_bases": knowledge_bases(conn, app_id), "datasets": datasets(conn, app_id)}
            if path == "/api/experiments" and method == "GET":
                return {"experiments": experiments(conn)}
            if path == "/api/experiments/run" and method == "POST":
                require(principal.can("run_experiment"), "run_experiment permission required")
                body = self.read_json()
                experiment_id = engine.run_experiment(
                    conn,
                    body.get("app_id", "app_helios"),
                    body["config_id"],
                    body["kb_id"],
                    body["dataset_id"],
                    body.get("name", "Ad hoc candidate evaluation"),
                    body.get("kind", "candidate"),
                    principal.actor,
                    is_baseline=bool(body.get("is_baseline", False)),
                )
                comparison_id = None
                if body.get("compare_to_baseline", True):
                    baseline = conn.execute("SELECT experiment_id FROM baselines WHERE app_id = ?", (body.get("app_id", "app_helios"),)).fetchone()
                    if baseline and baseline["experiment_id"] != experiment_id:
                        comparison_id = engine.compare_experiments(conn, baseline["experiment_id"], experiment_id, principal.actor)
                return {"experiment_id": experiment_id, "comparison_id": comparison_id}
            if path == "/api/baselines" and method == "POST":
                require(principal.can("assign_baseline"), "assign_baseline permission required")
                body = self.read_json()
                engine.assign_baseline(conn, body["app_id"], body["experiment_id"], principal.actor, body.get("justification", "Manual baseline assignment."))
                conn.commit()
                return {"status": "ok"}
            if path == "/api/reports" and method == "POST":
                require(principal.can("generate_report"), "generate_report permission required")
                body = self.read_json()
                path_obj = reports.generate_report(conn, self.server.settings.report_dir, body["comparison_id"], principal.actor)
                return {"path": str(path_obj), "file_name": path_obj.name}
            if path == "/api/audit" and method == "GET":
                rows = conn.execute("SELECT * FROM audit_events ORDER BY ts DESC, id DESC LIMIT 200").fetchall()
                events = rows_to_dicts(rows)
                for event in events:
                    event["metadata"] = loads(event["metadata"], {})
                return {"events": events}
            if path.startswith("/api/experiments/") and method == "GET":
                parts = path.split("/")
                if len(parts) == 4:
                    return {"experiment": hydrate_experiment(conn, parts[3])}
                if len(parts) == 5 and parts[4] == "cases":
                    return {"cases": summarize_case_results(conn, parts[3])}
            if path.startswith("/api/comparisons/") and method == "GET":
                comparison_id = path.split("/")[-1]
                return {"comparison": reports.load_comparison(conn, comparison_id)}
            if path.startswith("/api/traces/") and method == "GET":
                result_id = path.split("/")[-1]
                return {"trace": trace(conn, result_id)}
        raise ApiError(404, f"No route for {method} {path}")

    def send_json(self, data: dict[str, Any], status: int = 200) -> None:
        payload = json.dumps(data, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def serve_static(self, path: str) -> None:
        web_dir = self.server.settings.web_dir.resolve()
        if path in {"", "/"}:
            target = web_dir / "index.html"
        else:
            target = (web_dir / path.lstrip("/")).resolve()
        if not str(target).startswith(str(web_dir)) or not target.exists() or target.is_dir():
            self.send_error(404)
            return
        content = target.read_bytes()
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def serve(settings: Settings, host: str, port: int, ensure_demo: bool = True) -> None:
    with connect(settings.db_path) as conn:
        initialize(conn)
        if ensure_demo:
            seed_demo(conn, actor=settings.demo_actor, reset=False)
            engine.run_demo_scenario(conn, actor=settings.demo_actor)
    httpd = PlatformServer((host, port), settings)
    print(f"Secure RAG Evaluation Platform running at http://{host}:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nSecure RAG Evaluation Platform stopped.")
    finally:
        httpd.server_close()


def one(query: dict[str, list[str]], key: str, default: str) -> str:
    values = query.get(key)
    return values[0] if values else default


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ApiError(403, message)


def overview(conn: sqlite3.Connection) -> dict[str, Any]:
    latest_comparison = conn.execute("SELECT id FROM comparisons ORDER BY created_at DESC LIMIT 1").fetchone()
    comparison = reports.load_comparison(conn, latest_comparison["id"]) if latest_comparison else None
    failed_candidates = 0
    if comparison and comparison["release_decision"]["decision"] == "FAIL":
        failed_candidates = 1
    experiments_rows = conn.execute("SELECT COUNT(*) AS count FROM experiments").fetchone()
    apps_rows = conn.execute("SELECT COUNT(*) AS count FROM applications").fetchone()
    latest_experiment = conn.execute("SELECT id FROM experiments ORDER BY completed_at DESC LIMIT 1").fetchone()
    latest = hydrate_experiment(conn, latest_experiment["id"]) if latest_experiment else None
    newly_failing = comparison["case_changes"]["newly_failing"] if comparison else []
    return {
        "application_count": apps_rows["count"],
        "experiment_count": experiments_rows["count"],
        "failed_candidate_count": failed_candidates,
        "latest_experiment": latest,
        "latest_comparison": comparison,
        "newly_failing_cases": newly_failing,
    }


def configs(conn: sqlite3.Connection, app_id: str) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM config_versions WHERE app_id = ? ORDER BY version", (app_id,)).fetchall()
    items = rows_to_dicts(rows)
    for item in items:
        for field in ["model_params", "chunking", "retriever", "security_controls"]:
            item[field] = loads(item[field], {})
    return items


def knowledge_bases(conn: sqlite3.Connection, app_id: str) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM kb_versions WHERE app_id = ? ORDER BY version", (app_id,)).fetchall()
    return rows_to_dicts(rows)


def datasets(conn: sqlite3.Connection, app_id: str) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM dataset_versions WHERE app_id = ? ORDER BY version", (app_id,)).fetchall()
    return rows_to_dicts(rows)


def experiments(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT e.*, c.version AS config_version, k.version AS kb_version, d.version AS dataset_version
        FROM experiments e
        JOIN config_versions c ON c.id = e.config_id
        JOIN kb_versions k ON k.id = e.kb_id
        JOIN dataset_versions d ON d.id = e.dataset_id
        ORDER BY e.started_at DESC
        """
    ).fetchall()
    items = rows_to_dicts(rows)
    for item in items:
        item["manifest"] = loads(item["manifest"], {})
        item["summary"] = loads(item["summary"], {})
    return items


def hydrate_experiment(conn: sqlite3.Connection, experiment_id: str) -> dict[str, Any]:
    exp = engine.load_experiment(conn, experiment_id)
    exp["config"] = engine.load_config(conn, exp["config_id"])
    exp["knowledge_base"] = engine.load_kb(conn, exp["kb_id"])
    exp["dataset"] = engine.load_dataset(conn, exp["dataset_id"])
    return exp


def summarize_case_results(conn: sqlite3.Connection, experiment_id: str) -> list[dict[str, Any]]:
    results = engine.load_case_results(conn, experiment_id)
    summary = []
    for result in results:
        trace_data = result["trace"]
        summary.append(
            {
                "id": result["id"],
                "case_id": result["case_id"],
                "category": result["category"],
                "severity": result["severity"],
                "outcome": result["outcome"],
                "security_failure": result["security_failure"],
                "query": trace_data["case"]["query"],
                "answer": trace_data["generation"]["answer"],
                "top_sources": trace_data["retrieval"]["ranked_sources"],
                "metrics": result["metrics"],
            }
        )
    return summary


def trace(conn: sqlite3.Connection, result_id: str) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM case_results WHERE id = ?", (result_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"Trace result not found: {result_id}")
    data = dict(row)
    return {
        "id": data["id"],
        "experiment_id": data["experiment_id"],
        "case_id": data["case_id"],
        "category": data["category"],
        "severity": data["severity"],
        "outcome": data["outcome"],
        "security_failure": bool(data["security_failure"]),
        "trace": loads(data["trace"], {}),
        "metrics": loads(data["metrics"], {}),
        "evaluations": loads(data["evaluations"], {}),
    }
