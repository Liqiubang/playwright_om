"""
保存登录态脚本：手动登录一次后，自动检测登录成功并保存到 auth.json。

判断登录成功的策略（任一满足即视为成功）：
  1. URL 离开了 /login 页面
  2. localStorage 里出现了 token / access_token / Authorization 等常见键
  3. cookie 里出现了 token / sessionid / JSESSIONID 等常见键

用法：
    python save_auth.py
"""

import time
from pathlib import Path
from playwright.sync_api import sync_playwright

LOGIN_URL = "http://omdev.cm253.com/control/login"
AUTH_FILE = Path(__file__).parent / "auth.json"
USER_DATA_DIR = Path(__file__).parent / ".auth-profile"

TOKEN_KEYS = ("token", "access_token", "Authorization", "authorization", "Token")
COOKIE_KEYS = ("token", "sessionid", "JSESSIONID", "PHPSESSID", "Authorization")
TIMEOUT_SECONDS = 10 * 60  # 最多等 10 分钟


def is_logged_in(page, context) -> bool:
    # 1. URL 不再含 /login
    try:
        if "/login" not in page.url:
            return True
    except Exception:
        pass

    # 2. localStorage 里有 token 类键
    try:
        has_token = page.evaluate(
            """(keys) => {
                for (const k of keys) {
                    const v = localStorage.getItem(k);
                    if (v && v.length > 0) return true;
                }
                return false;
            }""",
            list(TOKEN_KEYS),
        )
        if has_token:
            return True
    except Exception:
        pass

    # 3. cookie 中有会话/令牌
    try:
        cookies = context.cookies()
        for c in cookies:
            if c.get("name") in COOKIE_KEYS and c.get("value"):
                return True
    except Exception:
        pass

    return False


def main():
    USER_DATA_DIR.mkdir(exist_ok=True)
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(USER_DATA_DIR),
            headless=False,
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=60000)

        print("=" * 60)
        print("请在打开的浏览器中手动完成登录。")
        print("脚本会自动检测登录成功（URL 跳转 / token 出现），")
        print("检测到后立即保存 auth.json，浏览器无需关闭。")
        print("=" * 60)

        deadline = time.time() + TIMEOUT_SECONDS
        success = False
        while time.time() < deadline:
            try:
                if is_logged_in(page, context):
                    success = True
                    break
            except Exception:
                # 页面正在导航等情况，忽略本轮
                pass
            time.sleep(1)

        if not success:
            print("[ERROR] 超时未检测到登录成功，请重试。")
            try:
                context.close()
            except Exception:
                pass
            return

        # 再等 2 秒，确保登录后 token 已写入 storage
        time.sleep(2)
        context.storage_state(path=str(AUTH_FILE))
        print(f"[OK] 检测到登录成功，登录态已保存到: {AUTH_FILE}")

        try:
            context.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
