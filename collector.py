"""
collector.py
Pulls commits, pull requests, and issues from the GitHub REST API
and stores them in the local SQLite database.

Usage:
    python collector.py owner/repo
    python collector.py owner/repo --max-pages 5

Requires a GITHUB_TOKEN environment variable (or .env file) for a
higher rate limit (5000 req/hr vs 60 req/hr unauthenticated).
"""

import argparse
import os
import time

import requests
from dotenv import load_dotenv

from db import get_connection, init_db, upsert_commits, upsert_issues, upsert_pull_requests

load_dotenv()

API_BASE = "https://api.github.com"


def get_headers() -> dict:
    token = os.getenv("GITHUB_TOKEN")
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_paginated(url: str, params: dict | None = None, max_pages: int = 10) -> list[dict]:
    """
    Generic paginator for GitHub list endpoints.
    Stops after max_pages or when there's no more data.
    """
    results = []
    params = dict(params or {})
    params.setdefault("per_page", 100)
    page = 1

    while page <= max_pages:
        params["page"] = page
        resp = requests.get(url, headers=get_headers(), params=params, timeout=30)

        if resp.status_code == 403:
            reset = resp.headers.get("X-RateLimit-Reset")
            print(f"Rate limited. Try again later (reset epoch: {reset}). Stopping early.")
            break

        resp.raise_for_status()
        data = resp.json()

        if not data:
            break

        results.extend(data)

        # Be polite to the API
        time.sleep(0.2)
        page += 1

    return results


def collect_commits(repo: str, max_pages: int = 10) -> list[dict]:
    """Fetch commit history for a repo."""
    print(f"Fetching commits for {repo}...")
    raw = fetch_paginated(f"{API_BASE}/repos/{repo}/commits", max_pages=max_pages)

    commits = []
    for c in raw:
        commit_info = c.get("commit", {})
        author_info = commit_info.get("author", {}) or {}
        gh_author = c.get("author") or {}

        commits.append({
            "sha": c["sha"],
            "repo": repo,
            "author_login": gh_author.get("login"),
            "author_name": author_info.get("name"),
            "date": author_info.get("date"),
            "message": (commit_info.get("message") or "").split("\n")[0][:200],
        })

    print(f"  -> {len(commits)} commits")
    return commits


def collect_pull_requests(repo: str, max_pages: int = 10) -> list[dict]:
    """Fetch pull requests (open + closed) for a repo, including diff stats."""
    print(f"Fetching pull requests for {repo}...")
    raw = fetch_paginated(
        f"{API_BASE}/repos/{repo}/pulls",
        params={"state": "all", "sort": "created", "direction": "desc"},
        max_pages=max_pages,
    )

    prs = []
    for pr in raw:
        author = pr.get("user") or {}
        prs.append({
            "id": pr["id"],
            "repo": repo,
            "number": pr["number"],
            "title": (pr.get("title") or "")[:200],
            "author_login": author.get("login"),
            "state": pr.get("state"),
            "created_at": pr.get("created_at"),
            "merged_at": pr.get("merged_at"),
            "closed_at": pr.get("closed_at"),
            # additions/deletions/changed_files require a per-PR call; see note below.
            "additions": None,
            "deletions": None,
            "changed_files": None,
        })

    print(f"  -> {len(prs)} pull requests")
    return prs


def enrich_pr_diff_stats(repo: str, prs: list[dict], limit: int = 30) -> list[dict]:
    """
    Optionally enrich a subset of PRs with additions/deletions/changed_files.
    This costs 1 extra API call per PR, so we cap it with `limit` to stay
    within rate limits for a quick demo.
    """
    print(f"Enriching diff stats for up to {limit} PRs...")
    for pr in prs[:limit]:
        url = f"{API_BASE}/repos/{repo}/pulls/{pr['number']}"
        resp = requests.get(url, headers=get_headers(), timeout=30)
        if resp.status_code != 200:
            continue
        data = resp.json()
        pr["additions"] = data.get("additions")
        pr["deletions"] = data.get("deletions")
        pr["changed_files"] = data.get("changed_files")
        time.sleep(0.2)
    return prs


def collect_issues(repo: str, max_pages: int = 10) -> list[dict]:
    """
    Fetch issues for a repo. The GitHub /issues endpoint also returns PRs,
    so we filter those out using the 'pull_request' key.
    """
    print(f"Fetching issues for {repo}...")
    raw = fetch_paginated(
        f"{API_BASE}/repos/{repo}/issues",
        params={"state": "all"},
        max_pages=max_pages,
    )

    issues = []
    for i in raw:
        if "pull_request" in i:
            continue  # skip, this is a PR not a real issue

        author = i.get("user") or {}
        issues.append({
            "id": i["id"],
            "repo": repo,
            "number": i["number"],
            "title": (i.get("title") or "")[:200],
            "author_login": author.get("login"),
            "state": i.get("state"),
            "created_at": i.get("created_at"),
            "closed_at": i.get("closed_at"),
        })

    print(f"  -> {len(issues)} issues")
    return issues


def run_collection(repo: str, max_pages: int = 10, enrich_limit: int = 30) -> None:
    init_db()
    conn = get_connection()

    commits = collect_commits(repo, max_pages=max_pages)
    upsert_commits(conn, commits)

    prs = collect_pull_requests(repo, max_pages=max_pages)
    prs = enrich_pr_diff_stats(repo, prs, limit=enrich_limit)
    upsert_pull_requests(conn, prs)

    issues = collect_issues(repo, max_pages=max_pages)
    upsert_issues(conn, issues)

    conn.close()
    print("Done. Data saved to devflow.db")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Collect GitHub repo activity into SQLite")
    parser.add_argument("repo", help="owner/repo, e.g. facebook/react")
    parser.add_argument("--max-pages", type=int, default=5, help="Pages of 100 items to fetch per endpoint")
    parser.add_argument("--enrich-limit", type=int, default=30, help="Number of PRs to fetch diff stats for")
    args = parser.parse_args()

    run_collection(args.repo, max_pages=args.max_pages, enrich_limit=args.enrich_limit)
