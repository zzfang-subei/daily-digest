"""
Obsidian 写入模块
将 AI 整理后的任务和笔记写入 Obsidian vault 的 markdown 文件
"""

import os
from datetime import datetime, timedelta
from pathlib import Path


def _vault_path():
    return Path(os.getenv("OBSIDIAN_VAULT_PATH", ""))


def _ensure_dir(filepath):
    filepath.parent.mkdir(parents=True, exist_ok=True)


def _write_with_replace(filepath, new_content, marker):
    """
    写入文件，同日重复运行时替换旧内容而非追加。
    用 marker（如标题行）定位旧内容的起始位置，替换到文件末尾。
    如果文件不存在或找不到 marker，则追加/创建。
    """
    if filepath.exists():
        existing = filepath.read_text(encoding="utf-8")
        marker_pos = existing.find(marker)
        if marker_pos >= 0:
            # 找到旧内容，替换从 marker 到文件末尾
            before = existing[:marker_pos].rstrip("\n")
            if before:
                final = before + "\n\n" + new_content
            else:
                final = new_content
            filepath.write_text(final, encoding="utf-8")
            return
        else:
            # 文件存在但没有 marker，追加
            with open(filepath, "a", encoding="utf-8") as f:
                f.write("\n\n" + new_content)
            return
    else:
        _ensure_dir(filepath)
        filepath.write_text(new_content, encoding="utf-8")


def write_tasks(tasks):
    """
    将任务写入 Obsidian 的任务文件。
    格式兼容 Obsidian Tasks 插件（emoji 格式）。
    """
    if not tasks:
        print("[Obsidian] 没有任务需要写入")
        return

    vault = _vault_path()
    if not vault.exists():
        print(f"[Obsidian] vault 路径不存在: {vault}")
        return

    today = datetime.now().strftime("%Y-%m-%d")
    tasks_file = vault / "Tasks" / f"{today}.md"
    _ensure_dir(tasks_file)

    priority_emoji = {
        "P0": "🔺",  # highest
        "P1": "⏫",  # high
        "P2": "🔼",  # medium
        "P3": "🔽",  # low
    }

    lines = []
    lines.append(f"## {today} AI 整理的待办\n")

    for task in tasks:
        emoji = priority_emoji.get(task.get("priority", "P2"), "🔼")
        title = task.get("title", "未命名任务")
        nature = task.get("nature", "")
        source = task.get("source", "")
        due = task.get("due_hint", "")

        # 构建 Obsidian Tasks 格式的任务行
        line = f"- [ ] {title} {emoji}"
        if due:
            line += f" 📅 {due}"
        line += f" ➕ {today}"

        # 性质和来源作为缩进子内容
        meta_parts = []
        if nature:
            meta_parts.append(nature)
        if source:
            meta_parts.append(f"来源: {source}")
        if meta_parts:
            line += f"\n\t- {' | '.join(meta_parts)}"

        lines.append(line)

    content = "\n".join(lines) + "\n"

    # 同日覆盖：如果文件已存在，替换当天 AI 生成的部分
    _write_with_replace(tasks_file, content, f"## {today} AI 整理的待办")

    print(f"[Obsidian] 已写入 {len(tasks)} 条任务到 {tasks_file}")


def write_daily_note(ai_result):
    """
    将 AI 整理的完整日报写入每日笔记。
    ai_result 格式：{"markdown": "完整 Markdown 日报", "tasks": [...], "get_count": N, "flomo_count": N}
    """
    vault = _vault_path()
    if not vault.exists():
        print(f"[Obsidian] vault 路径不存在: {vault}")
        return

    daily_dir = vault / os.getenv("OBSIDIAN_DAILY_DIR", "Daily")
    today = datetime.now().strftime("%Y-%m-%d")
    daily_file = daily_dir / f"{today}.md"
    _ensure_dir(daily_file)

    markdown = ai_result.get("markdown", "")
    if not markdown.strip():
        print("[Obsidian] 没有日报内容需要写入")
        return

    # 添加标题头
    marker = f"# {today} 每日智能简报"
    full_content = marker + "\n\n" + markdown

    # 同日覆盖：替换旧的日报内容
    _write_with_replace(daily_file, full_content, marker)
    print(f"[Obsidian] 已写入日报到 {daily_file}")


def read_history_context(days=3):
    """
    读取近 N 天的简报和任务（含完成状态），供 AI 做跨日关联和搁置追踪。
    返回 dict:
        - "yesterday_summary": 昨日简报全文（最重要，用于去重和延续）
        - "task_history": 近 N 天的任务及完成状态汇总
    """
    vault = _vault_path()
    if not vault.exists():
        return {"yesterday_summary": "", "task_history": ""}

    daily_dir = vault / os.getenv("OBSIDIAN_DAILY_DIR", "Daily")
    yesterday_summary = ""
    task_history_parts = []

    for i in range(1, days + 1):
        day = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")

        # 读取日报（仅昨天的完整读取，更早的跳过以节省 token）
        if i == 1:
            daily_file = daily_dir / f"{day}.md"
            if daily_file.exists():
                text = daily_file.read_text(encoding="utf-8")
                marker = f"# {day} 每日智能简报"
                pos = text.find(marker)
                if pos >= 0:
                    yesterday_summary = text[pos:]

        # 读取任务（近 N 天都读，标注完成状态）
        tasks_file = vault / "Tasks" / f"{day}.md"
        if tasks_file.exists():
            tasks_text = tasks_file.read_text(encoding="utf-8").strip()
            if tasks_text:
                task_history_parts.append(f"--- {day} 的任务 ---\n{tasks_text}")

    task_history = "\n\n".join(task_history_parts)

    found_days = len(task_history_parts)
    if yesterday_summary or task_history:
        print(f"[Obsidian] 已读取近 {days} 天历史（找到 {found_days} 天任务数据）")
    else:
        print(f"[Obsidian] 近 {days} 天无历史数据")

    return {"yesterday_summary": yesterday_summary, "task_history": task_history}


# 保留旧接口兼容
def read_yesterday_summary():
    ctx = read_history_context(days=3)
    return {"summary": ctx["yesterday_summary"], "tasks": ctx["task_history"]}


def append_topics(markdown):
    """
    从 AI 日报的「选题 & 素材」板块提取选题，追加到长期选题池文件。
    选题池按月份组织，每个选题记录日期和内容。
    """
    import re

    vault = _vault_path()
    if not vault.exists():
        return

    # 提取选题板块
    pattern = r'##\s+[^\n]*选题[^\n]*\n(.*?)(?=\n##\s|\Z)'
    match = re.search(pattern, markdown, re.DOTALL)
    if not match:
        return

    topic_section = match.group(1).strip()
    if not topic_section:
        return

    # 提取每个选题标题
    topics = re.findall(r'\*\*[🔴🟡🟢]\s*选题[：:]\s*(.+?)\*\*', topic_section)
    if not topics:
        return

    today = datetime.now().strftime("%Y-%m-%d")
    month = datetime.now().strftime("%Y-%m")

    # 选题池文件按月组织
    pool_file = vault / "选题池.md"
    _ensure_dir(pool_file)

    # 构建新条目
    new_entries = []
    for t in topics:
        new_entries.append(f"- [ ] {t} ➕ {today}")

    entry_text = "\n".join(new_entries)

    # 追加到文件
    month_header = f"## {month}"
    if pool_file.exists():
        existing = pool_file.read_text(encoding="utf-8")
        if month_header in existing:
            # 在当月标题下追加
            pos = existing.find(month_header)
            end_of_header = existing.find("\n", pos) + 1
            updated = existing[:end_of_header] + entry_text + "\n" + existing[end_of_header:]
            pool_file.write_text(updated, encoding="utf-8")
        else:
            # 新月份，在文件开头（标题后）追加
            with open(pool_file, "a", encoding="utf-8") as f:
                f.write(f"\n\n{month_header}\n\n{entry_text}\n")
    else:
        pool_file.write_text(f"# 选题池\n\n{month_header}\n\n{entry_text}\n", encoding="utf-8")

    print(f"[Obsidian] 已沉淀 {len(topics)} 个选题到选题池")


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(".env")

    # 测试用假数据（新格式）
    test_result = {
        "markdown": "### 一、📝 内容选题工场\n\n今日暂无\n\n### 二、🔍 信号提炼\n\n测试内容\n",
        "tasks": [
            {"title": "给客户A发报价", "priority": "P0", "nature": "消耗性", "source": "Get笔记", "due_hint": "2026-03-05"},
            {"title": "准备周会PPT", "priority": "P1", "nature": "积累性", "source": "Flomo", "due_hint": ""},
        ],
        "get_count": 3,
        "flomo_count": 2,
    }

    write_tasks(test_result["tasks"])
    write_daily_note(test_result)
    print("测试写入完成")
