"""
scheduler.py
Optional APScheduler wrapper for daily GitHub activity refreshes.

Run locally:
    python scheduler.py owner/repo
"""

import argparse
import os
import time

from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv

from collector import run_collection

load_dotenv()


def scheduled_collection(repo: str, max_pages: int, enrich_limit: int) -> None:
    print(f"Starting scheduled collection for {repo}")
    run_collection(repo, max_pages=max_pages, enrich_limit=enrich_limit)


def start_scheduler(repo: str, hour: int = 8, minute: int = 0, max_pages: int = 5, enrich_limit: int = 30) -> None:
    scheduler = BackgroundScheduler(timezone=os.getenv("DEVFLOW_TIMEZONE", "UTC"))
    scheduler.add_job(
        scheduled_collection,
        trigger="cron",
        hour=hour,
        minute=minute,
        args=[repo, max_pages, enrich_limit],
        id=f"daily-devflow-{repo.replace('/', '-')}",
        replace_existing=True,
    )
    scheduler.start()
    print(f"Scheduled daily collection for {repo} at {hour:02d}:{minute:02d}. Press Ctrl+C to stop.")

    try:
        while True:
            time.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        print("Scheduler stopped.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run DevFlow Insight collection on a daily schedule")
    parser.add_argument("repo", help="owner/repo, e.g. facebook/react")
    parser.add_argument("--hour", type=int, default=8, help="Hour of day to run, 0-23")
    parser.add_argument("--minute", type=int, default=0, help="Minute of hour to run, 0-59")
    parser.add_argument("--max-pages", type=int, default=5, help="Pages of 100 items to fetch per endpoint")
    parser.add_argument("--enrich-limit", type=int, default=30, help="Number of PRs to fetch diff stats for")
    args = parser.parse_args()

    start_scheduler(
        args.repo,
        hour=args.hour,
        minute=args.minute,
        max_pages=args.max_pages,
        enrich_limit=args.enrich_limit,
    )
