import json
import logging
import webbrowser

import typer
import yaml

from repo_weekly.collect.github_api import load_github_token
from repo_weekly.config import load_settings
from repo_weekly.paths import BRIEFING_SECRETS, IMA_LOCAL_DIR, RUNS_DIR, SECRETS_YAML, TEAMO_SESSION
from repo_weekly.pipeline import report_latest, run_weekly

app = typer.Typer(help="多仓库周报工作流", no_args_is_help=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)


def _teamo_api_key() -> str:
    if not TEAMO_SESSION.exists():
        return ""
    data = json.loads(TEAMO_SESSION.read_text(encoding="utf-8"))
    return (data.get("account") or {}).get("apiKey") or ""


def _ima_local(name: str) -> str:
    path = IMA_LOCAL_DIR / name
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


@app.command()
def init() -> None:
    """从本机已有配置聚合密钥，写入 config/secrets.yaml，无需手工输入。"""
    existing = {}
    if SECRETS_YAML.exists():
        existing = yaml.safe_load(SECRETS_YAML.read_text(encoding="utf-8")) or {}

    briefing = {}
    if BRIEFING_SECRETS.exists():
        briefing = yaml.safe_load(BRIEFING_SECRETS.read_text(encoding="utf-8")) or {}

    sources: list[str] = []

    llm_api_key = (existing.get("llm") or {}).get("api_key") or _teamo_api_key()
    if llm_api_key:
        sources.append("LLM 密钥：来自 TeamoRouter 会话")

    smtp = dict(existing.get("smtp") or briefing.get("smtp") or {})
    mail_from = existing.get("mail_from") or briefing.get("mail_from") or smtp.get("user", "")
    mail_to = existing.get("mail_to") or briefing.get("mail_to") or smtp.get("user", "")
    if smtp:
        sources.append("邮箱配置：复用每日简报")

    ima = dict(existing.get("ima") or briefing.get("ima") or {})
    if not ima:
        client_id, api_key = _ima_local("client_id"), _ima_local("api_key")
        if client_id and api_key:
            ima = {"client_id": client_id, "api_key": api_key}
    if ima:
        sources.append("ima 凭证：已就绪")

    token = (existing.get("github") or {}).get("token")
    if not token:
        try:
            token = load_github_token({}) or ""
        except Exception:
            token = ""
    if token:
        sources.append("GitHub 访问：取自本机登录凭据")

    secrets = {
        "llm": {"api_key": llm_api_key},
        "smtp": smtp,
        "mail_from": mail_from,
        "mail_to": mail_to,
        "ima": ima,
        "github": {"token": token},
    }
    if not llm_api_key:
        raise typer.BadParameter("未找到 LLM 密钥：请确认 TeamoRouter 已登录")
    if not smtp:
        raise typer.BadParameter("未找到邮箱配置：请先在每日简报中完成邮箱设置")

    SECRETS_YAML.parent.mkdir(parents=True, exist_ok=True)
    SECRETS_YAML.write_text(
        yaml.safe_dump(secrets, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    typer.echo(f"已写入 {SECRETS_YAML}")
    for line in sources:
        typer.echo(f"  - {line}")
    if not token:
        typer.echo("  - 警告：未读取到 GitHub 凭据，GitHub 采集将失败", err=True)


@app.command("send-test")
def send_test() -> None:
    """用当前配置发送一封测试邮件。"""
    from repo_weekly.mail import send_email

    settings = load_settings()
    attempts = send_email(
        settings.secrets,
        "[开发周报] 配置测试",
        "<p>这是一封测试邮件，收到即表示 SMTP 配置可用。</p>",
    )
    typer.echo(f"测试邮件发送成功（尝试 {attempts} 次），收件人 {settings.secrets['mail_to']}")


@app.command()
def run(
    week: str = typer.Option(None, "--week", help="ISO 周编号，如 2026-W49；默认上一个完整自然周"),
    since: str = typer.Option(None, "--since", help="起始日期 YYYY-MM-DD（与 --until 成对）"),
    until: str = typer.Option(None, "--until", help="结束日期 YYYY-MM-DD（与 --since 成对）"),
    skip_mail: bool = typer.Option(False, "--skip-mail", help="跳过邮件推送"),
    skip_ima: bool = typer.Option(False, "--skip-ima", help="跳过 ima 存档"),
    no_open: bool = typer.Option(False, "--no-open", help="不自动打开浏览器"),
    force_mail: bool = typer.Option(False, "--force-mail", help="同一周重复发送邮件"),
) -> None:
    """生成周报：采集、归纳、渲染、邮件推送与 ima 存档。"""
    settings = load_settings()
    stats = run_weekly(
        settings,
        week=week,
        since=since,
        until=until,
        skip_mail=skip_mail,
        skip_ima=skip_ima,
        no_open=no_open,
        force_mail=force_mail,
    )
    typer.echo(json.dumps(stats, ensure_ascii=False, indent=2))


@app.command("open")
def open_index() -> None:
    """打开本地周报索引页。"""
    path = RUNS_DIR / "index.html"
    if not path.exists():
        raise typer.BadParameter("还没有周报，请先运行 weekly run")
    webbrowser.open(path.as_uri())
    typer.echo(f"已打开 {path}")


@app.command()
def report() -> None:
    """打印最近一次生成的周报统计。"""
    stats = report_latest()
    if not stats:
        typer.echo("暂无生成记录")
        return
    typer.echo(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    app()
