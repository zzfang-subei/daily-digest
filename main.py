"""
每日智能简报 - 主流程
从 Get笔记 + Flomo 拉取数据 → AI 整理 → 写入 Obsidian + 推送飞书
"""

import sys
import traceback
from datetime import datetime
from dotenv import load_dotenv

from get_biji import fetch_today as fetch_get_biji
from flomo_reader import fetch_today as fetch_flomo, fetch_recent as fetch_flomo_recent
from dida_reader import fetch_today as fetch_dida
from ai_processor import process as ai_process
from obsidian_writer import write_tasks, write_daily_note, read_yesterday_summary, append_topics
from feishu_sender import send_daily_report, send_text


def run():
    """执行一次完整的每日整理流程。"""
    now = datetime.now()
    print(f"\n{'='*50}")
    print(f"每日智能简报 - {now.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*50}\n")

    errors = []  # 收集非致命错误，最后统一通知

    # 1. 拉取数据
    print("[步骤1] 拉取 Get笔记 数据...")
    get_biji_items = []
    try:
        get_biji_items = fetch_get_biji()
    except Exception as e:
        print(f"[错误] Get笔记拉取失败: {e}")
        errors.append(f"Get笔记拉取失败: {e}")

    print(f"\n[步骤1] 拉取 Flomo 数据...")
    flomo_items = []
    try:
        flomo_items = fetch_flomo()
    except Exception as e:
        print(f"[错误] Flomo拉取失败: {e}")
        errors.append(f"Flomo拉取失败: {e}")

    print(f"\n[步骤1] 拉取滴答清单数据...")
    dida_items = []
    try:
        dida_items = fetch_dida()
    except Exception as e:
        print(f"[错误] 滴答清单拉取失败: {e}")
        errors.append(f"滴答清单拉取失败: {e}")

    # 检查是否有内容
    total = len(get_biji_items) + len(flomo_items) + len(dida_items)
    if total == 0:
        print("\n[结束] 今天没有新内容，跳过处理")
        return

    print(f"\n[汇总] 共获取 {len(get_biji_items)} 条Get笔记 + {len(flomo_items)} 条Flomo + {len(dida_items)} 条滴答 = {total} 条内容")

    # 2. 读取昨日上下文（用于跨日关联）
    print(f"\n[步骤2] 读取昨日简报...")
    yesterday_ctx = None
    try:
        yesterday_ctx = read_yesterday_summary()
    except Exception as e:
        print(f"[警告] 读取昨日简报失败（不影响流程）: {e}")

    # 3. AI 整理
    print(f"\n[步骤3] AI 整理内容...")
    try:
        result = ai_process(get_biji_items, flomo_items, dida_items=dida_items, yesterday_context=yesterday_ctx)
    except Exception as e:
        print(f"[错误] AI 处理失败: {e}")
        traceback.print_exc()
        send_text(f"⚠️ 每日简报 AI 处理失败: {e}")
        return

    task_count = len(result.get("tasks", []))
    md_len = len(result.get("markdown", ""))
    print(f"[AI结果] Markdown 日报 {md_len} 字 | 提取任务 {task_count} 条")

    # 4. 写入 Obsidian
    print(f"\n[步骤4] 写入 Obsidian...")
    try:
        write_tasks(result.get("tasks", []))
        write_daily_note(result)
        append_topics(result.get("markdown", ""))
    except Exception as e:
        print(f"[错误] Obsidian 写入失败: {e}")
        traceback.print_exc()
        errors.append(f"Obsidian写入失败: {e}")

    # 5. 推送飞书
    print(f"\n[步骤5] 推送飞书日报...")
    try:
        send_daily_report(result)
    except Exception as e:
        print(f"[错误] 飞书推送失败: {e}")
        traceback.print_exc()
        errors.append(f"飞书推送失败: {e}")

    # 6. 如果有非致命错误，汇总通知
    if errors:
        error_msg = f"⚠️ 每日简报运行完成，但有 {len(errors)} 个问题：\n" + "\n".join(f"• {e}" for e in errors)
        print(f"\n[通知] {error_msg}")
        try:
            send_text(error_msg)
        except Exception:
            pass

    print(f"\n{'='*50}")
    print(f"流程完成 - {datetime.now().strftime('%H:%M:%S')}")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    load_dotenv(".env")
    run()
