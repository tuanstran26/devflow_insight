"""
dashboard.py
Streamlit dashboard for DevFlow Insight.

Run with:
    streamlit run dashboard.py
"""

import os

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

from analysis import (
    avg_pr_merge_time_by_author,
    commit_frequency_by_week,
    issue_resolution_time,
    pr_size_distribution,
    pr_throughput_by_week,
    top_contributors_by_commits,
)
from collector import run_collection
from db import get_connection, init_db

load_dotenv()

st.set_page_config(page_title="DevFlow Insight", layout="wide")

st.title("DevFlow Insight")
st.caption("Automated software engineering activity analytics - Python + SQL + GitHub API")


def chart_layout(fig):
    fig.update_layout(
        margin=dict(l=20, r=20, t=60, b=20),
        legend_title_text="",
    )
    return fig


# ---------------------------------------------------------------------------
# Sidebar: data collection controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Data Source")
    default_repo = os.getenv("DEFAULT_REPO", "facebook/react")
    repo = st.text_input("GitHub repo (owner/repo)", value=default_repo)

    max_pages = st.slider("Pages to fetch (100 items/page)", 1, 10, 3)
    enrich_limit = st.slider("PRs to enrich with diff stats", 0, 50, 20)

    if st.button("Collect / Refresh Data", type="primary"):
        with st.spinner(f"Fetching activity for {repo}..."):
            try:
                run_collection(repo, max_pages=max_pages, enrich_limit=enrich_limit)
                st.success("Data collected successfully.")
            except Exception as e:
                st.error(f"Collection failed: {e}")

    st.markdown("---")
    st.caption(
        "Tip: set GITHUB_TOKEN in a .env file to avoid GitHub API rate limits "
        "(60 req/hr unauthenticated vs 5000 req/hr with a token)."
    )

# ---------------------------------------------------------------------------
# Main dashboard
# ---------------------------------------------------------------------------
init_db()
conn = get_connection()

date_bounds = pd.read_sql_query(
    """
    SELECT MIN(activity_date) AS min_date, MAX(activity_date) AS max_date
    FROM (
        SELECT date(date) AS activity_date FROM commits
        UNION ALL
        SELECT date(created_at) AS activity_date FROM pull_requests
        UNION ALL
        SELECT date(created_at) AS activity_date FROM issues
    )
    WHERE activity_date IS NOT NULL
    """,
    conn,
)

start_date = None
end_date = None
with st.sidebar:
    st.header("Dashboard Filters")
    if date_bounds.empty or pd.isna(date_bounds.loc[0, "min_date"]):
        st.caption("Date filters appear after data collection.")
    else:
        min_date = pd.to_datetime(date_bounds.loc[0, "min_date"]).date()
        max_date = pd.to_datetime(date_bounds.loc[0, "max_date"]).date()
        selected_dates = st.date_input(
            "Activity date range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
        )
        if isinstance(selected_dates, tuple) and len(selected_dates) == 2:
            start_date = selected_dates[0].isoformat()
            end_date = selected_dates[1].isoformat()

summary = pd.read_sql_query(
    """
    SELECT
        (SELECT COUNT(*) FROM commits) AS commits,
        (SELECT COUNT(*) FROM pull_requests) AS pull_requests,
        (SELECT COUNT(*) FROM pull_requests WHERE merged_at IS NOT NULL) AS merged_prs,
        (SELECT COUNT(*) FROM issues) AS issues
    """,
    conn,
).iloc[0]

metric_cols = st.columns(4)
metric_cols[0].metric("Commits", f"{int(summary['commits']):,}")
metric_cols[1].metric("Pull Requests", f"{int(summary['pull_requests']):,}")
metric_cols[2].metric("Merged PRs", f"{int(summary['merged_prs']):,}")
metric_cols[3].metric("Issues", f"{int(summary['issues']):,}")

tab1, tab2, tab3, tab4 = st.tabs(
    ["Contributors", "Pull Requests", "Issues", "Export"]
)

with tab1:
    st.subheader("Top Contributors by Commits")
    df_top = top_contributors_by_commits(conn, limit=10, start_date=start_date, end_date=end_date)
    if df_top.empty:
        st.info("No commit data yet. Use the sidebar to collect data.")
    else:
        fig = px.bar(
            df_top,
            x="author_login",
            y="commit_count",
            title="Most Active Commit Authors",
            labels={"author_login": "Contributor", "commit_count": "Commits"},
        )
        st.plotly_chart(chart_layout(fig), use_container_width=True)
        st.dataframe(df_top, use_container_width=True)

    st.subheader("Commit Frequency by Week")
    df_freq = commit_frequency_by_week(conn, start_date=start_date, end_date=end_date)
    if not df_freq.empty:
        fig2 = px.line(
            df_freq,
            x="week",
            y="commit_count",
            markers=True,
            title="Weekly Commit Volume",
            labels={"week": "Week", "commit_count": "Commits"},
        )
        st.plotly_chart(chart_layout(fig2), use_container_width=True)

with tab2:
    st.subheader("Average PR Merge Time by Author (hours)")
    df_merge = avg_pr_merge_time_by_author(conn, start_date=start_date, end_date=end_date)
    if df_merge.empty:
        st.info("No merged PR data yet.")
    else:
        fig3 = px.bar(
            df_merge,
            x="author_login",
            y="avg_merge_hours",
            title="Average Time from PR Open to Merge",
            labels={"author_login": "Author", "avg_merge_hours": "Avg Hours"},
        )
        st.plotly_chart(chart_layout(fig3), use_container_width=True)
        st.dataframe(df_merge, use_container_width=True)

    st.subheader("PR Throughput by Week (Opened vs Merged)")
    df_through = pr_throughput_by_week(conn, start_date=start_date, end_date=end_date)
    if not df_through.empty:
        fig4 = px.line(
            df_through,
            x="week",
            y=["opened", "merged"],
            markers=True,
            title="Weekly PR Throughput",
            labels={"week": "Week", "value": "Pull Requests", "variable": "Status"},
        )
        st.plotly_chart(chart_layout(fig4), use_container_width=True)

    st.subheader("PR Size Distribution (lines changed)")
    df_size = pr_size_distribution(conn, start_date=start_date, end_date=end_date)
    if not df_size.empty:
        fig5 = px.histogram(
            df_size,
            x="total_changes",
            nbins=30,
            title="PR Size Distribution",
            labels={"total_changes": "Lines Changed"},
        )
        st.plotly_chart(chart_layout(fig5), use_container_width=True)

with tab3:
    st.subheader("Issue Resolution Time by Author (hours)")
    df_issues = issue_resolution_time(conn, start_date=start_date, end_date=end_date)
    if df_issues.empty:
        st.info("No closed-issue data yet.")
    else:
        fig6 = px.bar(
            df_issues,
            x="author_login",
            y="avg_resolution_hours",
            title="Average Issue Resolution Time",
            labels={"author_login": "Author", "avg_resolution_hours": "Avg Hours"},
        )
        st.plotly_chart(chart_layout(fig6), use_container_width=True)
        st.dataframe(df_issues, use_container_width=True)

with tab4:
    st.subheader("Export Data (PowerBI-ready)")
    st.caption("Download CSVs that can be loaded directly into PowerBI, Excel, or Google Sheets.")

    exports = {
        "top_contributors.csv": top_contributors_by_commits(conn, limit=50, start_date=start_date, end_date=end_date),
        "pr_merge_times.csv": avg_pr_merge_time_by_author(conn, start_date=start_date, end_date=end_date),
        "commit_frequency.csv": commit_frequency_by_week(conn, start_date=start_date, end_date=end_date),
        "issue_resolution.csv": issue_resolution_time(conn, start_date=start_date, end_date=end_date),
        "pr_throughput.csv": pr_throughput_by_week(conn, start_date=start_date, end_date=end_date),
        "pr_size_distribution.csv": pr_size_distribution(conn, start_date=start_date, end_date=end_date),
    }

    for filename, df in exports.items():
        if df.empty:
            continue
        st.download_button(
            label=f"Download {filename}",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name=filename,
            mime="text/csv",
        )

conn.close()
