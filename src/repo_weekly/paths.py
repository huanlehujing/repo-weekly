import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"
CONFIG_YAML = CONFIG_DIR / "config.yaml"
SECRETS_YAML = CONFIG_DIR / "secrets.yaml"
DATA_DIR = PROJECT_ROOT / "data"
RUNS_DIR = PROJECT_ROOT / "runs"
DB_PATH = DATA_DIR / "weekly.sqlite3"
TEMPLATES_DIR = PACKAGE_DIR / "render" / "templates"

TEAMO_SESSION = Path(os.environ.get("APPDATA", "")) / "com.teamolab.teamorouter" / "login-session.json"
IMA_LOCAL_DIR = Path.home() / ".config" / "ima"
BRIEFING_SECRETS = PROJECT_ROOT.parent / "daily-briefing" / "config" / "secrets.yaml"
