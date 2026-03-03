"""
Get笔记 Token 自动管理模块
使用 Playwright 自动从浏览器获取新鲜的 JWT token。

首次使用：python3 token_manager.py --login  （会打开浏览器让你登录）
之后每次运行会自动用保存的登录状态获取新 token。
"""

import os
import sys
import json
import time
import base64
from pathlib import Path

STATE_FILE = Path(__file__).parent / ".biji_browser_state.json"
BIJI_URL = "https://www.biji.com"
API_DOMAIN = "get-notes.luojilab.com"


def _is_token_valid(token):
    """检查 JWT token 是否还有至少 2 分钟有效期。"""
    try:
        payload = token.replace("Bearer ", "").split(".")[1]
        payload += "=" * (4 - len(payload) % 4)
        data = json.loads(base64.b64decode(payload))
        return data.get("exp", 0) > time.time() + 120
    except Exception:
        return False


def get_fresh_token(env_token=None):
    """
    获取新鲜的 Get笔记 JWT token。
    1. 先检查传入的 token（来自 .env）是否仍然有效
    2. 用保存的浏览器状态 headless 自动获取
    3. 如果都失败，提示需要重新登录
    """
    # 优先用 .env 里的 token（如果还没过期）
    if env_token and _is_token_valid(env_token):
        return env_token

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[Token] playwright 未安装，无法自动刷新 token")
        print("[Token] 请运行: pip3 install playwright && python3 -m playwright install chromium")
        return env_token

    # 用 Playwright 获取
    with sync_playwright() as p:
        if STATE_FILE.exists():
            print("[Token] 使用已保存的登录状态自动获取 token...")
            token = _try_headless(p)
            if token:
                return token
            print("[Token] 自动获取失败，登录状态可能已过期")

        print("[Token] 请运行 python3 token_manager.py --login 重新登录")
        return env_token


def _try_headless(p):
    """用保存的浏览器状态在 headless 模式下获取 token。"""
    token = None

    try:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(storage_state=str(STATE_FILE))
        page = context.new_page()

        def on_request(request):
            nonlocal token
            if API_DOMAIN in request.url:
                auth = request.headers.get("authorization", "")
                if auth.startswith("Bearer ") and len(auth) > 50:
                    token = auth

        page.on("request", on_request)
        page.goto(BIJI_URL, wait_until="networkidle", timeout=30000)

        # 如果首页没触发 API，尝试点击进入笔记页面
        if not token:
            page.wait_for_timeout(3000)

        if token:
            # 更新浏览器状态
            context.storage_state(path=str(STATE_FILE))
            print("[Token] 自动获取成功")

        context.close()
        browser.close()
    except Exception as e:
        print(f"[Token] headless 模式异常: {e}")

    return token


def _manual_login(p):
    """打开浏览器让用户手动登录 biji.com。"""
    token = None

    # 尝试打开浏览器（优先用系统 Chrome）
    browser = None
    for launch_opts in [
        {"headless": False, "channel": "chrome"},
        {"headless": False},
    ]:
        try:
            browser = p.chromium.launch(**launch_opts)
            break
        except Exception:
            continue

    if not browser:
        print("[Token] 无法打开浏览器，请确保安装了 Chrome")
        return None

    # 如果有旧的状态文件，加载它（可能部分 cookie 还有效）
    context_opts = {}
    if STATE_FILE.exists():
        try:
            context_opts["storage_state"] = str(STATE_FILE)
        except Exception:
            pass

    context = browser.new_context(**context_opts)
    page = context.new_page()

    def on_request(request):
        nonlocal token
        if API_DOMAIN in request.url:
            auth = request.headers.get("authorization", "")
            if auth.startswith("Bearer ") and len(auth) > 50:
                token = auth

    page.on("request", on_request)
    page.goto(BIJI_URL)

    print()
    print("=" * 50)
    print("  请在打开的浏览器中登录 biji.com")
    print("  登录后页面加载完成会自动检测")
    print("  最长等待 3 分钟")
    print("=" * 50)
    print()

    for i in range(180):
        page.wait_for_timeout(1000)
        if token:
            print("[Token] 检测到登录成功！正在保存浏览器状态...")
            context.storage_state(path=str(STATE_FILE))
            break

    if not token:
        print("[Token] 等待超时，未检测到登录。请重试。")

    context.close()
    browser.close()
    return token


def login():
    """手动触发登录流程（首次设置或状态过期时使用）。"""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        token = _manual_login(p)

    if token:
        print(f"[Token] 登录成功，状态已保存到 {STATE_FILE}")
        print(f"[Token] token: {token[:60]}...")
    else:
        print("[Token] 登录失败")

    return token


if __name__ == "__main__":
    if "--login" in sys.argv:
        login()
    else:
        token = get_fresh_token()
        if token:
            valid = _is_token_valid(token)
            print(f"[Token] {'有效' if valid else '已过期'}: {token[:60]}...")
        else:
            print("[Token] 获取失败，请运行: python3 token_manager.py --login")
