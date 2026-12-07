# 多仓库周报工作流

把本机项目与 GitHub 仓库的开发动作（提交、PR、issue）汇总起来，由大模型归纳成一份周报：完成了什么、有什么风险、下周建议。一条命令生成，本地网页翻看历史，邮件送到邮箱，同时存档到 ima 知识库。

## 解决的问题

多个代码仓库的提交分散在本机与 GitHub，回顾一周做过什么全靠回忆；团队周报或周期复盘缺少真实依据。本工具用真实提交数据生成结构化周报，重复生成沿用已有结果，不重发邮件、不重复建笔记。

## 流水线

```mermaid
flowchart LR
    A[本机 git 仓库] --> C[提交去重合并]
    B[GitHub 提交/PR/issue] --> C
    C --> D[LLM 归纳周报]
    D --> E[文件名引用校验]
    E --> F[渲染 HTML 周报与历史页]
    F --> G[邮件推送]
    F --> H[ima 知识库存档]
    F --> I[浏览器查看]
```

## 目录结构

```
repo-weekly/
  pyproject.toml
  config/
    config.yaml            # 仓库清单、模型、采集参数、知识库名
    secrets.example.yaml   # 密钥模板，weekly init 自动生成 secrets.yaml
  src/repo_weekly/
    collect/               # 本机 git（GitPython）与 GitHub REST API 采集、合并去重
    summarize.py           # LLM 归纳为结构化周报
    verify.py              # 文件名引用校验
    render/                # Jinja2 渲染单周页与历史索引页
    store/                 # SQLite schema 与读写封装
    mail.py                # SMTP 邮件发送
    ima.py                 # ima 知识库存档
    weeks.py               # 自然周计算与时间窗口
    pipeline.py            # 编排一次完整生成
    cli.py                 # 命令行入口
  tests/
  data/                    # SQLite 数据库（运行生成）
  runs/                    # 周报 HTML（运行生成）
```

## 快速开始

```bash
# 1. 安装依赖
uv sync

# 2. 聚合本机已有配置（每日简报邮箱、TeamoRouter 密钥、ima 凭证、GitHub 凭据）
uv run weekly init

# 3. 生成上一完整自然周（周一至周日）的周报
uv run weekly run

# 指定周或时间段
uv run weekly run --week 2026-W49
uv run weekly run --since 2026-12-01 --until 2026-12-07

# 只生成本地网页，不推送
uv run weekly run --skip-mail --skip-ima

# 打开历史索引页；查看最近一次统计；测试邮件配置
uv run weekly open
uv run weekly report
uv run weekly send-test
```

`run` 完成后自动打开浏览器展示历史索引页；`--no-open` 关闭该行为。

## 配置

`config/config.yaml` 的 `repositories` 列出纳入周报的仓库，每项可带 `local_path`（本机路径）与 `github`（`owner/repo`），两者都可选但要至少有一个；`title` 为页面、邮件与 ima 笔记中展示的中文名，不填时用 `name`。`llm` 小节控制模型与每次归纳的提交条数上限；`ima.knowledge_base_name` 指定存档目标知识库。

`config/secrets.yaml` 存 LLM 密钥、邮箱授权码、ima 凭证与 GitHub 令牌，已被 gitignore。通常无需手工填写：`weekly init` 会从 TeamoRouter 会话、每日简报配置与本机 git 凭据自动聚合。GitHub 令牌留空时自动从本机 git 登录凭据读取。

## 关键设计

- **双来源合并**：同一仓库的提交按 SHA 去重；本机版本保留文件统计，GitHub 版本补充作者账号；只存在于远端的提交也保留。
- **单源失败隔离**：某个仓库或某个来源采集失败时记录提示并继续其余仓库；全部仓库都失败时直接报错退出。空仓库（GitHub 返回 409）视为没有数据。
- **自然周计算**：默认生成上一个完整自然周（周一至周日），时间窗口按本地时区折算为 UTC 传给 GitHub API。
- **归纳约束**：提示词限定只依据输入数据归纳，不编造；输出固定 JSON 结构（按仓库分组的完成项、风险项、下周建议）。
- **文件名引用校验**：从周报文本中提取疑似文件名（按代码扩展名白名单过滤，域名不会被误判为文件），与当周提交实际涉及的文件名比对，未命中的引用在页面上列出，通过率记入索引页。
- **幂等投递**：周报按周入库，重复生成覆盖更新当周内容；邮件与 ima 存档按周记录投递状态，已成功的不重复发送；`--force-mail` 可强制重发。
- **ima 存档**：周报转换成 Markdown 笔记，经 ima 开放接口建笔记并关联到指定知识库。

## 实测指标

2026-12-07 在 5 个仓库（daily-briefing、meeting-minutes、club-management、personal-website、repo-weekly）上实测，本机与 GitHub 双来源采集：

| 指标 | 数值 |
| --- | --- |
| 覆盖仓库数量 | 5（本机 + GitHub） |
| 2026-W49 提交数 | 4 |
| 2026-W50 提交数 | 5 |
| W49 运行 token 用量 | 1,486 + 2,755 |
| W50 运行 token 用量 | 1,944 + 2,495 |
| 文件名引用校验 | 33/33 通过（首测 run） |
| 端到端耗时（采集 → 归纳 → 渲染 → 入库） | 约 38 秒 |
| 首次全链路（含邮件与 ima 存档） | 约 1 分钟 |
| 重复生成 | 邮件不重发、笔记不重建（按周幂等） |

## 运行环境说明

- GitHub 令牌取自本机 git 登录凭据（`git credential fill`），不落盘；网络中断时 GitHub 单源采集失败，本机来源继续。
- 本机仓库用 GitPython 读取；尚未纳入 git 的目录会在采集提示中列出。
- 周报页与索引页为纯静态 HTML，存放在 `runs/`，无常驻服务进程。

## 测试

```bash
uv run pytest
```

覆盖自然周计算、提交合并去重、文件名引用校验、临时 git 仓库采集（含窗口外过滤）、SQLite 幂等写入与渲染。
