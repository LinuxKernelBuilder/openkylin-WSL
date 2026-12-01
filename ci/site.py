"""Render a small read-only engineering report from the repository's actual API records."""
import html
import json
import os
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

repo = os.environ["GITHUB_REPOSITORY"]
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)


def api(endpoint):
    data = subprocess.check_output(["gh", "api", f"repos/{repo}/{endpoint}"])
    return json.loads(data)


def link(label, url):
    return f'<a href="{html.escape(url, quote=True)}">{html.escape(label)}</a>'


now = datetime.now(timezone.utc)
start = now - timedelta(days=30)
date_filter = start.strftime("%Y-%m-%d")
runs = []
for page in range(1, 11):
    batch = api(f"actions/runs?per_page=100&created=%3E%3D{date_filter}&page={page}")["workflow_runs"]
    runs.extend(r for r in batch if datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")) >= start)
    if len(batch) < 100:
        break
limited = len(batch) == 100 and page == 10
periods = {}
for days in (7, 30):
    cutoff = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    counts = Counter(r["conclusion"] or r["status"] for r in runs if r["created_at"] >= cutoff)
    periods[str(days)] = dict(counts)
period_html = "".join(
    f'<tr><th>{days} 天</th><td>{sum(counts.values())}</td><td>{counts.get("success", 0)}</td>'
    f'<td>{counts.get("failure", 0)}</td><td>{counts.get("cancelled", 0)}</td></tr>'
    for days, counts in periods.items())
releases = [r for r in api("releases?per_page=30") if not r["draft"]]
rows = []
for run in runs:
    state = run["conclusion"] or run["status"]
    rows.append("<tr><td>" + html.escape(run["created_at"]) + "</td><td>" +
                link(run["name"], run["html_url"]) + "</td><td>" +
                html.escape(run["head_sha"][:8]) + "</td><td>" + html.escape(state) + "</td></tr>")
downloads = "".join("<li>" + link(r["tag_name"], r["html_url"]) +
                    (" · 预发布" if r["prerelease"] else " · 正式版") + "</li>" for r in releases)
when = now.isoformat(timespec="seconds")
rendered = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>openKylin WSL 工程记录</title><style>
body{{font:16px/1.6 system-ui;margin:auto;padding:2rem;max-width:72rem;color:#172b36}}
table{{border-collapse:collapse;width:100%}}th,td{{text-align:left;border-bottom:1px solid #cbd8df;padding:.4rem}}
a{{color:#005a84}}small{{color:#475569}}</style><main>
<h1>openKylin WSL 工程记录</h1><small>更新于 {when}</small>
<h2>发行下载</h2>{'<ul>'+downloads+'</ul>' if downloads else '<p>尚无已公开的 GitHub Release。</p>'}
<h2>运行统计</h2><table><tr><th>统计期</th><th>总运行</th><th>成功</th><th>失败</th><th>取消</th></tr>{period_html}</table>
{'<p>当前查询已达到 1,000 条记录上限，统计仅覆盖已读取的记录。</p>' if limited else ''}
<h2>近 30 天的 {len(runs)} 次工作流运行</h2><table><tr><th>UTC 时间</th><th>工作流</th><th>提交</th><th>状态</th></tr>
{''.join(rows)}</table></main></html>"""
(out / "index.html").write_text(rendered, encoding="utf-8")
(out / "report.json").write_text(json.dumps({
    "as_of": when, "periods_days": periods, "query_limit_reached": limited, "runs": [{k: r[k] for k in ("name", "created_at", "head_sha", "conclusion", "status", "html_url")}
                            for r in runs],
    "releases": [{k: r[k] for k in ("tag_name", "published_at", "prerelease", "html_url")} for r in releases],
}, indent=2))
