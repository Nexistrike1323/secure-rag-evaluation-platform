from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = PROJECT_ROOT / "var" / "platform.db"
REPORT_DIR = PROJECT_ROOT / "var" / "reports"
WEB_DIR = PROJECT_ROOT / "web"


@dataclass(frozen=True)
class Settings:
    db_path: Path = DEFAULT_DB_PATH
    report_dir: Path = REPORT_DIR
    web_dir: Path = WEB_DIR
    demo_actor: str = "demo-ai-security-analyst"
    code_version: str = "local-vertical-slice-0.1.0"


DEFAULT_SETTINGS = Settings()
