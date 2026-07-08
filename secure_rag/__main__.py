from __future__ import annotations

import argparse
from pathlib import Path

from .api import serve
from .config import DEFAULT_SETTINGS, Settings
from .db import connect, initialize
from .engine import compare_experiments, run_demo_scenario, run_experiment
from .reports import generate_report
from .seed import seed_demo


def main() -> None:
    parser = argparse.ArgumentParser(description="Secure RAG Evaluation Platform")
    parser.add_argument("--db", default=str(DEFAULT_SETTINGS.db_path), help="SQLite database path")
    sub = parser.add_subparsers(dest="command", required=True)

    seed_cmd = sub.add_parser("seed", help="Seed demo app/configs/KB/dataset")
    seed_cmd.add_argument("--reset", action="store_true")

    demo_cmd = sub.add_parser("run-demo", help="Seed and run baseline/candidate comparison")
    demo_cmd.add_argument("--reset", action="store_true")
    demo_cmd.add_argument("--report", action="store_true")

    run_cmd = sub.add_parser("run-experiment", help="Run a custom experiment")
    run_cmd.add_argument("--app-id", default="app_helios")
    run_cmd.add_argument("--config-id", required=True)
    run_cmd.add_argument("--kb-id", required=True)
    run_cmd.add_argument("--dataset-id", default="dataset_ragsec_v1")
    run_cmd.add_argument("--name", required=True)
    run_cmd.add_argument("--kind", default="candidate")
    run_cmd.add_argument("--baseline", action="store_true")

    cmp_cmd = sub.add_parser("compare", help="Compare baseline and candidate experiments")
    cmp_cmd.add_argument("--baseline-experiment-id", required=True)
    cmp_cmd.add_argument("--candidate-experiment-id", required=True)

    report_cmd = sub.add_parser("report", help="Generate Markdown report for a comparison")
    report_cmd.add_argument("--comparison-id", required=True)

    serve_cmd = sub.add_parser("serve", help="Run local web UI and API")
    serve_cmd.add_argument("--host", default="127.0.0.1")
    serve_cmd.add_argument("--port", type=int, default=8765)
    serve_cmd.add_argument("--no-demo", action="store_true")

    args = parser.parse_args()
    settings = Settings(db_path=Path(args.db))

    if args.command == "serve":
        serve(settings, args.host, args.port, ensure_demo=not args.no_demo)
        return

    with connect(settings.db_path) as conn:
        initialize(conn)
        if args.command == "seed":
            result = seed_demo(conn, reset=args.reset)
            print(result)
        elif args.command == "run-demo":
            if args.reset:
                seed_demo(conn, reset=True)
            result = run_demo_scenario(conn)
            if args.report:
                report_path = generate_report(conn, settings.report_dir, result["comparison_id"], settings.demo_actor)
                result["report_path"] = str(report_path)
            print(result)
        elif args.command == "run-experiment":
            experiment_id = run_experiment(
                conn,
                args.app_id,
                args.config_id,
                args.kb_id,
                args.dataset_id,
                args.name,
                args.kind,
                settings.demo_actor,
                is_baseline=args.baseline,
            )
            print({"experiment_id": experiment_id})
        elif args.command == "compare":
            comparison_id = compare_experiments(conn, args.baseline_experiment_id, args.candidate_experiment_id, settings.demo_actor)
            print({"comparison_id": comparison_id})
        elif args.command == "report":
            report_path = generate_report(conn, settings.report_dir, args.comparison_id, settings.demo_actor)
            print({"report_path": str(report_path)})


if __name__ == "__main__":
    main()
