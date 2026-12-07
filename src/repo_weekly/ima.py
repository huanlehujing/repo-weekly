import time

import httpx

IMA_BASE_URL = "https://ima.qq.com"
RETRIES = 3
BASE_BACKOFF = 2.0
MEDIA_TYPE_NOTE = 11


class ImaError(RuntimeError):
    pass


def load_ima_credentials(secrets: dict) -> tuple[str, str]:
    section = secrets.get("ima") or {}
    client_id = section.get("client_id")
    api_key = section.get("api_key")
    if not client_id or not api_key:
        raise KeyError("secrets.yaml 缺少 ima.client_id / ima.api_key，请运行 weekly init 补全")
    return client_id, api_key


class ImaClient:
    def __init__(
        self,
        client_id: str,
        api_key: str,
        *,
        base_url: str = IMA_BASE_URL,
        timeout: float = 60.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            headers={
                "ima-openapi-clientid": client_id,
                "ima-openapi-apikey": api_key,
                "Content-Type": "application/json",
            },
            timeout=timeout,
        )

    def close(self) -> None:
        self._client.close()

    def _post(self, path: str, body: dict) -> dict:
        url = f"{self._base_url}/{path}"
        last_error: Exception | None = None
        for attempt in range(1, RETRIES + 1):
            try:
                response = self._client.post(url, json=body)
                response.raise_for_status()
                payload = response.json()
                code = payload.get("code")
                if code not in (0, None):
                    raise ImaError(f"ima 接口错误 {code}: {payload.get('msg')}")
                return payload.get("data") or {}
            except (httpx.TransportError, httpx.HTTPStatusError) as error:
                last_error = error
                if attempt < RETRIES:
                    time.sleep(BASE_BACKOFF * attempt)
        raise ImaError(f"ima 请求失败 {path}: {last_error}")

    def list_addable_knowledge_bases(self) -> list[dict]:
        data = self._post(
            "openapi/wiki/v1/get_addable_knowledge_base_list", {"cursor": "", "limit": 50}
        )
        return data.get("addable_knowledge_base_list") or []

    def resolve_knowledge_base(self, name: str) -> str:
        matches = [info for info in self.list_addable_knowledge_bases() if info.get("name") == name]
        if not matches:
            raise ImaError(f"ima 中没有名称为「{name}」的可添加知识库")
        if len(matches) > 1:
            raise ImaError(f"ima 中有多个名称为「{name}」的知识库，无法确定目标")
        return matches[0]["id"]

    def create_note(self, content: str) -> str:
        data = self._post(
            "openapi/note/v1/import_doc", {"content_format": 1, "content": content}
        )
        note_id = data.get("note_id")
        if not note_id:
            raise ImaError(f"ima 建笔记未返回 note_id: {data}")
        return note_id

    def add_note_to_knowledge(self, knowledge_base_id: str, note_id: str, title: str) -> str:
        data = self._post(
            "openapi/wiki/v1/add_knowledge",
            {
                "media_type": MEDIA_TYPE_NOTE,
                "note_info": {"content_id": note_id},
                "title": title,
                "knowledge_base_id": knowledge_base_id,
            },
        )
        return data.get("media_id") or ""


def report_to_markdown(
    week_key: str,
    start_date: str,
    end_date: str,
    items: list[dict],
    risks: list[str],
    next_week: list[str],
) -> str:
    lines = [f"# 开发周报 {week_key}（{start_date} ~ {end_date}）", ""]
    for item in items:
        lines.append(f"## {item['name']}")
        lines.append("")
        lines.append(item.get("summary") or "")
        for highlight in item.get("highlights") or []:
            lines.append(f"- {highlight}")
        lines.append("")
    lines.append("## 风险与遗留")
    lines.append("")
    for risk in risks or ["无"]:
        lines.append(f"- {risk}")
    lines.append("")
    lines.append("## 下周建议")
    lines.append("")
    for suggestion in next_week or ["无"]:
        lines.append(f"- {suggestion}")
    return "\n".join(lines)


def archive_to_ima(secrets: dict, knowledge_base_name: str, title: str, markdown: str) -> str:
    client_id, api_key = load_ima_credentials(secrets)
    client = ImaClient(client_id, api_key)
    try:
        knowledge_base_id = client.resolve_knowledge_base(knowledge_base_name)
        note_id = client.create_note(markdown)
        media_id = client.add_note_to_knowledge(knowledge_base_id, note_id, title)
        return media_id
    finally:
        client.close()
