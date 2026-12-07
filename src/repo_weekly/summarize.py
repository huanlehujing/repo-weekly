import json

from openai import OpenAI

SYSTEM_PROMPT = """你是开发周报助手。输入是某位开发者一周内在多个代码仓库中的提交、PR 与 issue 数据。

请把这些数据归纳成一份中文周报，严格按下面的 JSON 结构输出：
{
  "repositories": [
    {
      "name": "仓库名",
      "summary": "这个仓库本周做了什么，一到两句话",
      "highlights": ["具体完成项，每条一句话"]
    }
  ],
  "risks": ["从提交内容中能看出的风险或遗留问题，如未完成的功能、频繁返工的模块；没有就给空数组"],
  "next_week": ["基于当前进展的下周建议，两到四条"]
}

要求：
- 只依据输入数据归纳，不得编造输入中不存在的工作内容
- 输出里每个仓库的 name 必须与输入中的仓库名完全一致，直接复制，不得改写
- highlights 要具体，包含关键模块名或功能名，可从提交信息与改动文件名中提取
- 提交信息里的技术名词保持原文（如 FunASR、Pydantic、cloudflared）
- 仓库顺序按输入顺序；只出现在输入里的仓库才能出现在输出里
"""


class LLMClient:
    def __init__(self, base_url: str, api_key: str, timeout: float = 120.0) -> None:
        self.client = OpenAI(base_url=base_url, api_key=api_key, timeout=timeout)

    def chat_json(self, model: str, system: str, user: str) -> tuple[dict, int, int]:
        response = self.client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or "{}"
        payload = _parse_json(content)
        usage = response.usage
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0
        return payload, prompt_tokens, completion_tokens


def _parse_json(content: str) -> dict:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    return json.loads(text)


def build_user_prompt(week_label: str, collect_result: dict) -> str:
    repos = []
    for item in collect_result["repositories"]:
        commits = []
        for commit in item["commits"]:
            lines = [f"- {commit.get('date') or ''} {commit.get('message', '')}"]
            if commit.get("file_count"):
                files = ", ".join(commit.get("files") or [])
                lines.append(f"  改动 {commit['file_count']} 个文件: {files}")
            commits.append("\n".join(lines))
        repos.append(
            {
                "repo": item.get("title") or item["repo"],
                "commits": commits,
                "pulls": item["pulls"],
                "issues": item["issues"],
            }
        )
    payload = {"周": week_label, "仓库": repos}
    return json.dumps(payload, ensure_ascii=False, indent=1)


def summarize(client: LLMClient, model: str, week_label: str, collect_result: dict) -> tuple[dict, int, int]:
    user = build_user_prompt(week_label, collect_result)
    return client.chat_json(model, SYSTEM_PROMPT, user)
