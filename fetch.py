import json
import os
import re
import subprocess
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

API = "https://api.github.com"
HEADERS = {
    "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
    "Accept": "application/vnd.github+json",
}
# Kept outside OneDrive so syncing doesn't lock git files
CLONE_DIR = Path.home() / ".triagent" / "repos"


def parse_repo_url(url):
    m = re.fullmatch(r"https://github\.com/([\w.-]+)/([\w.-]+?)(?:\.git)?/?", url.strip())
    if not m or any(part in (".", "..") for part in m.groups()):
        raise ValueError("Use a URL like https://github.com/owner/repo")
    return m.group(1), m.group(2)


def get(path, **params):
    r = requests.get(f"{API}{path}", headers=HEADERS, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def fetch_issues(owner, repo, limit=10):
    issues = []
    for page in range(1, 6):  # hard cap: 5 pages
        batch = get(f"/repos/{owner}/{repo}/issues", state="open", per_page=50, page=page)
        for item in batch:
            if "pull_request" in item:
                continue
            issues.append({
                "number": item["number"],
                "title": item["title"],
                "body": (item["body"] or "")[:3000],  # saves LLM tokens
                "labels": [label["name"] for label in item["labels"]],
            })
            if len(issues) == limit:
                return issues
        if len(batch) < 50:
            break
    return issues


def fetch_commits(owner, repo, limit=30):
    return [
        {
            "sha": c["sha"][:7],
            "message": c["commit"]["message"].split("\n")[0],
            "date": c["commit"]["author"]["date"],
        }
        for c in get(f"/repos/{owner}/{repo}/commits", per_page=limit)
    ]


def clone_repo(owner, repo):
    target = CLONE_DIR / owner / repo
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["git", "clone", "--depth", "50",
             f"https://github.com/{owner}/{repo}.git", str(target)],
            check=True, timeout=300,
        )
    return target


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: python fetcher.py https://github.com/owner/repo")

    owner, repo = parse_repo_url(sys.argv[1])
    data = {
        "repo": f"{owner}/{repo}",
        "issues": fetch_issues(owner, repo),
        "commits": fetch_commits(owner, repo),
        "local_path": str(clone_repo(owner, repo)),
    }

    Path("runs").mkdir(exist_ok=True)
    Path("runs/data.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

    print(f"Issues: {len(data['issues'])}, commits: {len(data['commits'])}")
    for issue in data["issues"]:
        print(f"  #{issue['number']} {issue['title']}")


if __name__ == "__main__":
    main()