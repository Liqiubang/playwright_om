"""
pytest 公共 fixture：
- 读取 auth.json 实现免登录
- 浏览器最大化 + 每步间隔 1 秒
- shot(name) fixture：保存截图到 screenshot/，并采集到自定义报告
- 测试结束后生成美观的 HTML 测试报告到 report/

运行：
    pytest testcases/ --headed
"""

from datetime import datetime
from pathlib import Path
import base64
import html
import time
import pytest

ROOT = Path(__file__).parent
AUTH_FILE = ROOT / "auth.json"
SCREENSHOT_DIR = ROOT / "screenshot"
REPORT_DIR = ROOT / "report"
REPORT_FILE = REPORT_DIR / "report.html"   # 固定报告文件名，每次覆盖


def _clean_dir(d: Path):
    """清空目录中的所有文件"""
    if d.exists():
        for f in d.iterdir():
            if f.is_file():
                f.unlink()
    else:
        d.mkdir(parents=True, exist_ok=True)


# 启动时清空截图和报告目录，保证每次运行都是全新结果
_clean_dir(SCREENSHOT_DIR)
_clean_dir(REPORT_DIR)


# ---------- 浏览器配置 ----------
@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    return {
        **browser_type_launch_args,
        "args": [*browser_type_launch_args.get("args", []), "--start-maximized"],
        "slow_mo": 1000,
    }


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    args = {**browser_context_args, "no_viewport": True}
    if AUTH_FILE.exists():
        args["storage_state"] = str(AUTH_FILE)
    return args


# ---------- 截图 fixture ----------
@pytest.fixture
def shot(page, request):
    """用法：shot("步骤名")"""
    steps = []
    request.node._shot_steps = steps

    def _take(name: str):
        ts = datetime.now().strftime("%H%M%S_%f")[:-3]
        safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in name)
        filename = f"{safe}_{ts}.png"
        filepath = SCREENSHOT_DIR / filename
        page.screenshot(path=str(filepath), full_page=True)
        steps.append({
            "name": name,
            "filename": filename,
            "filepath": str(filepath),
            "time": datetime.now().strftime("%H:%M:%S"),
        })
        print(f"[SHOT] {name} -> {filepath}")
        return filepath

    return _take


# ---------- 收集每个用例的执行结果 ----------
_test_records = []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when != "call":
        return

    record = {
        "nodeid": item.nodeid,
        "name": item.name,
        "scenario": (item.function.__doc__ or "").strip() or item.name,
        "outcome": report.outcome,  # passed / failed / skipped
        "duration": report.duration,
        "start_time": datetime.fromtimestamp(call.start).strftime("%Y-%m-%d %H:%M:%S"),
        "end_time": datetime.fromtimestamp(call.stop).strftime("%Y-%m-%d %H:%M:%S"),
        "steps": getattr(item, "_shot_steps", []) or [],
        "error": str(report.longrepr) if report.failed else "",
    }
    _test_records.append(record)


# ---------- 会话开始/结束打点 ----------
def pytest_sessionstart(session):
    session._start_ts = time.time()
    session._start_at = datetime.now()


def pytest_sessionfinish(session, exitstatus):
    if not _test_records:
        return
    end_at = datetime.now()
    duration = time.time() - getattr(session, "_start_ts", time.time())
    _render_report(REPORT_FILE, session._start_at, end_at, duration, _test_records)
    print(f"\n[REPORT] HTML 报告已生成: {REPORT_FILE}")


# ---------- 渲染 HTML 报告 ----------
def _img_to_base64(path: str) -> str:
    """把截图转成 base64 嵌入 HTML，单文件可分发。"""
    try:
        with open(path, "rb") as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode()
    except Exception:
        return ""


def _render_report(out_path: Path, start_at, end_at, duration: float, records):
    total = len(records)
    passed = sum(1 for r in records if r["outcome"] == "passed")
    failed = sum(1 for r in records if r["outcome"] == "failed")
    skipped = sum(1 for r in records if r["outcome"] == "skipped")
    pass_rate = (passed / total * 100) if total else 0

    cases_html = []
    for idx, r in enumerate(records, 1):
        outcome_cls = {"passed": "ok", "failed": "fail", "skipped": "skip"}.get(r["outcome"], "skip")
        outcome_text = {"passed": "通过", "failed": "失败", "skipped": "跳过"}.get(r["outcome"], r["outcome"])

        steps_html = []
        for sidx, s in enumerate(r["steps"], 1):
            img_data = _img_to_base64(s["filepath"])
            steps_html.append(f"""
              <div class="step">
                <div class="step-head">
                  <span class="step-no">步骤 {sidx}</span>
                  <span class="step-name">{html.escape(s["name"])}</span>
                  <span class="step-time">{s["time"]}</span>
                </div>
                <a href="{img_data}" target="_blank" class="step-img-wrap">
                  <img src="{img_data}" alt="{html.escape(s["name"])}" loading="lazy"/>
                </a>
                <div class="step-file">{html.escape(s["filename"])}</div>
              </div>
            """)
        steps_block = "\n".join(steps_html) if steps_html else '<div class="empty">该用例未采集截图</div>'

        error_block = ""
        if r["error"]:
            error_block = f'<details class="error"><summary>失败详情</summary><pre>{html.escape(r["error"])}</pre></details>'

        cases_html.append(f"""
          <section class="case">
            <header class="case-head" onclick="toggleCase(this)">
              <span class="case-idx">#{idx}</span>
              <span class="case-name">{html.escape(r["name"])}</span>
              <span class="case-scenario">{html.escape(r["scenario"])}</span>
              <span class="badge {outcome_cls}">{outcome_text}</span>
              <span class="case-duration">{r["duration"]:.2f}s</span>
              <span class="case-time">{r["start_time"]}</span>
              <span class="chev">▾</span>
            </header>
            <div class="case-body">
              {error_block}
              <div class="steps">{steps_block}</div>
            </div>
          </section>
        """)

    cases_block = "\n".join(cases_html)

    html_doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>自动化测试报告 - {end_at.strftime('%Y-%m-%d %H:%M:%S')}</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:#f5f7fb;color:#1f2937;line-height:1.6}}
.wrap{{max-width:1200px;margin:0 auto;padding:24px}}
.header{{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:#fff;padding:32px;border-radius:12px;box-shadow:0 4px 20px rgba(102,126,234,.25);margin-bottom:24px}}
.header h1{{font-size:28px;font-weight:700;margin-bottom:8px}}
.header .sub{{opacity:.9;font-size:14px}}
.summary{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-bottom:24px}}
.card{{background:#fff;padding:20px;border-radius:10px;box-shadow:0 2px 8px rgba(0,0,0,.06);border-left:4px solid #667eea}}
.card.ok{{border-left-color:#10b981}}
.card.fail{{border-left-color:#ef4444}}
.card.skip{{border-left-color:#f59e0b}}
.card .label{{font-size:13px;color:#6b7280;margin-bottom:6px}}
.card .value{{font-size:26px;font-weight:700;color:#111827}}
.card.ok .value{{color:#10b981}}
.card.fail .value{{color:#ef4444}}
.card.skip .value{{color:#f59e0b}}
.meta{{background:#fff;padding:18px 24px;border-radius:10px;box-shadow:0 2px 8px rgba(0,0,0,.06);margin-bottom:24px;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;font-size:14px}}
.meta div span{{color:#6b7280;margin-right:6px}}
.cases h2{{font-size:18px;margin-bottom:12px;color:#111827}}
.case{{background:#fff;border-radius:10px;box-shadow:0 2px 8px rgba(0,0,0,.06);margin-bottom:14px;overflow:hidden}}
.case-head{{display:grid;grid-template-columns:48px 1fr 2fr 80px 80px 160px 24px;align-items:center;gap:12px;padding:14px 18px;cursor:pointer;user-select:none;transition:background .15s}}
.case-head:hover{{background:#f9fafb}}
.case-idx{{color:#9ca3af;font-weight:600;font-size:13px}}
.case-name{{font-weight:600;font-size:15px;color:#111827;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.case-scenario{{color:#6b7280;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.case-duration,.case-time{{font-size:12px;color:#6b7280;text-align:right}}
.badge{{display:inline-block;padding:4px 12px;border-radius:999px;font-size:12px;font-weight:600;text-align:center}}
.badge.ok{{background:#d1fae5;color:#065f46}}
.badge.fail{{background:#fee2e2;color:#991b1b}}
.badge.skip{{background:#fef3c7;color:#92400e}}
.chev{{transition:transform .2s;color:#9ca3af}}
.case.collapsed .chev{{transform:rotate(-90deg)}}
.case.collapsed .case-body{{display:none}}
.case-body{{padding:18px;border-top:1px solid #f3f4f6;background:#fafbfc}}
.error{{background:#fef2f2;border:1px solid #fecaca;border-radius:8px;padding:12px;margin-bottom:14px}}
.error summary{{cursor:pointer;font-weight:600;color:#991b1b}}
.error pre{{margin-top:10px;font-size:12px;white-space:pre-wrap;word-break:break-word;color:#7f1d1d;max-height:300px;overflow:auto}}
.steps{{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:14px}}
.step{{background:#fff;border:1px solid #e5e7eb;border-radius:8px;overflow:hidden;transition:transform .15s,box-shadow .15s}}
.step:hover{{transform:translateY(-2px);box-shadow:0 6px 16px rgba(0,0,0,.08)}}
.step-head{{padding:10px 12px;background:#f9fafb;border-bottom:1px solid #e5e7eb;display:flex;align-items:center;gap:8px;font-size:13px}}
.step-no{{background:#667eea;color:#fff;font-size:11px;padding:2px 8px;border-radius:4px;font-weight:600}}
.step-name{{flex:1;font-weight:500;color:#111827;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.step-time{{color:#9ca3af;font-size:11px}}
.step-img-wrap{{display:block;background:#000}}
.step-img-wrap img{{width:100%;height:260px;object-fit:contain;background:#f3f4f6;display:block;cursor:zoom-in;transition:opacity .2s}}
.step-img-wrap:hover img{{opacity:.92}}
.step-file{{padding:6px 12px;font-size:11px;color:#9ca3af;background:#fafbfc;border-top:1px solid #f3f4f6;word-break:break-all}}
.empty{{padding:24px;text-align:center;color:#9ca3af;font-size:13px}}
.footer{{text-align:center;color:#9ca3af;font-size:12px;margin-top:32px;padding:20px}}
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <h1>🚀 自动化测试报告</h1>
    <div class="sub">Playwright + Pytest · 生成于 {end_at.strftime('%Y-%m-%d %H:%M:%S')}</div>
  </div>

  <div class="summary">
    <div class="card"><div class="label">用例总数</div><div class="value">{total}</div></div>
    <div class="card ok"><div class="label">通过</div><div class="value">{passed}</div></div>
    <div class="card fail"><div class="label">失败</div><div class="value">{failed}</div></div>
    <div class="card skip"><div class="label">跳过</div><div class="value">{skipped}</div></div>
    <div class="card"><div class="label">通过率</div><div class="value">{pass_rate:.1f}%</div></div>
    <div class="card"><div class="label">总耗时</div><div class="value">{duration:.2f}s</div></div>
  </div>

  <div class="meta">
    <div><span>开始时间：</span>{start_at.strftime('%Y-%m-%d %H:%M:%S')}</div>
    <div><span>结束时间：</span>{end_at.strftime('%Y-%m-%d %H:%M:%S')}</div>
    <div><span>测试环境：</span>Chromium (Playwright)</div>
    <div><span>报告类型：</span>UI 自动化测试</div>
  </div>

  <div class="cases">
    <h2>📋 测试场景详情</h2>
    {cases_block}
  </div>

  <div class="footer">由 Playwright + Pytest 自动生成 · 点击截图可放大查看</div>
</div>

<script>
function toggleCase(head){{
  head.parentElement.classList.toggle('collapsed');
}}
// 默认折叠通过的用例，展开失败的
document.querySelectorAll('.case').forEach(function(c){{
  if(!c.querySelector('.badge.fail')) c.classList.add('collapsed');
}});
</script>
</body>
</html>"""

    out_path.write_text(html_doc, encoding="utf-8")
