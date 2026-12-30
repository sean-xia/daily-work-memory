import argparse
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

DEFAULT_BRAIN_DIR = Path.home() / ".gemini" / "antigravity" / "brain"
DEFAULT_MEMORY_DIR = Path.home() / ".gemini" / "memory"

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
DATE_FILE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.md$")
REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)
CORRECTION_RE = re.compile(
    r"(不要|不能|不对|改成|改为|调整为|换成|记住|以后|禁忌|统一|别用|避免|删掉|去掉|隐去|"
    r"don't|do not|never|instead|remember|always avoid)",
    re.IGNORECASE,
)
PATH_RE = re.compile(r"(?:[A-Za-z]:\\[^\s\"'`<>|)\]]+|/(?:Users|home|var|opt|srv|data)/[^\s\"'`<>|)\]]+)")
GREETINGS = {"你好", "在吗", "hi", "hello", "hey"}


def local_tz():
    return datetime.now().astimezone().tzinfo


def parse_iso(ts: str, tz):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(tz)
    except Exception:
        return None


def find_latest_daily_date(daily_dir: Path, tz):
    if not daily_dir.exists():
        return None
    dates = []
    for p in daily_dir.iterdir():
        m = DATE_FILE_RE.match(p.name)
        if m:
            try:
                dates.append(datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=tz))
            except ValueError:
                pass
    return max(dates) if dates else None


def main():
    parser = argparse.ArgumentParser(description="Extract recent Antigravity session summaries.")
    parser.add_argument("--days", type=float, default=1.0, help="Lookback window in days (default: 1.0).")
    parser.add_argument("--auto-since-last", action="store_true", help="Look back from the latest daily log date.")
    parser.add_argument("--brain-dir", type=Path, default=DEFAULT_BRAIN_DIR, help="Path to brain/sessions directory.")
    parser.add_argument("--memory-dir", type=Path, default=DEFAULT_MEMORY_DIR, help="Path to memory directory.")
    parser.add_argument("--exclude-id", action="append", default=[], help="Session ID to exclude (repeatable).")
    parser.add_argument("--max-chars", type=int, default=450, help="Max characters for final reply preview.")
    args = parser.parse_args()

    tz = local_tz()
    now = datetime.now(tz)
    daily_dir = args.memory_dir / "daily"

    if args.auto_since_last:
        latest = find_latest_daily_date(daily_dir, tz)
        if latest:
            cutoff = min(latest - timedelta(days=0.5), now - timedelta(days=1.2))
            actual_days = max(1.0, (now - cutoff).total_seconds() / 86400.0)
        else:
            cutoff = now - timedelta(days=7)
            actual_days = 7.0
    else:
        cutoff = now - timedelta(days=args.days)
        actual_days = args.days

    exclude = set(args.exclude_id)
    sessions = []

    if not args.brain_dir.exists():
        print(f"未找到会话目录：{args.brain_dir}")
        return

    for entry in args.brain_dir.iterdir():
        if not entry.is_dir() or not UUID_RE.match(entry.name) or entry.name in exclude:
            continue
        transcript = entry / ".system_generated" / "logs" / "transcript.jsonl"
        if not transcript.exists():
            continue

        user_msgs = []
        correction_msgs = []
        mentioned_paths = []
        last_reply = ""
        first_ts = None
        last_ts = None
        media_count = 0

        try:
            with transcript.open("r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    ts = parse_iso(obj.get("created_at", ""), tz)
                    if ts:
                        if first_ts is None or ts < first_ts:
                            first_ts = ts
                        if last_ts is None or ts > last_ts:
                            last_ts = ts
                    t = obj.get("type")
                    if t == "USER_INPUT":
                        content = obj.get("content", "")
                        m = REQ_RE.search(content)
                        text = (m.group(1) if m else content).strip()
                        text = re.sub(r"\s+", " ", text)
                        if obj.get("media"):
                            media_count += len(obj["media"])
                        if text and text.lower() not in GREETINGS:
                            user_msgs.append(text[:300])
                            if CORRECTION_RE.search(text) and len(correction_msgs) < 5:
                                correction_msgs.append(text[:240])
                    elif t == "PLANNER_RESPONSE":
                        c = (obj.get("content") or "").strip()
                        if c:
                            last_reply = re.sub(r"\s+", " ", c)[: args.max_chars]
                            for pm in PATH_RE.findall(c):
                                if "antigravity" not in pm.lower() or "brain" not in pm.lower():
                                    if pm not in mentioned_paths:
                                        mentioned_paths.append(pm)
        except Exception:
            continue

        if not user_msgs or last_ts is None or last_ts < cutoff:
            continue

        joined_req = " ".join(user_msgs)
        if "执行每日工作复盘" in joined_req or "extract_recent_sessions.py" in joined_req:
            continue

        sessions.append({
            "id": entry.name,
            "start": first_ts.strftime("%Y-%m-%d %H:%M") if first_ts else "",
            "end": last_ts.strftime("%Y-%m-%d %H:%M"),
            "requests": user_msgs[:5],
            "corrections": correction_msgs,
            "paths": mentioned_paths[-5:],
            "total_requests": len(user_msgs),
            "media_count": media_count,
            "last_reply_preview": last_reply,
            "_sort_key": last_ts.timestamp(),
        })

    sessions.sort(key=lambda x: x["_sort_key"], reverse=True)
    for s in sessions:
        s.pop("_sort_key", None)

    print(f"# 近期会话摘要（回溯 {actual_days:.1f} 天，共 {len(sessions)} 个会话）\n")
    for idx, s in enumerate(sessions, 1):
        print(f"## 会话 {idx}（{s['end']} | ID: {s['id'][:8]}）")
        if s["media_count"]:
            print(f"- 附件数量：{s['media_count']}")
        print("- 用户诉求：")
        for r in s["requests"]:
            print(f"  - {r}")
        if s["total_requests"] > len(s["requests"]):
            print(f"  - （另有 {s['total_requests'] - len(s['requests'])} 条后续消息）")
        if s["corrections"]:
            print("- 关键纠正与禁忌：")
            for cm in s["corrections"]:
                print(f"  - {cm}")
        if s["paths"]:
            print(f"- 涉及路径：{', '.join(s['paths'])}")
        if s["last_reply_preview"]:
            print(f"- 最终结果预览：{s['last_reply_preview']}")
        print()


if __name__ == "__main__":
    main()
