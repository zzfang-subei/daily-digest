"""
Flomo 数据拉取模块
使用 Benature/flomo 库读取笔记（需要从浏览器获取 Bearer token）
"""

import os
import re
from datetime import datetime, timedelta
from flomo import Flomo, Parser


def _get_client():
    token = os.getenv("FLOMO_TOKEN", "")
    if not token.startswith("Bearer"):
        token = f"Bearer {token}"
    return Flomo(token)


def strip_html(html_text):
    """简单去除 HTML 标签，保留纯文本。"""
    text = re.sub(r"<br\s*/?>", "\n", html_text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.strip()
    return text


def fetch_today():
    """拉取今日的 Flomo 笔记。"""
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
        client = _get_client()
        raw_memos = client.get_all_memos()
    except Exception as e:
        print(f"[Flomo] 拉取失败: {e}")
        print("[Flomo] 提示: token 可能已过期，请重新从浏览器获取")
        return []

    results = []
    for raw in raw_memos:
        p = Parser(raw)
        # Parser 的 created_at 可能是 datetime 或 string
        created = str(raw.get("created_at", ""))[:10]
        if created >= since_date_str:
            results.append({
                "content": p.text or strip_html(raw.get("content", "")),
                "tags": p.tags if p.tags else [],
                "created_at": created,
            })

    label = f"自{since_date_str}起" if since_date_str != datetime.now().strftime("%Y-%m-%d") else "今日"
    print(f"[Flomo] {label}共 {len(results)} 条笔记（总库 {len(raw_memos)} 条）")
    return results


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(".env")
    memos = fetch_today()
    if not memos:
        print("今天还没有 Flomo 笔记，尝试拉最近 3 天的...")
        memos = fetch_recent(days=3)
    for m in memos:
        tags = " ".join(f"#{t}" for t in m["tags"]) if m["tags"] else ""
        print(f"  [{m['created_at']}] {tags}")
        print(f"    {m['content'][:100]}")
        print()
