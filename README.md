# daily-work-memory

一套轻量、零依赖的跨会话工作记忆技能，用于帮助 AI Agent 在不同时间、不同工作目录启动新会话时，自动记住近期工作进展、关键文件路径、用户纠正过的偏好禁忌以及待办事项。

## 解决什么问题

常规 AI 会话彼此隔离，新开对话往往需要重新交代背景、口径和上次做到哪一步。本方案通过三层结构打通跨会话记忆：

- **全局滚动记忆**：精简保留最近 14 天核心要点，控制在 3.5 KB 以内，启动即注入。
- **按日复盘归档**：完整工作记录按日期落盘，平时不占上下文，需要时再查。
- **启动检查机制**：通过 `SessionStart` 钩子在打开新会话时检查当天是否已复盘，未复盘则自动提醒补齐，已复盘则静默放行，不怕断电或退出客户端。

## 目录结构

```text
daily-work-memory/
├── SKILL.md
├── README.md
├── LICENSE
├── scripts/
│   ├── extract_recent_sessions.py
│   └── check_daily_review_hook.py
└── templates/
    ├── recent_work.md
    ├── hooks.json
    └── sidecar.json
```

## 快速安装

可以通过 Skills CLI 安装，或直接将仓库克隆到你的技能目录：

```bash
git clone https://github.com/sean-xia/daily-work-memory.git ~/.agents/skills/daily-work-memory
```

随后让你的 Agent 读取 `SKILL.md` 并按步骤完成本地目录初始化、脚本复制、`hooks.json` 配置与全局规则挂载。

## 跨工具复用

脚本和模板仅依赖 Python 标准库与纯文本 Markdown。

- **Antigravity**：在 `~/.gemini/GEMINI.md` 引用 `recent_work.md`，并配置 `SessionStart` 钩子。
- **Claude Code**：在 `~/.claude/CLAUDE.md` 中引用同一份 `recent_work.md`。
- **Codex**：在 `~/.codex/AGENTS.md` 中引用同一份 `recent_work.md`。

多工具指向同一个 Markdown 记忆文件后，即可实现跨 Agent 上下文共享。

## 隐私说明

本仓库不包含任何个人日志、真实路径或私密配置，所有脚本默认仅读写你本机用户目录下的会话日志与记忆文件夹。

## 许可协议

MIT License
