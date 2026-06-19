"""
report.py
Generates a self-contained HTML report summarizing repo activity.
The HTML can be opened in a browser and printed to PDF if needed.

Usage:
    python report.py owner/repo
    -> writes report_<owner>_<repo>.html
"""

import argparse
import os
from datetime import datetime

import pandas as pd
from dotenv import load_dotenv

from analysis import (
    avg_pr_merge_time_by_author,
    commit_frequency_by_week,
    issue_resolution_time,
    pr_throughput_by_week,
    top_contributors_by_commits,
)
from db import get_connection, init_db

load_dotenv()

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>DevFlow Insight Report - {repo}</title>
<style>
    :root {{
        --ink: #172033;
        --muted: #5f6b7a;
        --line: #d8dee8;
        --panel: #f7f9fc;
        --accent: #2563eb;
    }}
    body {{
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        margin: 0;
        color: var(--ink);
        background: #ffffff;
    }}
    main {{
        max-width: 1080px;
        margin: 0 auto;
        padding: 42px;
    }}
    header {{
        border-bottom: 3px solid var(--ink);
        margin-bottom: 28px;
        padding-bottom: 18px;
    }}
    h1 {{
        font-size: 38px;
        line-height: 1.1;
        margin: 0 0 10px;
    }}
    h2 {{
        color: var(--accent);
        font-size: 21px;
        margin-top: 38px;
    }}
    .meta {{
        color: var(--muted);
        font-size: 14px;
        line-height: 1.7;
    }}
    .summary {{
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 14px;
        margin: 24px 0 12px;
    }}
    .metric {{
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 16px;
        background: var(--panel);
    }}
    .metric-label {{
        color: var(--muted);
        font-size: 13px;
        margin-bottom: 8px;
    }}
    .metric-value {{
        font-size: 28px;
        font-weight: 700;
    }}
    table {{
        border-collapse: collapse;
        width: 100%;
        margin: 12px 0 24px;
        font-size: 14px;
    }}
    th, td {{
        border-bottom: 1px solid var(--line);
        padding: 9px 12px;
        text-align: left;
    }}
    th {{
        background-color: var(--panel);
        color: var(--muted);
        font-size: 12px;
        text-transform: uppercase;
    }}
    tr:nth-child(even) {{
        background-color: #fbfcfe;
    }}
    .empty {{
        color: var(--muted);
        font-style: italic;
    }}
    @media print {{
        main {{ padding: 20px; }}
        .summary {{ grid-template-columns: repeat(2, 1fr); }}
    }}
</style>
</head>
<body>
<main>
    <header>
        <h1>DevFlow Insight Report</h1>
        <div class="meta">
            Repository: <b>{repo}</b><br>
            Generated: {generated_at}<br>
            Prepared by: {prepared_by}
        </div>
    </header>

    <section class="summary">
        <div class="metric"><div class="metric-label">Commits</div><div class="metric-value">{commit_count}</div></div>
        <div class="metric"><div class="metric-label">Pull Requests</div><div class="metric-value">{pr_count}</div></div>
        <div class="metric"><div class="metric-label">Merged PRs</div><div class="metric-value">{merged_pr_count}</div></div>
        <div class="metric"><div class="metric-label">Issues</div><div class="metric-value">{issue_count}</div></div>
    </section>

    <h2>Top Contributors by Commits</h2>
    {top_contributors}

    <h2>Average PR Merge Time by Author (hours)</h2>
    {pr_merge}

    <h2>Commit Frequency by Week</h2>
    {commit_freq}

    <h2>PR Throughput by Week</h2>
    {pr_throughput}

    <h2>Issue Resolution Time by Author (hours)</h2>
    {issue_resolution}
</main>
</body>
</html>
"""


def df_to_html_table(df: pd.DataFrame) -> str:
    if df.empty:
        return '<p class="empty">No data available.</p>'
    return df.to_html(index=False, border=0)


def generate_report(repo: str, output_path: str | None = None) -> str:
    init_db()
    conn = get_connection()

    summary = pd.read_sql_query(
        """
        SELECT
            (SELECT COUNT(*) FROM commits) AS commit_count,
            (SELECT COUNT(*) FROM pull_requests) AS pr_count,
            (SELECT COUNT(*) FROM pull_requests WHERE merged_at IS NOT NULL) AS merged_pr_count,
            (SELECT COUNT(*) FROM issues) AS issue_count
        """,
        conn,
    ).iloc[0]

    html = HTML_TEMPLATE.format(
        repo=repo,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        prepared_by=os.getenv("DEVFLOW_AUTHOR", "Your Name"),
        commit_count=f"{int(summary['commit_count']):,}",
        pr_count=f"{int(summary['pr_count']):,}",
        merged_pr_count=f"{int(summary['merged_pr_count']):,}",
        issue_count=f"{int(summary['issue_count']):,}",
        top_contributors=df_to_html_table(top_contributors_by_commits(conn, limit=10)),
        pr_merge=df_to_html_table(avg_pr_merge_time_by_author(conn)),
        commit_freq=df_to_html_table(commit_frequency_by_week(conn)),
        pr_throughput=df_to_html_table(pr_throughput_by_week(conn)),
        issue_resolution=df_to_html_table(issue_resolution_time(conn)),
    )

    conn.close()

    if output_path is None:
        safe_repo = repo.replace("/", "_")
        output_path = f"report_{safe_repo}.html"

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"Report written to {output_path}")
    return output_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate an HTML activity report")
    parser.add_argument("repo", help="owner/repo, e.g. facebook/react")
    parser.add_argument("--output", help="Output HTML file path", default=None)
    args = parser.parse_args()

    generate_report(args.repo, args.output)
