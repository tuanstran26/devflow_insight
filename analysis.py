"""
analysis.py
SQL-backed analytics functions. Each function runs a SQL query against
the SQLite database and returns a pandas DataFrame, ready for display
in Streamlit, export to CSV, or inclusion in a report.
"""

import sqlite3
from typing import Any

import pandas as pd


def _date_filter(column: str, start_date: str | None, end_date: str | None) -> tuple[str, dict[str, Any]]:
    filters = []
    params: dict[str, Any] = {}
    if start_date:
        filters.append(f"date({column}) >= date(:start_date)")
        params["start_date"] = start_date
    if end_date:
        filters.append(f"date({column}) <= date(:end_date)")
        params["end_date"] = end_date
    return (" AND " + " AND ".join(filters) if filters else ""), params


def avg_pr_merge_time_by_author(
    conn: sqlite3.Connection,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """Average time (in hours) from PR creation to merge, per author."""
    query = """
        SELECT
            author_login,
            COUNT(*) AS merged_pr_count,
            ROUND(AVG((julianday(merged_at) - julianday(created_at)) * 24), 2) AS avg_merge_hours
        FROM pull_requests
        WHERE merged_at IS NOT NULL
        {date_filter}
        GROUP BY author_login
        ORDER BY avg_merge_hours ASC
    """
    date_filter, params = _date_filter("created_at", start_date, end_date)
    return pd.read_sql_query(query.format(date_filter=date_filter), conn, params=params)


def commit_frequency_by_week(
    conn: sqlite3.Connection,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """Number of commits per ISO week."""
    query = """
        SELECT
            strftime('%Y-W%W', date) AS week,
            COUNT(*) AS commit_count
        FROM commits
        WHERE 1 = 1
        {date_filter}
        GROUP BY week
        ORDER BY week ASC
    """
    date_filter, params = _date_filter("date", start_date, end_date)
    return pd.read_sql_query(query.format(date_filter=date_filter), conn, params=params)


def issue_resolution_time(
    conn: sqlite3.Connection,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """Average time (in hours) to close an issue, per author."""
    query = """
        SELECT
            author_login,
            COUNT(*) AS closed_issue_count,
            ROUND(AVG((julianday(closed_at) - julianday(created_at)) * 24), 2) AS avg_resolution_hours
        FROM issues
        WHERE closed_at IS NOT NULL
        {date_filter}
        GROUP BY author_login
        ORDER BY avg_resolution_hours ASC
    """
    date_filter, params = _date_filter("created_at", start_date, end_date)
    return pd.read_sql_query(query.format(date_filter=date_filter), conn, params=params)


def top_contributors_by_commits(
    conn: sqlite3.Connection,
    limit: int = 10,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """Top N contributors ranked by number of commits."""
    query = """
        SELECT
            author_login,
            COUNT(*) AS commit_count
        FROM commits
        WHERE author_login IS NOT NULL
        {date_filter}
        GROUP BY author_login
        ORDER BY commit_count DESC
        LIMIT :limit
    """
    date_filter, params = _date_filter("date", start_date, end_date)
    params["limit"] = int(limit)
    return pd.read_sql_query(query.format(date_filter=date_filter), conn, params=params)


def pr_throughput_by_week(
    conn: sqlite3.Connection,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """Number of PRs opened vs merged per week."""
    query = """
        SELECT
            strftime('%Y-W%W', created_at) AS week,
            COUNT(*) AS opened,
            SUM(CASE WHEN merged_at IS NOT NULL THEN 1 ELSE 0 END) AS merged
        FROM pull_requests
        WHERE 1 = 1
        {date_filter}
        GROUP BY week
        ORDER BY week ASC
    """
    date_filter, params = _date_filter("created_at", start_date, end_date)
    return pd.read_sql_query(query.format(date_filter=date_filter), conn, params=params)


def pr_size_distribution(
    conn: sqlite3.Connection,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """Lines changed (additions + deletions) per PR, for distribution analysis."""
    query = """
        SELECT
            number,
            author_login,
            additions,
            deletions,
            (COALESCE(additions, 0) + COALESCE(deletions, 0)) AS total_changes
        FROM pull_requests
        WHERE additions IS NOT NULL
        {date_filter}
        ORDER BY total_changes DESC
    """
    date_filter, params = _date_filter("created_at", start_date, end_date)
    return pd.read_sql_query(query.format(date_filter=date_filter), conn, params=params)


# Convenience registry used by the dashboard and report generator
ANALYSES = {
    "Avg PR Merge Time by Author": avg_pr_merge_time_by_author,
    "Commit Frequency by Week": commit_frequency_by_week,
    "Issue Resolution Time by Author": issue_resolution_time,
    "Top Contributors by Commits": top_contributors_by_commits,
    "PR Throughput by Week": pr_throughput_by_week,
    "PR Size Distribution": pr_size_distribution,
}
