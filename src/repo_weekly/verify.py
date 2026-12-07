import re
from pathlib import Path

FILE_PATTERN = re.compile(r"[A-Za-z0-9_\-./]+\.[A-Za-z0-9]{1,6}")
CODE_EXTENSIONS = {
    "py", "js", "ts", "tsx", "jsx", "json", "yaml", "yml", "md", "html", "css",
    "sql", "sh", "ps1", "j2", "toml", "txt", "db", "sqlite3", "svg", "webp",
    "png", "jpg", "lock", "cfg", "ini", "vue", "wxml", "wxss", "bat", "env",
}


def _collect_texts(report: dict) -> list[str]:
    texts = []
    for repo in report.get("repositories") or []:
        texts.append(repo.get("summary") or "")
        for item in repo.get("highlights") or []:
            texts.append(str(item))
    for key in ("risks", "next_week"):
        for item in report.get(key) or []:
            texts.append(str(item))
    return texts


def verify_report(report: dict, known_files: set[str]) -> dict:
    joined = "\n".join(_collect_texts(report))
    mentions = set()
    for match in FILE_PATTERN.findall(joined):
        if match.startswith("http") or match.startswith("www."):
            continue
        name = Path(match).name
        if "." not in name:
            continue
        extension = name.rsplit(".", 1)[1].lower()
        if extension not in CODE_EXTENSIONS:
            continue
        mentions.add(name)

    known_basenames = {Path(f).name for f in known_files}
    unresolved = sorted(mention for mention in mentions if mention not in known_basenames)
    total = len(mentions)
    passed = total - len(unresolved)
    pass_rate = 1.0 if total == 0 else passed / total
    return {
        "mentioned": total,
        "unresolved": unresolved,
        "pass_rate": round(pass_rate, 4),
    }


def known_files_of(collect_result: dict) -> set[str]:
    files: set[str] = set()
    for item in collect_result["repositories"]:
        for commit in item["commits"]:
            for path in commit.get("files") or []:
                files.add(path)
    return files
