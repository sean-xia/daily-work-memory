---
name: daily-work-memory
description: Build a cross-session rolling work memory with automatic daily review and startup check-on-launch hooks for Antigravity and other AI agents. Use when the user wants agents to remember recent work, file paths, corrections, and open tasks across new conversations and different working directories.
---

# 跨会话每日工作记忆

为 AI Agent 建立一套轻量的跨会话记忆闭环，避免每次开启新对话或切换工作目录时重复交代近期进度、文件路径与长期偏好。

## 核心结构

这套机制由三部分组成，全部使用纯文本 Markdown 和 Python 标准库，无第三方依赖。

1. **滚动记忆摘要**
   保存在 `~/.gemini/memory/recent_work.md`，控制在 3,500 字节以内，只保留最近 14 天的核心进展、关键产出路径、新踩的坑和未完成待办。通过在全局规则文件 `GEMINI.md`（或 `AGENTS.md` / `CLAUDE.md`）末尾引用它，确保任意时间、任意目录启动新会话都能自动加载。
2. **按日完整归档**
   保存在 `~/.gemini/memory/daily/YYYY-MM-DD.md`，存放每天的完整复盘记录，平时不默认注入上下文，需要回溯时按需查阅。
3. **启动检查加定时兜底**
   - 启动检查（`SessionStart` 钩子）：每次开启新会话时检查当天日志是否存在。当天已复盘则立即输出 `{}` 静默放行；当天未复盘则仅提醒一次，自动补齐自上次复盘以来的空档。
   - 定时兜底（可选自动化任务）：常开电脑可配置每天固定时间执行一次增量复盘。

## 部署步骤

### 准备目录并复制文件

创建以下本地目录：

- `~/.gemini/memory/daily`
- `~/.gemini/memory/scripts`

将本技能 `scripts/` 下的两个脚本复制到 `~/.gemini/memory/scripts/`：

- `extract_recent_sessions.py`
- `check_daily_review_hook.py`

将 `templates/recent_work.md` 复制到 `~/.gemini/memory/recent_work.md`。

### 挂载全局规则引用

在全局规则文件 `~/.gemini/GEMINI.md` 末尾添加以下引用（确保合并后总大小低于 24 KB）：

```markdown
## 跨会话近期工作记忆
- **详细按日复盘目录**：`~/.gemini/memory/daily/`（按需查阅，不默认加载）
- **滚动记忆（每次新会话自动加载）**：
@[近期工作记忆](/abs/path/to/.gemini/memory/recent_work.md)
```

在 Claude Code 或 Codex 中，可将 `recent_work.md` 软链接或引用进 `~/.claude/CLAUDE.md` 或 `~/.codex/AGENTS.md`，即可实现多工具共享同一份记忆。

### 配置启动检查钩子

参考 `templates/hooks.json`，将 `SessionStart` 钩子写入 `~/.gemini/config/hooks.json`，并将 `<PYTHON_CMD>` 与 `<SCRIPT_PATH>` 替换为本机绝对路径。

该钩子具有幂等性：当天已有 `daily/YYYY-MM-DD.md` 时毫秒级输出 `{}` 放行；当天未复盘且尚未提醒过时，向会话注入一条提示，待当前任务完成后顺手补跑复盘。

### 配置定时任务（可选）

若使用 Antigravity 且希望每天定时自动汇总，可参考 `templates/sidecar.json` 创建 `~/.gemini/config/sidecars/daily-work-review/sidecar.json`，并在仪表盘中手动启用。

## 执行复盘规范

当收到复盘指令或启动钩子提醒时，按以下顺序执行：

1. 运行增量提取脚本（自动从 `daily/` 最新日志日期向前回溯，支持断电或关机后自动补齐）：

   ```bash
   python extract_recent_sessions.py --auto-since-last
   ```

2. 若无实质新增工作会话，简短记录今日无新增并退出，不编造内容。
3. 若有新增工作，提炼四类信息：已完成事项、关键产出文件路径、用户新纠正的偏好与禁忌、未完成待办。
4. 将完整复盘写入 `~/.gemini/memory/daily/<YYYY-MM-DD>.md`。
5. 滚动更新 `~/.gemini/memory/recent_work.md`，新条目置于顶部，清理超过 14 天的旧进展，并将文件体积严格控制在 3,500 字节以内。
6. 若发现属于长期通用的规范或铁律，建议升格写入全局规则文件，避免 14 天后被滚动淘汰。

## 脚本参数说明

`extract_recent_sessions.py` 常用参数：

- `--auto-since-last`：自动检查 `daily/` 最新日期并补齐中间空档。
- `--days N`：指定回溯天数（默认 `1.0`）。
- `--brain-dir PATH`：自定义会话日志目录（默认 `~/.gemini/antigravity/brain`）。
- `--memory-dir PATH`：自定义记忆根目录（默认 `~/.gemini/memory`）。
- `--exclude-id ID`：排除指定会话 ID，可多次传入。
- `--max-chars N`：单条最终回复预览的最大字符数（默认 `450`）。
