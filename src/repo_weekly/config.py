from pathlib import Path

import yaml

from repo_weekly.paths import CONFIG_YAML, SECRETS_YAML


def _load_yaml(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"配置文件不存在: {path}")
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


class Settings:
    def __init__(self, config: dict, secrets: dict) -> None:
        self.config = config
        self.secrets = secrets

    def section(self, name: str) -> dict:
        value = self.config.get(name)
        if value is None:
            raise KeyError(f"config.yaml 缺少小节: {name}")
        return value

    def secret(self, name: str) -> dict:
        value = self.secrets.get(name)
        if value is None:
            raise KeyError(f"secrets.yaml 缺少小节: {name}，请先运行 weekly init")
        return value

    def repositories(self) -> list[dict]:
        repos = self.section("repositories")
        for repo in repos:
            if not repo.get("name"):
                raise ValueError(f"仓库清单缺少 name: {repo}")
        return repos


def load_settings() -> Settings:
    config = _load_yaml(CONFIG_YAML)
    secrets = _load_yaml(SECRETS_YAML) if SECRETS_YAML.exists() else {}
    return Settings(config, secrets)
