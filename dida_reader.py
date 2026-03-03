"""
滴答清单（Dida365）数据拉取模块
通过官方 Open API 获取任务数据，作为每日简报的数据源之一。

首次使用需运行: python3 dida_reader.py --login
"""

import os
import asyncio
import httpx
from datetime import datetime, date


def _get_client():
    """创建 Dida365 客户端（同步包装）。"""
    from dida365 import Dida365Client
    return Dida365Client(
        client_id=os.getenv("DIDA365_CLIENT_ID", ""),
        client_secret=os.getenv("DIDA365_CLIENT_SECRET", ""),
        redirect_uri=os.getenv("DIDA365_REDIRECT_URI", "http://localhost:8080/callback"),
        save_to_env=True,
    )


async def _authenticate():
    """执行 OAuth 授权流程（会打开浏览器）。"""
    client = _get_client()
    token = await client.authenticate(scope="tasks:write tasks:read")
    print(f"[滴答] 授权成功，token 已保存")
    return token


async def _fetch_all_tasks():
    """拉取所有项目 + 收集箱的所有任务。"""
    client = _get_client()

    # 检查 token
    if not client.auth.token or client.auth.token.is_expired:
        print("[滴答] Token 无效或已过期，需要重新授权")
        print("[滴答] 请运行: python3 dida_reader.py --login")
        return [], []

    projects = await client.get_projects()
    all_tasks = []

    # 1. 拉取各项目任务
    for proj in projects:
        try:
            proj_data = await client.get_project_with_data(proj.id)
            for task in proj_data.tasks:
                all_tasks.append({
                    "_task": task,
                    "project_name": proj.name,
                })
        except Exception as e:
            print(f"[滴答] 拉取项目 {proj.name} 失败: {e}")

    # 2. 拉取收集箱（inbox）任务 — Open API 需要直接请求
    try:
        inbox_tasks = await _fetch_inbox_tasks(client)
        for task_dict in inbox_tasks:
            all_tasks.append({
                "_raw": task_dict,
                "project_name": "收集箱",
            })
    except Exception as e:
        print(f"[滴答] 拉取收集箱失败: {e}")

    return projects, all_tasks


async def _fetch_inbox_tasks(client):
    """通过 raw API 拉取收集箱任务。"""
    token = client.auth.token.access_token if client.auth.token else os.getenv("DIDA365_ACCESS_TOKEN", "")
    if not token:
        return []

    async with httpx.AsyncClient() as http:
        resp = await http.get(
            "https://api.dida365.com/open/v1/project/inbox/data",
            headers={"Authorization": f"Bearer {token}"},
            timeout=15,
        )
        if resp.status_code != 200:
            print(f"[滴答] 收集箱请求失败: {resp.status_code}")
            return []
        data = resp.json()
        return data.get("tasks", [])


def _format_task(task_info):
    """将任务对象转换为简报用的 dict。兼容 SDK 对象和原始 dict（收集箱）。"""
    project_name = task_info["project_name"]

    if "_task" in task_info:
        # SDK 对象（来自项目）
        task = task_info["_task"]
        priority_val = task.priority.value if hasattr(task.priority, 'value') else task.priority
        status_val = task.status.value if hasattr(task.status, 'value') else task.status
        title = task.title or ""
        content = task.content or ""
        due_date = task.due_date.strftime("%Y-%m-%d") if task.due_date else ""
        created_at = task.created_time.strftime("%Y-%m-%d") if task.created_time else ""
        completed_at = task.completed_time.strftime("%Y-%m-%d") if task.completed_time else ""
        task_id = task.id
        items = task.items or []
        sub_tasks = [{"title": s.title, "completed": (s.status.value if hasattr(s.status, 'value') else s.status) == 1} for s in items]
    else:
        # 原始 dict（来自收集箱 raw API）
        raw = task_info["_raw"]
        priority_val = raw.get("priority", 0)
        status_val = raw.get("status", 0)
        title = raw.get("title", "")
        content = raw.get("content", "")
        task_id = raw.get("id", "")
        # 解析日期字符串
        due_date = _parse_date(raw.get("dueDate", ""))
        created_at = _parse_date(raw.get("createdTime", ""))
        completed_at = _parse_date(raw.get("completedTime", ""))
        items = raw.get("items", [])
        sub_tasks = [{"title": s.get("title", ""), "completed": s.get("status", 0) == 1} for s in items] if items else []

    priority_map = {0: "无", 1: "低", 3: "中", 5: "高"}

    return {
        "id": task_id,
        "title": title,
        "content": content,
        "project": project_name,
        "priority": priority_map.get(priority_val, "无"),
        "completed": status_val == 2,
        "due_date": due_date,
        "created_at": created_at,
        "completed_at": completed_at,
        "sub_tasks": sub_tasks,
    }


def _parse_date(date_str):
    """从 ISO 日期字符串中提取 YYYY-MM-DD。"""
    if not date_str:
        return ""
    return date_str[:10]


def fetch_today():
    """
    拉取与今天相关的滴答清单任务：
    1. 今天创建的任务
    2. 今天到期的任务
    3. 已过期未完成的任务
    4. 今天完成的任务

    返回格式化后的任务列表，供 AI 处理。
    """
    try:
        projects, all_task_infos = asyncio.run(_fetch_all_tasks())
    except Exception as e:
        print(f"[滴答] 拉取失败: {e}")
        return []

    if not all_task_infos:
        print("[滴答] 无任务数据")
        return []

    today_str = date.today().strftime("%Y-%m-%d")
    results = []
    seen_ids = set()

    for task_info in all_task_infos:
        formatted = _format_task(task_info)
        task_id = formatted.get("id", "")

        # 去重
        if task_id in seen_ids:
            continue

        include = False
        tags = []

        # 今天创建
        if formatted["created_at"] == today_str:
            include = True
            tags.append("今日新建")

        # 今天到期
        if formatted["due_date"] == today_str:
            include = True
            tags.append("今日到期")

        # 近 7 天内过期未完成（太久远的不拉，避免噪音）
        if formatted["due_date"] and formatted["due_date"] < today_str and not formatted["completed"]:
            from datetime import timedelta
            seven_days_ago = (date.today() - timedelta(days=7)).strftime("%Y-%m-%d")
            if formatted["due_date"] >= seven_days_ago:
                include = True
                tags.append("近期过期")

        # 今天完成
        if formatted["completed"] and formatted["completed_at"] == today_str:
            include = True
            tags.append("今日完成")

        # 高优先级未完成
        if formatted["priority"] in ("高", "中") and not formatted["completed"]:
            include = True
            if not any("优先级" in t for t in tags):
                tags.append(f"{formatted['priority']}优先级")

        if include:
            seen_ids.add(task_id)
            formatted["tags"] = tags
            results.append(formatted)

    inbox_count = sum(1 for t in all_task_infos if t["project_name"] == "收集箱")
    print(f"[滴答] 今日相关任务 {len(results)} 条（总库 {len(all_task_infos)} 条：{len(all_task_infos)-inbox_count} 项目 + {inbox_count} 收集箱）")
    return results


def format_for_ai(items):
    """将滴答清单任务格式化为 AI 可读的文本块。"""
    if not items:
        return ""

    lines = []
    for i, item in enumerate(items, 1):
        tags_str = "、".join(item.get("tags", []))
        status = "✅已完成" if item["completed"] else "⬜未完成"
        line = f"--- 滴答清单 #{i} [{tags_str}] [{status}] ---"
        line += f"\n任务: {item['title']}"
        line += f"\n清单: {item['project']}"
        if item.get("content"):
            # 截取描述前 200 字，避免太长
            content = item["content"][:200]
            line += f"\n描述: {content}"
        line += f"\n优先级: {item['priority']}"
        if item["due_date"]:
            line += f"\n截止: {item['due_date']}"
        # 子任务
        sub_tasks = item.get("sub_tasks", [])
        if sub_tasks:
            line += f"\n子任务({len(sub_tasks)}个):"
            for s in sub_tasks:
                ss = "✅" if s["completed"] else "⬜"
                line += f"\n  {ss} {s['title']}"
        lines.append(line)

    return "\n\n".join(lines)


if __name__ == "__main__":
    import sys
    from dotenv import load_dotenv
    load_dotenv(".env")

    if "--login" in sys.argv:
        print("正在打开浏览器进行滴答清单授权...")
        asyncio.run(_authenticate())
    else:
        items = fetch_today()
        if items:
            print(f"\n=== 今日相关任务 ({len(items)} 条) ===\n")
            for item in items:
                tags = "、".join(item.get("tags", []))
                status = "✅" if item["completed"] else "⬜"
                print(f"  {status} [{tags}] {item['title']} ({item['project']})")
                if item["due_date"]:
                    print(f"     截止: {item['due_date']} | 优先级: {item['priority']}")
                print()
        else:
            print("今天没有相关任务")
