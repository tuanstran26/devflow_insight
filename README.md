# DevFlow Insight

DevFlow Insight is a small developer-productivity analytics tool for GitHub repositories. It collects commits, pull requests, and issues from the GitHub REST API, stores them in SQLite, runs SQL-backed analysis, and presents the results in a Streamlit dashboard plus an HTML report.

The project is designed as an interview-friendly demo of automation, data collection, SQL analytics, and lightweight operational deployment.

## What It Shows

- GitHub API collection for commits, pull requests, and issues
- SQLite schema and repeatable upserts for local analytics
- SQL-based metrics for contributor activity, PR throughput, merge time, issue resolution time, and PR size
- Streamlit dashboard with date filtering, charted trends, summary metrics, and CSV exports
- HTML report generation for a clean snapshot that can be printed to PDF
- Optional APScheduler wrapper for daily refresh automation
- AWS EC2 deployment path for a short-lived live demo

## Architecture

```text
GitHub REST API
      |
      v
collector.py  ----------> devflow.db (SQLite)
                                |
                                v
analysis.py  (SQL queries -> pandas DataFrames)
                                |
              -----------------+------------------
              |                |                  |
              v                v                  v
       dashboard.py       report.py          CSV exports
       Streamlit UI       HTML report        PowerBI / Excel
```

## Setup

Create a GitHub token at [github.com/settings/tokens](https://github.com/settings/tokens). For public repositories, a classic token with `public_repo` scope is enough.

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env`:

```bash
GITHUB_TOKEN=your_token_here
DEFAULT_REPO=owner/repo
DEVFLOW_AUTHOR=Your Name
DEVFLOW_TIMEZONE=Asia/Bangkok
```

## Run The Demo

Collect data from a repository with real history:

```bash
python collector.py owner/repo --max-pages 3 --enrich-limit 20
```

Launch the dashboard:

```bash
streamlit run dashboard.py
```

Generate the HTML report:

```bash
python report.py owner/repo
```

The report is written as `report_owner_repo.html`.

## Analysis Checks

You can sanity-check the SQL metrics directly from a Python shell:

```python
from db import get_connection
from analysis import top_contributors_by_commits, pr_throughput_by_week

conn = get_connection()
print(top_contributors_by_commits(conn, limit=10))
print(pr_throughput_by_week(conn))
conn.close()
```

Useful sanity checks:

- Top contributors should match names you expect from the repo history.
- PR throughput should not be empty if the repository uses pull requests.
- PR size distribution only appears for PRs included in `--enrich-limit`.
- Issue resolution data may be sparse if the repo does not use GitHub issues heavily.

## Scheduled Refresh Note

`scheduler.py` demonstrates how daily automation would work with APScheduler:

```bash
python scheduler.py owner/repo --hour 8 --minute 0
```

In production, the same wrapper could run on an EC2 instance, a container, or a small internal VM. The important idea is simple: `run_collection()` is idempotent because inserts use upserts, so the scheduled job can safely refresh the same repository every day.

## AWS EC2 Demo Path

For a short interview demo, a free-tier EC2 instance is enough:

```bash
sudo apt update
sudo apt install -y python3-venv git
git clone https://github.com/<your-user>/devflow-insight.git
cd devflow-insight
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env
python collector.py owner/repo --max-pages 3 --enrich-limit 20
streamlit run dashboard.py --server.port 80 --server.address 0.0.0.0
```

Open port `80` in the EC2 security group. If the live deployment is flaky, the fallback story is: the app is designed for EC2, the deployment steps are documented, and local Streamlit remains the primary demo path.

## Files

| File | Purpose |
|---|---|
| `collector.py` | Fetches GitHub commits, PRs, and issues |
| `db.py` | Initializes SQLite and writes rows |
| `schema.sql` | Database schema |
| `analysis.py` | SQL metrics exposed as pandas DataFrames |
| `dashboard.py` | Streamlit dashboard |
| `report.py` | HTML report generator |
| `scheduler.py` | APScheduler daily refresh example |

## CV Bullet

Built DevFlow Insight, a Python and SQL analytics tool that collects GitHub engineering activity, stores it in SQLite, visualizes contributor and pull-request metrics in Streamlit, and generates HTML reports with optional scheduled refresh automation.

## Cover Letter Blurb

I recently built DevFlow Insight, a small developer-productivity analytics project that reflects the kind of tooling I enjoy building: practical automation, clean data pipelines, SQL-backed analysis, and a dashboard that helps teams understand engineering flow. It collects GitHub commits, pull requests, and issues, turns them into metrics such as PR throughput and merge time, and packages the results in both Streamlit and HTML report formats.
