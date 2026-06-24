"""
批量运行所有测试用例并生成 HTML 测试报告

用法：
    python run_all.py
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
TESTS = [
    "testcases/test_send_sms.py",
    "testcases/test_send_whatsapp.py",
]
REPORT = ROOT / "report" / "report.html"


def main():
    cmd = [sys.executable, "-m", "pytest", *TESTS, "--headed"]
    print(f"运行命令：{' '.join(cmd)}\n")
    result = subprocess.run(cmd, cwd=str(ROOT))

    print(f"\n{'=' * 50}")
    if result.returncode == 0:
        print("全部测试通过")
    else:
        print(f"测试结束，存在失败用例（退出码 {result.returncode}）")

    if REPORT.exists():
        print(f"测试报告：{REPORT}")
    else:
        print("未找到测试报告")


if __name__ == "__main__":
    main()
