"""
Get笔记数据拉取模块
使用 biji.com 内部 Web API 拉取笔记和录音内容
"""

import os
import re
import requests
from datetime import datetime, timedelta


API_BASE = "https://get-notes.luojilab.com/voicenotes"


_cached_token = None


def _get_token():
    """获取有效的 token，优先自动刷新。"""
    global _cached_token
    if _cached_token:
        return _cached_token

    env_token = os.getenv("GET_BIJI_TOKEN", "")
    if env_token and not env_token.startswith("Bearer"):
        env_token = f"Bearer {env_token}"

    try:
        from token_manager import get_fresh_token
        fresh = get_fresh_token(env_token)
        if fresh:
            _cached_token = fresh
            return fresh
    except ImportError:
        pass

    _cached_token = env_token
    return env_token


def _headers():
    token = _get_token()
    return {
        "Authorization": token,
        "Content-Type": "application/json",
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://www.biji.com",
        "Referer": "https://www.biji.com/",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    }


def get_notes(limit=20, since_id=""):
    """
    拉取笔记列表。
    返回 list[dict]，每个 dict 包含 title, content, tags, note_type, created_at 等。
    """
    resp = requests.get(
        f"{API_BASE}/web/notes",
        headers=_headers(),
        params={
            "limit": limit,
            "since_id": since_id,
            "sort": "create_desc",
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()

    items = data.get("c", {}).get("list", [])
    has_more = data.get("c", {}).get("has_more", False)

    results = []
    for item in items:
        tags = [t.get("name", "") for t in item.get("tags", [])]
        results.append({
            "id": item.get("note_id", ""),
            "title": item.get("title", ""),
            "content": item.get("content", ""),
            "note_type": item.get("note_type", ""),
            "tags": tags,
            "created_at": item.get("created_at", ""),
            "source": "Get笔记",
        })

    return results, has_more


def fetch_today():
    """拉取今日的 Get笔记 内容。"""
    today_str = datetime.now().strftime("%Y-%m-%d")
    return _fetch_since(today_str)


def fetch_recent(days=1):
    """拉取最近 N 天的笔记。"""
    cutoff = datetime.now() - timedelta(days=days)
    cutoff_str = cutoff.strftime("%Y-%m-%d")
    return _fetch_since(cutoff_str)


def _fetch_since(since_date_str):
    """拉取指定日期之后的笔记。"""
    try:
        all_notes, has_more = get_notes(limit=50)
    except Exception as e:
        print(f"[Get笔记] 拉取失败: {e}")
        print("[Get笔记] 提示: token 可能已过期，请运行 python3 token_manager.py --login 重新登录")
        return []

    results = []
    for note in all_notes:
        created = note.get("created_at", "")[:10]
        if created >= since_date_str:
            results.append(note)

    label = f"自{since_date_str}起" if since_date_str != datetime.now().strftime("%Y-%m-%d") else "今日"
    print(f"[Get笔记] {label}共 {len(results)} 条笔记（本次拉取 {len(all_notes)} 条）")
    return results


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(".env")
    results = fetch_today()
    if not results:
        print("今天没有 Get笔记，尝试拉最近 7 天的...")
        results = fetch_recent(days=7)
    for r in results:
        tags = " ".join(f"#{t}" for t in r["tags"]) if r["tags"] else ""
        print(f"  [{r['note_type']}] {r['title'][:40]} {tags}")
        print(f"    {r['content'][:100]}")
        print()
