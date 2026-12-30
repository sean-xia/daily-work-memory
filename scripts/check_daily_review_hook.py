import json
import os
import sys
from datetime import datetime
from pathlib import Path

MEMORY_DIR = Path(os.environ.get("DAILY_MEMORY_DIR", str(Path.home() / ".gemini" / "memory")))
DAILY_DIR = MEMORY_DIR / "daily"
STATE_FILE = MEMORY_DIR / ".last_hook_notify"
EXTRACT_SCRIPT = MEMORY_DIR / "scripts" / "extract_recent_sessions.py"


def main():
    try:
        raw = sys.stdin.read()
        _ = json.loads(raw) if raw.strip() else {}
    except Exception:
        pass

    today = datetime.now().astimezone().strftime("%Y-%m-%d")
    daily_file = DAILY_DIR / f"{today}.md"

    if daily_file.exists():
        print(json.dumps({}))
        return

    try:
        if STATE_FILE.exists() and STATE_FILE.read_text(encoding="utf-8").strip() == today:
            print(json.dumps({}))
            return
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(today, encoding="utf-8")
    except Exception:
        pass

    python_bin = sys.executable or "python"
    msg = (
        f"[每日工作复盘自动检查] 检测到今天（{today}）尚未生成复盘日志 "
        f"(`{daily_file}`)。请在完成用户当前请求后，顺手运行 "
        f"`{python_bin} \"{EXTRACT_SCRIPT}\" --auto-since-last`，"
        f"将新增工作复盘写入 `{daily_file}` 并滚动更新 `{MEMORY_DIR / 'recent_work.md'}`"
        f"（控制在 3500 字节以内）。若无实质新增工作，简短记录并退出。"
    )

    out = {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": msg
                }
            }
        ]
    }
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
