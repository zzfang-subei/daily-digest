"""
飞书推送模块
通过 webhook 机器人发送每日日报卡片到飞书群
"""

import os
import time
import hashlib
import hmac
import base64
import json
import requests
from datetime import datetime


def _gen_sign(timestamp, secret):
    """生成飞书 webhook 签名。"""
    string_to_sign = f"{timestamp}\n{secret}"
    hmac_code = hmac.new(
        string_to_sign.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).digest()
    return base64.b64encode(hmac_code).decode("utf-8")


def _send(payload):
    """发送消息到飞书 webhook。"""
    url = os.getenv("FEISHU_WEBHOOK_URL", "")
    secret = os.getenv("FEISHU_WEBHOOK_SECRET", "")

    if not url:
        print("[飞书] 未配置 webhook URL，跳过推送")
        return None

    if secret:
        timestamp = str(int(time.time()))
        payload["timestamp"] = timestamp
        payload["sign"] = _gen_sign(int(timestamp), secret)

    resp = requests.post(
        url,
        headers={"Content-Type": "application/json; charset=utf-8"},
        json=payload,
        timeout=10,
    )
    result = resp.json()

    if result.get("code") != 0:
        print(f"[飞书] 发送失败: {result}")
    else:
        print("[飞书] 发送成功")

    return result


def _extract_section(markdown, section_keyword):
    """从 Markdown 日报中提取指定板块的内容（去掉标题行和尾部分隔线）。"""
    import re
    pattern = rf'##\s+[^\n]*{re.escape(section_keyword)}[^\n]*\n(.*?)(?=\n##\s|\Z)'
    match = re.search(pattern, markdown, re.DOTALL)
    if match:
        # 去掉尾部的 --- 分隔线
        text = match.group(1).strip()
        text = re.sub(r'\n*---\s*$', '', text).strip()
        return text
    return ""


def send_daily_report(ai_result):
    """
    将 AI 整理的精华摘要以飞书卡片形式发送。
    新版简报 4 个板块：今日一句话 + 选题素材 + 今日行动 + 军师观察。
    """
    today = datetime.now().strftime("%Y-%m-%d %A")
    markdown = ai_result.get("markdown", "")
    tasks = ai_result.get("tasks", [])
    get_count = ai_result.get("get_count", 0)
    flomo_count = ai_result.get("flomo_count", 0)

    elements = []

    # 1. 今日一句话
    oneliner = _extract_section(markdown, "今日一句话")
    if oneliner:
        elements.append({
            "tag": "markdown",
            "content": f"**📋 今日一句话**\n{oneliner}",
        })
        elements.append({"tag": "hr"})

    # 2. 选题 & 素材
    topic_text = _extract_section(markdown, "选题")
    if topic_text:
        elements.append({
            "tag": "markdown",
            "content": f"**📝 选题 & 素材**\n\n{topic_text}",
        })
        elements.append({"tag": "hr"})

    # 3. 今日行动（任务 + 矛盾 + 消耗积累比）
    action_text = _extract_section(markdown, "今日行动")
    if action_text:
        elements.append({
            "tag": "markdown",
            "content": f"**✅ 今日行动**\n\n{action_text}",
        })
        elements.append({"tag": "hr"})

    # 4. 军师观察（研几 + 明日聚焦 + 静思）
    insight_text = _extract_section(markdown, "军师观察")
    if insight_text:
        elements.append({
            "tag": "markdown",
            "content": f"**🔍 军师观察**\n\n{insight_text}",
        })
        elements.append({"tag": "hr"})

    # 如果以上都没提取到（兜底），直接发完整 markdown
    if not elements:
        # 截取前 2000 字
        content = markdown[:2000]
        if len(markdown) > 2000:
            content += "\n\n...完整内容请查看 Obsidian"
        elements.append({
            "tag": "markdown",
            "content": content,
        })
        elements.append({"tag": "hr"})

    # 移除最后多余的 hr
    if elements and elements[-1].get("tag") == "hr":
        elements.pop()

    # 底部统计
    elements.append({
        "tag": "note",
        "elements": [
            {
                "tag": "plain_text",
                "content": f"Get笔记 {get_count} 条 + Flomo {flomo_count} 条 | 任务 {len(tasks)} 条 | 完整日报已同步 Obsidian",
            }
        ],
    })

    payload = {
        "msg_type": "interactive",
        "card": {
            "config": {
                "wide_screen_mode": True,
                "enable_forward": True,
            },
            "header": {
                "template": "blue",
                "title": {
                    "tag": "plain_text",
                    "content": f"📊 每日智能简报 | {today}",
                },
            },
            "elements": elements,
        },
    }

    return _send(payload)


def send_text(text):
    """发送纯文本消息（用于错误通知等）。"""
    return _send({
        "msg_type": "text",
        "content": {"text": text},
    })


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(".env")

    # 测试用假数据（新格式）
    test_result = {
        "markdown": "### 一、📝 内容选题工场\n\n今日暂无\n\n---\n\n### 二、🔍 信号提炼\n\n**🏔️ 今日 TOP 3 关键信息**\n\n1. 测试信息1\n2. 测试信息2\n3. 测试信息3\n\n---\n\n### 三、✅ 任务管理\n\n| 优先级 | 任务描述 | 性质 |\n|---|---|---|\n| 🔴 P0 | 给客户A发报价 | ⚡消耗性 |\n| 🟡 P1 | 准备周会PPT | 🌱积累性 |",
        "tasks": [
            {"title": "给客户A发报价", "priority": "P0", "nature": "消耗性", "source": "Get笔记", "due_hint": "2026-03-05"},
            {"title": "准备周会PPT", "priority": "P1", "nature": "积累性", "source": "Flomo", "due_hint": ""},
        ],
        "get_count": 3,
        "flomo_count": 2,
    }

    send_daily_report(test_result)
